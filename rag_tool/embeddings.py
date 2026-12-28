"""Zero-dependency dense vector embedding clients (Ollama, OpenAI-compatible, Gemini).

Uses only the Python 3 standard library (`urllib.request`, `array`, `json`, `math`)
so the RAG repository remains 100% pip-free while unlocking local Ollama and cloud
semantic vector retrieval fused with BM25+ and char N-gram TF-IDF via RRF.
"""

from __future__ import annotations

from array import array
from dataclasses import dataclass
import json
import math
import os
import sys
import time
from typing import Callable, Sequence
from urllib import error as urllib_error
from urllib import request as urllib_request

SUPPORTED_PROVIDERS = ("ollama", "openai", "gemini")

DEFAULT_MODELS: dict[str, str] = {
    "ollama": "bge-m3",
    "openai": "text-embedding-3-small",
    "gemini": "gemini-embedding-001",
}

_RETRYABLE_HTTP_CODES = frozenset({408, 429, 500, 502, 503, 504})

DEFAULT_BASE_URLS: dict[str, str] = {
    "ollama": "http://127.0.0.1:11434",
    "openai": "https://api.openai.com/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta",
}


class EmbeddingError(RuntimeError):
    """Raised when a local Ollama or cloud embedding request fails."""


@dataclass(frozen=True)
class EmbeddingConfig:
    provider: str = "ollama"
    model: str = ""
    base_url: str = ""
    api_key: str = ""
    batch_size: int = 16
    timeout_sec: float = 30.0
    max_retries: int = 2
    retry_backoff_sec: float = 0.5

    def resolved(self) -> "EmbeddingConfig":
        prov = (self.provider or "ollama").strip().lower()
        if prov not in SUPPORTED_PROVIDERS:
            raise ValueError(
                f"不支持的 Embedding 提供方 '{self.provider}'，可选：{', '.join(SUPPORTED_PROVIDERS)}"
            )
        model = self.model.strip() or DEFAULT_MODELS[prov]
        base_url = (self.base_url.strip() or DEFAULT_BASE_URLS[prov]).rstrip("/")
        api_key = self.api_key.strip()
        if not api_key:
            api_key = os.environ.get("RAG_EMBED_API_KEY", "").strip()
        if not api_key and prov == "openai":
            api_key = os.environ.get("OPENAI_API_KEY", "").strip()
        if not api_key and prov == "gemini":
            api_key = (
                os.environ.get("GEMINI_API_KEY", "").strip()
                or os.environ.get("GOOGLE_API_KEY", "").strip()
            )
        return EmbeddingConfig(
            provider=prov,
            model=model,
            base_url=base_url,
            api_key=api_key,
            batch_size=max(1, int(self.batch_size)),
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
        batch_size: int = 16,
        timeout_sec: float = 30.0,
        max_retries: int = 2,
        retry_backoff_sec: float = 0.5,
    ) -> "EmbeddingConfig":
        env_provider = provider or os.environ.get("RAG_EMBED_PROVIDER") or "ollama"
        env_model = model or os.environ.get("RAG_EMBED_MODEL") or ""
        env_base_url = base_url or os.environ.get("RAG_EMBED_BASE_URL") or ""
        env_api_key = api_key or os.environ.get("RAG_EMBED_API_KEY") or ""
        return cls(
            provider=env_provider,
            model=env_model,
            base_url=env_base_url,
            api_key=env_api_key,
            batch_size=batch_size,
            timeout_sec=timeout_sec,
            max_retries=max_retries,
            retry_backoff_sec=retry_backoff_sec,
        ).resolved()


def normalize_vector(vec: Sequence[float]) -> list[float]:
    """L2-normalize a float vector; return zeros unchanged."""
    vals = [float(x) for x in vec]
    norm_sq = sum(x * x for x in vals)
    if norm_sq <= 0.0:
        return vals
    inv = 1.0 / math.sqrt(norm_sq)
    return [x * inv for x in vals]


def pack_vector(vec: Sequence[float]) -> bytes:
    """Serialize float vector into compact little-endian float32 bytes."""
    arr = array("f", vec)
    if sys.byteorder != "little":
        arr.byteswap()
    return arr.tobytes()


def unpack_vector(blob: bytes) -> array:
    """Deserialize compact little-endian float32 bytes into an array('f')."""
    arr = array("f")
    arr.frombytes(blob)
    if sys.byteorder != "little":
        arr.byteswap()
    return arr


def dot_product(a: Sequence[float], b: Sequence[float]) -> float:
    """Compute exact dot product (cosine similarity for L2-normalized vectors)."""
    if len(a) != len(b):
        return 0.0
    return float(sum(x * y for x, y in zip(a, b)))


class EmbeddingClient:
    """Zero-dependency HTTP client for Ollama, OpenAI-compatible, and Gemini embeddings."""

    def __init__(
        self,
        config: EmbeddingConfig,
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
                raise EmbeddingError(
                    f"Embedding HTTP {exc.code} ({self.config.provider} @ {url}): {detail or exc.reason}"
                ) from exc
            except (urllib_error.URLError, TimeoutError, OSError) as exc:
                if attempt + 1 < attempts:
                    delay = self.config.retry_backoff_sec * (2**attempt)
                    if delay > 0.0:
                        self._sleep(delay)
                    continue
                raise EmbeddingError(
                    f"无法连接 Embedding 服务 ({self.config.provider} @ {url})：{exc}"
                ) from exc

        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise EmbeddingError(f"Embedding 服务返回非合法 JSON：{raw[:200]}") from exc
        if not isinstance(data, dict):
            raise EmbeddingError(f"Embedding 服务返回异常结构：{type(data).__name__}")
        return data

    def _embed_ollama_batch(self, texts: list[str]) -> list[list[float]]:
        # Modern Ollama >= 0.1.46 supports batch /api/embed; fall back to legacy /api/embeddings on 404.
        url = f"{self.config.base_url}/api/embed"
        try:
            data = self._post_json(url, {"model": self.config.model, "input": texts}, headers={})
            embeddings = data.get("embeddings")
            if isinstance(embeddings, list) and len(embeddings) == len(texts):
                return [normalize_vector(v) for v in embeddings]
            if isinstance(data.get("embedding"), list) and len(texts) == 1:
                return [normalize_vector(data["embedding"])]
        except EmbeddingError as exc:
            if "HTTP 404" not in str(exc):
                raise

        legacy_url = f"{self.config.base_url}/api/embeddings"
        results: list[list[float]] = []
        for text in texts:
            data = self._post_json(legacy_url, {"model": self.config.model, "prompt": text}, headers={})
            vec = data.get("embedding")
            if not isinstance(vec, list) or not vec:
                raise EmbeddingError(f"Ollama 响应缺少 embedding 字段：{data}")
            results.append(normalize_vector(vec))
        return results

    def _embed_openai_batch(self, texts: list[str]) -> list[list[float]]:
        if not self.config.api_key and "127.0.0.1" not in self.config.base_url and "localhost" not in self.config.base_url:
            raise EmbeddingError(
                "调用 OpenAI 兼容云端 Embedding 需要提供 API Key（--api-key 或设置 RAG_EMBED_API_KEY / OPENAI_API_KEY）。"
            )
        headers: dict[str, str] = {}
        if self.config.api_key:
            headers["Authorization"] = f"Bearer {self.config.api_key}"
        url = f"{self.config.base_url}/embeddings"
        data = self._post_json(url, {"model": self.config.model, "input": texts}, headers=headers)
        items = data.get("data")
        if not isinstance(items, list) or len(items) != len(texts):
            raise EmbeddingError(f"OpenAI 兼容接口返回向量数不匹配：期望 {len(texts)}，实际 {type(items).__name__}")
        ordered = sorted(items, key=lambda item: int(item.get("index", 0)))
        vectors: list[list[float]] = []
        for item in ordered:
            vec = item.get("embedding")
            if not isinstance(vec, list) or not vec:
                raise EmbeddingError("OpenAI 兼容接口返回空向量。")
            vectors.append(normalize_vector(vec))
        return vectors

    def _embed_gemini_batch(self, texts: list[str], task_type: str) -> list[list[float]]:
        if not self.config.api_key:
            raise EmbeddingError(
                "调用 Gemini Embedding 需要提供 API Key（--api-key 或设置 RAG_EMBED_API_KEY / GEMINI_API_KEY）。"
            )
        model_ref = (
            self.config.model
            if self.config.model.startswith("models/")
            else f"models/{self.config.model}"
        )
        url = f"{self.config.base_url}/{model_ref}:batchEmbedContents"
        requests_payload = [
            {
                "model": model_ref,
                "content": {"parts": [{"text": text}]},
                "taskType": task_type,
            }
            for text in texts
        ]
        data = self._post_json(
            url,
            {"requests": requests_payload},
            headers={"x-goog-api-key": self.config.api_key},
        )
        items = data.get("embeddings")
        if not isinstance(items, list) or len(items) != len(texts):
            raise EmbeddingError(f"Gemini Embedding 返回数量不匹配：期望 {len(texts)}")
        vectors: list[list[float]] = []
        for item in items:
            vals = item.get("values") if isinstance(item, dict) else None
            if not isinstance(vals, list) or not vals:
                raise EmbeddingError("Gemini Embedding 返回空向量。")
            vectors.append(normalize_vector(vals))
        return vectors

    def embed_texts(
        self,
        texts: Sequence[str],
        *,
        is_query: bool = False,
        progress_cb: Callable[[int, int], None] | None = None,
    ) -> list[list[float]]:
        """Embed a sequence of texts in batches, returning L2-normalized vectors."""
        cleaned = [t if t and t.strip() else " " for t in texts]
        if not cleaned:
            return []

        all_vectors: list[list[float]] = []
        step = self.config.batch_size
        total = len(cleaned)
        for start in range(0, total, step):
            batch = cleaned[start : start + step]
            if self.config.provider == "ollama":
                all_vectors.extend(self._embed_ollama_batch(batch))
            elif self.config.provider == "openai":
                all_vectors.extend(self._embed_openai_batch(batch))
            elif self.config.provider == "gemini":
                task = "RETRIEVAL_QUERY" if is_query else "RETRIEVAL_DOCUMENT"
                all_vectors.extend(self._embed_gemini_batch(batch, task_type=task))
            else:
                raise EmbeddingError(f"未知 Embedding 提供方：{self.config.provider}")
            if progress_cb is not None:
                progress_cb(min(total, start + len(batch)), total)
        return all_vectors

    def embed_query(self, query: str) -> list[float]:
        vectors = self.embed_texts([query], is_query=True)
        if not vectors:
            raise EmbeddingError("查询向量生成失败。")
        return vectors[0]
