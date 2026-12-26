"""Zero-dependency CLI for the Personal Knowledge RAG engine."""

from __future__ import annotations

import argparse
import dataclasses
import json
import sys
from pathlib import Path

from .config import DEFAULT_DB_PATH, DEFAULT_KNOWLEDGE_DIR, RAGConfig
from .embeddings import EmbeddingClient, EmbeddingConfig, EmbeddingError, SUPPORTED_PROVIDERS
from .retriever import HybridRetriever, SearchResult, export_llm_context
from .storage import SQLiteIndexStore


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _build_config(args: argparse.Namespace) -> RAGConfig:
    knowledge_dir = Path(args.knowledge_dir) if getattr(args, "knowledge_dir", None) else DEFAULT_KNOWLEDGE_DIR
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


def _format_results_text(
    query: str,
    results: list[SearchResult],
    max_chars: int = 700,
) -> str:
    if not results:
        return f"未找到与 \"{query}\" 相关的知识片段。\n提示：可尝试更换中英文关键词，或运行 `python rag.py list` 查看已收录文档。"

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
        lines.append(
            f"    元数据: id={res.doc_id} | stage={res.stage} | domain={res.domain} "
            f"| score={res.rrf_score:.4f} (BM25={res.bm25_score:.2f}, Cos={res.cosine_score:.3f}{dense_part})"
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
        lines.append(
            f"- **路径**：{res.breadcrumb}\n"
            f"- **得分**：RRF `{res.rrf_score:.4f}` | BM25 `{res.bm25_score:.2f}` | Cosine `{res.cosine_score:.3f}`{dense_md}"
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
        stats = store.embed_chunks(embedder, force=args.force)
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
        results = retriever.search(
            query=args.query,
            top_k=args.top_k,
            stage=args.stage,
            domain=args.domain,
            tag=args.tag,
            expand_chain=not args.no_chain,
            include_neighbors=args.context,
            unique_docs=args.unique_docs,
            embedder=embedder,
        )
    except (ValueError, EmbeddingError) as exc:
        print(f"错误：稠密向量检索失败 — {exc}", file=sys.stderr)
        return 1

    if args.format == "json":
        payload = {
            "query": args.query,
            "count": len(results),
            "results": [dataclasses.asdict(r) for r in results],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    elif args.format == "markdown":
        print(_format_results_markdown(args.query, results, max_chars=args.max_chars))
    else:
        print(_format_results_text(args.query, results, max_chars=args.max_chars))
    return 0


def _cmd_export(args: argparse.Namespace) -> int:
    cfg = _build_config(args)
    store = SQLiteIndexStore(cfg)
    if not _ensure_indexed(store, auto_index=not args.no_auto_index):
        return 1

    retriever = HybridRetriever(store)
    try:
        embedder = _build_embedder(args)
        results = retriever.search(
            query=args.query,
            top_k=args.top_k,
            stage=args.stage,
            domain=args.domain,
            tag=args.tag,
            expand_chain=True,
            include_neighbors=False,
            unique_docs=args.unique_docs,
            embedder=embedder,
        )
    except (ValueError, EmbeddingError) as exc:
        print(f"错误：稠密向量导出失败 — {exc}", file=sys.stderr)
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


def _cmd_interactive(args: argparse.Namespace) -> int:
    cfg = _build_config(args)
    store = SQLiteIndexStore(cfg)
    if not _ensure_indexed(store, auto_index=not args.no_auto_index):
        return 1
    retriever = HybridRetriever(store)
    try:
        embedder = _build_embedder(args)
    except ValueError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1

    mode_banner = (
        f"（三路融合：BM25+ / N-gram / Dense {embedder.config.provider}:{embedder.config.model}）"
        if embedder
        else "（纯离线双路：BM25+ / N-gram）"
    )
    print(f"=== 个人知识库 RAG 交互检索台 {mode_banner} ===")
    print("直接输入中英文问题即可检索。内置命令：:list | :stats | :chain <文档ID> | :reindex | :quit")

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
            print("命令：:list | :stats | :chain <doc_id> | :reindex | :quit，或直接输入查询问题。")
            continue
        if raw == ":list":
            docs = store.list_documents()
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
        if raw == ":chain" or raw.startswith(":chain "):
            target = raw[len(":chain") :].strip()
            if not target:
                print("用法：:chain <文档ID、路径或标题关键词>")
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
        if raw.startswith(":"):
            print(f"未知命令：{raw}（输入 :help 查看可用内置命令）")
            continue

        try:
            results = retriever.search(query=raw, top_k=args.top_k, expand_chain=True, embedder=embedder)
            print(_format_results_text(raw, results, max_chars=600))
        except EmbeddingError as exc:
            print(f"稠密检索错误：{exc}")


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
        description="个人前沿知识 RAG 离线检索引擎（零依赖 Python 标准库 + SQLite 混合检索）",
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
    p_emb.add_argument("--model", type=str, default=None, help="模型名（如 bge-m3 / nomic-embed-text / text-embedding-3-small / text-embedding-004）")
    p_emb.add_argument("--base-url", type=str, default=None, help="自定义端点（默认 Ollama http://127.0.0.1:11434）")
    p_emb.add_argument("--api-key", type=str, default=None, help="云端 API Key（或设置 RAG_EMBED_API_KEY / OPENAI_API_KEY / GEMINI_API_KEY）")
    p_emb.add_argument("--batch-size", type=int, default=16, help="批量嵌入请求大小（默认 16）")
    p_emb.add_argument("--timeout", type=float, default=30.0, help="单次 API 超时秒数（默认 30）")
    p_emb.add_argument("--force", action="store_true", help="忽略缓存强制重算所有分块向量")
    p_emb.add_argument("--format", choices=("text", "json"), default="text")
    p_emb.set_defaults(func=_cmd_embed)

    # query
    p_q = sub.add_parser("query", parents=[common, dense_opts], help="混合检索知识库（中英文 + 可选稠密向量 + 逻辑链追溯）")
    p_q.add_argument("query", type=str, help="查询问题或关键词（支持中英文混合）")
    p_q.add_argument("-k", "--top-k", type=int, default=5, help="返回最相关的前 K 个片段（默认 5）")
    p_q.add_argument("--stage", type=int, default=None, help="按阶段编号过滤（如 1）")
    p_q.add_argument("--domain", type=str, default=None, help="按领域过滤（如 ai-llm、atlas）")
    p_q.add_argument("--tag", type=str, default=None, help="按标签过滤（如 lora、roofline）")
    p_q.add_argument("--context", action="store_true", help="附加同文档前后相邻段落摘要")
    p_q.add_argument("--unique-docs", action="store_true", help="每篇文档最多返回最相关的 1 个分块")
    p_q.add_argument("--no-chain", action="store_true", help="不展示前置/下游知识逻辑链")
    p_q.add_argument("--max-chars", type=int, default=700, help="正文展示最大字符数（0 为不截断）")
    p_q.add_argument("--format", choices=("text", "markdown", "json"), default="text")
    p_q.set_defaults(func=_cmd_query)

    # export
    p_exp = sub.add_parser("export", parents=[common, dense_opts], help="导出防幻觉溯源 RAG 上下文包（供粘贴给 LLM）")
    p_exp.add_argument("query", type=str, help="要生成上下文包的查询问题")
    p_exp.add_argument("-k", "--top-k", type=int, default=5)
    p_exp.add_argument("--stage", type=int, default=None)
    p_exp.add_argument("--domain", type=str, default=None)
    p_exp.add_argument("--tag", type=str, default=None)
    p_exp.add_argument("--unique-docs", action="store_true", help="每篇文档最多导出最相关的 1 个分块")
    p_exp.add_argument("-o", "--output", type=str, default=None, help="将上下文包写入指定 Markdown 文件")
    p_exp.set_defaults(func=_cmd_export)

    # chain
    p_ch = sub.add_parser("chain", parents=[common], help="追踪指定知识文档的上下游逻辑链与 Mermaid 导图")
    p_ch.add_argument("doc_ref", type=str, help="文档 ID、路径或标题关键词（如 ai-02-multilayer-geometry）")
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

    # interactive
    p_int = sub.add_parser("interactive", parents=[common, dense_opts], help="进入交互式离线/三路融合检索终端")
    p_int.add_argument("-k", "--top-k", type=int, default=4)
    p_int.set_defaults(func=_cmd_interactive)

    return parser


def main(argv: list[str] | None = None) -> int:
    _ensure_utf8_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))
