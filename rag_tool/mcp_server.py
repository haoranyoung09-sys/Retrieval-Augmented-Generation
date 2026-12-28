"""Zero-dependency Model Context Protocol (MCP) JSON-RPC 2.0 server over stdio.

Exposes the local Personal Knowledge RAG engine directly to MCP-compatible AI agents
and editors (Claude Desktop, Cursor, Windsurf, Antigravity, etc.) via:
    python rag.py mcp

Tools exposed:
  - rag_search: Bilingual hybrid search (BM25+ + char N-gram TF-IDF + RRF + optional section expansion)
  - rag_chain: Upstream prerequisites & downstream dependents logic-chain graph + Mermaid
  - rag_read_doc: Read a knowledge document (full, line range, or specific heading section)
  - rag_list_docs: List indexed documents filtered by stage or domain
  - rag_stats: Inspect index document/chunk/domain statistics
  - rag_doctor: Run knowledge graph, link, Mermaid, and index health checks

Resources exposed:
  - knowledge://<doc_id>: Full Markdown source of any indexed document
"""

from __future__ import annotations

import dataclasses
import json
import sys
from typing import Any, TextIO

from .doctor import format_doctor_report, run_doctor
from .retriever import HybridRetriever
from .storage import SQLiteIndexStore

MCP_PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "personal-knowledge-rag", "version": "1.0.0"}

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "rag_search",
        "description": "Search the local bilingual CS/AI/Systems/Finance/Math knowledge base using hybrid BM25+ & N-gram RRF retrieval with source line citations and dependency chains.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Chinese, English, or mixed technical query."},
                "top_k": {"type": "integer", "default": 5, "minimum": 1, "maximum": 20},
                "stage": {"type": "integer", "description": "Optional domain stage filter (1..9)."},
                "domain": {"type": "string", "description": "Optional domain filter (e.g. ai-llm, systems-compilers, math-stats-decisions)."},
                "tag": {"type": "string", "description": "Optional tag filter."},
                "expand_section": {"type": "boolean", "default": False, "description": "Return full enclosing section text instead of single chunk."},
                "unique_docs": {"type": "boolean", "default": False, "description": "Return at most one chunk per document."},
            },
            "required": ["query"],
        },
    },
    {
        "name": "rag_chain",
        "description": "Trace upstream prerequisites, downstream dependents, related documents, and Mermaid graph for a document ID, alias, path, or title.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "doc_ref": {"type": "string", "description": "Document ID, alias, relative path, or title keyword."},
                "depth": {"type": "integer", "default": 4, "minimum": 1, "maximum": 10},
            },
            "required": ["doc_ref"],
        },
    },
    {
        "name": "rag_read_doc",
        "description": "Read a knowledge base document (entire file, specific line range, or matching section heading).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "doc_ref": {"type": "string", "description": "Document ID, alias, path, or title keyword."},
                "start_line": {"type": "integer", "minimum": 1},
                "end_line": {"type": "integer", "minimum": 1},
                "section": {"type": "string", "description": "Optional heading keyword to extract."},
            },
            "required": ["doc_ref"],
        },
    },
    {
        "name": "rag_list_docs",
        "description": "List indexed knowledge base documents with optional stage or domain filters.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "stage": {"type": "integer"},
                "domain": {"type": "string"},
            },
        },
    },
    {
        "name": "rag_stats",
        "description": "Return SQLite RAG index scale, domain breakdown, and dense embedding coverage.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "rag_doctor",
        "description": "Run a full health check across graph links, DAG cycles, Mermaid safety, synonyms, and index freshness.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


class MCPServer:
    """Zero-dependency stdio JSON-RPC 2.0 MCP server for the knowledge RAG engine."""

    def __init__(self, store: SQLiteIndexStore) -> None:
        self.store = store
        if not self.store.exists():
            self.store.index_directory(full=True)
        self.retriever = HybridRetriever(self.store)

    def _ok(self, req_id: Any, result: Any) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    def _err(self, req_id: Any, code: int, message: str) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}

    def _call_tool(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        if name == "rag_search":
            query = str(args.get("query") or "").strip()
            if not query:
                return {"isError": True, "content": [{"type": "text", "text": "Missing required parameter: query"}]}
            results = self.retriever.search(
                query=query,
                top_k=int(args.get("top_k", 5)),
                stage=int(args["stage"]) if args.get("stage") is not None else None,
                domain=str(args["domain"]) if args.get("domain") else None,
                tag=str(args["tag"]) if args.get("tag") else None,
                expand_section=bool(args.get("expand_section", False)),
                unique_docs=bool(args.get("unique_docs", False)),
                expand_chain=True,
            )
            payload = {
                "query": query,
                "count": len(results),
                "results": [dataclasses.asdict(r) for r in results],
            }
            return {
                "content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False, indent=2)}]
            }

        if name == "rag_chain":
            doc_ref = str(args.get("doc_ref") or "").strip()
            chain = self.retriever.get_logic_chain(doc_ref, max_depth=int(args.get("depth", 4)))
            if chain is None:
                return {"isError": True, "content": [{"type": "text", "text": f"Document not found: {doc_ref}"}]}
            return {
                "content": [{"type": "text", "text": json.dumps(chain, ensure_ascii=False, indent=2)}]
            }

        if name == "rag_read_doc":
            doc_ref = str(args.get("doc_ref") or "").strip()
            data = self.retriever.read_document(
                doc_ref,
                start_line=int(args["start_line"]) if args.get("start_line") is not None else None,
                end_line=int(args["end_line"]) if args.get("end_line") is not None else None,
                section=str(args["section"]) if args.get("section") else None,
            )
            if data is None:
                return {"isError": True, "content": [{"type": "text", "text": f"Document not found: {doc_ref}"}]}
            header = (
                f"# {data['document']['title']} ({data['document']['rel_path']}"
                f":L{data['start_line']}-L{data['end_line']}/{data['total_lines']})\n\n"
            )
            return {"content": [{"type": "text", "text": header + str(data["content"])}]}

        if name == "rag_list_docs":
            docs = self.store.list_documents(
                stage=int(args["stage"]) if args.get("stage") is not None else None,
                domain=str(args["domain"]) if args.get("domain") else None,
            )
            return {
                "content": [{"type": "text", "text": json.dumps(docs, ensure_ascii=False, indent=2)}]
            }

        if name == "rag_stats":
            return {
                "content": [{"type": "text", "text": json.dumps(self.store.get_stats(), ensure_ascii=False, indent=2)}]
            }

        if name == "rag_doctor":
            rep = run_doctor(self.store)
            return {
                "isError": not rep.ok,
                "content": [{"type": "text", "text": format_doctor_report(rep)}],
            }

        return {"isError": True, "content": [{"type": "text", "text": f"Unknown tool: {name}"}]}

    def handle_message(self, msg: dict[str, Any]) -> dict[str, Any] | None:
        """Process a single JSON-RPC 2.0 request or notification."""
        method = msg.get("method")
        req_id = msg.get("id")
        params = msg.get("params") or {}

        # Notifications have no id and expect no reply
        if req_id is None:
            return None

        if method == "initialize":
            return self._ok(
                req_id,
                {
                    "protocolVersion": MCP_PROTOCOL_VERSION,
                    "capabilities": {"tools": {}, "resources": {}},
                    "serverInfo": SERVER_INFO,
                },
            )
        if method == "ping":
            return self._ok(req_id, {})
        if method == "tools/list":
            return self._ok(req_id, {"tools": TOOL_DEFINITIONS})
        if method == "tools/call":
            tool_name = str(params.get("name") or "")
            tool_args = params.get("arguments") or {}
            if not isinstance(tool_args, dict):
                return self._err(req_id, -32602, "Tool arguments must be an object.")
            return self._ok(req_id, self._call_tool(tool_name, tool_args))
        if method == "resources/list":
            docs = self.store.list_documents()
            resources = [
                {
                    "uri": f"knowledge://{d['doc_id']}",
                    "name": d["title"],
                    "description": d["summary"] or d["rel_path"],
                    "mimeType": "text/markdown",
                }
                for d in docs
            ]
            return self._ok(req_id, {"resources": resources})
        if method == "resources/read":
            uri = str(params.get("uri") or "")
            if not uri.startswith("knowledge://"):
                return self._err(req_id, -32602, f"Unsupported resource URI: {uri}")
            doc_id = uri[len("knowledge://") :]
            data = self.retriever.read_document(doc_id)
            if data is None:
                return self._err(req_id, -32002, f"Resource not found: {uri}")
            return self._ok(
                req_id,
                {
                    "contents": [
                        {
                            "uri": uri,
                            "mimeType": "text/markdown",
                            "text": str(data["content"]),
                        }
                    ]
                },
            )

        return self._err(req_id, -32601, f"Method not found: {method}")

    def serve_stdio(
        self,
        in_stream: TextIO | None = None,
        out_stream: TextIO | None = None,
    ) -> int:
        """Run the stdio newline-delimited JSON-RPC loop until EOF."""
        reader = in_stream or sys.stdin
        writer = out_stream or sys.stdout
        for raw_line in reader:
            line = raw_line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError as exc:
                resp = self._err(None, -32700, f"Parse error: {exc}")
                writer.write(json.dumps(resp, ensure_ascii=False) + "\n")
                writer.flush()
                continue
            if not isinstance(msg, dict):
                resp = self._err(None, -32600, "Invalid Request: expected JSON object")
                writer.write(json.dumps(resp, ensure_ascii=False) + "\n")
                writer.flush()
                continue
            reply = self.handle_message(msg)
            if reply is not None:
                writer.write(json.dumps(reply, ensure_ascii=False) + "\n")
                writer.flush()
        return 0
