"""Zero-dependency HTTP cross-encoder reranker clients (Jina, Cohere, OpenAI-compat / vLLM, Ollama).

Uses only Python 3 standard library (`urllib.request`, `json`, `time`) so the
repository remains 100% pip-free while enabling two-stage Retrieve -> Rerank pipelines.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
import time
from typing import Callable, Sequence
from urllib import error as urllib_error
from urllib import request as urllib_request

SUPPORTED_RERANK_PROVIDERS = ("jina", "cohere", "openai", "ollama")

DEFAULT_RERANK_MODELS: dict[str, str] = {
    "jina": "jina-reranker-v2-base-multilingual",
    "cohere": "rerank-v3.5",
    "openai": "bge-reranker-v2-m3",
    "ollama": "bge-reranker-v2-m3",
}

DEFAULT_RERANK_URLS: dict[str, str] = {
    "jina": "https://api.jina.ai/v1/rerank",
    "cohere": "https://api.cohere.com/v2/rerank",
    "openai": "http://127.0.0.1:8000/v1/rerank",
    "ollama": "http://127.0.0.1:11434/api/rerank",
}

_RETRYABLE_HTTP_CODES = frozenset({408, 429, 500, 502, 503, 504})


class RerankError(RuntimeError):
    """Raised when an HTTP reranker request fails."""


@dataclass(frozen=True)
class RerankConfig:
    provider: str = "openai"
    model: str = ""
    base_url: str = ""
    api_key: str = ""
    timeout_sec: float = 30.0
    max_retries: int = 2
    retry_backoff_sec: float = 0.5

    def resolved(self) -> "RerankConfig":
        prov = (self.provider or "openai").strip().lower()
        if prov not in SUPPORTED_RERANK_PROVIDERS:
            raise ValueError(
                f"不支持的 Reranker 提供方 '{self.provider}'，可选：{', '.join(SUPPORTED_RERANK_PROVIDERS)}"
            )
        model = self.model.strip() or DEFAULT_RERANK_MODELS[prov]
        base_url = (self.base_url.strip() or DEFAULT_RERANK_URLS[prov]).rstrip("/")
        api_key = self.api_key.strip()
        if not api_key:
            api_key = os.environ.get("RAG_RERANK_API_KEY", "").strip()
        if not api_key and prov == "jina":
            api_key = os.environ.get("JINA_API_KEY", "").strip()
        if not api_key and prov == "cohere":
            api_key = os.environ.get("COHERE_API_KEY", "").strip()
        if not api_key and prov == "openai":
            api_key = os.environ.get("OPENAI_API_KEY", "").strip()
        return RerankConfig(
            provider=prov,
            model=model,
            base_url=base_url,
            api_key=api_key,
            timeout_sec=max(1.0, float(self.timeout_sec)),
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
        timeout_sec: float = 30.0,
        max_retries: int = 2,
        retry_backoff_sec: float = 0.5,
    ) -> "RerankConfig":
        return cls(
            provider=provider or os.environ.get("RAG_RERANK_PROVIDER") or "openai",
            model=model or os.environ.get("RAG_RERANK_MODEL") or "",
            base_url=base_url or os.environ.get("RAG_RERANK_BASE_URL") or "",
            api_key=api_key or os.environ.get("RAG_RERANK_API_KEY") or "",
            timeout_sec=timeout_sec,
            max_retries=max_retries,
            retry_backoff_sec=retry_backoff_sec,
        ).resolved()


class RerankClient:
    """Zero-dependency HTTP cross-encoder reranker client."""

    def __init__(
        self,
        config: RerankConfig,
        urlopen_fn: Callable[..., object] = urllib_request.urlopen,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self.config = config.resolved()
        self._urlopen = urlopen_fn
        self._sleep = sleep_fn

    def _resolve_endpoint(self) -> str:
        url = self.config.base_url
        if url.endswith("/rerank"):
            return url
        if self.config.provider == "ollama":
            return f"{url}/api/rerank"
        return f"{url}/rerank"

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
                raise RerankError(
                    f"Rerank HTTP {exc.code} ({self.config.provider} @ {url}): {detail or exc.reason}"
                ) from exc
            except (urllib_error.URLError, TimeoutError, OSError) as exc:
                if attempt + 1 < attempts:
                    delay = self.config.retry_backoff_sec * (2**attempt)
                    if delay > 0.0:
                        self._sleep(delay)
                    continue
                raise RerankError(
                    f"无法连接 Reranker 服务 ({self.config.provider} @ {url})：{exc}"
                ) from exc

        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise RerankError(f"Reranker 返回非合法 JSON：{raw[:200]}") from exc
        if not isinstance(data, dict):
            raise RerankError(f"Reranker 返回异常结构：{type(data).__name__}")
        return data

    def rerank(
        self,
        query: str,
        documents: Sequence[str],
        top_n: int | None = None,
    ) -> list[tuple[int, float]]:
        """Score candidate documents against query, returning sorted (index, relevance_score) pairs."""
        docs = list(documents)
        if not query.strip() or not docs:
            return []

        url = self._resolve_endpoint()
        headers: dict[str, str] = {}
        is_local = "127.0.0.1" in url or "localhost" in url
        if self.config.provider in ("jina", "cohere") and not self.config.api_key and not is_local:
            raise RerankError(
                f"调用 {self.config.provider} Reranker 需要提供 API Key（--rerank-api-key 或环境变量 RAG_RERANK_API_KEY）。"
            )
        if self.config.api_key:
            headers["Authorization"] = f"Bearer {self.config.api_key}"

        payload: dict[str, object] = {
            "model": self.config.model,
            "query": query,
            "documents": docs,
        }
        if top_n is not None and top_n > 0:
            payload["top_n"] = min(top_n, len(docs))

        data = self._post_json(url, payload, headers=headers)
        items = data.get("results") or data.get("data")
        if not isinstance(items, list):
            raise RerankError(f"Reranker 响应缺少 results 列表：{list(data.keys())}")

        scored: list[tuple[int, float]] = []
        for pos, item in enumerate(items):
            if not isinstance(item, dict):
                continue
            idx = int(item.get("index", pos))
            if idx < 0 or idx >= len(docs):
                continue
            raw_score = item.get("relevance_score", item.get("score", 0.0))
            scored.append((idx, float(raw_score)))

        scored.sort(key=lambda pair: (-pair[1], pair[0]))
        return scored
