"""Zero-dependency CLI for the Personal Knowledge RAG engine."""

from __future__ import annotations

import argparse
import dataclasses
import json
from pathlib import Path
import sys

from .config import DEFAULT_DB_PATH, DEFAULT_KNOWLEDGE_DIR, RAGConfig, REPO_ROOT
from .doctor import format_doctor_report, run_doctor
from .embeddings import EmbeddingClient, EmbeddingConfig, EmbeddingError, SUPPORTED_PROVIDERS
from .evaluator import evaluate_retriever, format_eval_summary, load_eval_cases
from .graph_export import build_graph_payload, export_graph_html, export_graph_mermaid
from .llm_client import LLMClient, LLMClientError, LLMConfig, SUPPORTED_LLM_PROVIDERS
from .mcp_server import MCPServer
from .reranker import RerankClient, RerankConfig, RerankError, SUPPORTED_RERANK_PROVIDERS
from .retriever import (
    HybridRetriever,
    SearchResult,
    build_grounded_qa_prompts,
    export_llm_context,
)
from .scaffold import DOMAIN_REGISTRY, create_monograph_scaffold
from .storage import SQLiteIndexStore

DEFAULT_EVAL_BENCHMARK = REPO_ROOT / "tests" / "eval_benchmark.jsonl"


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _build_config(args: argparse.Namespace) -> RAGConfig:
    knowledge_dir = (
        Path(args.knowledge_dir) if getattr(args, "knowledge_dir", None) else DEFAULT_KNOWLEDGE_DIR
    )
    db_path = Path(args.db) if getattr(args, "db", None) else DEFAULT_DB_PATH
    return RAGConfig(knowledge_dir=knowledge_dir, db_path=db_path)


def _ensure_indexed(store: SQLiteIndexStore, auto_index: bool = True) -> bool:
    if store.exists():
        return True
    if not auto_index:
        print("错误：索引不存在。请先运行 `python rag.py index`。", file=sys.stderr)
        return False
    print("[rag] 未检测到本地索引，正在首次自动构建...", file=sys.stderr)
    try:
        stats = store.index_directory(full=True)
    except (ValueError, OSError, UnicodeDecodeError) as exc:
        print(f"错误：自动构建索引失败 — {exc}", file=sys.stderr)
        return False
    print(
        f"[rag] 自动建库完成：{stats.total_docs} 篇文档 / {stats.total_chunks} 个语义分块 "
        f"({stats.elapsed_ms:.1f} ms)",
        file=sys.stderr,
    )
    return True


def _truncate(text: str, max_chars: int) -> str:
    cleaned = text.strip()
    if max_chars <= 0 or len(cleaned) <= max_chars:
        return cleaned
    return cleaned[:max_chars].rstrip() + "\n... [已截断，使用 --max-chars 0 查看完整分块]"


def _build_embedder(args: argparse.Namespace) -> EmbeddingClient | None:
    if not getattr(args, "dense", False) and not getattr(args, "embed_provider", None):
        return None
    emb_cfg = EmbeddingConfig.from_env(
        provider=getattr(args, "embed_provider", None),
        model=getattr(args, "embed_model", None),
        base_url=getattr(args, "embed_base_url", None),
        api_key=getattr(args, "embed_api_key", None),
    )
    return EmbeddingClient(emb_cfg)


def _build_reranker(args: argparse.Namespace) -> RerankClient | None:
    if not getattr(args, "rerank", False) and not getattr(args, "rerank_provider", None):
        return None
    rr_cfg = RerankConfig.from_env(
        provider=getattr(args, "rerank_provider", None),
        model=getattr(args, "rerank_model", None),
        base_url=getattr(args, "rerank_base_url", None),
        api_key=getattr(args, "rerank_api_key", None),
    )
    return RerankClient(rr_cfg)


def _format_results_text(
    query: str,
    results: list[SearchResult],
    max_chars: int = 700,
) -> str:
    if not results:
        return f'未找到与 "{query}" 相关的知识片段。\n提示：可尝试更换中英文关键词，或运行 `python rag.py list` 查看已收录文档。'

    lines: list[str] = [
        f"=== 检索结果：{query}（命中 {len(results)} 条）===",
    ]
    if results[0].expanded_anchors:
        lines.append(f"概念桥接触发：{', '.join(results[0].expanded_anchors)}")
    lines.append("")

    for idx, res in enumerate(results, start=1):
        lines.append(
            f"[{idx}] {res.doc_title}  |  {res.rel_path}:L{res.start_line}-L{res.end_line}"
        )
        lines.append(f"    路径: {res.breadcrumb}")
        dense_part = f", Dense={res.dense_score:.3f}" if res.dense_score > 0.0 else ""
        rerank_part = f", Rerank={res.rerank_score:.3f}" if res.rerank_score > 0.0 else ""
        lines.append(
            f"    元数据: id={res.doc_id} | stage={res.stage} | domain={res.domain} "
            f"| score={res.rrf_score:.4f} (BM25={res.bm25_score:.2f}, Cos={res.cosine_score:.3f}{dense_part}{rerank_part})"
        )
        if res.matched_terms:
            lines.append(f"    命中词元: {', '.join(res.matched_terms[:10])}")
        if res.prev_snippet:
            lines.append(f"    [上一段落] {res.prev_snippet}")
        lines.append("    --- 片段正文 ---")
        for body_line in _truncate(res.content, max_chars).splitlines():
            lines.append(f"    {body_line}")
        if res.next_snippet:
            lines.append(f"    [下一段落] {res.next_snippet}")
        if res.logic_chain:
            if res.logic_chain.prerequisites:
                pre = ", ".join(f"{p.doc_id}({p.title})" for p in res.logic_chain.prerequisites)
                lines.append(f"    前置逻辑链 <- {pre}")
            if res.logic_chain.dependents:
                dep = ", ".join(f"{d.doc_id}({d.title})" for d in res.logic_chain.dependents)
                lines.append(f"    下游延伸链 -> {dep}")
            if res.logic_chain.related:
                rel = ", ".join(f"{r.doc_id}" for r in res.logic_chain.related)
                lines.append(f"    关联节点   ~  {rel}")
        lines.append("")

    return "\n".join(lines).rstrip()


def _format_results_markdown(query: str, results: list[SearchResult], max_chars: int = 0) -> str:
    if not results:
        return f"### 未找到与 `{query}` 相关的知识片段"
    lines: list[str] = [f"## 检索结果：`{query}`（Top {len(results)}）", ""]
    for idx, res in enumerate(results, start=1):
        lines.append(
            f"### {idx}. {res.heading} — `{res.rel_path}:L{res.start_line}-L{res.end_line}`"
        )
        dense_md = f" | Dense `{res.dense_score:.3f}`" if res.dense_score > 0.0 else ""
        rerank_md = f" | Rerank `{res.rerank_score:.3f}`" if res.rerank_score > 0.0 else ""
        lines.append(
            f"- **路径**：{res.breadcrumb}\n"
            f"- **得分**：RRF `{res.rrf_score:.4f}` | BM25 `{res.bm25_score:.2f}` | Cosine `{res.cosine_score:.3f}`{dense_md}{rerank_md}"
        )
        if res.logic_chain:
            if res.logic_chain.prerequisites:
                pre = " / ".join(f"`{p.doc_id}` {p.title}" for p in res.logic_chain.prerequisites)
                lines.append(f"- **前置依赖**：{pre}")
            if res.logic_chain.dependents:
                dep = " / ".join(f"`{d.doc_id}` {d.title}" for d in res.logic_chain.dependents)
                lines.append(f"- **下游延伸**：{dep}")
        lines.append("")
        lines.append(_truncate(res.content, max_chars))
        lines.append("")
    return "\n".join(lines).rstrip()


def _cmd_index(args: argparse.Namespace) -> int:
    cfg = _build_config(args)
    store = SQLiteIndexStore(cfg)
    try:
        stats = store.index_directory(full=args.full)
    except (ValueError, OSError, UnicodeDecodeError) as exc:
        print(f"错误：索引构建失败 — {exc}", file=sys.stderr)
        return 1

    if args.format == "json":
        print(json.dumps(dataclasses.asdict(stats), ensure_ascii=False, indent=2))
        return 0

    mode = "全量重建" if args.full else "增量同步"
    print(f"[rag] 索引{mode}完成 ({stats.elapsed_ms:.1f} ms)")
    print(f"  知识库目录 : {cfg.knowledge_dir}")
    print(f"  索引数据库 : {cfg.db_path}")
    print(
        f"  文件变更   : 新增 {stats.added} | 更新 {stats.updated} | "
        f"未变 {stats.unchanged} | 移除 {stats.removed} | 跳过非索引 {stats.skipped_non_index}"
    )
    print(f"  当前规模   : {stats.total_docs} 篇文档 / {stats.total_chunks} 个语义分块")
    return 0


def _cmd_embed(args: argparse.Namespace) -> int:
    cfg = _build_config(args)
    store = SQLiteIndexStore(cfg)
    if not _ensure_indexed(store, auto_index=not args.no_auto_index):
        return 1

    def _on_progress(done: int, total: int) -> None:
        if args.format != "json":
            print(f"[rag] 向量计算进度: {done}/{total} ({done * 100.0 / max(1, total):.1f}%)", file=sys.stderr)

    try:
        emb_cfg = EmbeddingConfig.from_env(
            provider=args.provider,
            model=args.model,
            base_url=args.base_url,
            api_key=args.api_key,
            batch_size=args.batch_size,
            timeout_sec=args.timeout,
        )
        embedder = EmbeddingClient(emb_cfg)
        stats = store.embed_chunks(embedder, force=args.force, progress_cb=_on_progress)
    except (ValueError, EmbeddingError, OSError) as exc:
        print(f"错误：稠密向量构建失败 — {exc}", file=sys.stderr)
        return 1

    if args.format == "json":
        print(json.dumps(dataclasses.asdict(stats), ensure_ascii=False, indent=2))
        return 0

    print(f"[rag] 稠密向量同步完成 ({stats.elapsed_ms:.1f} ms)")
    print(f"  提供方 / 模型 : {stats.provider} / {stats.model} (dim={stats.dim})")
    print(
        f"  分块变更     : 新嵌入 {stats.embedded} | 命中缓存跳过 {stats.skipped_cached} | 总分块 {stats.total_chunks}"
    )
    return 0


def _cmd_query(args: argparse.Namespace) -> int:
    cfg = _build_config(args)
    store = SQLiteIndexStore(cfg)
    if not _ensure_indexed(store, auto_index=not args.no_auto_index):
        return 1

    retriever = HybridRetriever(store)
    try:
        embedder = _build_embedder(args)
        reranker = _build_reranker(args)
        results = retriever.search(
            query=args.query,
            top_k=args.top_k,
            stage=args.stage,
            domain=args.domain,
            tag=args.tag,
            expand_chain=not args.no_chain,
            include_neighbors=args.context,
            expand_section=args.expand_section,
            unique_docs=args.unique_docs,
            embedder=embedder,
            reranker=reranker,
        )
    except (ValueError, EmbeddingError, RerankError) as exc:
        print(f"错误：检索失败 — {exc}", file=sys.stderr)
        return 1

    max_chars = 0 if (args.expand_section and args.max_chars == 700) else args.max_chars
    if args.format == "json":
        payload = {
            "query": args.query,
            "count": len(results),
            "results": [dataclasses.asdict(r) for r in results],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    elif args.format == "markdown":
        print(_format_results_markdown(args.query, results, max_chars=max_chars))
    else:
        print(_format_results_text(args.query, results, max_chars=max_chars))
    return 0


def _cmd_export(args: argparse.Namespace) -> int:
    cfg = _build_config(args)
    store = SQLiteIndexStore(cfg)
    if not _ensure_indexed(store, auto_index=not args.no_auto_index):
        return 1

    retriever = HybridRetriever(store)
    try:
        embedder = _build_embedder(args)
        reranker = _build_reranker(args)
        results = retriever.search(
            query=args.query,
            top_k=args.top_k,
            stage=args.stage,
            domain=args.domain,
            tag=args.tag,
            expand_chain=True,
            include_neighbors=False,
            expand_section=args.expand_section,
            unique_docs=args.unique_docs,
            embedder=embedder,
            reranker=reranker,
        )
    except (ValueError, EmbeddingError, RerankError) as exc:
        print(f"错误：导出失败 — {exc}", file=sys.stderr)
        return 1
    bundle = export_llm_context(args.query, results)
    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(bundle, encoding="utf-8")
        print(f"[rag] 已导出 {len(results)} 条证据片段至 {out_path}")
    else:
        print(bundle)
    return 0


def _cmd_ask(args: argparse.Namespace) -> int:
    cfg = _build_config(args)
    store = SQLiteIndexStore(cfg)
    if not _ensure_indexed(store, auto_index=not args.no_auto_index):
        return 1

    retriever = HybridRetriever(store)
    try:
        embedder = _build_embedder(args)
        reranker = _build_reranker(args)
        results = retriever.search(
            query=args.query,
            top_k=args.top_k,
            stage=args.stage,
            domain=args.domain,
            tag=args.tag,
            expand_chain=True,
            expand_section=args.expand_section,
            unique_docs=args.unique_docs,
            embedder=embedder,
            reranker=reranker,
        )
        if not results:
            print("当前知识库未检索到与该问题相关的片段，无法生成溯源回答。", file=sys.stderr)
            return 1
        llm_cfg = LLMConfig.from_env(
            provider=args.llm_provider,
            model=args.llm_model,
            base_url=args.llm_base_url,
            api_key=args.llm_api_key,
            temperature=args.temperature,
            max_tokens=args.max_tokens,
        )
        sys_prompt, user_prompt = build_grounded_qa_prompts(args.query, results)
        answer = LLMClient(llm_cfg).generate(sys_prompt, user_prompt)
    except (ValueError, EmbeddingError, RerankError, LLMClientError) as exc:
        print(f"错误：问答生成失败 — {exc}", file=sys.stderr)
        return 1

    if args.format == "json":
        payload = {
            "query": args.query,
            "provider": llm_cfg.provider,
            "model": llm_cfg.model,
            "answer": answer,
            "sources": [
                {
                    "doc_id": r.doc_id,
                    "rel_path": r.rel_path,
                    "start_line": r.start_line,
                    "end_line": r.end_line,
                    "breadcrumb": r.breadcrumb,
                }
                for r in results
            ],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    print(answer)
    print("\n--- 参考知识片段 ---")
    for idx, r in enumerate(results, start=1):
        print(f"[{idx}] {r.doc_title} — {r.rel_path}:L{r.start_line}-L{r.end_line} ({r.breadcrumb})")
    return 0


def _cmd_chain(args: argparse.Namespace) -> int:
    cfg = _build_config(args)
    store = SQLiteIndexStore(cfg)
    if not _ensure_indexed(store, auto_index=not args.no_auto_index):
        return 1

    retriever = HybridRetriever(store)
    chain = retriever.get_logic_chain(args.doc_ref, max_depth=args.depth)
    if chain is None:
        print(f"未找到匹配的文档节点：{args.doc_ref}", file=sys.stderr)
        return 1

    if args.format == "json":
        print(json.dumps(chain, ensure_ascii=False, indent=2))
        return 0

    doc = chain["document"]
    lines = [
        f"=== 知识逻辑链追踪：{doc['doc_id']} ===",
        f"标题   : {doc['title']}",
        f"路径   : {doc['rel_path']} (stage={doc['stage']}, domain={doc['domain']})",
        f"摘要   : {doc['summary']}",
        "",
        "前置基础链（由近到远）：",
    ]
    upstream = chain["upstream_prerequisites"]
    if upstream:
        for item in upstream:
            indent = "  " * int(item["depth"])
            lines.append(f"{indent}<- [{item['doc_id']}] {item['title']} ({item['rel_path']})")
    else:
        lines.append("  （无前置依赖，为起点节点）")

    lines.append("")
    lines.append("下游延伸链（直接/间接依赖本文）：")
    downstream = chain["downstream_dependents"]
    if downstream:
        for item in downstream:
            indent = "  " * int(item["depth"])
            lines.append(f"{indent}-> [{item['doc_id']}] {item['title']} ({item['rel_path']})")
    else:
        lines.append("  （当前阶段末端节点）")

    lines.append("")
    lines.append("横向关联节点：")
    related = chain["related"]
    if related:
        for item in related:
            lines.append(f"  ~ [{item['doc_id']}] {item['title']} ({item['rel_path']})")
    else:
        lines.append("  （无）")

    if args.format == "markdown":
        lines.append("")
        lines.append("```mermaid")
        lines.append(str(chain["mermaid"]))
        lines.append("```")

    print("\n".join(lines))
    return 0


def _cmd_list(args: argparse.Namespace) -> int:
    cfg = _build_config(args)
    store = SQLiteIndexStore(cfg)
    if not _ensure_indexed(store, auto_index=not args.no_auto_index):
        return 1

    docs = store.list_documents(stage=args.stage, domain=args.domain)
    if args.format == "json":
        print(json.dumps(docs, ensure_ascii=False, indent=2))
        return 0

    if not docs:
        print("当前条件下没有已索引文档。")
        return 0

    print(f"=== 已索引知识文档（共 {len(docs)} 篇）===")
    for d in docs:
        tags_str = ", ".join(d["tags"][:6])
        print(
            f"- [{d['doc_id']}] (stage={d['stage']} | {d['domain']} | {d['chunk_count']} chunks) "
            f"{d['title']}"
        )
        print(f"    文件: {d['rel_path']}")
        if tags_str:
            print(f"    标签: {tags_str}")
    return 0


def _cmd_stats(args: argparse.Namespace) -> int:
    cfg = _build_config(args)
    store = SQLiteIndexStore(cfg)
    if not _ensure_indexed(store, auto_index=not args.no_auto_index):
        return 1

    info = store.get_stats()
    if args.format == "json":
        print(json.dumps(info, ensure_ascii=False, indent=2))
        return 0

    print("=== 个人 RAG 索引健康状态 ===")
    print(f"索引文件     : {info['db_path']}")
    print(f"最后同步时间 : {info['last_indexed_at']}")
    print(f"文档总数     : {info['total_docs']}")
    print(f"分块总数     : {info['total_chunks']} (平均词元长度 {info['avg_doc_len']:.1f})")
    print(f"词法索引词项 : {info['unique_lexical_terms']} | 字符 N-gram: {info['unique_ngrams']}")
    print("按阶段分布   :")
    for item in info["by_stage"]:
        print(f"  - 阶段 {item['stage']}: {item['docs']} 篇文档 / {item['chunks']} 分块")
    print("按领域分布   :")
    for item in info["by_domain"]:
        print(f"  - {item['domain']}: {item['docs']} 篇文档 / {item['chunks']} 分块")
    dense_list = info.get("dense_indexes") or []
    if dense_list:
        print("稠密向量索引 :")
        total_c = max(1, int(info["total_chunks"]))
        for d in dense_list:
            pct = (int(d["embedded_chunks"]) / total_c) * 100.0
            print(
                f"  - {d['provider']} / {d['model']} (dim={d['dim']}): "
                f"{d['embedded_chunks']}/{info['total_chunks']} 分块 ({pct:.1f}%)"
            )
    else:
        print("稠密向量索引 : 未构建（可选执行 `python rag.py embed --provider ollama --model bge-m3` 开启三路融合）")
    return 0


def _cmd_doctor(args: argparse.Namespace) -> int:
    cfg = _build_config(args)
    store = SQLiteIndexStore(cfg)
    report = run_doctor(store, cfg.knowledge_dir)
    if args.format == "json":
        print(json.dumps(dataclasses.asdict(report), ensure_ascii=False, indent=2))
    else:
        print(format_doctor_report(report))
    if not report.ok:
        return 1
    if args.strict and report.warnings:
        return 1
    return 0


def _cmd_eval(args: argparse.Namespace) -> int:
    cfg = _build_config(args)
    store = SQLiteIndexStore(cfg)
    if not _ensure_indexed(store, auto_index=not args.no_auto_index):
        return 1
    bench_path = Path(args.benchmark) if args.benchmark else DEFAULT_EVAL_BENCHMARK
    if not bench_path.is_file():
        print(f"错误：评测集文件不存在 — {bench_path}", file=sys.stderr)
        return 1
    try:
        cases = load_eval_cases(bench_path)
        embedder = _build_embedder(args)
        reranker = _build_reranker(args)
        retriever = HybridRetriever(store)
        summary = evaluate_retriever(
            retriever,
            cases,
            top_k=args.top_k,
            embedder=embedder,
            reranker=reranker,
        )
    except (ValueError, OSError, json.JSONDecodeError, EmbeddingError, RerankError) as exc:
        print(f"错误：检索评测失败 — {exc}", file=sys.stderr)
        return 1

    if args.format == "json":
        print(json.dumps(dataclasses.asdict(summary), ensure_ascii=False, indent=2))
    else:
        print(format_eval_summary(summary))

    if args.min_mrr is not None and summary.mrr_at_k < args.min_mrr:
        print(
            f"错误：MRR@{summary.top_k} ({summary.mrr_at_k:.4f}) 低于门槛 {args.min_mrr:.4f}",
            file=sys.stderr,
        )
        return 1
    if args.min_hit1 is not None and summary.hit_at_1 < args.min_hit1:
        print(
            f"错误：Hit@1 ({summary.hit_at_1:.4f}) 低于门槛 {args.min_hit1:.4f}",
            file=sys.stderr,
        )
        return 1
    return 0


def _cmd_graph(args: argparse.Namespace) -> int:
    cfg = _build_config(args)
    store = SQLiteIndexStore(cfg)
    if not _ensure_indexed(store, auto_index=not args.no_auto_index):
        return 1

    payload = build_graph_payload(
        store,
        stage=args.stage,
        domain=args.domain,
        include_related=not args.no_related,
    )
    if args.format == "json":
        rendered = json.dumps(payload, ensure_ascii=False, indent=2)
    elif args.format == "mermaid":
        rendered = export_graph_mermaid(payload)
    else:
        rendered = export_graph_html(payload)

    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rendered, encoding="utf-8")
        print(
            f"[rag] 已导出 {args.format.upper()} 知识图谱至 {out_path} "
            f"({payload['node_count']} 节点 / {payload['edge_count']} 边)"
        )
    else:
        print(rendered)
    return 0


def _cmd_mcp(args: argparse.Namespace) -> int:
    cfg = _build_config(args)
    store = SQLiteIndexStore(cfg)
    server = MCPServer(store)
    return server.serve_stdio()


def _cmd_new(args: argparse.Namespace) -> int:
    cfg = _build_config(args)
    tags = [t.strip() for t in args.tags.split(",") if t.strip()] if args.tags else None
    try:
        created_path, doc_id = create_monograph_scaffold(
            cfg.knowledge_dir,
            domain=args.domain,
            slug=args.slug,
            title=args.title,
            difficulty=args.difficulty,
            tags=tags,
            doc_id=args.doc_id,
        )
    except (ValueError, FileExistsError, OSError) as exc:
        print(f"错误：创建文档脚手架失败 — {exc}", file=sys.stderr)
        return 1

    print(f"[rag] 已创建文档脚手架：{created_path}")
    print(f"  doc_id : {doc_id}")
    print("  后续步骤：")
    print("    1. 补全 Frontmatter（summary/prerequisites/related）与正文各节（避免 <300 字短导语）")
    print("    2. 同步更新所属领域 00-*-index.md、knowledge/00-atlas/*、README.md 与 rag_tool/synonyms.json")
    print("    3. 运行 `python rag.py index` 与 `python rag.py doctor` 验证图谱与检索质量")
    return 0


def _cmd_interactive(args: argparse.Namespace) -> int:
    cfg = _build_config(args)
    store = SQLiteIndexStore(cfg)
    if not _ensure_indexed(store, auto_index=not args.no_auto_index):
        return 1
    retriever = HybridRetriever(store)
    try:
        embedder = _build_embedder(args)
        reranker = _build_reranker(args)
    except ValueError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1

    active_stage: int | None = None
    active_domain: str | None = None
    active_tag: str | None = None
    dense_enabled = embedder is not None
    expand_section = False

    mode_banner = (
        f"（三路融合：BM25+ / N-gram / Dense {embedder.config.provider}:{embedder.config.model}）"
        if embedder
        else "（纯离线双路：BM25+ / N-gram）"
    )
    print(f"=== 个人知识库 RAG 交互检索台 {mode_banner} ===")
    print(
        "直接输入中英文问题即可检索。内置命令："
        ":list | :stats | :chain <ID> | :read <ID> | :export <问题> | :filter | :expand | :doctor | :reindex | :quit"
    )

    while True:
        try:
            raw = input("\nrag> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n已退出检索台。")
            return 0

        if not raw:
            continue
        if raw in (":q", ":quit", ":exit", "quit", "exit"):
            print("已退出检索台。")
            return 0
        if raw == ":help":
            print(
                "命令：\n"
                "  :list | :stats | :doctor | :reindex | :quit\n"
                "  :chain <doc_id>        追踪上下游依赖链\n"
                "  :read <doc_id> [小节]   阅读指定文档或小节\n"
                "  :export <问题>         输出带行号溯源的 LLM 上下文包\n"
                "  :filter [domain=X] [stage=N] [tag=T] | :filter clear\n"
                "  :expand on|off         切换整节上下文展开\n"
                "  :dense on|off          切换稠密向量三路融合"
            )
            continue
        if raw == ":list":
            docs = store.list_documents(stage=active_stage, domain=active_domain)
            for d in docs:
                print(f"- [{d['doc_id']}] (stage={d['stage']}) {d['title']} -> {d['rel_path']}")
            continue
        if raw == ":stats":
            info = store.get_stats()
            print(
                f"文档: {info['total_docs']} | 分块: {info['total_chunks']} | "
                f"词项: {info['unique_lexical_terms']} | 更新: {info['last_indexed_at']}"
            )
            continue
        if raw == ":doctor":
            print(format_doctor_report(run_doctor(store, cfg.knowledge_dir)))
            continue
        if raw == ":reindex":
            try:
                st = store.index_directory(full=False)
                print(
                    f"增量同步完成: +{st.added} ~{st.updated} ={st.unchanged} -{st.removed} "
                    f"({st.elapsed_ms:.1f} ms)"
                )
            except (ValueError, OSError, UnicodeDecodeError) as exc:
                print(f"索引同步失败：{exc}")
            continue
        if raw == ":filter" or raw.startswith(":filter "):
            spec = raw[len(":filter") :].strip()
            if not spec:
                print(
                    f"当前过滤: stage={active_stage} | domain={active_domain} | tag={active_tag} "
                    f"| expand={expand_section} | dense={dense_enabled}"
                )
                continue
            if spec.lower() == "clear":
                active_stage = None
                active_domain = None
                active_tag = None
                print("已清空全部过滤条件。")
                continue
            for part in spec.split():
                if "=" not in part:
                    continue
                k, v = part.split("=", 1)
                k = k.strip().lower()
                v = v.strip()
                if k == "stage":
                    active_stage = int(v) if v.isdigit() else None
                elif k == "domain":
                    active_domain = v or None
                elif k == "tag":
                    active_tag = v or None
            print(f"已更新过滤: stage={active_stage} | domain={active_domain} | tag={active_tag}")
            continue
        if raw.startswith(":expand"):
            val = raw[len(":expand") :].strip().lower()
            expand_section = (val == "on") if val in ("on", "off") else (not expand_section)
            print(f"整节上下文展开: {'ON' if expand_section else 'OFF'}")
            continue
        if raw.startswith(":dense"):
            val = raw[len(":dense") :].strip().lower()
            if embedder is None:
                try:
                    embedder = EmbeddingClient(EmbeddingConfig.from_env())
                except ValueError as exc:
                    print(f"初始化稠密向量失败：{exc}")
                    continue
            dense_enabled = (val == "on") if val in ("on", "off") else (not dense_enabled)
            print(f"稠密向量融合: {'ON' if dense_enabled else 'OFF'}")
            continue
        if raw == ":chain" or raw.startswith(":chain "):
            target = raw[len(":chain") :].strip()
            if not target:
                print("用法：:chain <文档ID、别名、路径或标题关键词>")
                continue
            chain = retriever.get_logic_chain(target)
            if not chain:
                print(f"未找到文档节点：{target}")
                continue
            doc = chain["document"]
            print(f"节点: [{doc['doc_id']}] {doc['title']} ({doc['rel_path']})")
            for p in chain["upstream_prerequisites"]:
                print(f"  前置(d={p['depth']}) <- [{p['doc_id']}] {p['title']}")
            for dep in chain["downstream_dependents"]:
                print(f"  下游(d={dep['depth']}) -> [{dep['doc_id']}] {dep['title']}")
            continue
        if raw == ":read" or raw.startswith(":read "):
            parts = raw[len(":read") :].strip().split(None, 1)
            if not parts:
                print("用法：:read <文档ID/别名> [可选小节关键词]")
                continue
            doc_data = retriever.read_document(
                parts[0],
                section=parts[1] if len(parts) > 1 else None,
            )
            if not doc_data:
                print(f"未找到文档：{parts[0]}")
                continue
            dinfo = doc_data["document"]
            print(f"=== {dinfo['title']} ({dinfo['rel_path']}:L{doc_data['start_line']}-L{doc_data['end_line']}) ===")
            print(_truncate(str(doc_data["content"]), 2400))
            continue
        if raw == ":export" or raw.startswith(":export "):
            q = raw[len(":export") :].strip()
            if not q:
                print("用法：:export <查询问题>")
                continue
            try:
                res = retriever.search(
                    query=q,
                    top_k=args.top_k,
                    stage=active_stage,
                    domain=active_domain,
                    tag=active_tag,
                    expand_chain=True,
                    expand_section=expand_section,
                    embedder=embedder if dense_enabled else None,
                    reranker=reranker,
                )
                print(export_llm_context(q, res))
            except (EmbeddingError, RerankError) as exc:
                print(f"导出错误：{exc}")
            continue
        if raw.startswith(":"):
            print(f"未知命令：{raw}（输入 :help 查看可用内置命令）")
            continue

        try:
            results = retriever.search(
                query=raw,
                top_k=args.top_k,
                stage=active_stage,
                domain=active_domain,
                tag=active_tag,
                expand_chain=True,
                expand_section=expand_section,
                embedder=embedder if dense_enabled else None,
                reranker=reranker,
            )
            print(_format_results_text(raw, results, max_chars=0 if expand_section else 600))
        except (EmbeddingError, RerankError) as exc:
            print(f"检索错误：{exc}")


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--knowledge-dir",
        type=str,
        default=None,
        help="知识库 Markdown 根目录（默认：./knowledge）",
    )
    common.add_argument(
        "--db",
        type=str,
        default=None,
        help="SQLite 索引文件路径（默认：./.rag_index/index.db）",
    )
    common.add_argument(
        "--no-auto-index",
        action="store_true",
        help="索引不存在时不自动构建，直接报错返回",
    )

    parser = argparse.ArgumentParser(
        prog="rag.py",
        description="个人前沿知识 RAG 离线检索引擎（零依赖 Python 标准库 + SQLite 混合检索 + MCP Server）",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    dense_opts = argparse.ArgumentParser(add_help=False)
    dense_opts.add_argument(
        "--dense",
        action="store_true",
        help="启用三路融合（叠加本地 Ollama / 云端稠密向量余弦检索；需先运行 `python rag.py embed`）",
    )
    dense_opts.add_argument(
        "--embed-provider",
        choices=SUPPORTED_PROVIDERS,
        default=None,
        help="稠密向量提供方（ollama / openai / gemini，默认读取 RAG_EMBED_PROVIDER 或 ollama）",
    )
    dense_opts.add_argument("--embed-model", type=str, default=None, help="覆盖默认 Embedding 模型名")
    dense_opts.add_argument("--embed-base-url", type=str, default=None, help="自定义 Ollama 或 OpenAI 兼容端点 URL")
    dense_opts.add_argument("--embed-api-key", type=str, default=None, help="云端 Embedding API Key（也可走环境变量）")

    rerank_opts = argparse.ArgumentParser(add_help=False)
    rerank_opts.add_argument(
        "--rerank",
        action="store_true",
        help="启用二阶段 Cross-Encoder HTTP 精排（支持 Jina / Cohere / vLLM-OpenAI / Ollama）",
    )
    rerank_opts.add_argument(
        "--rerank-provider",
        choices=SUPPORTED_RERANK_PROVIDERS,
        default=None,
        help="Reranker 提供方（jina / cohere / openai / ollama）",
    )
    rerank_opts.add_argument("--rerank-model", type=str, default=None, help="覆盖默认 Reranker 模型名")
    rerank_opts.add_argument("--rerank-base-url", type=str, default=None, help="自定义 Reranker 端点 URL")
    rerank_opts.add_argument("--rerank-api-key", type=str, default=None, help="Reranker API Key")

    # index
    p_idx = sub.add_parser("index", parents=[common], help="构建或增量更新知识库索引")
    p_idx.add_argument("--full", action="store_true", help="强制清空并全量重建索引")
    p_idx.add_argument("--format", choices=("text", "json"), default="text")
    p_idx.set_defaults(func=_cmd_index)

    # embed
    p_emb = sub.add_parser("embed", parents=[common], help="通过本地 Ollama 或云端 API 增量计算稠密向量索引")
    p_emb.add_argument(
        "--provider",
        choices=SUPPORTED_PROVIDERS,
        default=None,
        help="Embedding 提供方（ollama / openai / gemini，默认读取 RAG_EMBED_PROVIDER 或 ollama）",
    )
    p_emb.add_argument("--model", type=str, default=None, help="模型名（如 bge-m3 / text-embedding-3-small / gemini-embedding-001）")
    p_emb.add_argument("--base-url", type=str, default=None, help="自定义端点（默认 Ollama http://127.0.0.1:11434）")
    p_emb.add_argument("--api-key", type=str, default=None, help="云端 API Key（或设置 RAG_EMBED_API_KEY / OPENAI_API_KEY / GEMINI_API_KEY）")
    p_emb.add_argument("--batch-size", type=int, default=16, help="批量嵌入请求大小（默认 16）")
    p_emb.add_argument("--timeout", type=float, default=30.0, help="单次 API 超时秒数（默认 30）")
    p_emb.add_argument("--force", action="store_true", help="忽略缓存强制重算所有分块向量")
    p_emb.add_argument("--format", choices=("text", "json"), default="text")
    p_emb.set_defaults(func=_cmd_embed)

    # query
    p_q = sub.add_parser("query", parents=[common, dense_opts, rerank_opts], help="混合检索知识库（中英文 + 可选稠密向量/精排 + 逻辑链追溯）")
    p_q.add_argument("query", type=str, help="查询问题或关键词（支持中英文混合）")
    p_q.add_argument("-k", "--top-k", type=int, default=5, help="返回最相关的前 K 个片段（默认 5）")
    p_q.add_argument("--stage", type=int, default=None, help="按领域编号过滤（1..9）")
    p_q.add_argument("--domain", type=str, default=None, help="按领域过滤（如 ai-llm、math-stats-decisions）")
    p_q.add_argument("--tag", type=str, default=None, help="按标签过滤（如 lora、roofline）")
    p_q.add_argument("--context", action="store_true", help="附加同文档前后相邻段落摘要")
    p_q.add_argument("--expand-section", action="store_true", help="自动拉回命中分块所属的完整小节正文（父子上下文扩展）")
    p_q.add_argument("--unique-docs", action="store_true", help="每篇文档最多返回最相关的 1 个分块")
    p_q.add_argument("--no-chain", action="store_true", help="不展示前置/下游知识逻辑链")
    p_q.add_argument("--max-chars", type=int, default=700, help="正文展示最大字符数（0 为不截断）")
    p_q.add_argument("--format", choices=("text", "markdown", "json"), default="text")
    p_q.set_defaults(func=_cmd_query)

    # export
    p_exp = sub.add_parser("export", parents=[common, dense_opts, rerank_opts], help="导出防幻觉溯源 RAG 上下文包（供粘贴给 LLM）")
    p_exp.add_argument("query", type=str, help="要生成上下文包的查询问题")
    p_exp.add_argument("-k", "--top-k", type=int, default=5)
    p_exp.add_argument("--stage", type=int, default=None)
    p_exp.add_argument("--domain", type=str, default=None)
    p_exp.add_argument("--tag", type=str, default=None)
    p_exp.add_argument("--expand-section", action="store_true", help="导出命中分块所属的完整小节正文")
    p_exp.add_argument("--unique-docs", action="store_true", help="每篇文档最多导出最相关的 1 个分块")
    p_exp.add_argument("-o", "--output", type=str, default=None, help="将上下文包写入指定 Markdown 文件")
    p_exp.set_defaults(func=_cmd_export)

    # ask
    p_ask = sub.add_parser("ask", parents=[common, dense_opts, rerank_opts], help="检索知识库并调用本地 Ollama / 云端 LLM 生成带行号溯源的回答")
    p_ask.add_argument("query", type=str, help="要提问的技术问题")
    p_ask.add_argument("-k", "--top-k", type=int, default=5)
    p_ask.add_argument("--stage", type=int, default=None)
    p_ask.add_argument("--domain", type=str, default=None)
    p_ask.add_argument("--tag", type=str, default=None)
    p_ask.add_argument("--expand-section", action="store_true", help="喂给 LLM 完整小节上下文")
    p_ask.add_argument("--unique-docs", action="store_true")
    p_ask.add_argument("--llm-provider", choices=SUPPORTED_LLM_PROVIDERS, default=None, help="LLM 提供方（ollama / openai / gemini）")
    p_ask.add_argument("--llm-model", type=str, default=None, help="LLM 模型名（如 qwen2.5:7b / gpt-4o-mini / gemini-2.5-flash）")
    p_ask.add_argument("--llm-base-url", type=str, default=None)
    p_ask.add_argument("--llm-api-key", type=str, default=None)
    p_ask.add_argument("--temperature", type=float, default=0.2)
    p_ask.add_argument("--max-tokens", type=int, default=1600)
    p_ask.add_argument("--format", choices=("text", "json"), default="text")
    p_ask.set_defaults(func=_cmd_ask)

    # chain
    p_ch = sub.add_parser("chain", parents=[common], help="追踪指定知识文档的上下游逻辑链与 Mermaid 导图")
    p_ch.add_argument("doc_ref", type=str, help="文档 ID、别名、路径或标题关键词")
    p_ch.add_argument("--depth", type=int, default=5, help="上下游最大追溯深度（默认 5）")
    p_ch.add_argument("--format", choices=("text", "markdown", "json"), default="text")
    p_ch.set_defaults(func=_cmd_chain)

    # list
    p_ls = sub.add_parser("list", parents=[common], help="列出当前已索引的全部知识文档")
    p_ls.add_argument("--stage", type=int, default=None)
    p_ls.add_argument("--domain", type=str, default=None)
    p_ls.add_argument("--format", choices=("text", "json"), default="text")
    p_ls.set_defaults(func=_cmd_list)

    # stats
    p_st = sub.add_parser("stats", parents=[common], help="查看索引规模与阶段/领域统计")
    p_st.add_argument("--format", choices=("text", "json"), default="text")
    p_st.set_defaults(func=_cmd_stats)

    # doctor
    p_doc = sub.add_parser("doctor", parents=[common], help="审计知识库断链、DAG 环路、Mermaid 语法、分块质量、同义词与索引新鲜度")
    p_doc.add_argument("--strict", action="store_true", help="将 Warning 也视为非零退出码（适合 CI 门禁）")
    p_doc.add_argument("--format", choices=("text", "json"), default="text")
    p_doc.set_defaults(func=_cmd_doctor)

    # eval
    p_ev = sub.add_parser("eval", parents=[common, dense_opts, rerank_opts], help="基于 Golden JSONL 评测集计算 Hit@1/3/K、Recall、MRR 与 NDCG")
    p_ev.add_argument("--benchmark", type=str, default=None, help="JSONL 评测集路径（默认 tests/eval_benchmark.jsonl）")
    p_ev.add_argument("-k", "--top-k", type=int, default=5)
    p_ev.add_argument("--min-mrr", type=float, default=None, help="低于该 MRR@K 时返回非零退出码")
    p_ev.add_argument("--min-hit1", type=float, default=None, help="低于该 Hit@1 时返回非零退出码")
    p_ev.add_argument("--format", choices=("text", "json"), default="text")
    p_ev.set_defaults(func=_cmd_eval)

    # graph
    p_gr = sub.add_parser("graph", parents=[common], help="导出全库交互式离线 HTML 图谱、Mermaid 或 JSON 拓扑")
    p_gr.add_argument("--stage", type=int, default=None)
    p_gr.add_argument("--domain", type=str, default=None)
    p_gr.add_argument("--no-related", action="store_true", help="仅导出 prerequisites 依赖边，不包含横向 related 边")
    p_gr.add_argument("--format", choices=("html", "mermaid", "json"), default="html")
    p_gr.add_argument("-o", "--output", type=str, default=None, help="将图谱输出至指定文件")
    p_gr.set_defaults(func=_cmd_graph)

    # mcp
    p_mcp = sub.add_parser("mcp", parents=[common], help="启动零依赖 MCP (Model Context Protocol) JSON-RPC stdio 服务")
    p_mcp.set_defaults(func=_cmd_mcp)

    # new
    p_new = sub.add_parser("new", parents=[common], help="按规范模板在目标领域快速生成新专题文档脚手架")
    p_new.add_argument("domain", choices=sorted(DOMAIN_REGISTRY), help="目标领域名")
    p_new.add_argument("slug", type=str, help="英文短横线文件名标识（如 distributed-locks）")
    p_new.add_argument("--title", type=str, required=True, help="文档中文标题")
    p_new.add_argument("--difficulty", choices=("foundational", "intermediate", "advanced"), default="advanced")
    p_new.add_argument("--tags", type=str, default="", help="逗号分隔的标签列表")
    p_new.add_argument("--doc-id", type=str, default=None, help="自定义 doc_id（默认自动生成）")
    p_new.set_defaults(func=_cmd_new)

    # interactive
    p_int = sub.add_parser("interactive", parents=[common, dense_opts, rerank_opts], help="进入交互式离线/三路融合检索终端")
    p_int.add_argument("-k", "--top-k", type=int, default=4)
    p_int.set_defaults(func=_cmd_interactive)

    return parser


def main(argv: list[str] | None = None) -> int:
    _ensure_utf8_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))
