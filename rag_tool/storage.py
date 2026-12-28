"""SQLite-backed persistent inverted index with SHA-256 incremental updates."""

from __future__ import annotations

import hashlib
import json
import math
import sqlite3
import time
from collections import Counter, defaultdict
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterator

from .chunker import Chunk, chunk_document
from .config import RAGConfig, SCHEMA_VERSION
from .embeddings import EmbeddingClient, EmbeddingError, pack_vector
from .parser import ParsedDocument, parse_markdown_file
from .tokenizer import tokenize_char_ngrams, tokenize_lexical


@dataclass
class IndexStats:
    added: int = 0
    updated: int = 0
    unchanged: int = 0
    removed: int = 0
    skipped_non_index: int = 0
    total_docs: int = 0
    total_chunks: int = 0
    elapsed_ms: float = 0.0


@dataclass
class EmbedStats:
    provider: str = ""
    model: str = ""
    dim: int = 0
    embedded: int = 0
    skipped_cached: int = 0
    total_chunks: int = 0
    elapsed_ms: float = 0.0


class SQLiteIndexStore:
    """Manages the local SQLite RAG index with incremental SHA-256 sync."""

    def __init__(self, config: RAGConfig | None = None) -> None:
        self.config = config or RAGConfig()
        self.db_path = Path(self.config.db_path)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA foreign_keys = ON;")
            conn.execute("PRAGMA journal_mode = WAL;")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def exists(self) -> bool:
        return self.db_path.exists() and self.db_path.stat().st_size > 0

    def init_schema(self, conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS meta_info (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS documents (
                doc_id TEXT PRIMARY KEY,
                rel_path TEXT UNIQUE NOT NULL,
                title TEXT NOT NULL,
                stage INTEGER NOT NULL DEFAULT 0,
                domain TEXT NOT NULL DEFAULT 'general',
                status TEXT NOT NULL DEFAULT 'active',
                difficulty TEXT NOT NULL DEFAULT 'intermediate',
                summary TEXT NOT NULL DEFAULT '',
                tags_json TEXT NOT NULL DEFAULT '[]',
                aliases_json TEXT NOT NULL DEFAULT '[]',
                prerequisites_json TEXT NOT NULL DEFAULT '[]',
                related_json TEXT NOT NULL DEFAULT '[]',
                sha256 TEXT NOT NULL,
                line_count INTEGER NOT NULL DEFAULT 0,
                chunk_count INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS chunks (
                chunk_id TEXT PRIMARY KEY,
                doc_id TEXT NOT NULL,
                chunk_index INTEGER NOT NULL,
                heading TEXT NOT NULL,
                parent_heading TEXT NOT NULL,
                breadcrumb TEXT NOT NULL,
                start_line INTEGER NOT NULL,
                end_line INTEGER NOT NULL,
                content TEXT NOT NULL,
                contextual_text TEXT NOT NULL,
                prev_chunk_id TEXT,
                next_chunk_id TEXT,
                token_len REAL NOT NULL DEFAULT 1.0,
                cosine_norm REAL NOT NULL DEFAULT 1.0,
                FOREIGN KEY (doc_id) REFERENCES documents(doc_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS lexical_postings (
                term TEXT NOT NULL,
                chunk_id TEXT NOT NULL,
                tf REAL NOT NULL,
                PRIMARY KEY (term, chunk_id),
                FOREIGN KEY (chunk_id) REFERENCES chunks(chunk_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS ngram_postings (
                ngram TEXT NOT NULL,
                chunk_id TEXT NOT NULL,
                tf REAL NOT NULL,
                PRIMARY KEY (ngram, chunk_id),
                FOREIGN KEY (chunk_id) REFERENCES chunks(chunk_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS lexical_df (
                term TEXT PRIMARY KEY,
                df INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS ngram_df (
                ngram TEXT PRIMARY KEY,
                df INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS chunk_embeddings (
                chunk_id TEXT NOT NULL,
                provider TEXT NOT NULL,
                model TEXT NOT NULL,
                dim INTEGER NOT NULL,
                text_sha256 TEXT NOT NULL,
                vector_blob BLOB NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (chunk_id, provider, model),
                FOREIGN KEY (chunk_id) REFERENCES chunks(chunk_id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_chunks_doc_id ON chunks(doc_id);
            CREATE INDEX IF NOT EXISTS idx_lex_term ON lexical_postings(term);
            CREATE INDEX IF NOT EXISTS idx_lex_chunk ON lexical_postings(chunk_id);
            CREATE INDEX IF NOT EXISTS idx_ngram_term ON ngram_postings(ngram);
            CREATE INDEX IF NOT EXISTS idx_ngram_chunk ON ngram_postings(chunk_id);
            CREATE INDEX IF NOT EXISTS idx_emb_provider_model ON chunk_embeddings(provider, model);
            """
        )
        # Backward-compatible migration for existing v4 SQLite indexes opened before reindex
        doc_cols = {
            row["name"] for row in conn.execute("PRAGMA table_info(documents);").fetchall()
        }
        if "aliases_json" not in doc_cols:
            conn.execute(
                "ALTER TABLE documents ADD COLUMN aliases_json TEXT NOT NULL DEFAULT '[]';"
            )

    def _clear_all(self, conn: sqlite3.Connection) -> None:
        # Use individual execute() statements rather than executescript() so deletions stay
        # inside the active SQLite transaction and roll back cleanly if a full rebuild fails.
        for table in (
            "chunk_embeddings",
            "lexical_postings",
            "ngram_postings",
            "lexical_df",
            "ngram_df",
            "chunks",
            "documents",
            "meta_info",
        ):
            conn.execute(f"DELETE FROM {table};")

    def _discover_markdown_files(self, knowledge_dir: Path) -> list[Path]:
        if not knowledge_dir.exists():
            return []
        files: list[Path] = []
        for path in sorted(knowledge_dir.rglob("*.md")):
            # Skip hidden directories or files (e.g. .git, .rag_index)
            rel_parts = path.relative_to(knowledge_dir).parts
            if any(part.startswith(".") for part in rel_parts):
                continue
            if path.is_file():
                files.append(path)
        return files

    @staticmethod
    def _file_sha256(path: Path) -> str:
        text = path.read_text(encoding="utf-8")
        if text.startswith("\ufeff"):
            text = text[1:]
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def _insert_document_and_chunks(
        self,
        conn: sqlite3.Connection,
        doc: ParsedDocument,
        chunks: list[Chunk],
    ) -> None:
        cfg = self.config
        meta = doc.meta

        conn.execute(
            """
            INSERT INTO documents (
                doc_id, rel_path, title, stage, domain, status, difficulty,
                summary, tags_json, aliases_json, prerequisites_json, related_json,
                sha256, line_count, chunk_count
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                meta.doc_id,
                meta.rel_path,
                meta.title,
                meta.stage,
                meta.domain,
                meta.status,
                meta.difficulty,
                meta.summary,
                json.dumps(meta.tags, ensure_ascii=False),
                json.dumps(meta.aliases, ensure_ascii=False),
                json.dumps(meta.prerequisites, ensure_ascii=False),
                json.dumps(meta.related, ensure_ascii=False),
                meta.sha256,
                meta.line_count,
                len(chunks),
            ),
        )

        title_tokens = tokenize_lexical(meta.title)
        tag_token_groups = [(tag, tokenize_lexical(tag)) for tag in meta.tags]
        summary_tokens = tokenize_lexical(meta.summary)

        lex_rows: list[tuple[str, str, float]] = []
        ngram_rows: list[tuple[str, str, float]] = []
        chunk_rows: list[tuple] = []

        for chunk in chunks:
            content_tokens = tokenize_lexical(chunk.content)
            heading_tokens = tokenize_lexical(chunk.heading)
            parent_tokens = tokenize_lexical(chunk.parent_heading)
            chunk_vocab = set(content_tokens) | set(heading_tokens)
            token_len = max(1.0, float(len(content_tokens) + len(heading_tokens)))

            weighted_tf: dict[str, float] = defaultdict(float)
            for tok in content_tokens:
                weighted_tf[tok] += cfg.content_weight
            for tok in heading_tokens:
                weighted_tf[tok] += cfg.heading_weight
            # Only boost enclosing section parent heading (e.g. H2 above H3), not the document-wide
            # title — otherwise every H2 chunk gets polluted with all document title terms.
            if chunk.parent_heading and chunk.parent_heading != meta.title:
                for tok in parent_tokens:
                    weighted_tf[tok] += cfg.heading_weight * 0.45

            if chunk.chunk_index == 0:
                for tok in title_tokens:
                    weighted_tf[tok] += cfg.title_weight
                for tok in summary_tokens:
                    weighted_tf[tok] += cfg.summary_weight
                for _tag, t_toks in tag_token_groups:
                    for tok in t_toks:
                        weighted_tf[tok] += cfg.tag_weight * 0.5
            else:
                # Only boost document tags & title terms that are genuinely relevant to this chunk
                for tok in title_tokens:
                    if tok in chunk_vocab:
                        weighted_tf[tok] += cfg.title_weight * 0.6
                for _tag, t_toks in tag_token_groups:
                    if any(tok in chunk_vocab for tok in t_toks):
                        for tok in t_toks:
                            weighted_tf[tok] += cfg.tag_weight * 0.75

            for term, tf_val in weighted_tf.items():
                lex_rows.append((term, chunk.chunk_id, tf_val))

            ngram_source = f"{chunk.breadcrumb}\n{chunk.content}"
            if chunk.chunk_index == 0 and meta.summary:
                ngram_source = f"{ngram_source}\n{meta.summary}"
            ng_counts = Counter(tokenize_char_ngrams(ngram_source))
            for ng, count in ng_counts.items():
                sublinear_tf = 1.0 + math.log(count)
                ngram_rows.append((ng, chunk.chunk_id, sublinear_tf))

            chunk_rows.append(
                (
                    chunk.chunk_id,
                    chunk.doc_id,
                    chunk.chunk_index,
                    chunk.heading,
                    chunk.parent_heading,
                    chunk.breadcrumb,
                    chunk.start_line,
                    chunk.end_line,
                    chunk.content,
                    chunk.contextual_text,
                    chunk.prev_chunk_id,
                    chunk.next_chunk_id,
                    token_len,
                    1.0,  # placeholder cosine_norm updated in _refresh_corpus_stats
                )
            )

        conn.executemany(
            """
            INSERT INTO chunks (
                chunk_id, doc_id, chunk_index, heading, parent_heading, breadcrumb,
                start_line, end_line, content, contextual_text,
                prev_chunk_id, next_chunk_id, token_len, cosine_norm
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            chunk_rows,
        )
        conn.executemany(
            "INSERT INTO lexical_postings (term, chunk_id, tf) VALUES (?, ?, ?)",
            lex_rows,
        )
        conn.executemany(
            "INSERT INTO ngram_postings (ngram, chunk_id, tf) VALUES (?, ?, ?)",
            ngram_rows,
        )

    def _refresh_corpus_stats(self, conn: sqlite3.Connection, knowledge_dir: Path) -> tuple[int, int]:
        """Recompute exact DF tables, avgdl, and L2 TF-IDF cosine norms across the corpus."""
        conn.execute("DELETE FROM lexical_df;")
        conn.execute("DELETE FROM ngram_df;")

        conn.execute(
            """
            INSERT INTO lexical_df (term, df)
            SELECT term, COUNT(*) FROM lexical_postings GROUP BY term;
            """
        )
        conn.execute(
            """
            INSERT INTO ngram_df (ngram, df)
            SELECT ngram, COUNT(*) FROM ngram_postings GROUP BY ngram;
            """
        )

        row = conn.execute(
            "SELECT COUNT(*) AS cnt, COALESCE(AVG(token_len), 0.0) AS avg_len FROM chunks;"
        ).fetchone()
        total_chunks = int(row["cnt"])
        avg_doc_len = float(row["avg_len"]) if total_chunks > 0 else 0.0

        total_docs = int(conn.execute("SELECT COUNT(*) FROM documents;").fetchone()[0])

        # Recompute exact L2 cosine norm for each chunk over char N-gram TF-IDF
        if total_chunks > 0:
            ngram_idf: dict[str, float] = {}
            for df_row in conn.execute("SELECT ngram, df FROM ngram_df;"):
                df = int(df_row["df"])
                ngram_idf[df_row["ngram"]] = math.log(1.0 + total_chunks / (df + 1.0))

            norm_sq: dict[str, float] = defaultdict(float)
            for p_row in conn.execute("SELECT ngram, chunk_id, tf FROM ngram_postings;"):
                idf = ngram_idf.get(p_row["ngram"], 0.0)
                w = float(p_row["tf"]) * idf
                norm_sq[p_row["chunk_id"]] += w * w

            norm_updates = [
                (math.sqrt(sq) if sq > 0.0 else 1.0, cid)
                for cid, sq in norm_sq.items()
            ]
            if norm_updates:
                conn.executemany(
                    "UPDATE chunks SET cosine_norm = ? WHERE chunk_id = ?;",
                    norm_updates,
                )

        now_iso = datetime.now(timezone.utc).isoformat()
        meta_pairs = [
            ("schema_version", SCHEMA_VERSION),
            ("last_indexed_at", now_iso),
            ("total_docs", str(total_docs)),
            ("total_chunks", str(total_chunks)),
            ("avg_doc_len", f"{avg_doc_len:.6f}"),
            ("knowledge_root", str(knowledge_dir.resolve())),
        ]
        conn.executemany(
            "INSERT OR REPLACE INTO meta_info (key, value) VALUES (?, ?);",
            meta_pairs,
        )
        return total_docs, total_chunks

    def index_directory(
        self,
        knowledge_dir: Path | None = None,
        full: bool = False,
    ) -> IndexStats:
        """Index or incrementally update all Markdown documents under knowledge_dir."""
        t0 = time.perf_counter()
        root = Path(knowledge_dir) if knowledge_dir is not None else Path(self.config.knowledge_dir)
        stats = IndexStats()

        md_files = self._discover_markdown_files(root)

        with self.connect() as conn:
            self.init_schema(conn)

            stored_schema_row = conn.execute(
                "SELECT value FROM meta_info WHERE key = 'schema_version';"
            ).fetchone()
            stored_schema = stored_schema_row["value"] if stored_schema_row else None

            existing_by_path: dict[str, tuple[str, str]] = {
                row["rel_path"]: (row["doc_id"], row["sha256"])
                for row in conn.execute("SELECT rel_path, doc_id, sha256 FROM documents;")
            }

            # Automatically upgrade to a full rebuild if index schema version changed
            effective_full = full or (
                bool(existing_by_path) and stored_schema != SCHEMA_VERSION
            )

            current_paths: set[str] = set()
            seen_doc_ids: dict[str, str] = {}
            to_process: list[tuple[Path, str, str, bool]] = []

            for file_path in md_files:
                rel_path = file_path.resolve().relative_to(root.resolve()).as_posix()
                current_paths.add(rel_path)
                sha = self._file_sha256(file_path)

                if not effective_full and rel_path in existing_by_path:
                    old_doc_id, old_sha = existing_by_path[rel_path]
                    if old_sha == sha:
                        stats.unchanged += 1
                        seen_doc_ids[old_doc_id] = rel_path
                        continue
                    to_process.append((file_path, rel_path, sha, True))
                else:
                    to_process.append((file_path, rel_path, sha, False))

            # Phase 1: Parse & validate ALL changed/added files before mutating any DB rows.
            # This guarantees duplicate doc_ids or read errors leave the prior index untouched.
            disabled_existing_paths: list[str] = []
            to_insert: list[tuple[ParsedDocument, list[Chunk], bool]] = []
            for file_path, rel_path, _sha, is_update in to_process:
                parsed = parse_markdown_file(file_path, root)
                if not parsed.meta.index_enabled:
                    stats.skipped_non_index += 1
                    if is_update and rel_path in existing_by_path:
                        disabled_existing_paths.append(rel_path)
                    continue

                doc_id = parsed.meta.doc_id
                if doc_id in seen_doc_ids and seen_doc_ids[doc_id] != rel_path:
                    raise ValueError(
                        f"Duplicate document id '{doc_id}' found in "
                        f"'{seen_doc_ids[doc_id]}' and '{rel_path}'."
                    )
                seen_doc_ids[doc_id] = rel_path
                chunks = chunk_document(parsed, self.config)
                to_insert.append((parsed, chunks, is_update))

            # Phase 2: Perform ALL deletions before ANY insertions so ID swaps or
            # disable+recreate operations across files can never delete freshly inserted rows.
            changed_any = effective_full
            if effective_full:
                self._clear_all(conn)
            else:
                for old_path in existing_by_path:
                    if old_path not in current_paths:
                        conn.execute("DELETE FROM documents WHERE rel_path = ?;", (old_path,))
                        stats.removed += 1
                        changed_any = True

                for rel_path in disabled_existing_paths:
                    conn.execute("DELETE FROM documents WHERE rel_path = ?;", (rel_path,))
                    stats.removed += 1
                    changed_any = True

                for parsed, _chunks, is_update in to_insert:
                    if is_update:
                        conn.execute(
                            "DELETE FROM documents WHERE rel_path = ?;",
                            (parsed.meta.rel_path,),
                        )
                    conn.execute(
                        "DELETE FROM documents WHERE doc_id = ?;",
                        (parsed.meta.doc_id,),
                    )

            # Phase 3: Insert all added/updated documents and chunks cleanly.
            for parsed, chunks, is_update in to_insert:
                self._insert_document_and_chunks(conn, parsed, chunks)
                if is_update:
                    stats.updated += 1
                else:
                    stats.added += 1
                changed_any = True

            if changed_any or not existing_by_path:
                total_docs, total_chunks = self._refresh_corpus_stats(conn, root)
            else:
                total_docs = int(conn.execute("SELECT COUNT(*) FROM documents;").fetchone()[0])
                total_chunks = int(conn.execute("SELECT COUNT(*) FROM chunks;").fetchone()[0])

            stats.total_docs = total_docs
            stats.total_chunks = total_chunks

        stats.elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return stats

    def embed_chunks(
        self,
        embedder: EmbeddingClient,
        force: bool = False,
        progress_cb: Callable[[int, int], None] | None = None,
    ) -> EmbedStats:
        """Incrementally compute and store dense vector embeddings for indexed chunks."""
        t0 = time.perf_counter()
        if not self.exists():
            raise EmbeddingError("本地索引不存在，请先运行 `python rag.py index`。")

        cfg = embedder.config
        with self.connect() as conn:
            self.init_schema(conn)
            chunk_rows = conn.execute(
                "SELECT chunk_id, contextual_text FROM chunks ORDER BY doc_id, chunk_index;"
            ).fetchall()
            total_chunks = len(chunk_rows)
            if total_chunks == 0:
                return EmbedStats(
                    provider=cfg.provider,
                    model=cfg.model,
                    dim=0,
                    embedded=0,
                    skipped_cached=0,
                    total_chunks=0,
                    elapsed_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                )

            existing_hashes: dict[str, tuple[str, int]] = {}
            if not force:
                for row in conn.execute(
                    """
                    SELECT chunk_id, text_sha256, dim
                    FROM chunk_embeddings
                    WHERE provider = ? AND model = ?;
                    """,
                    (cfg.provider, cfg.model),
                ):
                    existing_hashes[row["chunk_id"]] = (row["text_sha256"], int(row["dim"]))

            pending: list[tuple[str, str, str]] = []
            skipped_cached = 0
            known_dim = 0
            for row in chunk_rows:
                cid = row["chunk_id"]
                ctx_text = row["contextual_text"]
                text_sha = hashlib.sha256(ctx_text.encode("utf-8")).hexdigest()
                cached = existing_hashes.get(cid)
                if not force and cached is not None and cached[0] == text_sha:
                    skipped_cached += 1
                    known_dim = known_dim or cached[1]
                    continue
                pending.append((cid, ctx_text, text_sha))

            embedded = 0
            if pending:
                vectors = embedder.embed_texts(
                    [item[1] for item in pending],
                    is_query=False,
                    progress_cb=progress_cb,
                )
                if len(vectors) != len(pending):
                    raise EmbeddingError(
                        f"Embedding 返回数量异常：期望 {len(pending)}，实际 {len(vectors)}"
                    )
                now_iso = datetime.now(timezone.utc).isoformat()
                rows_to_upsert: list[tuple] = []
                for (cid, _txt, text_sha), vec in zip(pending, vectors):
                    dim = len(vec)
                    if dim <= 0:
                        raise EmbeddingError(f"分块 {cid} 生成了零维向量。")
                    if known_dim and dim != known_dim:
                        raise EmbeddingError(
                            f"向量维度不一致：历史维度 {known_dim}，新向量维度 {dim}。请使用 --force 全量重算。"
                        )
                    known_dim = dim
                    rows_to_upsert.append(
                        (cid, cfg.provider, cfg.model, dim, text_sha, pack_vector(vec), now_iso)
                    )
                conn.executemany(
                    """
                    INSERT OR REPLACE INTO chunk_embeddings (
                        chunk_id, provider, model, dim, text_sha256, vector_blob, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?);
                    """,
                    rows_to_upsert,
                )
                embedded = len(rows_to_upsert)

            conn.executemany(
                "INSERT OR REPLACE INTO meta_info (key, value) VALUES (?, ?);",
                [
                    ("last_embed_provider", cfg.provider),
                    ("last_embed_model", cfg.model),
                    ("last_embed_dim", str(known_dim)),
                ],
            )

        return EmbedStats(
            provider=cfg.provider,
            model=cfg.model,
            dim=known_dim,
            embedded=embedded,
            skipped_cached=skipped_cached,
            total_chunks=total_chunks,
            elapsed_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        )

    def get_stats(self) -> dict[str, object]:
        """Return summary statistics of the current SQLite index."""
        if not self.exists():
            return {"indexed": False, "db_path": str(self.db_path)}

        with self.connect() as conn:
            self.init_schema(conn)
            meta = {
                row["key"]: row["value"]
                for row in conn.execute("SELECT key, value FROM meta_info;")
            }
            lex_terms = int(conn.execute("SELECT COUNT(*) FROM lexical_df;").fetchone()[0])
            ngram_terms = int(conn.execute("SELECT COUNT(*) FROM ngram_df;").fetchone()[0])
            by_stage = [
                {"stage": int(r["stage"]), "docs": int(r["docs"]), "chunks": int(r["chunks"])}
                for r in conn.execute(
                    """
                    SELECT stage, COUNT(*) AS docs, COALESCE(SUM(chunk_count), 0) AS chunks
                    FROM documents
                    GROUP BY stage
                    ORDER BY stage;
                    """
                )
            ]
            by_domain = [
                {"domain": r["domain"], "docs": int(r["docs"]), "chunks": int(r["chunks"])}
                for r in conn.execute(
                    """
                    SELECT domain, COUNT(*) AS docs, COALESCE(SUM(chunk_count), 0) AS chunks
                    FROM documents
                    GROUP BY domain
                    ORDER BY domain;
                    """
                )
            ]
            dense_indexes = [
                {
                    "provider": r["provider"],
                    "model": r["model"],
                    "dim": int(r["dim"]),
                    "embedded_chunks": int(r["cnt"]),
                }
                for r in conn.execute(
                    """
                    SELECT provider, model, MAX(dim) AS dim, COUNT(*) AS cnt
                    FROM chunk_embeddings
                    GROUP BY provider, model
                    ORDER BY provider, model;
                    """
                )
            ]

        return {
            "indexed": True,
            "db_path": str(self.db_path),
            "last_indexed_at": meta.get("last_indexed_at", ""),
            "knowledge_root": meta.get("knowledge_root", ""),
            "total_docs": int(meta.get("total_docs", "0")),
            "total_chunks": int(meta.get("total_chunks", "0")),
            "avg_doc_len": float(meta.get("avg_doc_len", "0.0")),
            "unique_lexical_terms": lex_terms,
            "unique_ngrams": ngram_terms,
            "by_stage": by_stage,
            "by_domain": by_domain,
            "dense_indexes": dense_indexes,
        }

    def list_documents(
        self,
        stage: int | None = None,
        domain: str | None = None,
    ) -> list[dict[str, object]]:
        """List indexed documents optionally filtered by stage or domain."""
        if not self.exists():
            return []

        sql = "SELECT * FROM documents WHERE 1=1"
        params: list[object] = []
        if stage is not None:
            sql += " AND stage = ?"
            params.append(stage)
        if domain:
            sql += " AND lower(domain) = lower(?)"
            params.append(domain)
        sql += " ORDER BY stage ASC, rel_path ASC;"

        with self.connect() as conn:
            self.init_schema(conn)
            rows = conn.execute(sql, params).fetchall()

        return [
            {
                "doc_id": r["doc_id"],
                "rel_path": r["rel_path"],
                "title": r["title"],
                "stage": int(r["stage"]),
                "domain": r["domain"],
                "status": r["status"],
                "difficulty": r["difficulty"],
                "summary": r["summary"],
                "tags": json.loads(r["tags_json"]),
                "aliases": json.loads(r["aliases_json"]) if "aliases_json" in r.keys() else [],
                "prerequisites": json.loads(r["prerequisites_json"]),
                "related": json.loads(r["related_json"]),
                "chunk_count": int(r["chunk_count"]),
                "line_count": int(r["line_count"]),
            }
            for r in rows
        ]
