"""Hybrid offline retriever (BM25+ + char N-gram TF-IDF + RRF) and logic-chain graph engine."""

from __future__ import annotations

import json
import math
import re
import sqlite3
from collections import defaultdict, deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from .config import RAGConfig, ZH_PHRASE_STOPWORDS
from .embeddings import EmbeddingClient, EmbeddingError, dot_product, unpack_vector
from .reranker import RerankClient
from .storage import SQLiteIndexStore
from .tokenizer import (
    expand_query_ngrams,
    expand_query_terms,
    get_expanded_sibling_ngram_sets,
    get_expanded_sibling_token_sets,
    load_synonym_groups,
    normalize_text,
    split_cjk_subspans,
    tokenize_char_ngrams,
    tokenize_lexical,
)

_PHRASE_CHUNK_RE = re.compile(r"[\u4e00-\u9fff]{2,}|[a-z0-9]+(?:[-_./+][a-z0-9]+)*")
_SQL_BATCH_SIZE = 400


@dataclass
class DocRef:
    doc_id: str
    title: str
    rel_path: str
    stage: int = 0
    domain: str = ""


@dataclass
class LogicChainInfo:
    prerequisites: list[DocRef] = field(default_factory=list)
    dependents: list[DocRef] = field(default_factory=list)
    related: list[DocRef] = field(default_factory=list)


@dataclass
class SearchResult:
    chunk_id: str
    doc_id: str
    rel_path: str
    doc_title: str
    stage: int
    domain: str
    tags: list[str]
    heading: str
    parent_heading: str
    breadcrumb: str
    start_line: int
    end_line: int
    content: str
    rrf_score: float
    bm25_score: float
    cosine_score: float
    phrase_bonus: float
    dense_score: float = 0.0
    rerank_score: float = 0.0
    matched_terms: list[str] = field(default_factory=list)
    expanded_anchors: list[str] = field(default_factory=list)
    prev_snippet: str | None = None
    next_snippet: str | None = None
    logic_chain: LogicChainInfo | None = None


def _batched(items: list[str], batch_size: int = _SQL_BATCH_SIZE) -> Iterable[list[str]]:
    for idx in range(0, len(items), batch_size):
        yield items[idx : idx + batch_size]


def _extract_phrase_targets(norm_query: str) -> list[str]:
    spans: list[str] = []
    for m in _PHRASE_CHUNK_RE.finditer(norm_query):
        val = m.group(0).strip()
        if not val:
            continue
        if "\u4e00" <= val[0] <= "\u9fff":
            sub_parts = split_cjk_subspans(val)
        else:
            sub_parts = [val]
        for sub in sub_parts:
            if len(sub) < 2 or sub in ZH_PHRASE_STOPWORDS:
                continue
            if sub not in spans:
                spans.append(sub)
    return spans


class HybridRetriever:
    """Offline hybrid RAG retriever over SQLiteIndexStore."""

    def __init__(self, store: SQLiteIndexStore) -> None:
        self.store = store
        self.config = store.config
        self.synonym_groups = load_synonym_groups(self.config.synonyms_path)

    def _load_doc_graph(
        self, conn: sqlite3.Connection
    ) -> tuple[dict[str, dict], dict[str, list[str]]]:
        docs: dict[str, dict] = {}
        dependents: dict[str, list[str]] = defaultdict(list)
        for row in conn.execute("SELECT * FROM documents;"):
            prereqs = json.loads(row["prerequisites_json"])
            related = json.loads(row["related_json"])
            aliases = json.loads(row["aliases_json"]) if "aliases_json" in row.keys() else []
            docs[row["doc_id"]] = {
                "doc_id": row["doc_id"],
                "title": row["title"],
                "rel_path": row["rel_path"],
                "stage": int(row["stage"]),
                "domain": row["domain"],
                "status": row["status"],
                "difficulty": row["difficulty"],
                "summary": row["summary"],
                "tags": json.loads(row["tags_json"]),
                "aliases": aliases,
                "prerequisites": prereqs,
                "related": related,
                "chunk_count": int(row["chunk_count"]),
            }
            for pre in prereqs:
                dependents[pre].append(row["doc_id"])
        return docs, dependents

    @staticmethod
    def _to_doc_ref(doc_id: str, docs_map: dict[str, dict]) -> DocRef:
        info = docs_map.get(doc_id)
        if not info:
            return DocRef(doc_id=doc_id, title=f"[未索引文档: {doc_id}]", rel_path="")
        return DocRef(
            doc_id=info["doc_id"],
            title=info["title"],
            rel_path=info["rel_path"],
            stage=info["stage"],
            domain=info["domain"],
        )

    def _get_eligible_chunk_ids(
        self,
        conn: sqlite3.Connection,
        stage: int | None,
        domain: str | None,
        tag: str | None,
    ) -> set[str] | None:
        if stage is None and not domain and not tag:
            return None

        sql = """
            SELECT c.chunk_id, d.tags_json
            FROM chunks c
            JOIN documents d ON c.doc_id = d.doc_id
            WHERE 1=1
        """
        params: list[object] = []
        if stage is not None:
            sql += " AND d.stage = ?"
            params.append(stage)
        if domain:
            sql += " AND lower(d.domain) = lower(?)"
            params.append(domain)

        tag_norm = normalize_text(tag).strip() if tag else ""
        eligible: set[str] = set()
        for row in conn.execute(sql, params):
            if tag_norm:
                doc_tags = [normalize_text(t) for t in json.loads(row["tags_json"])]
                if not any(tag_norm == t or tag_norm in t for t in doc_tags):
                    continue
            eligible.add(row["chunk_id"])
        return eligible

    def search(
        self,
        query: str,
        top_k: int = 5,
        stage: int | None = None,
        domain: str | None = None,
        tag: str | None = None,
        expand_chain: bool = True,
        include_neighbors: bool = False,
        expand_section: bool = False,
        unique_docs: bool = False,
        min_score: float = 0.0,
        embedder: EmbeddingClient | None = None,
        reranker: RerankClient | None = None,
    ) -> list[SearchResult]:
        """Run hybrid BM25+ & N-gram TF-IDF (plus optional dense vector) retrieval fused with RRF."""
        if not query or not query.strip() or top_k <= 0 or not self.store.exists():
            return []

        cfg = self.config
        norm_query = normalize_text(query).strip()
        weighted_terms, expanded_anchors = expand_query_terms(
            norm_query,
            self.synonym_groups,
            synonym_weight=cfg.synonym_weight,
            max_per_group=cfg.max_synonyms_per_group,
        )
        weighted_ngrams = expand_query_ngrams(
            norm_query,
            self.synonym_groups,
            synonym_weight=cfg.synonym_weight,
            max_per_group=cfg.max_synonyms_per_group,
        )

        if not weighted_terms and not weighted_ngrams and embedder is None:
            return []

        with self.store.connect() as conn:
            self.store.init_schema(conn)
            meta = {
                row["key"]: row["value"]
                for row in conn.execute("SELECT key, value FROM meta_info;")
            }
            total_chunks = int(meta.get("total_chunks", "0"))
            avg_doc_len = float(meta.get("avg_doc_len", "0.0"))
            if total_chunks <= 0 or avg_doc_len <= 0.0:
                return []

            eligible = self._get_eligible_chunk_ids(conn, stage=stage, domain=domain, tag=tag)
            if eligible is not None and not eligible:
                return []

            # Fetch chunk lengths and cosine norms needed for scoring
            chunk_stats: dict[str, tuple[float, float]] = {}
            for row in conn.execute("SELECT chunk_id, token_len, cosine_norm FROM chunks;"):
                cid = row["chunk_id"]
                if eligible is not None and cid not in eligible:
                    continue
                chunk_stats[cid] = (float(row["token_len"]), float(row["cosine_norm"]))

            if not chunk_stats:
                return []

            # --- Channel 1: BM25+ Lexical Retrieval ---
            bm25_scores: dict[str, float] = defaultdict(float)
            matched_terms_map: dict[str, list[str]] = defaultdict(list)
            chunk_matched_sets: dict[str, set[str]] = defaultdict(set)
            base_query_terms = set(tokenize_lexical(norm_query))

            lex_terms = list(weighted_terms.keys())
            if lex_terms:
                lex_df: dict[str, int] = {}
                for batch in _batched(lex_terms):
                    placeholders = ",".join("?" for _ in batch)
                    for row in conn.execute(
                        f"SELECT term, df FROM lexical_df WHERE term IN ({placeholders});",
                        batch,
                    ):
                        lex_df[row["term"]] = int(row["df"])

                present_terms = [t for t in lex_terms if t in lex_df]
                k1 = cfg.bm25_k1
                b = cfg.bm25_b
                delta = cfg.bm25_delta

                for batch in _batched(present_terms):
                    placeholders = ",".join("?" for _ in batch)
                    for row in conn.execute(
                        f"SELECT term, chunk_id, tf FROM lexical_postings WHERE term IN ({placeholders});",
                        batch,
                    ):
                        cid = row["chunk_id"]
                        stats_tuple = chunk_stats.get(cid)
                        if stats_tuple is None:
                            continue
                        dl, _ = stats_tuple
                        term = row["term"]
                        tf = float(row["tf"])
                        df = lex_df[term]
                        # Lucene non-negative IDF (safe on small focused corpora)
                        idf = math.log(1.0 + (total_chunks - df + 0.5) / (df + 0.5))
                        denom = tf + k1 * (1.0 - b + b * (dl / avg_doc_len))
                        score = weighted_terms[term] * idf * (((tf * (k1 + 1.0)) / denom) + delta)
                        bm25_scores[cid] += score
                        chunk_matched_sets[cid].add(term)
                        if len(matched_terms_map[cid]) < 12 and term not in matched_terms_map[cid]:
                            matched_terms_map[cid].append(term)

                # Reject synonym-only noise hits that matched only a severed fragment of a multi-token
                # synonym (e.g. "系统" sliced out of "自治系统" when querying "BGP") without hitting any
                # original query term or any complete synonym sibling.
                if expanded_anchors and bm25_scores:
                    sibling_sets = get_expanded_sibling_token_sets(
                        norm_query, self.synonym_groups, set(weighted_terms.keys())
                    )
                    noise_cids = [
                        cid
                        for cid in bm25_scores
                        if not (chunk_matched_sets[cid] & base_query_terms)
                        and not any(
                            sib_set.issubset(chunk_matched_sets[cid])
                            for sib_set in sibling_sets
                        )
                    ]
                    for cid in noise_cids:
                        del bm25_scores[cid]

            # --- Channel 2: Char N-gram TF-IDF Cosine Retrieval ---
            cosine_scores: dict[str, float] = {}
            if weighted_ngrams:
                unique_ngs = list(weighted_ngrams.keys())
                ng_df: dict[str, int] = {}
                for batch in _batched(unique_ngs):
                    placeholders = ",".join("?" for _ in batch)
                    for row in conn.execute(
                        f"SELECT ngram, df FROM ngram_df WHERE ngram IN ({placeholders});",
                        batch,
                    ):
                        ng_df[row["ngram"]] = int(row["df"])

                q_weights: dict[str, float] = {}
                q_norm_sq = 0.0
                for ng, mult in weighted_ngrams.items():
                    df = ng_df.get(ng)
                    if df is None:
                        continue
                    idf = math.log(1.0 + total_chunks / (df + 1.0))
                    w = mult * idf
                    q_weights[ng] = w
                    q_norm_sq += w * w

                if q_norm_sq > 0.0:
                    q_norm = math.sqrt(q_norm_sq)
                    dot_products: dict[str, float] = defaultdict(float)
                    chunk_matched_ngrams: dict[str, set[str]] = defaultdict(set)
                    for batch in _batched(list(q_weights.keys())):
                        placeholders = ",".join("?" for _ in batch)
                        for row in conn.execute(
                            f"SELECT ngram, chunk_id, tf FROM ngram_postings WHERE ngram IN ({placeholders});",
                            batch,
                        ):
                            cid = row["chunk_id"]
                            if cid not in chunk_stats:
                                continue
                            ng = row["ngram"]
                            idf = math.log(1.0 + total_chunks / (ng_df[ng] + 1.0))
                            doc_w = float(row["tf"]) * idf
                            dot_products[cid] += q_weights[ng] * doc_w
                            chunk_matched_ngrams[cid].add(ng)

                    for cid, dot in dot_products.items():
                        _, doc_norm = chunk_stats[cid]
                        if doc_norm > 0.0:
                            cos_val = dot / (q_norm * doc_norm)
                            if cos_val > 0.0:
                                cosine_scores[cid] = cos_val

                    # Apply the same synonym-fragment guard to Channel 2 so severed n-grams
                    # (e.g. "sup"/"per" from "superposition" or "膨胀" from "表膨胀") cannot
                    # promote unrelated chunks via cosine-only matching.
                    if expanded_anchors and cosine_scores:
                        base_query_ngrams = set(tokenize_char_ngrams(norm_query))
                        sibling_ngram_sets = get_expanded_sibling_ngram_sets(
                            norm_query, self.synonym_groups, set(weighted_ngrams.keys())
                        )
                        noise_cos_cids = [
                            cid
                            for cid in cosine_scores
                            if not (chunk_matched_ngrams[cid] & base_query_ngrams)
                            and not any(
                                sib_set.issubset(chunk_matched_ngrams[cid])
                                for sib_set in sibling_ngram_sets
                            )
                        ]
                        for cid in noise_cos_cids:
                            del cosine_scores[cid]

            # --- Channel 3 (Optional): Dense Semantic Embedding Cosine Retrieval ---
            dense_scores: dict[str, float] = {}
            if embedder is not None:
                emb_cfg = embedder.config
                emb_rows = conn.execute(
                    """
                    SELECT chunk_id, vector_blob
                    FROM chunk_embeddings
                    WHERE provider = ? AND model = ?;
                    """,
                    (emb_cfg.provider, emb_cfg.model),
                ).fetchall()
                if not emb_rows:
                    raise EmbeddingError(
                        f"当前索引中尚未找到 ({emb_cfg.provider}/{emb_cfg.model}) 的稠密向量。"
                        f"请先运行：`python rag.py embed --provider {emb_cfg.provider} --model {emb_cfg.model}`"
                    )
                q_vec = embedder.embed_query(query)
                for row in emb_rows:
                    cid = row["chunk_id"]
                    if cid not in chunk_stats:
                        continue
                    sim = dot_product(q_vec, unpack_vector(row["vector_blob"]))
                    if sim > 0.0:
                        dense_scores[cid] = sim

            # Drop cosine-only candidates below the noise floor so RRF never promotes spurious noise,
            # and admit dense-only semantic matches above min_dense_only_score when Channel 3 is active.
            filtered_cosine_only = {
                cid
                for cid, score in cosine_scores.items()
                if cid in bm25_scores or score >= cfg.min_cosine_only_score
            }
            filtered_dense_only = {
                cid
                for cid, score in dense_scores.items()
                if cid in bm25_scores or score >= cfg.min_dense_only_score
            }
            candidates = set(bm25_scores.keys()) | filtered_cosine_only | filtered_dense_only
            if not candidates:
                return []

            bm25_ranked = sorted(bm25_scores.items(), key=lambda kv: (-kv[1], kv[0]))
            bm25_rank_map = {cid: idx + 1 for idx, (cid, _) in enumerate(bm25_ranked)}

            # Rank all candidates with positive cosine score descending; below min_cosine_score,
            # apply a smooth linear ramp instead of a hard cliff so rich monograph chunks
            # whose L2 norm nudges cosine slightly below 0.06 do not drop off a ranking cliff
            # behind short index/roadmap chunks as the corpus grows.
            cos_ranked = sorted(
                (
                    (cid, score)
                    for cid, score in cosine_scores.items()
                    if cid in candidates and score > 0.0
                ),
                key=lambda kv: (-kv[1], kv[0]),
            )
            cos_rank_map = {cid: idx + 1 for idx, (cid, _) in enumerate(cos_ranked)}

            dense_ranked = sorted(
                (
                    (cid, score)
                    for cid, score in dense_scores.items()
                    if cid in candidates and score > 0.0
                ),
                key=lambda kv: (-kv[1], kv[0]),
            )
            dense_rank_map = {cid: idx + 1 for idx, (cid, _) in enumerate(dense_ranked)}

            # Pre-rank top candidate pool before loading chunk text for phrase bonus
            prelim: list[tuple[str, float]] = []
            rrf_k = cfg.rrf_k
            min_cos = cfg.min_cosine_score
            min_dense = cfg.min_dense_score
            for cid in candidates:
                r_score = 0.0
                if cid in bm25_rank_map:
                    r_score += cfg.bm25_rrf_weight / (rrf_k + bm25_rank_map[cid])
                if cid in cos_rank_map:
                    cos_val = cosine_scores[cid]
                    cos_scale = 1.0 if min_cos <= 0.0 else min(1.0, cos_val / min_cos)
                    r_score += (cfg.cosine_rrf_weight * cos_scale) / (rrf_k + cos_rank_map[cid])
                if cid in dense_rank_map:
                    dense_val = dense_scores[cid]
                    dense_scale = 1.0 if min_dense <= 0.0 else min(1.0, dense_val / min_dense)
                    r_score += (cfg.dense_rrf_weight * dense_scale) / (rrf_k + dense_rank_map[cid])
                prelim.append((cid, r_score))
            prelim.sort(key=lambda item: (-item[1], item[0]))

            pool_size = max(top_k * 6, 40)
            pool_ids = [cid for cid, _ in prelim[:pool_size]]
            prelim_map = dict(prelim[:pool_size])

            # Load chunk & document rows for pool
            chunk_rows: dict[str, sqlite3.Row] = {}
            for batch in _batched(pool_ids):
                placeholders = ",".join("?" for _ in batch)
                for row in conn.execute(
                    f"""
                    SELECT c.*, d.rel_path, d.title AS doc_title, d.stage, d.domain, d.tags_json
                    FROM chunks c
                    JOIN documents d ON c.doc_id = d.doc_id
                    WHERE c.chunk_id IN ({placeholders});
                    """,
                    batch,
                ):
                    chunk_rows[row["chunk_id"]] = row

            # Apply bounded exact phrase / heading bonus
            phrase_targets = _extract_phrase_targets(norm_query)
            scored_final: list[tuple[str, float, float]] = []
            for cid in pool_ids:
                row = chunk_rows.get(cid)
                if row is None:
                    continue
                bonus = 0.0
                if phrase_targets:
                    heading_norm = normalize_text(f"{row['doc_title']} {row['breadcrumb']}")
                    content_norm = normalize_text(row["content"])
                    tags_norm = normalize_text(" ".join(json.loads(row["tags_json"])))
                    h_hits = sum(1 for p in phrase_targets if p in heading_norm)
                    c_hits = sum(1 for p in phrase_targets if p in content_norm)
                    covered = sum(
                        1
                        for p in phrase_targets
                        if p in heading_norm or p in content_norm or p in tags_norm
                    )
                    coverage = covered / len(phrase_targets)
                    ratio_h = h_hits / len(phrase_targets)
                    ratio_c = c_hits / len(phrase_targets)
                    # Scale phrase bonus by query-phrase coverage so an accidental 1-of-N
                    # heading substring hit cannot override a full-coverage top-ranked match.
                    bonus += (cfg.phrase_heading_bonus * ratio_h + cfg.phrase_content_bonus * ratio_c) * coverage
                    if len(norm_query) >= 2 and norm_query in heading_norm:
                        bonus += cfg.phrase_heading_bonus * 0.5

                total_score = prelim_map[cid] + bonus
                if total_score >= min_score:
                    scored_final.append((cid, total_score, bonus))

            scored_final.sort(
                key=lambda item: (
                    -item[1],
                    -bm25_scores.get(item[0], 0.0),
                    -cosine_scores.get(item[0], 0.0),
                    item[0],
                )
            )

            # Optional Stage-2 Cross-Encoder Reranking fused with Stage-1 RRF
            rerank_scores: dict[str, float] = {}
            if reranker is not None and scored_final:
                rerank_n = min(len(scored_final), max(top_k * 3, cfg.rerank_top_n))
                rerank_slice = scored_final[:rerank_n]
                candidate_texts = [
                    chunk_rows[cid]["contextual_text"] for cid, _, _ in rerank_slice
                ]
                reranked = reranker.rerank(query, candidate_texts, top_n=rerank_n)
                rerank_rank_map: dict[str, int] = {}
                for rank_pos, (orig_idx, r_val) in enumerate(reranked, start=1):
                    r_cid = rerank_slice[orig_idx][0]
                    rerank_scores[r_cid] = r_val
                    rerank_rank_map[r_cid] = rank_pos

                boosted: list[tuple[str, float, float]] = []
                for cid, base_score, p_bonus in scored_final:
                    if cid in rerank_rank_map:
                        fused = base_score + cfg.rerank_rrf_weight / (
                            cfg.rrf_k + rerank_rank_map[cid]
                        )
                    else:
                        fused = base_score
                    boosted.append((cid, fused, p_bonus))
                boosted.sort(
                    key=lambda item: (
                        -item[1],
                        -rerank_scores.get(item[0], 0.0),
                        -bm25_scores.get(item[0], 0.0),
                        item[0],
                    )
                )
                scored_final = boosted

            docs_map, dependents_map = (
                self._load_doc_graph(conn) if expand_chain else ({}, {})
            )

            # Optional full-section expansion helper (Parent/Section Retrieval without overlap duplication)
            knowledge_root = Path(meta.get("knowledge_root") or self.config.knowledge_dir)

            def _expand_section_span(row: sqlite3.Row) -> tuple[str, int, int]:
                sec_rows = conn.execute(
                    """
                    SELECT start_line, end_line, content
                    FROM chunks
                    WHERE doc_id = ? AND heading = ?
                    ORDER BY chunk_index ASC;
                    """,
                    (row["doc_id"], row["heading"]),
                ).fetchall()
                if not sec_rows:
                    return str(row["content"]), int(row["start_line"]), int(row["end_line"])
                # Also include sibling subsections under the same H2 parent when total fits budget
                parent_h = str(row["parent_heading"] or "")
                doc_title = str(row["doc_title"] or "")
                if parent_h and parent_h != doc_title:
                    parent_rows = conn.execute(
                        """
                        SELECT start_line, end_line, content
                        FROM chunks
                        WHERE doc_id = ? AND (parent_heading = ? OR heading = ?)
                        ORDER BY chunk_index ASC;
                        """,
                        (row["doc_id"], parent_h, parent_h),
                    ).fetchall()
                    if parent_rows:
                        est_len = sum(len(r["content"]) for r in parent_rows)
                        if est_len <= cfg.section_expand_max_chars:
                            sec_rows = parent_rows

                s_line = min(int(r["start_line"]) for r in sec_rows)
                e_line = max(int(r["end_line"]) for r in sec_rows)
                src_file = knowledge_root / str(row["rel_path"])
                if src_file.is_file():
                    try:
                        all_lines = (
                            src_file.read_text(encoding="utf-8")
                            .lstrip("\ufeff")
                            .replace("\r\n", "\n")
                            .split("\n")
                        )
                        sliced = "\n".join(all_lines[max(0, s_line - 1) : e_line]).strip()
                        if sliced and len(sliced) <= cfg.section_expand_max_chars:
                            return sliced, s_line, e_line
                    except OSError:
                        pass
                stitched = "\n\n".join(str(r["content"]).strip() for r in sec_rows).strip()
                if len(stitched) <= cfg.section_expand_max_chars:
                    return stitched, s_line, e_line
                return str(row["content"]), int(row["start_line"]), int(row["end_line"])

            # Optional neighbor lookup helper
            def _fetch_snippet(neighbor_id: str | None) -> str | None:
                if not neighbor_id:
                    return None
                n_row = conn.execute(
                    "SELECT heading, start_line, end_line, content FROM chunks WHERE chunk_id = ?;",
                    (neighbor_id,),
                ).fetchone()
                if not n_row:
                    return None
                preview = n_row["content"].strip().replace("\n", " ")
                if len(preview) > 220:
                    preview = preview[:220].rstrip() + "..."
                return f"[{n_row['heading']} L{n_row['start_line']}-L{n_row['end_line']}] {preview}"

            results: list[SearchResult] = []
            seen_docs: set[str] = set()
            for cid, final_rrf, p_bonus in scored_final:
                row = chunk_rows[cid]
                doc_id = row["doc_id"]
                if unique_docs and doc_id in seen_docs:
                    continue
                seen_docs.add(doc_id)

                chain_info: LogicChainInfo | None = None
                if expand_chain and doc_id in docs_map:
                    d_info = docs_map[doc_id]
                    chain_info = LogicChainInfo(
                        prerequisites=[
                            self._to_doc_ref(p, docs_map) for p in d_info["prerequisites"]
                        ],
                        dependents=[
                            self._to_doc_ref(dep, docs_map)
                            for dep in sorted(set(dependents_map.get(doc_id, [])))
                        ],
                        related=[self._to_doc_ref(r, docs_map) for r in d_info["related"]],
                    )

                res_content = str(row["content"])
                res_start = int(row["start_line"])
                res_end = int(row["end_line"])
                if expand_section:
                    res_content, res_start, res_end = _expand_section_span(row)

                results.append(
                    SearchResult(
                        chunk_id=cid,
                        doc_id=doc_id,
                        rel_path=row["rel_path"],
                        doc_title=row["doc_title"],
                        stage=int(row["stage"]),
                        domain=row["domain"],
                        tags=json.loads(row["tags_json"]),
                        heading=row["heading"],
                        parent_heading=row["parent_heading"],
                        breadcrumb=row["breadcrumb"],
                        start_line=res_start,
                        end_line=res_end,
                        content=res_content,
                        rrf_score=round(final_rrf, 6),
                        bm25_score=round(bm25_scores.get(cid, 0.0), 4),
                        cosine_score=round(cosine_scores.get(cid, 0.0), 4),
                        phrase_bonus=round(p_bonus, 6),
                        dense_score=round(dense_scores.get(cid, 0.0), 4),
                        rerank_score=round(rerank_scores.get(cid, 0.0), 4),
                        matched_terms=matched_terms_map.get(cid, []),
                        expanded_anchors=list(expanded_anchors),
                        prev_snippet=_fetch_snippet(row["prev_chunk_id"]) if include_neighbors else None,
                        next_snippet=_fetch_snippet(row["next_chunk_id"]) if include_neighbors else None,
                        logic_chain=chain_info,
                    )
                )
                if len(results) >= top_k:
                    break

            return results

    def _resolve_doc_id(self, doc_ref: str, docs_map: dict[str, dict]) -> str | None:
        target_raw = doc_ref.strip()
        if not target_raw or not docs_map:
            return None
        target_norm = normalize_text(target_raw)
        target_path = target_norm.replace("\\", "/")
        if target_path.startswith("./"):
            target_path = target_path[2:]
        if target_path.startswith("knowledge/"):
            target_path = target_path[len("knowledge/") :]

        if target_raw in docs_map:
            return target_raw

        sorted_docs = sorted(docs_map.items(), key=lambda kv: kv[0])
        for did, info in sorted_docs:
            aliases = [normalize_text(a) for a in info.get("aliases", [])]
            if (
                normalize_text(did) == target_norm
                or target_norm in aliases
                or normalize_text(info["rel_path"]) == target_path
            ):
                return did
        for did, info in sorted_docs:
            aliases = [normalize_text(a) for a in info.get("aliases", [])]
            if (
                target_norm in normalize_text(did)
                or any(target_norm in a for a in aliases)
                or target_norm in normalize_text(info["title"])
                or target_path in normalize_text(info["rel_path"])
            ):
                return did
        return None

    def read_document(
        self,
        doc_ref: str,
        *,
        start_line: int | None = None,
        end_line: int | None = None,
        section: str | None = None,
    ) -> dict[str, object] | None:
        """Read a document (or a specific line range / section heading) with line numbers."""
        if not doc_ref or not doc_ref.strip() or not self.store.exists():
            return None

        with self.store.connect() as conn:
            self.store.init_schema(conn)
            docs_map, _ = self._load_doc_graph(conn)
            meta = {
                row["key"]: row["value"]
                for row in conn.execute("SELECT key, value FROM meta_info;")
            }
            resolved_id = self._resolve_doc_id(doc_ref, docs_map)
            if resolved_id is None:
                return None
            doc_info = docs_map[resolved_id]

            if section and section.strip():
                sec_norm = normalize_text(section.strip())
                c_rows = conn.execute(
                    """
                    SELECT heading, breadcrumb, start_line, end_line
                    FROM chunks
                    WHERE doc_id = ?
                    ORDER BY chunk_index ASC;
                    """,
                    (resolved_id,),
                ).fetchall()
                matched = [
                    r
                    for r in c_rows
                    if sec_norm in normalize_text(r["heading"])
                    or sec_norm in normalize_text(r["breadcrumb"])
                ]
                if matched:
                    start_line = min(int(r["start_line"]) for r in matched)
                    end_line = max(int(r["end_line"]) for r in matched)

        knowledge_root = Path(meta.get("knowledge_root") or self.config.knowledge_dir)
        src_path = knowledge_root / str(doc_info["rel_path"])
        if not src_path.is_file():
            return None
        lines = (
            src_path.read_text(encoding="utf-8")
            .lstrip("\ufeff")
            .replace("\r\n", "\n")
            .split("\n")
        )
        total_lines = len(lines)
        eff_start = max(1, int(start_line) if start_line is not None else 1)
        eff_end = min(total_lines, int(end_line) if end_line is not None else total_lines)
        if eff_start > eff_end:
            eff_start = eff_end
        selected = lines[eff_start - 1 : eff_end]
        return {
            "document": doc_info,
            "start_line": eff_start,
            "end_line": eff_end,
            "total_lines": total_lines,
            "content": "\n".join(selected),
        }

    def get_logic_chain(self, doc_ref: str, max_depth: int = 5) -> dict[str, object] | None:
        """Resolve a document by id/alias/path/title and trace full upstream & downstream logic chains."""
        if not doc_ref or not doc_ref.strip() or not self.store.exists():
            return None

        with self.store.connect() as conn:
            self.store.init_schema(conn)
            docs_map, dependents_map = self._load_doc_graph(conn)

        resolved_id = self._resolve_doc_id(doc_ref, docs_map)
        if resolved_id is None:
            return None

        eff_depth = max(0, max_depth)

        # Cycle-safe BFS for upstream prerequisites and downstream dependents (recording edges)
        def _bfs(
            start_id: str, get_neighbors, reverse_edge: bool
        ) -> tuple[list[dict[str, object]], list[tuple[str, str]]]:
            visited = {start_id}
            queue: deque[tuple[str, int]] = deque([(start_id, 0)])
            levels: list[dict[str, object]] = []
            traversed_edges: list[tuple[str, str]] = []
            seen_edges: set[tuple[str, str]] = set()
            while queue:
                curr, depth = queue.popleft()
                if depth >= eff_depth:
                    continue
                for nxt in get_neighbors(curr):
                    edge = (nxt, curr) if reverse_edge else (curr, nxt)
                    if edge not in seen_edges:
                        seen_edges.add(edge)
                        traversed_edges.append(edge)
                    if nxt in visited:
                        continue
                    visited.add(nxt)
                    ref = self._to_doc_ref(nxt, docs_map)
                    levels.append(
                        {
                            "depth": depth + 1,
                            "doc_id": ref.doc_id,
                            "title": ref.title,
                            "rel_path": ref.rel_path,
                            "stage": ref.stage,
                            "domain": ref.domain,
                        }
                    )
                    if nxt in docs_map:
                        queue.append((nxt, depth + 1))
            return levels, traversed_edges

        upstream, up_edges = _bfs(
            resolved_id,
            lambda d: docs_map.get(d, {}).get("prerequisites", []),
            reverse_edge=True,
        )
        downstream, down_edges = _bfs(
            resolved_id,
            lambda d: sorted(set(dependents_map.get(d, []))),
            reverse_edge=False,
        )
        related = [
            {
                "doc_id": r.doc_id,
                "title": r.title,
                "rel_path": r.rel_path,
                "stage": r.stage,
                "domain": r.domain,
            }
            for r in (
                self._to_doc_ref(rid, docs_map)
                for rid in docs_map[resolved_id]["related"]
            )
        ]

        # Build Mermaid logic-chain diagram respecting max_depth with safe IDs and escaped labels
        node_ids: dict[str, str] = {}
        used_mids: set[str] = set()

        def _safe_id(did: str) -> str:
            if did in node_ids:
                return node_ids[did]
            base = "n_" + (re.sub(r"[^a-zA-Z0-9_]", "_", did) or "doc")
            candidate = base
            suffix = 2
            while candidate in used_mids:
                candidate = f"{base}_{suffix}"
                suffix += 1
            node_ids[did] = candidate
            used_mids.add(candidate)
            return candidate

        def _escape_mermaid_text(raw: str) -> str:
            return (
                raw.replace("&", "&amp;")
                .replace('"', "'")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("#", "&#35;")
            )

        def _node_label(did: str) -> str:
            info = docs_map.get(did)
            title = info["title"] if info else did
            short = title if len(title) <= 24 else title[:23] + "…"
            return f'"{_escape_mermaid_text(did)}<br/>{_escape_mermaid_text(short)}"'

        nodes: dict[str, str] = {resolved_id: _node_label(resolved_id)}
        edges: list[str] = []
        solid_pairs: set[tuple[str, str]] = set()

        for src, dst in up_edges + down_edges:
            if (src, dst) in solid_pairs:
                continue
            solid_pairs.add((src, dst))
            nodes.setdefault(src, _node_label(src))
            nodes.setdefault(dst, _node_label(dst))
            edges.append(f"    {_safe_id(src)} --> {_safe_id(dst)}")

        for r in docs_map[resolved_id]["related"]:
            if (resolved_id, r) not in solid_pairs and (r, resolved_id) not in solid_pairs:
                nodes.setdefault(r, _node_label(r))
                edges.append(f"    {_safe_id(resolved_id)} -.-> {_safe_id(r)}")

        mermaid_lines = ["flowchart LR"]
        for did, lbl in nodes.items():
            sid = _safe_id(did)
            if did == resolved_id:
                mermaid_lines.append(f"    {sid}[{lbl}]:::focus")
            else:
                mermaid_lines.append(f"    {sid}[{lbl}]")
        mermaid_lines.extend(edges)
        mermaid_lines.append("    classDef focus fill:#1d4ed8,color:#fff,stroke:#1e3a8a,stroke-width:2px;")

        return {
            "document": docs_map[resolved_id],
            "upstream_prerequisites": upstream,
            "downstream_dependents": downstream,
            "related": related,
            "mermaid": "\n".join(mermaid_lines),
        }


def export_llm_context(query: str, results: list[SearchResult]) -> str:
    """Format retrieved chunks into a hallucination-resistant Markdown RAG prompt bundle."""
    lines: list[str] = [
        "# RAG 检索上下文包（可直接粘贴给任意 LLM 进行溯源问答）",
        "",
        f"> **用户问题**：{query}",
        "",
        "## 系统防幻觉约束指令（建议附带）",
        "- 请优先依据下方检索到的知识片段回答问题，并在关键论点后使用 `[来源: 文件路径:L起始-L结束]` 注明出处。",
        "- 如果检索片段未覆盖问题的某个部分，请明确指出“当前知识库未覆盖该细节”，不要编造。",
        "",
        "## 召回证据片段",
        "",
    ]

    if not results:
        lines.append("_未命中匹配片段。请尝试更具体的关键词或检查索引状态。_")
        return "\n".join(lines)

    for idx, res in enumerate(results, start=1):
        extra_scores = ""
        if res.dense_score > 0.0:
            extra_scores += f", Dense={res.dense_score:.3f}"
        if res.rerank_score > 0.0:
            extra_scores += f", Rerank={res.rerank_score:.3f}"
        lines.append(
            f"### 片段 {idx}｜`{res.rel_path}:L{res.start_line}-L{res.end_line}` "
            f"(RRF={res.rrf_score:.4f}, BM25={res.bm25_score:.2f}, Cos={res.cosine_score:.3f}{extra_scores})"
        )
        lines.append(f"- **知识路径**：{res.breadcrumb}")
        if res.tags:
            lines.append(f"- **标签**：`{', '.join(res.tags)}`")
        if res.logic_chain:
            if res.logic_chain.prerequisites:
                pre_str = " / ".join(f"`{p.doc_id}`({p.title})" for p in res.logic_chain.prerequisites)
                lines.append(f"- **前置知识链**：{pre_str}")
            if res.logic_chain.dependents:
                dep_str = " / ".join(f"`{d.doc_id}`({d.title})" for d in res.logic_chain.dependents)
                lines.append(f"- **下游延伸链**：{dep_str}")
        lines.append("")
        lines.append(res.content.strip())
        lines.append("")

    return "\n".join(lines)


def build_grounded_qa_prompts(query: str, results: list[SearchResult]) -> tuple[str, str]:
    """Build strict citation-enforcing (system_prompt, user_prompt) for `rag.py ask`."""
    system_prompt = (
        "你是一位严谨的计算机与系统工程专家助手。请严格依据提供的本地知识库检索证据回答用户问题：\n"
        "1. 每个关键技术结论后必须附带精确出处标注：`[来源: 文件路径:L起始-L结束]`。\n"
        "2. 禁止编造检索片段中未出现的数字、公式或结论；若证据不足以完整回答，明确说明“当前知识库片段未覆盖该细节”。\n"
        "3. 优先按「核心结论 -> 底层因果机理 -> 工程落地建议」结构简洁作答。"
    )
    context = export_llm_context(query, results)
    user_prompt = f"{context}\n\n---\n请基于上述检索片段，严格带出处标注地回答问题：{query}"
    return system_prompt, user_prompt
