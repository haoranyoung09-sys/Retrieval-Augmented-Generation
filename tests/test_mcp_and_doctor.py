"""Unit tests for the zero-dependency MCP stdio server, doctor auditor, HTML graph exporter, and scaffolder."""

from __future__ import annotations

import io
import json
from pathlib import Path
import tempfile
import unittest

from rag_tool.cli import main as cli_main
from rag_tool.config import RAGConfig
from rag_tool.doctor import run_doctor
from rag_tool.graph_export import build_graph_payload, export_graph_html, export_graph_mermaid
from rag_tool.mcp_server import MCPServer
from rag_tool.scaffold import create_monograph_scaffold
from rag_tool.storage import SQLiteIndexStore


class TestMCPDoctorGraphScaffold(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.kb_dir = self.root / "knowledge"
        self.kb_dir.mkdir()
        self.db_path = self.root / "index.db"

        (self.kb_dir / "01-ai-llm").mkdir()
        (self.kb_dir / "01-ai-llm" / "00-ai-llm-index.md").write_text(
            "---\n"
            "id: ai-00-index\n"
            "title: AI 领域索引\n"
            "stage: 1\n"
            "domain: ai-llm\n"
            "tags: [ai, index]\n"
            "prerequisites: []\n"
            "related: [ai-01-doc]\n"
            "summary: AI 索引总览。\n"
            "---\n\n"
            "# AI 领域索引\n\n"
            "## 1. 导图\n\n"
            "```mermaid\n"
            "mindmap\n"
            "  root((AI))\n"
            "    核心专题\n"
            "```\n",
            encoding="utf-8",
        )
        (self.kb_dir / "01-ai-llm" / "01-doc.md").write_text(
            "---\n"
            "id: ai-01-doc\n"
            "title: 分布式训练与张量并行\n"
            "stage: 1\n"
            "domain: ai-llm\n"
            "tags: [fsdp, tensor-parallelism]\n"
            "aliases: [legacy-ai-dist]\n"
            "prerequisites: [ai-00-index]\n"
            "related: [ai-00-index]\n"
            "summary: 讲解 FSDP 与张量并行通信原理。\n"
            "---\n\n"
            "# 分布式训练与张量并行\n\n"
            "## 1. 并行策略\n\n"
            "### 1.1 FSDP 与 ZeRO\n\n"
            + ("FSDP 将模型参数、梯度与优化器状态切分到所有 GPU 上并通过 All-Gather 与 Reduce-Scatter 同步。" * 8)
            + "\n\n"
            "### 1.2 张量并行通信\n\n"
            + ("张量并行在层内按列和行切分权重矩阵，需要极高带宽的 NVLink 支撑 All-Reduce 同步。" * 8)
            + "\n\n"
            "## 2. 上下游逻辑链\n\n"
            "- [AI 领域索引](00-ai-llm-index.md)\n",
            encoding="utf-8",
        )

        self.cfg = RAGConfig(knowledge_dir=self.kb_dir, db_path=self.db_path)
        self.store = SQLiteIndexStore(self.cfg)
        self.store.index_directory(full=True)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_mcp_stdio_protocol_tools_and_resources(self) -> None:
        server = MCPServer(self.store)
        requests = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "ping"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/list"},
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {
                    "name": "rag_search",
                    "arguments": {"query": "FSDP All-Gather", "top_k": 2, "expand_section": True},
                },
            },
            {
                "jsonrpc": "2.0",
                "id": 5,
                "method": "tools/call",
                "params": {"name": "rag_chain", "arguments": {"doc_ref": "legacy-ai-dist"}},
            },
            {
                "jsonrpc": "2.0",
                "id": 6,
                "method": "tools/call",
                "params": {"name": "rag_read_doc", "arguments": {"doc_ref": "legacy-ai-dist", "section": "张量并行"}},
            },
            {"jsonrpc": "2.0", "id": 7, "method": "resources/list"},
            {"jsonrpc": "2.0", "id": 8, "method": "resources/read", "params": {"uri": "knowledge://ai-01-doc"}},
            {"jsonrpc": "2.0", "id": 9, "method": "unknown/method"},
        ]
        in_buf = io.StringIO("\n".join(json.dumps(r) for r in requests) + "\n")
        out_buf = io.StringIO()
        code = server.serve_stdio(in_stream=in_buf, out_stream=out_buf)
        self.assertEqual(code, 0)

        responses = [json.loads(line) for line in out_buf.getvalue().splitlines() if line.strip()]
        # 9 requests with id (notification produces no reply)
        self.assertEqual(len(responses), 9)
        by_id = {r["id"]: r for r in responses}

        self.assertEqual(by_id[1]["result"]["serverInfo"]["name"], "personal-knowledge-rag")
        self.assertEqual(by_id[2]["result"], {})
        tool_names = {t["name"] for t in by_id[3]["result"]["tools"]}
        self.assertTrue({"rag_search", "rag_chain", "rag_read_doc", "rag_list_docs", "rag_stats", "rag_doctor"}.issubset(tool_names))

        search_payload = json.loads(by_id[4]["result"]["content"][0]["text"])
        self.assertEqual(search_payload["results"][0]["doc_id"], "ai-01-doc")
        # Section expansion pulls both sibling subsections under "## 1. 并行策略"
        self.assertIn("张量并行通信", search_payload["results"][0]["content"])

        chain_payload = json.loads(by_id[5]["result"]["content"][0]["text"])
        self.assertEqual(chain_payload["document"]["doc_id"], "ai-01-doc")

        read_text = by_id[6]["result"]["content"][0]["text"]
        self.assertIn("NVLink", read_text)

        res_uris = {r["uri"] for r in by_id[7]["result"]["resources"]}
        self.assertIn("knowledge://ai-01-doc", res_uris)
        self.assertIn("分布式训练与张量并行", by_id[8]["result"]["contents"][0]["text"])
        self.assertEqual(by_id[9]["error"]["code"], -32601)

    def test_doctor_detects_clean_repo_cycles_broken_links_and_unsafe_mermaid(self) -> None:
        clean = run_doctor(self.store, self.kb_dir)
        self.assertTrue(clean.ok, f"Expected clean report, got errors: {clean.errors}")
        self.assertEqual(clean.summary["dag_cycles"], 0)
        self.assertEqual(clean.summary["stale_index_files"], 0)

        # Introduce cyclic prerequisites, broken link, and raw '<' in Mermaid
        (self.kb_dir / "01-ai-llm" / "02-bad.md").write_text(
            "---\n"
            "id: bad-a\n"
            "title: Bad Cycle A\n"
            "stage: 1\n"
            "domain: ai-llm\n"
            "tags: [bad]\n"
            "prerequisites: [bad-b]\n"
            "summary: cycle test\n"
            "---\n\n"
            "## 1. Broken\n\n"
            "See [missing](./does-not-exist.md).\n\n"
            "```mermaid\n"
            "flowchart LR\n"
            "    A[a < 10] --> B\n"
            "```\n",
            encoding="utf-8",
        )
        (self.kb_dir / "01-ai-llm" / "03-bad.md").write_text(
            "---\n"
            "id: bad-b\n"
            "title: Bad Cycle B\n"
            "stage: 1\n"
            "domain: ai-llm\n"
            "tags: [bad]\n"
            "prerequisites: [bad-a]\n"
            "summary: cycle test\n"
            "---\n\n"
            "## 1. Body\n\n"
            "Mutual cycle node.\n",
            encoding="utf-8",
        )
        dirty = run_doctor(self.store, self.kb_dir)
        self.assertFalse(dirty.ok)
        joined_errs = "\n".join(dirty.errors)
        self.assertIn("环路", joined_errs)
        self.assertIn("断链", joined_errs)
        self.assertIn("Mermaid", joined_errs)
        self.assertGreater(dirty.summary["stale_index_files"], 0)

    def test_graph_export_html_mermaid_json_and_scaffold_new(self) -> None:
        payload = build_graph_payload(self.store)
        self.assertEqual(payload["node_count"], 2)
        self.assertGreaterEqual(payload["edge_count"], 1)

        mmd = export_graph_mermaid(payload)
        self.assertIn("flowchart LR", mmd)
        self.assertIn("-->", mmd)

        html = export_graph_html(payload)
        self.assertIn("<!DOCTYPE html>", html)
        self.assertIn("ai-01-doc", html)
        self.assertIn("<canvas id=\"graph\">", html)

        # Scaffold a new monograph and verify auto-numbering
        created, doc_id = create_monograph_scaffold(
            self.kb_dir,
            domain="ai-llm",
            slug="test-time-compute",
            title="测试时计算与推理缩放",
            tags=["ttc", "reasoning"],
        )
        self.assertTrue(created.exists())
        self.assertEqual(created.name, "02-test-time-compute.md")
        self.assertEqual(doc_id, "ai-02-test-time-compute")

        # Verify CLI `graph` and `doctor` exit cleanly
        out_html = self.root / "graph.html"
        rc = cli_main(
            [
                "graph",
                "--knowledge-dir",
                str(self.kb_dir),
                "--db",
                str(self.db_path),
                "--format",
                "html",
                "-o",
                str(out_html),
            ]
        )
        self.assertEqual(rc, 0)
        self.assertTrue(out_html.exists())


if __name__ == "__main__":
    unittest.main()
