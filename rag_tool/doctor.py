"""Knowledge base & RAG index health auditor (`python rag.py doctor`).

Checks graph references, prerequisite DAG cycles, orphan nodes, asymmetric related links,
relative Markdown links, Mermaid rendering safety, chunk size distribution, synonym dictionary
integrity, and SQLite index freshness — using only the Python 3 standard library.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
import re
from typing import Any

from .parser import is_closing_fence, match_opening_fence, parse_markdown_file
from .storage import SQLiteIndexStore
from .tokenizer import expand_query_terms, load_synonym_groups, tokenize_lexical

_UNQUOTED_NODE_RE = re.compile(r"\b[A-Za-z0-9_]+\[([^\"\]\[]+)\]")
_RAW_HTML_TAG_RE = re.compile(r"<(?!/?br\s*/?>)[a-zA-Z][^>]*>")


@dataclass
class DoctorReport:
    total_files: int = 0
    indexed_docs: int = 0
    skipped_non_index: int = 0
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    summary: dict[str, Any] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.errors


def check_mermaid_and_fences(path: Path) -> list[str]:
    """Validate balanced code fences and cross-renderer Mermaid syntax safety."""
    issues: list[str] = []
    lines = path.read_text(encoding="utf-8").replace("\r\n", "\n").split("\n")
    in_fence = False
    fence_char = ""
    fence_len = 0
    fence_is_mermaid = False
    opened_at = 0
    subgraph_depth = 0

    for idx, line in enumerate(lines, start=1):
        if in_fence:
            if is_closing_fence(line, fence_char, fence_len):
                if fence_is_mermaid and subgraph_depth != 0:
                    issues.append(
                        f"Mermaid subgraph/end 未闭合 (depth={subgraph_depth}): {path.name}:L{opened_at}"
                    )
                in_fence = False
                fence_char = ""
                fence_len = 0
                fence_is_mermaid = False
                subgraph_depth = 0
                continue
            if fence_is_mermaid:
                stripped = line.strip()
                if stripped.startswith("subgraph "):
                    subgraph_depth += 1
                elif stripped == "end":
                    subgraph_depth -= 1
                    if subgraph_depth < 0:
                        issues.append(f"Mermaid 多余的 end: {path.name}:L{idx}")
                if stripped.count('"') % 2 != 0:
                    issues.append(f"Mermaid 引号未成对: {path.name}:L{idx}")
                if _RAW_HTML_TAG_RE.search(stripped):
                    issues.append(f"Mermaid 含不安全 HTML 标签: {path.name}:L{idx}")
                cleaned_br = re.sub(r"</?br\s*/?>", "", stripped, flags=re.IGNORECASE)
                if "<" in cleaned_br:
                    issues.append(f"Mermaid 含裸 '<' 字符: {path.name}:L{idx}")
                unquoted_part = re.sub(r'"[^"]*"', '""', stripped)
                if " & " in unquoted_part:
                    issues.append(f"Mermaid 使用不兼容的 '&' 多边语法: {path.name}:L{idx}")
                for m in _UNQUOTED_NODE_RE.finditer(line):
                    label = m.group(1)
                    if any(ch in label for ch in ("/", "+", ":", "(", ")")):
                        issues.append(f"Mermaid 特殊字符节点未加双引号: {path.name}:L{idx}")
            continue
        opened = match_opening_fence(line)
        if opened is not None:
            fence_char, fence_len, fence_info = opened
            in_fence = True
            fence_is_mermaid = fence_info.lower().startswith("mermaid")
            opened_at = idx
            subgraph_depth = 0

    if in_fence:
        issues.append(f"代码块/Mermaid 围栏未闭合: {path.name}:L{opened_at}")
    return issues


def _find_prerequisite_cycles(prereq_map: dict[str, list[str]]) -> list[list[str]]:
    """Detect directed cycles in the prerequisites graph via 3-color DFS."""
    WHITE, GRAY, BLACK = 0, 1, 2
    color: dict[str, int] = {node: WHITE for node in prereq_map}
    stack: list[str] = []
    cycles: list[list[str]] = []
    seen_sigs: set[tuple[str, ...]] = set()

    def dfs(node: str) -> None:
        color[node] = GRAY
        stack.append(node)
        for nxt in prereq_map.get(node, []):
            if nxt not in color:
                continue
            if color[nxt] == GRAY:
                pos = stack.index(nxt)
                cyc = stack[pos:] + [nxt]
                sig = tuple(sorted(cyc[:-1]))
                if sig not in seen_sigs:
                    seen_sigs.add(sig)
                    cycles.append(cyc)
            elif color[nxt] == WHITE:
                dfs(nxt)
        stack.pop()
        color[node] = BLACK

    for node in sorted(prereq_map):
        if color[node] == WHITE:
            dfs(node)
    return cycles


def run_doctor(
    store: SQLiteIndexStore,
    knowledge_dir: Path | None = None,
    *,
    min_monograph_chunk_chars: int = 300,
    max_chunk_warn_chars: int = 2600,
) -> DoctorReport:
    """Audit knowledge files, graph topology, synonyms, chunks, and SQLite index freshness."""
    root = Path(knowledge_dir) if knowledge_dir is not None else Path(store.config.knowledge_dir)
    report = DoctorReport()

    if not root.exists():
        report.errors.append(f"知识库目录不存在：{root}")
        return report

    md_files = sorted(
        p
        for p in root.rglob("*.md")
        if p.is_file() and not any(part.startswith(".") for part in p.relative_to(root).parts)
    )
    report.total_files = len(md_files)

    id_to_rel: dict[str, str] = {}
    alias_to_id: dict[str, str] = {}
    parsed_indexed = []

    for path in md_files:
        rel = path.relative_to(root).as_posix()
        for m_err in check_mermaid_and_fences(path):
            report.errors.append(f"[{rel}] {m_err}")

        doc = parse_markdown_file(path, root)
        if not doc.meta.index_enabled:
            report.skipped_non_index += 1
            continue

        m = doc.meta
        if m.doc_id in id_to_rel:
            report.errors.append(
                f"重复 doc_id '{m.doc_id}'：{id_to_rel[m.doc_id]} 与 {rel}"
            )
        else:
            id_to_rel[m.doc_id] = rel

        for alias in m.aliases:
            if alias in id_to_rel or alias in alias_to_id:
                report.errors.append(f"别名冲突 '{alias}' ({rel})")
            else:
                alias_to_id[alias] = m.doc_id

        if not m.title:
            report.errors.append(f"缺少 title：{rel}")
        if not m.summary:
            report.warnings.append(f"缺少 summary：{rel}")
        if not m.tags:
            report.warnings.append(f"缺少 tags：{rel}")

        # Verify relative Markdown links
        for link in doc.links:
            if link.startswith(("http://", "https://", "mailto:", "#")):
                continue
            target_part = link.split("#", 1)[0]
            if not target_part:
                continue
            resolved = (path.parent / target_part).resolve()
            if not resolved.exists():
                report.errors.append(f"断链 '{link}' 位于 {rel}")

        parsed_indexed.append(doc)

    report.indexed_docs = len(parsed_indexed)
    valid_ids = set(id_to_rel.keys()) | set(alias_to_id.keys())

    # Graph checks: broken refs, DAG cycles, orphans, asymmetric related links
    prereq_map: dict[str, list[str]] = {}
    inbound: dict[str, int] = {d.meta.doc_id: 0 for d in parsed_indexed}
    outbound: dict[str, int] = {d.meta.doc_id: 0 for d in parsed_indexed}
    related_sets: dict[str, set[str]] = {}

    for doc in parsed_indexed:
        did = doc.meta.doc_id
        prereq_map[did] = []
        rel_set: set[str] = set()
        for pre in doc.meta.prerequisites:
            canonical = alias_to_id.get(pre, pre)
            if pre not in valid_ids:
                report.errors.append(f"前置依赖不存在：{did} -> {pre} ({doc.meta.rel_path})")
            else:
                prereq_map[did].append(canonical)
                outbound[did] += 1
                inbound[canonical] = inbound.get(canonical, 0) + 1
        for rel_id in doc.meta.related:
            canonical = alias_to_id.get(rel_id, rel_id)
            if rel_id not in valid_ids:
                report.errors.append(f"关联引用不存在：{did} -> {rel_id} ({doc.meta.rel_path})")
            else:
                rel_set.add(canonical)
                outbound[did] += 1
                inbound[canonical] = inbound.get(canonical, 0) + 1
        related_sets[did] = rel_set

    cycles = _find_prerequisite_cycles(prereq_map)
    for cyc in cycles:
        report.errors.append(f"前置依赖存在环路（非 DAG）：{' -> '.join(cyc)}")

    orphans = sorted(did for did in id_to_rel if inbound.get(did, 0) == 0 and outbound.get(did, 0) == 0)
    for orph in orphans:
        report.warnings.append(f"孤立文档（零入度且零出度）：{orph} ({id_to_rel[orph]})")

    asymmetric_count = 0
    for src, dsts in related_sets.items():
        for dst in dsts:
            if dst in related_sets and src not in related_sets[dst]:
                asymmetric_count += 1

    # Synonym dictionary checks
    syn_groups = load_synonym_groups(store.config.synonyms_path)
    syn_collision_count = 0
    syn_oversized = 0
    for group in syn_groups:
        if len(group) > store.config.max_synonyms_per_group:
            syn_oversized += 1
            report.errors.append(
                f"synonyms.json 同义词组超上限 ({len(group)}>{store.config.max_synonyms_per_group}): {group[:3]}"
            )
        for member in group:
            _, anchors = expand_query_terms(member, syn_groups)
            if len(anchors) > 1:
                syn_collision_count += 1
                report.errors.append(
                    f"synonyms.json 词项 '{member}' 跨组冲突触发多个锚点: {anchors}"
                )

    # SQLite index freshness & chunk size anomalies
    stale_files = 0
    short_chunks = 0
    oversized_chunks = 0
    dead_synonym_terms: list[str] = []

    if not store.exists():
        report.warnings.append("尚未构建 SQLite 索引，请运行 `python rag.py index`。")
    else:
        with store.connect() as conn:
            store.init_schema(conn)
            indexed_hashes = {
                row["rel_path"]: row["sha256"]
                for row in conn.execute("SELECT rel_path, sha256 FROM documents;").fetchall()
            }
            disk_hashes = {d.meta.rel_path: d.meta.sha256 for d in parsed_indexed}
            added_unindexed = sorted(set(disk_hashes) - set(indexed_hashes))
            removed_stale = sorted(set(indexed_hashes) - set(disk_hashes))
            modified_stale = sorted(
                rp for rp in set(disk_hashes) & set(indexed_hashes) if disk_hashes[rp] != indexed_hashes[rp]
            )
            stale_files = len(added_unindexed) + len(removed_stale) + len(modified_stale)
            if stale_files > 0:
                report.warnings.append(
                    f"SQLite 索引未同步（新增 {len(added_unindexed)} / 修改 {len(modified_stale)} / 待删 {len(removed_stale)}），请运行 `python rag.py index`。"
                )

            chunk_rows = conn.execute(
                """
                SELECT c.chunk_id, d.rel_path, length(c.content) AS clen
                FROM chunks c JOIN documents d ON c.doc_id = d.doc_id;
                """
            ).fetchall()
            for r in chunk_rows:
                clen = int(r["clen"])
                rp = str(r["rel_path"])
                if clen < min_monograph_chunk_chars and not rp.endswith("-index.md") and not rp.startswith("00-atlas/"):
                    short_chunks += 1
                if clen > max_chunk_warn_chars:
                    oversized_chunks += 1
            if short_chunks > 0:
                report.warnings.append(
                    f"检测到 {short_chunks} 个偏短正文分块 (<{min_monograph_chunk_chars} 字符)，可检查是否在 ## 与 ### 间留了过短导语。"
                )
            if oversized_chunks > 0:
                report.warnings.append(
                    f"检测到 {oversized_chunks} 个超大单体分块 (>{max_chunk_warn_chars} 字符，通常为大表格或长 Mermaid 图)。"
                )

            vocab = {
                row["term"] for row in conn.execute("SELECT term FROM lexical_df;").fetchall()
            }
            for group in syn_groups:
                for member in group:
                    toks = tokenize_lexical(member)
                    if toks and not any(t in vocab for t in toks):
                        dead_synonym_terms.append(member)
            if dead_synonym_terms:
                preview = ", ".join(dead_synonym_terms[:8])
                report.warnings.append(
                    f"synonyms.json 中有 {len(dead_synonym_terms)} 个词项未在当前语料命中：{preview}"
                )

    report.summary = {
        "total_files": report.total_files,
        "indexed_docs": report.indexed_docs,
        "skipped_non_index": report.skipped_non_index,
        "error_count": len(report.errors),
        "warning_count": len(report.warnings),
        "dag_cycles": len(cycles),
        "orphan_docs": len(orphans),
        "asymmetric_related_edges": asymmetric_count,
        "synonym_groups": len(syn_groups),
        "synonym_collisions": syn_collision_count,
        "stale_index_files": stale_files,
        "short_chunks": short_chunks,
        "oversized_chunks": oversized_chunks,
        "dead_synonym_terms": len(dead_synonym_terms),
    }
    return report


def format_doctor_report(report: DoctorReport) -> str:
    status = "PASS (健康)" if report.ok else f"FAIL ({len(report.errors)} 项错误)"
    s = report.summary
    lines = [
        f"=== 知识库与 RAG 索引体检报告：{status} ===",
        f"文档统计     : 共 {report.total_files} 个文件（已索引 {report.indexed_docs} / 跳过 {report.skipped_non_index}）",
        f"图谱健康度   : DAG 环路 {s.get('dag_cycles', 0)} | 孤立文档 {s.get('orphan_docs', 0)} | 单向 related 边 {s.get('asymmetric_related_edges', 0)}",
        f"词典与分块   : 同义词组 {s.get('synonym_groups', 0)}（冲突 {s.get('synonym_collisions', 0)} / 未命中词 {s.get('dead_synonym_terms', 0)}）| 偏短分块 {s.get('short_chunks', 0)} | 超大分块 {s.get('oversized_chunks', 0)}",
        f"索引新鲜度   : 待同步变更文件 {s.get('stale_index_files', 0)}",
    ]
    if report.errors:
        lines.append("")
        lines.append("【错误 Errors】")
        for err in report.errors:
            lines.append(f"  [x] {err}")
    if report.warnings:
        lines.append("")
        lines.append("【提示 Warnings】")
        for warn in report.warnings:
            lines.append(f"  [!] {warn}")
    return "\n".join(lines)
