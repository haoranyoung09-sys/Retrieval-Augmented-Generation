"""Offline unit tests for Ollama / OpenAI / Gemini dense embeddings and 3-channel RRF search."""

from __future__ import annotations

from email.message import Message
import io
import json
from pathlib import Path
import tempfile
import unittest
from urllib import error as urllib_error
from urllib import request as urllib_request

from rag_tool.config import RAGConfig
from rag_tool.embeddings import (
    EmbeddingClient,
    EmbeddingConfig,
    EmbeddingError,
    dot_product,
    normalize_vector,
    pack_vector,
    unpack_vector,
)
from rag_tool.retriever import HybridRetriever
from rag_tool.storage import SQLiteIndexStore


class _FakeResponse:
    def __init__(self, payload: dict) -> None:
        self._raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    def read(self, amt: int = -1) -> bytes:
        return self._raw if amt < 0 else self._raw[:amt]

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None


def _semantic_toy_vector(text: str) -> list[float]:
    """Deterministic 4-dim semantic vector mapping paraphrases with zero lexical overlap together."""
    low = text.lower()
    v = [0.05, 0.05, 0.05, 0.05]
    # Dim 0: compiler / SSA / UB domain
    if any(k in low for k in ("llvm", "ssa", "undefined behavior", "编译器优化", "代码凭空消失")):
        v[0] += 1.0
    # Dim 1: power grid / frequency / inertia domain
    if any(k in low for k in ("50hz", "电网", "inertia", "旋转惯量", "大停电", "电网频率崩塌")):
        v[1] += 1.0
    # Dim 2: market microstructure / adverse selection domain
    if any(k in low for k in ("clob", "做市商", "adverse selection", "逆向选择", "lvr", "流动性亏损")):
        v[2] += 1.0
    # Dim 3: generic fallback
    if sum(v) <= 0.25:
        v[3] += 1.0
    return v


class TestEmbeddingsAndDenseRAG(unittest.TestCase):
    def test_vector_pack_unpack_and_normalization(self) -> None:
        raw = [3.0, 4.0, 0.0]
        norm = normalize_vector(raw)
        self.assertAlmostEqual(norm[0], 0.6, places=6)
        self.assertAlmostEqual(norm[1], 0.8, places=6)
        blob = pack_vector(norm)
        restored = unpack_vector(blob)
        self.assertEqual(len(restored), 3)
        self.assertAlmostEqual(dot_product(norm, restored), 1.0, places=5)

    def test_ollama_modern_and_legacy_fallback_protocols(self) -> None:
        calls: list[str] = []

        def ollama_modern(req: urllib_request.Request, timeout: float = 30.0) -> _FakeResponse:
            calls.append(req.full_url)
            body = json.loads(req.data.decode("utf-8"))
            self.assertEqual(body["model"], "bge-m3")
            vecs = [_semantic_toy_vector(t) for t in body["input"]]
            return _FakeResponse({"embeddings": vecs})

        client = EmbeddingClient(EmbeddingConfig(provider="ollama", model="bge-m3"), urlopen_fn=ollama_modern)
        vecs = client.embed_texts(["LLVM SSA", "电网 50Hz"])
        self.assertEqual(len(vecs), 2)
        self.assertTrue(calls[0].endswith("/api/embed"))
        self.assertAlmostEqual(dot_product(vecs[0], vecs[0]), 1.0, places=5)

        legacy_calls: list[str] = []

        def ollama_legacy(req: urllib_request.Request, timeout: float = 30.0) -> _FakeResponse:
            legacy_calls.append(req.full_url)
            if req.full_url.endswith("/api/embed"):
                raise urllib_error.HTTPError(req.full_url, 404, "Not Found", Message(), io.BytesIO(b"404"))
            body = json.loads(req.data.decode("utf-8"))
            return _FakeResponse({"embedding": _semantic_toy_vector(body["prompt"])})

        legacy_client = EmbeddingClient(
            EmbeddingConfig(provider="ollama", model="nomic-embed-text"),
            urlopen_fn=ollama_legacy,
        )
        legacy_vecs = legacy_client.embed_texts(["LLVM SSA", "CLOB 做市商"])
        self.assertEqual(len(legacy_vecs), 2)
        self.assertEqual(len(legacy_calls), 3)
        self.assertTrue(legacy_calls[1].endswith("/api/embeddings"))

    def test_openai_and_gemini_provider_protocols(self) -> None:
        seen_headers: dict[str, str] = {}

        def fake_openai(req: urllib_request.Request, timeout: float = 30.0) -> _FakeResponse:
            seen_headers["auth"] = req.get_header("Authorization") or ""
            body = json.loads(req.data.decode("utf-8"))
            # Deliberately return out of order to verify index sorting
            items = [
                {"index": idx, "embedding": _semantic_toy_vector(text)}
                for idx, text in enumerate(body["input"])
            ]
            items.reverse()
            return _FakeResponse({"data": items})

        oa = EmbeddingClient(
            EmbeddingConfig(provider="openai", model="text-embedding-3-small", api_key="sk-test"),
            urlopen_fn=fake_openai,
        )
        oa_vecs = oa.embed_texts(["LLVM SSA", "电网 50Hz"])
        self.assertEqual(seen_headers["auth"], "Bearer sk-test")
        self.assertGreater(oa_vecs[0][0], oa_vecs[0][1])
        self.assertGreater(oa_vecs[1][1], oa_vecs[1][0])

        seen_tasks: list[str] = []

        def fake_gemini(req: urllib_request.Request, timeout: float = 30.0) -> _FakeResponse:
            self.assertEqual(req.get_header("X-goog-api-key"), "gem-key")
            body = json.loads(req.data.decode("utf-8"))
            reqs = body["requests"]
            seen_tasks.extend(r["taskType"] for r in reqs)
            return _FakeResponse(
                {"embeddings": [{"values": _semantic_toy_vector(r["content"]["parts"][0]["text"])} for r in reqs]}
            )

        gem = EmbeddingClient(
            EmbeddingConfig(provider="gemini", model="text-embedding-004", api_key="gem-key"),
            urlopen_fn=fake_gemini,
        )
        gem.embed_texts(["LLVM SSA"], is_query=False)
        gem.embed_query("代码凭空消失")
        self.assertEqual(seen_tasks, ["RETRIEVAL_DOCUMENT", "RETRIEVAL_QUERY"])

    def test_incremental_embedding_cache_and_zero_lexical_overlap_dense_retrieval(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            kdir = root / "knowledge"
            kdir.mkdir()
            db_path = root / "index.db"

            (kdir / "compiler.md").write_text(
                "---\nid: d-comp\ntitle: LLVM 编译器底层\nstage: 7\ndomain: deep-foundations\n"
                "tags: [llvm, ssa, ub]\nsummary: SSA 与未定义行为\n---\n\n"
                "# LLVM 编译器底层\n\n## 1. 未定义行为\n\nLLVM 利用 Undefined Behavior 假设激进删除不可达分支。\n",
                encoding="utf-8",
            )
            (kdir / "grid.md").write_text(
                "---\nid: d-grid\ntitle: 交流电网同步\nstage: 7\ndomain: deep-foundations\n"
                "tags: [grid, inertia]\nsummary: 旋转惯量与频率稳定\n---\n\n"
                "# 交流电网同步\n\n## 1. 旋转惯量\n\n同步发电机旋转惯量维持 50Hz 电网稳定。\n",
                encoding="utf-8",
            )

            embed_calls = 0

            def fake_ollama(req: urllib_request.Request, timeout: float = 30.0) -> _FakeResponse:
                nonlocal embed_calls
                embed_calls += 1
                body = json.loads(req.data.decode("utf-8"))
                return _FakeResponse({"embeddings": [_semantic_toy_vector(t) for t in body["input"]]})

            store = SQLiteIndexStore(RAGConfig(knowledge_dir=kdir, db_path=db_path))
            store.index_directory(full=True)
            retriever = HybridRetriever(store)
            embedder = EmbeddingClient(EmbeddingConfig(provider="ollama", model="bge-m3"), urlopen_fn=fake_ollama)

            # Querying dense before embedding raises an actionable EmbeddingError
            with self.assertRaises(EmbeddingError):
                retriever.search("代码凭空消失", embedder=embedder)

            # First embed computes all chunks
            st1 = store.embed_chunks(embedder)
            self.assertEqual(st1.embedded, st1.total_chunks)
            self.assertEqual(st1.skipped_cached, 0)
            self.assertEqual(st1.dim, 4)
            calls_after_first = embed_calls

            # Second embed hits 100% cache with zero extra API calls
            st2 = store.embed_chunks(embedder)
            self.assertEqual(st2.embedded, 0)
            self.assertEqual(st2.skipped_cached, st1.total_chunks)
            self.assertEqual(embed_calls, calls_after_first)

            # Stats surfaces dense coverage accurately
            stats = store.get_stats()
            self.assertEqual(len(stats["dense_indexes"]), 1)
            self.assertEqual(stats["dense_indexes"][0]["model"], "bge-m3")
            self.assertEqual(stats["dense_indexes"][0]["embedded_chunks"], st1.total_chunks)

            # Paraphrase query with ZERO lexical overlap against compiler.md:
            # Offline lexical search misses it, while 3-channel dense hybrid search nails Top-1!
            offline_hits = retriever.search("代码凭空消失", top_k=3)
            self.assertEqual(offline_hits, [])
            dense_hits = retriever.search("代码凭空消失", top_k=3, embedder=embedder)
            self.assertGreaterEqual(len(dense_hits), 1)
            self.assertEqual(dense_hits[0].doc_id, "d-comp")
            self.assertGreater(dense_hits[0].dense_score, 0.9)

            # Deleting a document cascades cleanly to chunk_embeddings
            (kdir / "grid.md").unlink()
            store.index_directory(full=False)
            stats_after_del = store.get_stats()
            self.assertEqual(stats_after_del["dense_indexes"][0]["embedded_chunks"], stats_after_del["total_chunks"])


if __name__ == "__main__":
    unittest.main()
