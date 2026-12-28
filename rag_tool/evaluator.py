"""Offline retrieval evaluation harness (`python rag.py eval`).

Computes Hit@1, Hit@3, Hit@K, Recall@K, MRR@K, and NDCG@K over a JSONL golden benchmark
so retrieval tuning (BM25 weights, bilingual synonyms, dense 3-way RRF, and cross-encoder
reranking) can be measured quantitatively.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
import json
import math
from pathlib import Path
from typing import Any

from .embeddings import EmbeddingClient
from .reranker import RerankClient
from .retriever import HybridRetriever


@dataclass
class EvalCase:
    query: str
    expected_doc_ids: list[str]
    stage: int | None = None
    domain: str | None = None
    category: str = "general"


@dataclass
class EvalFailure:
    query: str
    expected_doc_ids: list[str]
    actual_top_ids: list[str]
    rank: int | None
    category: str


@dataclass
class EvalSummary:
    total_cases: int
    top_k: int
    hit_at_1: float
    hit_at_3: float
    hit_at_k: float
    recall_at_k: float
    mrr_at_k: float
    ndcg_at_k: float
    by_category: dict[str, dict[str, float | int]] = field(default_factory=dict)
    failures: list[EvalFailure] = field(default_factory=list)


def load_eval_cases(path: Path) -> list[EvalCase]:
    """Load golden retrieval evaluation cases from a JSONL file."""
    cases: list[EvalCase] = []
    for line_no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        obj = json.loads(stripped)
        query = str(obj.get("query", "")).strip()
        if not query:
            raise ValueError(f"评测集第 {line_no} 行缺少 query 字段。")
        expected = obj.get("expected_doc_ids")
        if expected is None and obj.get("expected_doc_id"):
            expected = [obj["expected_doc_id"]]
        if not isinstance(expected, list) or not expected:
            raise ValueError(f"评测集第 {line_no} 行缺少 expected_doc_ids / expected_doc_id。")
        cases.append(
            EvalCase(
                query=query,
                expected_doc_ids=[str(x).strip() for x in expected if str(x).strip()],
                stage=int(obj["stage"]) if obj.get("stage") is not None else None,
                domain=str(obj["domain"]).strip() if obj.get("domain") else None,
                category=str(obj.get("category") or obj.get("domain") or "general").strip(),
            )
        )
    return cases


def _ndcg_at_k(ranked_doc_ids: list[str], relevant: set[str], k: int) -> float:
    if not relevant or k <= 0:
        return 0.0
    dcg = 0.0
    for idx, doc_id in enumerate(ranked_doc_ids[:k], start=1):
        if doc_id in relevant:
            dcg += 1.0 / math.log2(idx + 1)
    ideal_hits = min(len(relevant), k)
    idcg = sum(1.0 / math.log2(i + 1) for i in range(1, ideal_hits + 1))
    return dcg / idcg if idcg > 0.0 else 0.0


def evaluate_retriever(
    retriever: HybridRetriever,
    cases: list[EvalCase],
    *,
    top_k: int = 5,
    embedder: EmbeddingClient | None = None,
    reranker: RerankClient | None = None,
) -> EvalSummary:
    """Evaluate retriever against golden cases and compute standard IR metrics."""
    eff_k = max(1, int(top_k))
    if not cases:
        return EvalSummary(0, eff_k, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)

    hit1 = 0
    hit3 = 0
    hitk = 0
    recall_sum = 0.0
    mrr_sum = 0.0
    ndcg_sum = 0.0
    cat_buckets: dict[str, list[tuple[int, float, float]]] = defaultdict(list)
    failures: list[EvalFailure] = []

    for case in cases:
        hits = retriever.search(
            query=case.query,
            top_k=eff_k,
            stage=case.stage,
            domain=case.domain,
            expand_chain=False,
            unique_docs=True,
            embedder=embedder,
            reranker=reranker,
        )
        ranked_ids = [h.doc_id for h in hits]
        relevant = set(case.expected_doc_ids)

        first_rank: int | None = None
        for idx, did in enumerate(ranked_ids, start=1):
            if did in relevant:
                first_rank = idx
                break

        is_hit1 = 1 if first_rank == 1 else 0
        is_hit3 = 1 if (first_rank is not None and first_rank <= 3) else 0
        is_hitk = 1 if (first_rank is not None and first_rank <= eff_k) else 0
        rr = (1.0 / first_rank) if first_rank is not None else 0.0
        recall = len(set(ranked_ids[:eff_k]) & relevant) / len(relevant)
        ndcg = _ndcg_at_k(ranked_ids, relevant, eff_k)

        hit1 += is_hit1
        hit3 += is_hit3
        hitk += is_hitk
        recall_sum += recall
        mrr_sum += rr
        ndcg_sum += ndcg
        cat_buckets[case.category].append((is_hit1, rr, ndcg))

        if not is_hit1:
            failures.append(
                EvalFailure(
                    query=case.query,
                    expected_doc_ids=case.expected_doc_ids,
                    actual_top_ids=ranked_ids[:3],
                    rank=first_rank,
                    category=case.category,
                )
            )

    n = len(cases)
    by_category: dict[str, dict[str, float | int]] = {}
    for cat, vals in sorted(cat_buckets.items()):
        cn = len(vals)
        by_category[cat] = {
            "count": cn,
            "hit_at_1": round(sum(v[0] for v in vals) / cn, 4),
            "mrr_at_k": round(sum(v[1] for v in vals) / cn, 4),
            "ndcg_at_k": round(sum(v[2] for v in vals) / cn, 4),
        }

    return EvalSummary(
        total_cases=n,
        top_k=eff_k,
        hit_at_1=round(hit1 / n, 4),
        hit_at_3=round(hit3 / n, 4),
        hit_at_k=round(hitk / n, 4),
        recall_at_k=round(recall_sum / n, 4),
        mrr_at_k=round(mrr_sum / n, 4),
        ndcg_at_k=round(ndcg_sum / n, 4),
        by_category=by_category,
        failures=failures,
    )


def format_eval_summary(summary: EvalSummary, max_failures: int = 15) -> str:
    lines = [
        f"=== RAG 检索质量评测报告（样本数 {summary.total_cases}，K={summary.top_k}）===",
        f"Hit@1      : {summary.hit_at_1 * 100:.2f}%",
        f"Hit@3      : {summary.hit_at_3 * 100:.2f}%",
        f"Hit@{summary.top_k:<6}: {summary.hit_at_k * 100:.2f}%",
        f"Recall@{summary.top_k:<3}: {summary.recall_at_k * 100:.2f}%",
        f"MRR@{summary.top_k:<6}: {summary.mrr_at_k:.4f}",
        f"NDCG@{summary.top_k:<5}: {summary.ndcg_at_k:.4f}",
    ]
    if summary.by_category:
        lines.append("")
        lines.append("按分类细分：")
        for cat, info in summary.by_category.items():
            lines.append(
                f"  - {cat:<22} (n={info['count']:>2}): "
                f"Hit@1={float(info['hit_at_1']) * 100:5.1f}% | "
                f"MRR={float(info['mrr_at_k']):.4f} | NDCG={float(info['ndcg_at_k']):.4f}"
            )
    if summary.failures:
        lines.append("")
        lines.append(f"未命中 Top-1 用例（共 {len(summary.failures)} 条，展示前 {min(len(summary.failures), max_failures)} 条）：")
        for f in summary.failures[:max_failures]:
            lines.append(
                f"  - [{f.category}] \"{f.query}\" | 期望={f.expected_doc_ids} | 实际Top3={f.actual_top_ids} (rank={f.rank})"
            )
    return "\n".join(lines)
