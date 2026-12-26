"""Unit tests for Markdown frontmatter parsing, fence safety, line numbers, and chunking."""

from __future__ import annotations

import unittest

from rag_tool.chunker import chunk_document
from rag_tool.config import RAGConfig
from rag_tool.parser import parse_markdown_text


class TestMarkdownParser(unittest.TestCase):
    def test_frontmatter_rich_types_and_bom_crlf(self) -> None:
        raw = (
            "\ufeff---\r\n"
            'id: demo-doc\r\n'
            'title: "Title: With Colon"\r\n'
            "stage: 2\r\n"
            "domain: network-infra\r\n"
            "index: false\r\n"
            "tags: [tcp, quic, 'nat: cgnat']\r\n"
            "prerequisites:\r\n"
            "  - atlas-00-radar\r\n"
            "  - ai-00-index\r\n"
            "summary: >\r\n"
            "  First line of summary\r\n"
            "  second line of summary\r\n"
            "---\r\n"
            "\r\n"
            "# Main Heading\r\n"
            "\r\n"
            "Body paragraph line.\r\n"
        )
        doc = parse_markdown_text(raw, "02-net/demo.md")
        self.assertEqual(doc.meta.doc_id, "demo-doc")
        self.assertEqual(doc.meta.title, "Title: With Colon")
        self.assertEqual(doc.meta.stage, 2)
        self.assertEqual(doc.meta.domain, "network-infra")
        self.assertFalse(doc.meta.index_enabled)
        self.assertEqual(doc.meta.tags, ["tcp", "quic", "nat: cgnat"])
        self.assertEqual(doc.meta.prerequisites, ["atlas-00-radar", "ai-00-index"])
        self.assertEqual(doc.meta.summary, "First line of summary second line of summary")
        self.assertEqual(len(doc.sections), 1)
        self.assertEqual(doc.sections[0].start_line, 16)
        self.assertEqual(doc.sections[0].end_line, 18)

    def test_missing_and_unclosed_frontmatter_fallbacks(self) -> None:
        plain = "# Fallback Title\n\nSome content without frontmatter.\n"
        doc1 = parse_markdown_text(plain, "notes/my_note.md")
        self.assertEqual(doc1.meta.title, "Fallback Title")
        self.assertEqual(doc1.meta.doc_id, "notes-my_note")
        self.assertTrue(doc1.meta.index_enabled)
        self.assertEqual(len(doc1.sections), 1)

        unclosed = "---\ntitle: broken\n# Still Body\n\nKeep this content.\n"
        doc2 = parse_markdown_text(unclosed, "notes/unclosed.md")
        self.assertTrue(any("Keep this content." in s.content for s in doc2.sections))

    def test_code_fences_do_not_split_headings_or_extract_links(self) -> None:
        md = (
            "---\n"
            "id: fence-test\n"
            "title: Fence Safety\n"
            "---\n"
            "\n"
            "## Real Section\n"
            "\n"
            "```python\n"
            "# This python comment is NOT a markdown heading\n"
            "## Neither is this\n"
            "# [not-a-link](fake.md)\n"
            "print('ok')\n"
            "```\n"
            "\n"
            "~~~bash\n"
            "# Tilde fence comment\n"
            "echo hi\n"
            "~~~\n"
            "\n"
            "````markdown\n"
            "```mermaid\n"
            "flowchart LR\n"
            "# Nested fence comment\n"
            "```\n"
            "````\n"
            "\n"
            "Real link [here](./target.md).\n"
        )
        doc = parse_markdown_text(md, "fence.md")
        self.assertEqual(len(doc.sections), 1)
        self.assertEqual(doc.sections[0].heading, "Real Section")
        self.assertIn("# This python comment is NOT a markdown heading", doc.sections[0].content)
        self.assertIn("# Tilde fence comment", doc.sections[0].content)
        self.assertEqual(doc.links, ["./target.md"])

    def test_mermaid_detection_and_accurate_line_numbers(self) -> None:
        md = (
            "# Doc\n"
            "\n"
            "## Intro\n"
            "Line 4 body.\n"
            "\n"
            "## Diagram\n"
            "```mermaid\n"
            "flowchart LR\n"
            "    A --> B\n"
            "```\n"
        )
        doc = parse_markdown_text(md, "diag.md")
        diag_sec = [s for s in doc.sections if s.heading == "Diagram"][0]
        self.assertTrue(diag_sec.has_mermaid)
        self.assertEqual(diag_sec.start_line, 6)
        self.assertEqual(diag_sec.end_line, 10)

    def test_empty_and_whitespace_document(self) -> None:
        doc = parse_markdown_text("   \n\n  ", "empty.md")
        self.assertEqual(doc.sections, [])
        chunks = chunk_document(doc)
        self.assertEqual(chunks, [])

    def test_inline_triple_backticks_indented_fence_and_inline_code_links(self) -> None:
        md = (
            "---\n"
            "id: commonmark-edge\n"
            "title: CommonMark Edge Cases\n"
            "---\n\n"
            "## Section One\n\n"
            "```inline``` is an inline code span, NOT a code fence.\n"
            "Literal example `[not-a-link](missing.md)` and ``[also-ignored](nope.md)``, "
            "plus real [valid](./valid.md).\n\n"
            "```text\n"
            "    ```\n"
            "## Still inside fence after 4-space indented backticks\n"
            "```\n\n"
            "## Section Two\n\n"
            "Real second section body.\n"
        )
        doc = parse_markdown_text(md, "edge.md")
        self.assertEqual([s.heading for s in doc.sections], ["Section One", "Section Two"])
        self.assertEqual(doc.links, ["./valid.md"])
        self.assertIn("## Still inside fence", doc.sections[0].content)

    def test_frontmatter_inline_comments_and_quoted_hashes(self) -> None:
        md = (
            "---\n"
            'id: fm-comments # trailing comment\n'
            'title: "C# & #1 Guide" # comment after quoted hash\n'
            "stage: 2 # numeric comment\n"
            "index: false # must stay disabled\n"
            "tags: [alpha, beta] # list comment\n"
            "prerequisites:\n"
            "  - doc-1 # item comment\n"
            "---\n\n"
            "## Body\n\nHello.\n"
        )
        doc = parse_markdown_text(md, "fm.md")
        self.assertEqual(doc.meta.doc_id, "fm-comments")
        self.assertEqual(doc.meta.title, "C# & #1 Guide")
        self.assertEqual(doc.meta.stage, 2)
        self.assertFalse(doc.meta.index_enabled)
        self.assertEqual(doc.meta.tags, ["alpha", "beta"])
        self.assertEqual(doc.meta.prerequisites, ["doc-1"])


class TestChunker(unittest.TestCase):
    def test_heading_only_shell_skipped_but_preserved_in_breadcrumb(self) -> None:
        md = (
            "---\n"
            "id: hier-doc\n"
            "title: Hierarchy\n"
            "---\n"
            "# Hierarchy\n"
            "## Parent Only Heading\n"
            "### Child Section\n"
            "Substantive child body paragraph about residual streams.\n"
        )
        doc = parse_markdown_text(md, "hier.md")
        chunks = chunk_document(doc)
        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0].heading, "Child Section")
        self.assertIn("Parent Only Heading", chunks[0].breadcrumb)
        self.assertIn("[文档: Hierarchy | 路径:", chunks[0].contextual_text)

    def test_oversized_section_splits_with_overlap_and_preserves_mermaid_atomically(self) -> None:
        para = "这是一段用于测试长章节自动重叠切分的中文技术说明，包含注意力机制与残差流原理。" * 6
        mermaid = "```mermaid\nflowchart LR\n    A[Start] --> B[End]\n```"
        md = (
            "---\n"
            "id: long-sec\n"
            "title: Long Section Test\n"
            "---\n"
            "## Deep Dive\n\n"
            f"{para}\n\n"
            f"{mermaid}\n\n"
            f"{para}\n\n"
            f"{para}\n"
        )
        cfg = RAGConfig(max_chunk_chars=380, chunk_overlap_chars=80)
        doc = parse_markdown_text(md, "long.md")
        chunks = chunk_document(doc, cfg)
        self.assertGreaterEqual(len(chunks), 3)

        # Mermaid block must never be split across two chunks
        mermaid_chunks = [c for c in chunks if "```mermaid" in c.content]
        self.assertGreaterEqual(len(mermaid_chunks), 1)
        for mc in mermaid_chunks:
            self.assertIn("A[Start] --> B[End]", mc.content)
            self.assertEqual(mc.content.count("```"), 2)

        # Linked prev/next pointers must form a valid chain
        self.assertIsNone(chunks[0].prev_chunk_id)
        for i in range(len(chunks) - 1):
            self.assertEqual(chunks[i].next_chunk_id, chunks[i + 1].chunk_id)
            self.assertEqual(chunks[i + 1].prev_chunk_id, chunks[i].chunk_id)
        self.assertIsNone(chunks[-1].next_chunk_id)

    def test_single_giant_paragraph_fallback_split(self) -> None:
        giant = "第一句讨论高阶矩阵与奇异值分解。" * 80
        md = f"---\nid: giant\ntitle: Giant\n---\n## Wall\n\n{giant}\n"
        cfg = RAGConfig(max_chunk_chars=300, chunk_overlap_chars=60)
        doc = parse_markdown_text(md, "giant.md")
        chunks = chunk_document(doc, cfg)
        self.assertGreater(len(chunks), 3)
        for c in chunks:
            self.assertLessEqual(len(c.content), 420)

    def test_oversized_sentences_and_unpunctuated_text_stay_bounded_with_accurate_lines(self) -> None:
        # Case 1: Sentences longer than overlap_chars must NOT double chunk sizes
        s1 = "甲" * 250 + "。"
        s2 = "乙" * 250 + "。"
        s3 = "丙" * 250 + "。"
        md1 = f"---\nid: s-long\ntitle: Long Sentences\n---\n## S\n\n{s1}{s2}{s3}\n"
        cfg = RAGConfig(max_chunk_chars=300, chunk_overlap_chars=60)
        chunks1 = chunk_document(parse_markdown_text(md1, "s1.md"), cfg)
        self.assertEqual(len(chunks1), 3)
        for c in chunks1:
            self.assertLessEqual(len(c.content), 320)

        # Case 2: Short sentence + giant unpunctuated span splits cleanly without tiny stub
        md2 = "---\nid: s-nopunct\ntitle: No Punct\n---\n## S\n\n短句一。" + ("超长无标点段落" * 100) + "\n"
        chunks2 = chunk_document(parse_markdown_text(md2, "s2.md"), cfg)
        self.assertGreaterEqual(len(chunks2), 3)
        for c in chunks2:
            self.assertGreaterEqual(len(c.content), 40)
            self.assertLessEqual(len(c.content), 320)

        # Case 3: Multi-line oversized bullet list tracks advancing start_line/end_line
        bullets = "\n".join(f"- 第 {i:02d} 条关于残差流与高维几何的详细要点说明。" for i in range(1, 25))
        md3 = f"---\nid: s-list\ntitle: Bullet List\n---\n## Bullets\n\n{bullets}\n"
        chunks3 = chunk_document(parse_markdown_text(md3, "s3.md"), cfg)
        self.assertGreaterEqual(len(chunks3), 3)
        self.assertLess(chunks3[0].start_line, chunks3[-1].start_line)
        self.assertLess(chunks3[0].end_line, chunks3[-1].end_line)

        # Case 4: Dots inside IP CIDRs / version numbers / domains must never be treated as sentence breaks
        ip_list = "\n".join(
            f"- 第 {i:02d} 条规则拦截 `192.168.0.0/16`、`169.254.169.254` 与 TLS 1.3 域名 `api.example.com` 的异常出站请求"
            for i in range(1, 15)
        )
        md4 = f"---\nid: s-ips\ntitle: IP CIDR List\n---\n## Rules\n\n{ip_list}\n"
        chunks4 = chunk_document(parse_markdown_text(md4, "s4.md"), cfg)
        self.assertGreaterEqual(len(chunks4), 3)
        for c in chunks4:
            self.assertNotIn("0.0/16`", c.content[:12])
            for line in c.content.splitlines():
                if "192.168" in line:
                    self.assertIn("192.168.0.0/16", line)
                if "169.254" in line:
                    self.assertIn("169.254.169.254", line)

        # Case 5: Oversized Markdown ordered lists must never split after "1. "/"10. " leaving orphan markers
        ordered_list = "\n".join(
            f"{i}. 这是第 {i} 条关于零信任纵深防御与密码学工程的长规则条目说明内容。" * 2
            for i in range(1, 16)
        )
        md5 = f"---\nid: s-ordered\ntitle: Ordered List\n---\n## Steps\n\n{ordered_list}\n"
        chunks5 = chunk_document(parse_markdown_text(md5, "s5.md"), cfg)
        self.assertGreaterEqual(len(chunks5), 4)
        for c in chunks5:
            last_line = c.content.rstrip().splitlines()[-1].strip()
            self.assertFalse(
                last_line.endswith(".") and last_line[:-1].isdigit(),
                f"Orphaned ordered-list marker at end of chunk: {c.content!r}",
            )

    def test_no_orphan_heading_or_trailing_hr_chunks(self) -> None:
        big_tbl = "\n".join(f"| col{i} | val{i} detailed explanation about attention |" for i in range(30))
        md = (
            "---\n"
            "id: hr-heading\n"
            "title: HR & Heading Test\n"
            "---\n\n"
            "## 2. Big Table\n\n"
            f"{big_tbl}\n\n"
            "---\n"
        )
        cfg = RAGConfig(max_chunk_chars=400, chunk_overlap_chars=80)
        chunks = chunk_document(parse_markdown_text(md, "hr.md"), cfg)
        self.assertEqual(len(chunks), 1)
        self.assertIn("## 2. Big Table", chunks[0].content)
        self.assertIn("| col0 |", chunks[0].content)
        self.assertFalse(chunks[0].content.rstrip().endswith("---"))


if __name__ == "__main__":
    unittest.main()
