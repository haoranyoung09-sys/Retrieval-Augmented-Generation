"""Zero-dependency grounded Q&A LLM client (Ollama, OpenAI-compatible, Gemini).

Powers `python rag.py ask "<query>"` using only Python 3 standard library HTTP calls
so users can query the local knowledge base and receive strictly cited answers without
installing any external SDK.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
import time
from typing import Callable
from urllib import error as urllib_error
from urllib import request as urllib_request

SUPPORTED_LLM_PROVIDERS = ("ollama", "openai", "gemini")

DEFAULT_LLM_MODELS: dict[str, str] = {
    "ollama": "qwen2.5:7b",
    "openai": "gpt-4o-mini",
    "gemini": "gemini-2.5-flash",
}

DEFAULT_LLM_BASE_URLS: dict[str, str] = {
    "ollama": "http://127.0.0.1:11434",
    "openai": "https://api.openai.com/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta",
}

_RETRYABLE_HTTP_CODES = frozenset({408, 429, 500, 502, 503, 504})


class LLMClientError(RuntimeError):
    """Raised when a local Ollama or cloud LLM generation request fails."""


@dataclass(frozen=True)
class LLMConfig:
    provider: str = "ollama"
    model: str = ""
    base_url: str = ""
    api_key: str = ""
    temperature: float = 0.2
    max_tokens: int = 1600
    timeout_sec: float = 90.0
    max_retries: int = 2
    retry_backoff_sec: float = 0.5

    def resolved(self) -> "LLMConfig":
        prov = (self.provider or "ollama").strip().lower()
        if prov not in SUPPORTED_LLM_PROVIDERS:
            raise ValueError(
                f"不支持的 LLM 提供方 '{self.provider}'，可选：{', '.join(SUPPORTED_LLM_PROVIDERS)}"
            )
        model = self.model.strip() or DEFAULT_LLM_MODELS[prov]
        base_url = (self.base_url.strip() or DEFAULT_LLM_BASE_URLS[prov]).rstrip("/")
        api_key = self.api_key.strip()
        if not api_key:
            api_key = os.environ.get("RAG_LLM_API_KEY", "").strip()
        if not api_key and prov == "openai":
            api_key = os.environ.get("OPENAI_API_KEY", "").strip()
        if not api_key and prov == "gemini":
            api_key = (
                os.environ.get("GEMINI_API_KEY", "").strip()
                or os.environ.get("GOOGLE_API_KEY", "").strip()
            )
        return LLMConfig(
            provider=prov,
            model=model,
            base_url=base_url,
            api_key=api_key,
            temperature=max(0.0, min(2.0, float(self.temperature))),
            max_tokens=max(64, int(self.max_tokens)),
            timeout_sec=max(5.0, float(self.timeout_sec)),
            max_retries=max(0, int(self.max_retries)),
            retry_backoff_sec=max(0.0, float(self.retry_backoff_sec)),
        )

    @classmethod
    def from_env(
        cls,
        provider: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        api_key: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 1600,
        timeout_sec: float = 90.0,
    ) -> "LLMConfig":
        return cls(
            provider=provider or os.environ.get("RAG_LLM_PROVIDER") or "ollama",
            model=model or os.environ.get("RAG_LLM_MODEL") or "",
            base_url=base_url or os.environ.get("RAG_LLM_BASE_URL") or "",
            api_key=api_key or os.environ.get("RAG_LLM_API_KEY") or "",
            temperature=temperature,
            max_tokens=max_tokens,
            timeout_sec=timeout_sec,
        ).resolved()


class LLMClient:
    """Zero-dependency HTTP chat client for grounded RAG answers."""

    def __init__(
        self,
        config: LLMConfig,
        urlopen_fn: Callable[..., object] = urllib_request.urlopen,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self.config = config.resolved()
        self._urlopen = urlopen_fn
        self._sleep = sleep_fn

    def _post_json(self, url: str, payload: dict, headers: dict[str, str]) -> dict:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req_headers = {"Content-Type": "application/json", **headers}
        attempts = self.config.max_retries + 1
        raw = ""
        for attempt in range(attempts):
            req = urllib_request.Request(url, data=body, headers=req_headers, method="POST")
            try:
                with self._urlopen(req, timeout=self.config.timeout_sec) as resp:
                    raw = resp.read().decode("utf-8", errors="replace")
                break
            except urllib_error.HTTPError as exc:
                detail = ""
                try:
                    detail = exc.read(512).decode("utf-8", errors="replace").strip()
                except OSError:
                    detail = ""
                if exc.code in _RETRYABLE_HTTP_CODES and attempt + 1 < attempts:
                    delay = self.config.retry_backoff_sec * (2**attempt)
                    if delay > 0.0:
                        self._sleep(delay)
                    continue
                raise LLMClientError(
                    f"LLM HTTP {exc.code} ({self.config.provider} @ {url}): {detail or exc.reason}"
                ) from exc
            except (urllib_error.URLError, TimeoutError, OSError) as exc:
                if attempt + 1 < attempts:
                    delay = self.config.retry_backoff_sec * (2**attempt)
                    if delay > 0.0:
                        self._sleep(delay)
                    continue
                raise LLMClientError(
                    f"无法连接 LLM 服务 ({self.config.provider} @ {url})：{exc}"
                ) from exc

        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise LLMClientError(f"LLM 返回非合法 JSON：{raw[:200]}") from exc
        if not isinstance(data, dict):
            raise LLMClientError(f"LLM 返回异常结构：{type(data).__name__}")
        return data

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        """Generate a grounded answer from the configured local/cloud LLM provider."""
        prov = self.config.provider
        if prov == "ollama":
            url = f"{self.config.base_url}/api/chat"
            payload = {
                "model": self.config.model,
                "stream": False,
                "options": {
                    "temperature": self.config.temperature,
                    "num_predict": self.config.max_tokens,
                },
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            }
            data = self._post_json(url, payload, headers={})
            msg = data.get("message")
            if isinstance(msg, dict) and isinstance(msg.get("content"), str):
                return msg["content"].strip()
            if isinstance(data.get("response"), str):
                return data["response"].strip()
            raise LLMClientError(f"Ollama 响应缺少 message.content：{list(data.keys())}")

        if prov == "openai":
            is_local = "127.0.0.1" in self.config.base_url or "localhost" in self.config.base_url
            if not self.config.api_key and not is_local:
                raise LLMClientError(
                    "调用 OpenAI 兼容云端模型需要提供 API Key（--llm-api-key 或环境变量 RAG_LLM_API_KEY / OPENAI_API_KEY）。"
                )
            headers: dict[str, str] = {}
            if self.config.api_key:
                headers["Authorization"] = f"Bearer {self.config.api_key}"
            url = f"{self.config.base_url}/chat/completions"
            payload = {
                "model": self.config.model,
                "temperature": self.config.temperature,
                "max_tokens": self.config.max_tokens,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            }
            data = self._post_json(url, payload, headers=headers)
            choices = data.get("choices")
            if isinstance(choices, list) and choices:
                first = choices[0]
                if isinstance(first, dict) and isinstance(first.get("message"), dict):
                    content = first["message"].get("content")
                    if isinstance(content, str):
                        return content.strip()
            raise LLMClientError(f"OpenAI 兼容接口响应缺少 choices[0].message.content：{list(data.keys())}")

        if prov == "gemini":
            if not self.config.api_key:
                raise LLMClientError(
                    "调用 Gemini 生成模型需要提供 API Key（--llm-api-key 或环境变量 RAG_LLM_API_KEY / GEMINI_API_KEY）。"
                )
            model_ref = (
                self.config.model
                if self.config.model.startswith("models/")
                else f"models/{self.config.model}"
            )
            url = f"{self.config.base_url}/{model_ref}:generateContent"
            payload = {
                "systemInstruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                "generationConfig": {
                    "temperature": self.config.temperature,
                    "maxOutputTokens": self.config.max_tokens,
                },
            }
            data = self._post_json(
                url,
                payload,
                headers={"x-goog-api-key": self.config.api_key},
            )
            candidates = data.get("candidates")
            if isinstance(candidates, list) and candidates:
                parts = (candidates[0].get("content") or {}).get("parts") or []
                texts = [str(p.get("text", "")) for p in parts if isinstance(p, dict) and p.get("text")]
                if texts:
                    return "\n".join(texts).strip()
            raise LLMClientError(f"Gemini 响应缺少有效文本候选：{list(data.keys())}")

        raise LLMClientError(f"未知 LLM 提供方：{prov}")
