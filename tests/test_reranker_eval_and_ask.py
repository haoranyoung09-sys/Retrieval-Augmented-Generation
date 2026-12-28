"""Offline unit tests for RerankClient, LLMClient (`rag.py ask`), embedding retries, aliases, and evaluator."""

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
from rag_tool.embeddings import EmbeddingClient, EmbeddingConfig
from rag_tool.evaluator import EvalCase, evaluate_retriever, load_eval_cases
from rag_tool.llm_client import LLMClient, LLMConfig
from rag_tool.reranker import RerankClient, RerankConfig
from rag_tool.retriever import HybridRetriever, build_grounded_qa_prompts
from rag_tool.storage import SQLiteIndexStore


class _FakeHTTPResp:
    def __init__(self, payload: dict) -> None:
        self._raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    def read(self, amt: int = -1) -> bytes:
        return self._raw if amt < 0 else self._raw[:amt]

    def __enter__(self) -> "_FakeHTTPResp":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None


class TestRerankerEvalAskAndRetries(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.kb_dir = self.root / "kb"
        self.kb_dir.mkdir()
        self.db_path = self.root / "idx.db"

        (self.kb_dir / "q.md").write_text(
            "---\n"
            "id: math-01-queue\n"
            "title: 排队论与容量动力学\n"
            "stage: 9\n"
            "domain: math-stats-decisions\n"
            "aliases: [queue-theory]\n"
            "tags: [queuing, littles-law]\n"
            "summary: Little Law 与 M/M/1 尾延迟。\n"
            "---\n\n"
            "# 排队论与容量动力学\n\n"
            "## 1. 排队定律\n\n"
            "### 1.1 Little Law\n\n"
            "系统并发数等于吞吐量乘以平均响应时间。\n\n"
            "### 1.2 利用率拐点\n\n"
            "当利用率接近 100% 时排队等待时间呈双曲线爆炸。\n",
            encoding="utf-8",
        )
        (self.kb_dir / "c.md").write_text(
            "---\n"
            "id: math-02-control\n"
            "title: 控制论与负反馈稳定\n"
            "stage: 9\n"
            "domain: math-stats-decisions\n"
            "tags: [control, pid]\n"
            "summary: PID 控制器与时滞振荡。\n"
            "---\n\n"
            "# 控制论与负反馈稳定\n\n"
            "## 1. PID 控制\n\n"
            "积分饱和 Integral Windup 与时间延迟会导致自动扩缩容剧烈震荡。\n",
            encoding="utf-8",
        )

        self.cfg = RAGConfig(knowledge_dir=self.kb_dir, db_path=self.db_path)
        self.store = SQLiteIndexStore(self.cfg)
        self.store.index_directory(full=True)
        self.retriever = HybridRetriever(self.store)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_embedding_transient_429_retry_and_progress(self) -> None:
        attempts = 0
        sleeps: list[float] = []
        progress_events: list[tuple[int, int]] = []

        def flaky_urlopen(req: urllib_request.Request, timeout: float = 30.0) -> _FakeHTTPResp:
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                raise urllib_error.HTTPError(req.full_url, 429, "Too Many Requests", Message(), io.BytesIO(b"rate limit"))
            body = json.loads(req.data.decode("utf-8"))
            return _FakeHTTPResp({"embeddings": [[1.0, 0.0] for _ in body["input"]]})

        client = EmbeddingClient(
            EmbeddingConfig(provider="ollama", model="bge-m3", max_retries=2, retry_backoff_sec=0.1, batch_size=1),
            urlopen_fn=flaky_urlopen,
            sleep_fn=lambda s: sleeps.append(s),
        )
        vecs = client.embed_texts(["alpha", "beta"], progress_cb=lambda d, t: progress_events.append((d, t)))
        self.assertEqual(len(vecs), 2)
        self.assertEqual(attempts, 3)
        self.assertEqual(sleeps, [0.1])
        self.assertEqual(progress_events, [(1, 2), (2, 2)])

    def test_reranker_reorders_candidates_and_expands_section(self) -> None:
        def fake_rerank(req: urllib_request.Request, timeout: float = 30.0) -> _FakeHTTPResp:
            body = json.loads(req.data.decode("utf-8"))
            docs = body["documents"]
            results = []
            for idx, text in enumerate(docs):
                score = 0.98 if "利用率" in text else 0.12
                results.append({"index": idx, "relevance_score": score})
            return _FakeHTTPResp({"results": results})

        rr = RerankClient(
            RerankConfig(provider="openai", model="bge-reranker-v2-m3", base_url="http://127.0.0.1:8000/v1"),
            urlopen_fn=fake_rerank,
        )
        hits = self.retriever.search("排队", top_k=2, expand_section=True, reranker=rr)
        self.assertGreaterEqual(len(hits), 1)
        self.assertEqual(hits[0].doc_id, "math-01-queue")
        self.assertGreater(hits[0].rerank_score, 0.9)
        # Section expansion merges both 1.1 and 1.2 under "## 1. 排队定律"
        self.assertIn("Little Law", hits[0].content)
        self.assertIn("双曲线爆炸", hits[0].content)

    def test_llm_client_grounded_qa_across_providers(self) -> None:
        hits = self.retriever.search("PID 积分饱和", top_k=2)
        sys_p, usr_p = build_grounded_qa_prompts("什么是积分饱和？", hits)
        self.assertIn("来源", sys_p)
        self.assertIn("Integral Windup", usr_p)

        def fake_ollama(req: urllib_request.Request, timeout: float = 90.0) -> _FakeHTTPResp:
            return _FakeHTTPResp({"message": {"content": "积分饱和会导致震荡 [来源: c.md:L12-L16]"}})

        ans = LLMClient(LLMConfig(provider="ollama", model="qwen2.5:7b"), urlopen_fn=fake_ollama).generate(sys_p, usr_p)
        self.assertIn("c.md", ans)

        def fake_openai(req: urllib_request.Request, timeout: float = 90.0) -> _FakeHTTPResp:
            self.assertEqual(req.get_header("Authorization"), "Bearer sk-qa")
            return _FakeHTTPResp({"choices": [{"message": {"content": "OpenAI grounded answer"}}]})

        ans2 = LLMClient(
            LLMConfig(provider="openai", model="gpt-4o-mini", api_key="sk-qa"),
            urlopen_fn=fake_openai,
        ).generate(sys_p, usr_p)
        self.assertEqual(ans2, "OpenAI grounded answer")

        def fake_gemini(req: urllib_request.Request, timeout: float = 90.0) -> _FakeHTTPResp:
            self.assertEqual(req.get_header("X-goog-api-key"), "gem-qa")
            return _FakeHTTPResp({"candidates": [{"content": {"parts": [{"text": "Gemini grounded answer"}]}}]})

        ans3 = LLMClient(
            LLMConfig(provider="gemini", model="gemini-2.5-flash", api_key="gem-qa"),
            urlopen_fn=fake_gemini,
        ).generate(sys_p, usr_p)
        self.assertEqual(ans3, "Gemini grounded answer")

    def test_alias_resolution_and_evaluator_metrics(self) -> None:
        chain = self.retriever.get_logic_chain("queue-theory")
        self.assertIsNotNone(chain)
        self.assertEqual(chain["document"]["doc_id"], "math-01-queue")

        bench_file = self.root / "bench.jsonl"
        bench_file.write_text(
            json.dumps({"query": "Little Law 排队 利用率", "expected_doc_id": "math-01-queue", "category": "math"})
            + "\n"
            + json.dumps({"query": "PID 积分饱和 震荡", "expected_doc_ids": ["math-02-control"], "category": "math"})
            + "\n",
            encoding="utf-8",
        )
        cases = load_eval_cases(bench_file)
        self.assertEqual(len(cases), 2)
        summary = evaluate_retriever(self.retriever, cases, top_k=5)
        self.assertEqual(summary.hit_at_1, 1.0)
        self.assertEqual(summary.mrr_at_k, 1.0)
        self.assertEqual(summary.ndcg_at_k, 1.0)
        self.assertEqual(summary.failures, [])


if __name__ == "__main__":
    unittest.main()
