"""Unit & integration tests for tokenizer, SQLite incremental indexing, hybrid retrieval, and CLI."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from rag_tool.cli import main as cli_main
from rag_tool.config import RAGConfig
from rag_tool.retriever import HybridRetriever
from rag_tool.storage import SQLiteIndexStore
from rag_tool.tokenizer import (
    expand_query_ngrams,
    expand_query_terms,
    load_synonym_groups,
    tokenize_char_ngrams,
    tokenize_lexical,
)


class TestTokenizer(unittest.TestCase):
    def test_mixed_cjk_english_and_protected_acronyms(self) -> None:
        toks = tokenize_lexical("RoPE旋转位置编码与Bi-Encoder、BM25+、Logit Lens和Matrices")
        self.assertIn("rope", toks)
        self.assertIn("bi-encoder", toks)
        self.assertIn("encoder", toks)
        self.assertIn("bm25", toks)
        self.assertIn("lens", toks)  # Must NOT be singularized to "len"
        self.assertIn("matrix", toks)  # Irregular plural normalized
        self.assertIn("旋转", toks)
        self.assertIn("位置", toks)
        self.assertIn("编码", toks)

    def test_synonym_boundary_prevents_false_ascii_substring_matches(self) -> None:
        groups = [
            ["ai", "人工智能"],
            ["dp", "数据并行"],
            ["superposition", "叠加假说"],
        ]
        # "training" contains "ai" and "udp" contains "dp" — neither should falsely trigger!
        weighted, anchors = expand_query_terms("training udp protocol", groups)
        self.assertEqual(anchors, [])
        self.assertNotIn("人工", weighted)
        self.assertNotIn("数据", weighted)

        # Genuine match SHOULD trigger cross-lingual expansion at lower weight
        weighted2, anchors2 = expand_query_terms("superposition feature", groups, synonym_weight=0.3)
        self.assertEqual(anchors2, ["superposition"])
        self.assertIn("叠加", weighted2)
        self.assertAlmostEqual(weighted2["叠加"], 0.3)
        self.assertAlmostEqual(weighted2["superposition"], 1.0)

    def test_cjk_stop_phrases_do_not_leak_cross_boundary_ngrams(self) -> None:
        toks = tokenize_lexical("为什么训练大模型容易爆显存")
        self.assertNotIn("为什", toks)
        self.assertNotIn("么训", toks)
        self.assertNotIn("什么训", toks)
        self.assertNotIn("么训练", toks)
        self.assertIn("训练", toks)
        self.assertIn("显存", toks)

        # Ensure technical Chinese compounds containing 和/上/下/中/在/过 remain intact
        tech = tokenize_lexical("爱因斯坦求和 词频饱和度 上下文学习 潜在注意力 过度训练")
        self.assertIn("求和", tech)
        self.assertIn("饱和", tech)
        self.assertIn("上下文", tech)
        self.assertIn("潜在", tech)
        self.assertIn("过度", tech)

    def test_expand_query_ngrams_boundary_and_balanced_sibling_coverage(self) -> None:
        groups = [
            ["ai", "人工智能"],
            ["hallucination", "幻觉", "编造", "胡说八道"],
        ]
        # ASCII boundary safety: "training" must NOT trigger "ai" -> "人工"
        ng_safe = expand_query_ngrams("training udp", groups, synonym_weight=0.35)
        self.assertNotIn("人工", ng_safe)
        self.assertNotIn("智能", ng_safe)

        # Complete sibling coverage with L2-balanced sibling energy (no prefix mutilation)
        ng_bal = expand_query_ngrams("编造内容", groups, synonym_weight=0.35, max_per_group=12)
        self.assertIn("编造", ng_bal)
        self.assertAlmostEqual(ng_bal["编造"], 1.0)
        self.assertIn("幻觉", ng_bal)
        self.assertAlmostEqual(ng_bal["幻觉"], 0.35)
        # All n-grams of both "hallucination" and "胡说八道" must be present with equal L2 norm (= 0.35)
        for sib in ("hallucination", "胡说八道"):
            sib_ngs = list(dict.fromkeys(tokenize_char_ngrams(sib)))
            for ng in sib_ngs:
                self.assertIn(ng, ng_bal)
            l2_sq = sum(ng_bal[ng] ** 2 for ng in sib_ngs)
            self.assertAlmostEqual(l2_sq, 0.35 ** 2, places=6)

    def test_atomic_protocol_ip_snake_case_tokens_and_no_bare_digits(self) -> None:
        toks = tokenize_lexical("HTTP/3 与 0-RTT、TIME_WAIT、nf_conntrack、io_uring 及 1.1.1.1 / 100.64.0.0/10")
        self.assertIn("http/3", toks)
        self.assertNotIn("3", toks)
        self.assertNotIn("http", toks)
        self.assertIn("0-rtt", toks)
        self.assertIn("rtt", toks)
        self.assertNotIn("0", toks)
        self.assertIn("time_wait", toks)
        self.assertNotIn("time", toks)
        self.assertIn("nf_conntrack", toks)
        self.assertIn("io_uring", toks)
        self.assertNotIn("io", toks)
        self.assertIn("1.1.1.1", toks)
        self.assertIn("100.64.0.0/10", toks)

        # Attached dotted protocol versions ("TLS1.3", "TLS1.2", "OAuth2.0") must not emit dead "tls1"
        ver_toks = tokenize_lexical("TLS1.3 TLS1.2 OAuth2.0 X25519 IMDSv2 FIDO2")
        self.assertIn("tls1.3", ver_toks)
        self.assertIn("tls", ver_toks)
        self.assertIn("tls1.2", ver_toks)
        self.assertIn("oauth2.0", ver_toks)
        self.assertIn("oauth", ver_toks)
        self.assertNotIn("tls1", ver_toks)
        self.assertIn("x25519", ver_toks)
        self.assertIn("imdsv2", ver_toks)
        self.assertIn("fido2", ver_toks)

        # Dotted technical identifiers ("memory.high", "cpu.max", "torch.compile", "libssl.so")
        # preserve exact compound tokens alongside subparts, while bare decimals ("3.35") and "e.g" do not.
        dotted = tokenize_lexical("memory.high cpu.max torch.compile libssl.so pacs.008 3f+1 T+0 Apache-2.0 3.35 12.5 e.g.")
        self.assertIn("memory.high", dotted)
        self.assertIn("cpu.max", dotted)
        self.assertIn("torch.compile", dotted)
        self.assertIn("libssl.so", dotted)
        self.assertIn("pacs.008", dotted)
        self.assertIn("3f+1", dotted)
        self.assertIn("t+0", dotted)
        self.assertIn("apache-2.0", dotted)
        self.assertNotIn("3.35", dotted)
        self.assertNotIn("12.5", dotted)
        self.assertNotIn("e.g", dotted)

    def test_expand_query_terms_never_truncates_siblings_mid_phrase(self) -> None:
        groups = [
            ["mvcc", "多版本并发控制", "vacuum", "autovacuum", "表膨胀", "write skew", "写偏斜"],
        ]
        weighted, anchors = expand_query_terms("MVCC", groups, synonym_weight=0.35, max_per_group=12)
        self.assertEqual(anchors, ["mvcc"])
        # Even after a 7-char CJK phrase (11 tokens), later siblings stay completely intact
        for sib in ("表膨胀", "write skew", "写偏斜"):
            for tok in tokenize_lexical(sib):
                self.assertIn(tok, weighted)

    def test_real_synonyms_prevent_cross_stage_collisions(self) -> None:
        groups = load_synonym_groups()
        # Stage 3 "STRIDE 威胁建模" must NOT trigger Stage 1 tensor stride synonyms (einsum / 内存合并)
        w_stride, _ = expand_query_terms("STRIDE 威胁建模", groups)
        self.assertNotIn("einsum", w_stride)
        self.assertNotIn("合并", w_stride)
        # Stage 2 "TLS 终止" (with space!) MUST expand its own Stage 2 siblings and NOT Stage 3 PKI/OCSP
        w_tls_term, a_tls_term = expand_query_terms("TLS 终止", groups)
        self.assertEqual(a_tls_term, ["tls终止"])
        self.assertIn("sni", w_tls_term)
        self.assertIn("alpn", w_tls_term)
        self.assertIn("acme", w_tls_term)
        self.assertNotIn("ocsp", w_tls_term)
        self.assertNotIn("pki", w_tls_term)
        # Stage 3 "OAuth PKCE" must NOT expand into Stage 2 Supabase GoTrue synonyms
        w_oauth, _ = expand_query_terms("OAuth PKCE", groups)
        self.assertNotIn("gotrue", w_oauth)
        self.assertNotIn("supabase", w_oauth)
        # Stage 3 "SQL 注入" (with space!) MUST expand SQLi siblings, NOT pull Stage 2 poolers,
        # and ASCII boundary must prevent "NoSQL 注入" from matching "sql注入"
        w_sqli, a_sqli = expand_query_terms("SQL 注入 参数化查询", groups)
        self.assertIn("ssti", w_sqli)
        self.assertTrue(bool(a_sqli))
        self.assertNotIn("supavisor", w_sqli)
        self.assertNotIn("pgbouncer", w_sqli)
        w_nosql, a_nosql = expand_query_terms("NoSQL 注入", groups)
        self.assertEqual(a_nosql, [])
        self.assertNotIn("ssti", w_nosql)
        # Longest-match span dominance: "Zero Trust" must NOT trigger Stage 1 ZeRO/FSDP/MoE
        w_zt, a_zt = expand_query_terms("Zero Trust", groups)
        self.assertEqual(a_zt, ["zero trust"])
        self.assertIn("信任", w_zt)
        self.assertNotIn("fsdp", w_zt)
        self.assertNotIn("moe", w_zt)
        # Longest-match span dominance: "DNS 重绑定" and "DNS Rebinding" must trigger Stage 3 SSRF ONLY
        for rebind_q in ("DNS 重绑定", "DNS Rebinding"):
            w_reb, a_reb = expand_query_terms(rebind_q, groups)
            self.assertEqual(len(a_reb), 1)
            self.assertIn("ssrf", w_reb)
            self.assertIn("imdsv2", w_reb)
            self.assertNotIn("doh", w_reb)
            self.assertNotIn("dnssec", w_reb)
        # "alg: none" and "alg:none" must both activate JWT signature bypass synonyms
        for alg_q in ("alg: none", "alg:none"):
            w_alg, a_alg = expand_query_terms(alg_q, groups)
            self.assertEqual(len(a_alg), 1)
            self.assertIn("密钥", w_alg)
        # Stage 4 cross-stage boundary & longest-match span dominance guards
        w_vmp, a_vmp = expand_query_terms("虚拟内存分页", groups)
        self.assertEqual(a_vmp, ["虚拟内存分页"])
        self.assertIn("vllm", w_vmp)
        self.assertNotIn("tlb", w_vmp)
        self.assertNotIn("hugepage", w_vmp)
        w_vm, a_vm = expand_query_terms("虚拟内存", groups)
        self.assertEqual(a_vm, ["虚拟内存"])
        self.assertIn("tlb", w_vm)
        self.assertIn("hugepage", w_vm)
        self.assertNotIn("vllm", w_vm)
        w_oomk, a_oomk = expand_query_terms("OOM Killer", groups)
        self.assertEqual(a_oomk, ["oom killer"])
        self.assertIn("cgroup", w_oomk)
        self.assertNotIn("adamw", w_oomk)
        # Bare cross-domain "OOM" must NOT hijack OS/Container/Redis OOM queries into Stage 1 AdamW,
        # while scoped "显存 OOM" / "GPU OOM" cleanly bridges to Stage 1 training memory accounting.
        w_oom, a_oom = expand_query_terms("OOM", groups)
        self.assertEqual(a_oom, [])
        self.assertNotIn("adamw", w_oom)
        self.assertNotIn("cgroup", w_oom)
        for gpu_oom_q in ("显存 OOM", "GPU OOM"):
            w_goom, a_goom = expand_query_terms(gpu_oom_q, groups)
            self.assertEqual(len(a_goom), 1)
            self.assertIn("adamw", w_goom)
            self.assertNotIn("cgroup", w_goom)
        # Neutral "容器" must NOT bias Cgroups/OOM queries toward OverlayFS, and bare "共享内存"
        # must NOT inject GPU HBM/SRAM synonyms into OS IPC queries.
        w_cont, a_cont = expand_query_terms("容器", groups)
        self.assertEqual(a_cont, ["容器"])
        self.assertIn("container", w_cont)
        self.assertNotIn("overlayfs", w_cont)
        w_shm, a_shm = expand_query_terms("共享内存", groups)
        self.assertEqual(a_shm, [])
        self.assertNotIn("hbm", w_shm)
        w_gshm, a_gshm = expand_query_terms("GPU 共享内存", groups)
        self.assertEqual(a_gshm, ["gpu共享内存"])
        self.assertIn("hbm", w_gshm)
        w_lh, a_lh = expand_query_terms("Latency Hiding", groups)
        self.assertEqual(a_lh, ["latency hiding"])
        self.assertIn("延迟", w_lh)
        w_seccomp, a_seccomp = expand_query_terms("seccomp-bpf", groups)
        self.assertEqual(a_seccomp, ["seccomp-bpf"])
        self.assertIn("capability", w_seccomp)
        self.assertNotIn("cilium", w_seccomp)
        self.assertNotIn("xdp", w_seccomp)
        w_ebpf, a_ebpf = expand_query_terms("eBPF", groups)
        self.assertEqual(a_ebpf, ["ebpf"])
        self.assertIn("cilium", w_ebpf)
        self.assertIn("xdp", w_ebpf)
        self.assertNotIn("capability", w_ebpf)
        w_sysf, a_sysf = expand_query_terms("系统调用过滤", groups)
        self.assertEqual(a_sysf, ["系统调用过滤"])
        self.assertIn("seccomp", w_sysf)
        self.assertNotIn("kpti", w_sysf)
        w_sys, a_sys = expand_query_terms("系统调用", groups)
        self.assertEqual(a_sys, ["系统调用"])
        self.assertIn("kpti", w_sys)
        self.assertNotIn("seccomp", w_sys)
        w_csc, a_csc = expand_query_terms("缓存侧信道", groups)
        self.assertEqual(a_csc, ["缓存侧信道"])
        self.assertIn("kpti", w_csc)
        self.assertNotIn("argon2id", w_csc)
        w_tsc, a_tsc = expand_query_terms("时序侧信道", groups)
        self.assertEqual(a_tsc, ["时序侧信道"])
        self.assertIn("argon2id", w_tsc)
        self.assertNotIn("kpti", w_tsc)
        w_bc, a_bc = expand_query_terms("Bank Conflict", groups)
        self.assertEqual(a_bc, ["bank conflict"])
        self.assertIn("swizzling", w_bc)
        self.assertNotIn("einsum", w_bc)
        self.assertNotIn("合并", w_bc)
        w_mc, a_mc = expand_query_terms("Memory Coalescing", groups)
        self.assertEqual(a_mc, ["memory coalescing"])
        self.assertIn("合并", w_mc)
        self.assertNotIn("einsum", w_mc)
        w_rdma, a_rdma = expand_query_terms("GPUDirect RDMA", groups)
        self.assertEqual(a_rdma, ["gpudirect rdma"])
        self.assertIn("nvlink", w_rdma)
        self.assertNotIn("sendfile", w_rdma)
        w_dma, a_dma = expand_query_terms("DMA", groups)
        self.assertEqual(a_dma, ["dma"])
        self.assertIn("sendfile", w_dma)
        self.assertNotIn("nvlink", w_dma)
        # Stage 5 cross-stage boundary guards (semiconductor vs software supply chain, CUDA lock-in vs CUDA kernel, CFT vs BFT)
        w_semi, a_semi = expand_query_terms("半导体供应链", groups)
        self.assertEqual(a_semi, ["半导体供应链"])
        self.assertIn("tsv", w_semi)
        self.assertIn("chiplet", w_semi)
        self.assertNotIn("sbom", w_semi)
        self.assertNotIn("sigstore", w_semi)
        w_swsc, a_swsc = expand_query_terms("供应链安全", groups)
        self.assertEqual(a_swsc, ["供应链安全"])
        self.assertIn("sbom", w_swsc)
        self.assertNotIn("chiplet", w_swsc)
        w_swsc_en, a_swsc_en = expand_query_terms("software supply chain", groups)
        self.assertEqual(a_swsc_en, ["software supply chain"])
        self.assertIn("sigstore", w_swsc_en)
        self.assertNotIn("chiplet", w_swsc_en)
        # Bare cross-stage "supply chain" stays neutral so Sigstore does not bleed into chip-supply-chain links
        w_sc_bare, a_sc_bare = expand_query_terms("supply chain", groups)
        self.assertEqual(a_sc_bare, [])
        self.assertNotIn("sigstore", w_sc_bare)
        self.assertNotIn("chiplet", w_sc_bare)
        w_cuda_lock, a_cuda_lock = expand_query_terms("CUDA 锁定", groups)
        self.assertEqual(a_cuda_lock, ["cuda锁定"])
        self.assertIn("ptx", w_cuda_lock)
        self.assertIn("egress", w_cuda_lock)
        self.assertNotIn("triton", w_cuda_lock)
        w_cuda_k, a_cuda_k = expand_query_terms("CUDA Kernel", groups)
        self.assertEqual(a_cuda_k, ["cuda kernel"])
        self.assertIn("triton", w_cuda_k)
        self.assertNotIn("egress", w_cuda_k)
        w_hbm, a_hbm = expand_query_terms("HBM", groups)
        self.assertEqual(a_hbm, ["hbm"])
        self.assertIn("sram", w_hbm)
        self.assertNotIn("cowos", w_hbm)
        w_bft, a_bft = expand_query_terms("3f+1", groups)
        self.assertEqual(a_bft, ["3f+1"])
        self.assertIn("slashing", w_bft)
        self.assertNotIn("fencing", w_bft)
        w_cft, a_cft = expand_query_terms("Fencing Token", groups)
        self.assertEqual(a_cft, ["fencing token"])
        self.assertIn("raft", w_cft)
        self.assertNotIn("slashing", w_cft)
        # Exhaustive invariants: every group stays within max_synonyms_per_group (12)
        # and no individual member in synonyms.json may fire >1 synonym group
        for group in groups:
            self.assertLessEqual(
                len(group),
                12,
                f"Synonym group exceeds capacity cap (12): len={len(group)}, group={group!r}",
            )
            for member in group:
                _, anchors = expand_query_terms(member, groups)
                self.assertLessEqual(
                    len(anchors),
                    1,
                    f"Synonym member {member!r} triggered multiple groups: {anchors}",
                )


class TestIncrementalIndexingAndRetrieval(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.kb_dir = self.root / "kb"
        self.kb_dir.mkdir()
        self.db_path = self.root / "idx" / "test.db"

        (self.kb_dir / "doc_a.md").write_text(
            "---\n"
            "id: doc-a\n"
            "title: 低秩矩阵与 LoRA 微调\n"
            "stage: 1\n"
            "domain: ai-llm\n"
            "tags: [lora, svd, matrix]\n"
            "prerequisites: []\n"
            "related: [doc-b]\n"
            "summary: 讲解 SVD 有效秩与低秩微调原理。\n"
            "---\n\n"
            "## LoRA 数学本质\n\n"
            "微调增量矩阵的本征维度极低，因此可以用低秩分解 B*A 仅更新不到 1% 参数，旧标记 OLD_LORA_MARKER_991。\n",
            encoding="utf-8",
        )
        (self.kb_dir / "doc_b.md").write_text(
            "---\n"
            "id: doc-b\n"
            "title: 残差流与特征叠加假说\n"
            "stage: 1\n"
            "domain: ai-llm\n"
            "tags: [residual-stream, superposition, sae]\n"
            "prerequisites: [doc-a]\n"
            "related: [doc-a]\n"
            "summary: 讲解多层矩阵共享总线与高维近正交叠加。\n"
            "---\n\n"
            "## 叠加假说与多义神经元\n\n"
            "高维空间中存在指数级几乎正交向量，稀疏特征因此可以压缩叠加在更低维的残差流里。\n",
            encoding="utf-8",
        )
        (self.kb_dir / "template.md").write_text(
            "---\n"
            "id: tpl\n"
            "title: 模板文档\n"
            "index: false\n"
            "---\n\n"
            "## 模板\n\n不应被检索到 LoRA 残差流。\n",
            encoding="utf-8",
        )

        self.cfg = RAGConfig(knowledge_dir=self.kb_dir, db_path=self.db_path)
        self.store = SQLiteIndexStore(self.cfg)
        self.retriever = HybridRetriever(self.store)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_incremental_sync_add_modify_delete_and_non_index_toggle(self) -> None:
        st1 = self.store.index_directory()
        self.assertEqual(st1.added, 2)
        self.assertEqual(st1.skipped_non_index, 1)
        self.assertEqual(st1.total_docs, 2)

        # Second sync with no changes should skip everything
        st2 = self.store.index_directory()
        self.assertEqual(st2.added, 0)
        self.assertEqual(st2.updated, 0)
        self.assertEqual(st2.unchanged, 2)

        # Modify doc_a: replace unique keyword and confirm old keyword disappears
        (self.kb_dir / "doc_a.md").write_text(
            "---\n"
            "id: doc-a\n"
            "title: 低秩矩阵与 SwiGLU 门控\n"
            "stage: 1\n"
            "domain: ai-llm\n"
            "tags: [swiglu, matrix]\n"
            "prerequisites: []\n"
            "related: [doc-b]\n"
            "---\n\n"
            "## SwiGLU 双线性\n\n"
            "使用 Hadamard 逐元素门控乘积替代静态 ReLU，记号为 UNIQUE_SWIGLU_TOKEN。\n",
            encoding="utf-8",
        )
        st3 = self.store.index_directory()
        self.assertEqual(st3.updated, 1)
        self.assertEqual(st3.unchanged, 1)
        res_new = self.retriever.search("UNIQUE_SWIGLU_TOKEN")
        self.assertEqual(len(res_new), 1)
        self.assertEqual(res_new[0].doc_id, "doc-a")
        res_old = self.retriever.search("OLD_LORA_MARKER_991")
        self.assertEqual(res_old, [])

        # Add a Stage 2 document and verify stage filter
        (self.kb_dir / "doc_c.md").write_text(
            "---\n"
            "id: doc-c\n"
            "title: PostgreSQL WAL 与 Supabase RLS\n"
            "stage: 2\n"
            "domain: network-infra\n"
            "tags: [supabase, rls, wal]\n"
            "prerequisites: [doc-b]\n"
            "---\n\n"
            "## RLS 行级安全\n\n"
            "数据库内核根据 JWT Claims 过滤行级权限。\n",
            encoding="utf-8",
        )
        st4 = self.store.index_directory()
        self.assertEqual(st4.added, 1)
        self.assertEqual(st4.total_docs, 3)

        stage2_hits = self.retriever.search("JWT 权限 RLS", stage=2)
        self.assertEqual(len(stage2_hits), 1)
        self.assertEqual(stage2_hits[0].doc_id, "doc-c")
        self.assertEqual(self.retriever.search("JWT 权限 RLS", stage=1), [])

        # Delete doc_c and ensure purge
        (self.kb_dir / "doc_c.md").unlink()
        st5 = self.store.index_directory()
        self.assertEqual(st5.removed, 1)
        self.assertEqual(st5.total_docs, 2)
        self.assertEqual(self.retriever.search("JWT 权限 RLS"), [])

        # Toggle index: false on existing doc_b -> purged cleanly
        (self.kb_dir / "doc_b.md").write_text(
            "---\nid: doc-b\ntitle: Disabled\nindex: false\n---\n## Off\nDisabled.\n",
            encoding="utf-8",
        )
        st6 = self.store.index_directory()
        self.assertEqual(st6.removed, 1)
        self.assertEqual(st6.total_docs, 1)

    def test_duplicate_doc_id_raises_clear_error(self) -> None:
        (self.kb_dir / "dup.md").write_text(
            "---\nid: doc-a\ntitle: Duplicate\n---\n## Dup\nCollision.\n",
            encoding="utf-8",
        )
        with self.assertRaises(ValueError) as ctx:
            self.store.index_directory()
        self.assertIn("Duplicate document id 'doc-a'", str(ctx.exception))

    def test_incremental_sync_id_swap_disable_recreate_and_atomic_full_rollback(self) -> None:
        self.store.index_directory()

        # 1. Swap doc_ids between doc_a.md and doc_b.md — neither may be silently deleted!
        (self.kb_dir / "doc_a.md").write_text(
            "---\nid: doc-b\ntitle: Swapped B\n---\n## B\nSwapped into doc_a.md.\n",
            encoding="utf-8",
        )
        (self.kb_dir / "doc_b.md").write_text(
            "---\nid: doc-a\ntitle: Swapped A\n---\n## A\nSwapped into doc_b.md.\n",
            encoding="utf-8",
        )
        st_swap = self.store.index_directory()
        self.assertEqual(st_swap.total_docs, 2)
        by_id = {d["doc_id"]: d["rel_path"] for d in self.store.list_documents()}
        self.assertEqual(by_id, {"doc-b": "doc_a.md", "doc-a": "doc_b.md"})

        # 2. Disable z-sorted doc_b.md (currently doc-a) AND create a_new.md with doc-a
        (self.kb_dir / "doc_b.md").write_text(
            "---\nid: doc-a\ntitle: Disabled\nindex: false\n---\n## Off\nOff.\n",
            encoding="utf-8",
        )
        (self.kb_dir / "a_new.md").write_text(
            "---\nid: doc-a\ntitle: Recreated A\n---\n## New A\nFresh doc-a in a_new.md.\n",
            encoding="utf-8",
        )
        st_recreate = self.store.index_directory()
        self.assertEqual(st_recreate.total_docs, 2)
        by_id2 = {d["doc_id"]: d["rel_path"] for d in self.store.list_documents()}
        self.assertEqual(by_id2["doc-a"], "a_new.md")

        # 3. Failed index_directory(full=True) must roll back and preserve previous 2 valid docs
        (self.kb_dir / "collision.md").write_text(
            "---\nid: doc-a\ntitle: Collide\n---\n## C\nCollision.\n",
            encoding="utf-8",
        )
        with self.assertRaises(ValueError):
            self.store.index_directory(full=True)
        self.assertEqual(len(self.store.list_documents()), 2)

    def test_parent_heading_equal_to_title_does_not_pollute_unrelated_h2_chunks(self) -> None:
        (self.kb_dir / "multi.md").write_text(
            "---\n"
            "id: multi-sec\n"
            "title: 训练对齐与推理量化\n"
            "---\n\n"
            "# 训练对齐与推理量化\n\n"
            "## 1. 对齐方法\n\n"
            "本节只讲偏好优化与人类反馈。\n\n"
            "## 2. 量化硬件\n\n"
            "本节只讲整数压缩与离群通道。\n",
            encoding="utf-8",
        )
        self.store.index_directory(full=True)
        with self.store.connect() as conn:
            rows = conn.execute(
                """
                SELECT c.heading FROM chunks c
                JOIN lexical_postings lp ON c.chunk_id = lp.chunk_id
                WHERE c.doc_id = 'multi-sec' AND lp.term = '对齐'
                """
            ).fetchall()
        headings = [r["heading"] for r in rows]
        self.assertIn("1. 对齐方法", headings)
        self.assertNotIn("2. 量化硬件", headings)

    def test_logic_chain_windows_paths_multihop_mermaid_and_safe_ids(self) -> None:
        sub = self.kb_dir / "sub"
        sub.mkdir()
        # Use Mermaid reserved word 'end', colliding IDs 'a-b' vs 'a_b', and HTML tags in title
        (sub / "root.md").write_text(
            '---\nid: end\ntitle: "Root <BOS> #1"\nprerequisites: []\n---\n## R\nRoot body.\n',
            encoding="utf-8",
        )
        (sub / "mid1.md").write_text(
            "---\nid: a-b\ntitle: Mid One\nprerequisites: [end]\n---\n## M1\nMid 1.\n",
            encoding="utf-8",
        )
        (sub / "mid2.md").write_text(
            "---\nid: a_b\ntitle: Mid Two\nprerequisites: [a-b]\n---\n## M2\nMid 2.\n",
            encoding="utf-8",
        )
        self.store.index_directory(full=True)

        # Resolve with Windows backslashes and knowledge/ prefix
        ch_win = self.retriever.get_logic_chain(r"sub\mid2.md", max_depth=3)
        self.assertIsNotNone(ch_win)
        self.assertEqual(ch_win["document"]["doc_id"], "a_b")
        ch_pref = self.retriever.get_logic_chain("knowledge/sub/mid2.md", max_depth=3)
        self.assertIsNotNone(ch_pref)
        self.assertEqual(ch_pref["document"]["doc_id"], "a_b")

        mermaid = str(ch_win["mermaid"])
        # Multi-hop edge end -> a-b -> a_b must appear, with safe non-colliding IDs and escaped <BOS>
        self.assertIn("n_end[", mermaid)
        self.assertIn("n_a_b[", mermaid)
        self.assertIn("n_a_b_2[", mermaid)
        self.assertIn("n_end --> n_a_b", mermaid)
        self.assertIn("n_a_b --> n_a_b_2", mermaid)
        self.assertIn("&lt;BOS&gt;", mermaid)
        self.assertIn("&#35;1", mermaid)

    def test_cross_lingual_search_and_edge_queries(self) -> None:
        self.store.index_directory()

        # Pure English query finds Chinese superposition doc via synonym bridge
        en_hits = self.retriever.search("superposition residual stream")
        self.assertGreaterEqual(len(en_hits), 1)
        self.assertEqual(en_hits[0].doc_id, "doc-b")
        self.assertIsNotNone(en_hits[0].logic_chain)
        self.assertEqual(en_hits[0].logic_chain.prerequisites[0].doc_id, "doc-a")

        # Empty / whitespace / punctuation / unindexed term queries never crash
        self.assertEqual(self.retriever.search(""), [])
        self.assertEqual(self.retriever.search("   \t\n  "), [])
        self.assertEqual(self.retriever.search("???!!!。。。"), [])
        self.assertEqual(self.retriever.search("completely_nonexistent_xyzzy_token"), [])

        # Extremely long query (>1000 tokens/ngrams) tests SQLite parameter batching
        huge_query = " ".join(f"token{i} 测试词{i}" for i in range(450)) + " superposition"
        huge_hits = self.retriever.search(huge_query, top_k=2)
        self.assertGreaterEqual(len(huge_hits), 1)

    def test_synonym_fragment_guard_blocks_partial_leak_but_keeps_complete_bridge(self) -> None:
        # doc_sys contains generic "系统" (a severed fragment of "自治系统"), NOT "自治系统" or "BGP"
        (self.kb_dir / "doc_sys.md").write_text(
            "---\n"
            "id: doc-sys\n"
            "title: 推荐系统与排序\n"
            "stage: 1\n"
            "domain: ai-llm\n"
            "tags: [recsys]\n"
            "---\n\n"
            "## 系统架构\n\n"
            "现代推荐系统由召回和粗排组成。\n",
            encoding="utf-8",
        )
        # doc_bgp contains complete Chinese sibling "自治系统" without ASCII "BGP"
        (self.kb_dir / "doc_bgp.md").write_text(
            "---\n"
            "id: doc-bgp\n"
            "title: 公网互联拓扑\n"
            "stage: 2\n"
            "domain: network-infra\n"
            "tags: [routing]\n"
            "---\n\n"
            "## 自治系统互联\n\n"
            "全球自治系统通过商业对等互联交换路由通告。\n",
            encoding="utf-8",
        )
        # doc_en_noise mimics prefix n-grams ("sup"/"per") of "superposition" in Stage 2
        (self.kb_dir / "doc_en_noise.md").write_text(
            "---\n"
            "id: doc-en-noise\n"
            "title: Super performance\n"
            "stage: 2\n"
            "domain: network-infra\n"
            "tags: [misc]\n"
            "---\n\n"
            "## Super performance\n\n"
            "Super performance upper paper hyper.\n",
            encoding="utf-8",
        )
        # doc_buf contains "缓冲膨胀" (shares severed fragment "膨胀" with MVCC's "表膨胀")
        (self.kb_dir / "doc_buf.md").write_text(
            "---\n"
            "id: doc-buf\n"
            "title: 路由器深队列\n"
            "stage: 2\n"
            "domain: network-infra\n"
            "tags: [queue]\n"
            "---\n\n"
            "## 缓冲膨胀现象\n\n"
            "大缓存队列造成严重的缓冲膨胀问题。\n",
            encoding="utf-8",
        )
        # doc_skew contains later sibling "写偏斜" in MVCC group (previously truncated by token cap!)
        (self.kb_dir / "doc_skew.md").write_text(
            "---\n"
            "id: doc-skew\n"
            "title: 事务并发异常\n"
            "stage: 2\n"
            "domain: network-infra\n"
            "tags: [tx]\n"
            "---\n\n"
            "## 写偏斜案例\n\n"
            "两个并发事务修改不同行引发写偏斜。\n",
            encoding="utf-8",
        )
        self.store.index_directory(full=True)

        # Querying "BGP" inside stage=1 must NOT leak doc_sys via severed bigram "系统"
        self.assertEqual(self.retriever.search("BGP", stage=1), [])
        # Querying "BGP" across the corpus MUST bridge cleanly to doc_bgp via complete "自治系统"
        bgp_hits = self.retriever.search("BGP")
        self.assertEqual(len(bgp_hits), 1)
        self.assertEqual(bgp_hits[0].doc_id, "doc-bgp")
        self.assertGreater(bgp_hits[0].bm25_score, 0.0)

        # Channel 2 guard: "叠加假说" inside stage=2 must NOT leak doc_en_noise via "sup"/"per"
        self.assertEqual(self.retriever.search("叠加假说", stage=2), [])

        # Complete sibling bridging + Channel 2 guard: "MVCC" must hit doc_skew (BM25 > 0) and NOT doc_buf
        mvcc_hits = self.retriever.search("MVCC")
        self.assertEqual([h.doc_id for h in mvcc_hits], ["doc-skew"])
        self.assertGreater(mvcc_hits[0].bm25_score, 0.0)

        # Complete sibling bridging: "BBR" must hit doc_buf in BM25 (previously killed by mid-sibling cut)
        bbr_hits = self.retriever.search("BBR")
        self.assertEqual([h.doc_id for h in bbr_hits], ["doc-buf"])
        self.assertGreater(bbr_hits[0].bm25_score, 0.0)

    def test_small_corpus_common_term_still_scores_positive(self) -> None:
        # Both doc-a and doc-b contain "矩阵" -> df == N == 2; Lucene IDF must stay > 0
        self.store.index_directory()
        hits = self.retriever.search("矩阵")
        self.assertEqual(len(hits), 2)
        for h in hits:
            self.assertGreater(h.bm25_score, 0.0)
            self.assertGreater(h.rrf_score, 0.0)

    def test_partial_heading_substring_cannot_override_full_coverage_top_match(self) -> None:
        # doc_noise has "权重绑定" (accidentally contains "重绑定") in a short heading, ZERO "dns"
        (self.kb_dir / "doc_noise.md").write_text(
            "---\n"
            "id: doc-noise\n"
            "title: 矩阵权重绑定几何\n"
            "stage: 1\n"
            "domain: ai-llm\n"
            "tags: [matrix, weight-tying]\n"
            "---\n\n"
            "## 权重绑定原理\n\n"
            "输入嵌入矩阵与输出分类头共享权重绑定参数。\n",
            encoding="utf-8",
        )
        # doc_target covers BOTH "DNS" and "重绑定" in body (full coverage)
        (self.kb_dir / "doc_target.md").write_text(
            "---\n"
            "id: doc-target\n"
            "title: 云原生 SSRF 与元数据防线\n"
            "stage: 3\n"
            "domain: security-trust\n"
            "tags: [ssrf, imdsv2]\n"
            "---\n\n"
            "## 服务端请求伪造防线\n\n"
            "应用层黑名单会被 DNS 重绑定（DNS Rebinding）TOCTOU 竞态绕过，"
            "必须在 Custom Dialer 解析后直接校验目标 IP 并启用 IMDSv2。\n",
            encoding="utf-8",
        )
        self.store.index_directory(full=True)
        hits = self.retriever.search("DNS 重绑定", top_k=2)
        self.assertGreaterEqual(len(hits), 1)
        self.assertEqual(hits[0].doc_id, "doc-target")

    def test_smooth_cosine_ramp_prevents_hard_cliff_behind_short_chunks(self) -> None:
        # Rich substantive monograph chunk mentions GPU in title, tags, heading, and body,
        # while a short footer mentions GPU once with a tiny L2 n-gram norm (higher cosine).
        filler = " ".join(f"arch{i:03d}x spec{i:03d}y" for i in range(42))
        (self.kb_dir / "doc_gpu_rich.md").write_text(
            "---\n"
            "id: doc-gpu-rich\n"
            "title: GPU 微架构与显存物理\n"
            "stage: 4\n"
            "domain: systems-hardware\n"
            "tags: [gpu, simt, hbm]\n"
            "---\n\n"
            "## GPU 晶体管预算与并行吞吐\n\n"
            f"GPU 面向高吞吐并行计算，GPU 调度数十个线程束隐藏访存延迟。{filler}\n",
            encoding="utf-8",
        )
        (self.kb_dir / "doc_short_footer.md").write_text(
            "---\n"
            "id: doc-short-footer\n"
            "title: 全局索引\n"
            "stage: 5\n"
            "domain: society-finance\n"
            "tags: [index]\n"
            "---\n\n"
            "## 跨阶段连接\n\n"
            "参见第四阶段 GPU 物理连接文档与上游工艺。\n",
            encoding="utf-8",
        )
        # Choose a knee (0.10) right between doc-gpu-rich's cosine and doc-short-footer's cosine
        # to directly prove smooth ramp behavior right across min_cosine_score.
        cliff_cfg = RAGConfig(knowledge_dir=self.kb_dir, db_path=self.db_path, min_cosine_score=0.10)
        cliff_store = SQLiteIndexStore(cliff_cfg)
        cliff_store.index_directory(full=True)
        cliff_ret = HybridRetriever(cliff_store)
        hits = cliff_ret.search("GPU", top_k=2)
        self.assertEqual(len(hits), 2)
        self.assertEqual(hits[0].doc_id, "doc-gpu-rich")
        self.assertLess(hits[0].cosine_score, cliff_cfg.min_cosine_score)
        self.assertGreaterEqual(hits[1].cosine_score, cliff_cfg.min_cosine_score)

    def test_logic_chain_cycle_safety(self) -> None:
        # Create cyclic prerequisite doc-a <-> doc-b
        (self.kb_dir / "doc_a.md").write_text(
            "---\nid: doc-a\ntitle: Doc A\nprerequisites: [doc-b]\n---\n## A\nBody A.\n",
            encoding="utf-8",
        )
        self.store.index_directory(full=True)
        chain = self.retriever.get_logic_chain("doc-a", max_depth=5)
        self.assertIsNotNone(chain)
        up_ids = [item["doc_id"] for item in chain["upstream_prerequisites"]]
        self.assertEqual(up_ids, ["doc-b"])
        self.assertIn("flowchart LR", chain["mermaid"])

    def test_empty_corpus_handling(self) -> None:
        empty_dir = self.root / "empty_kb"
        empty_dir.mkdir()
        empty_db = self.root / "empty.db"
        store = SQLiteIndexStore(RAGConfig(knowledge_dir=empty_dir, db_path=empty_db))
        st = store.index_directory()
        self.assertEqual(st.total_docs, 0)
        self.assertEqual(st.total_chunks, 0)
        ret = HybridRetriever(store)
        self.assertEqual(ret.search("anything"), [])
        self.assertIsNone(ret.get_logic_chain("anything"))

    def test_cli_end_to_end_commands(self) -> None:
        base_args = ["--knowledge-dir", str(self.kb_dir), "--db", str(self.db_path)]

        # --no-auto-index fails cleanly before index exists
        err_buf = io.StringIO()
        with redirect_stderr(err_buf):
            rc_fail = cli_main(["query", "LoRA", "--no-auto-index", *base_args])
        self.assertEqual(rc_fail, 1)

        # Auto-index on query --format json keeps stdout valid JSON
        out_buf, err_buf = io.StringIO(), io.StringIO()
        with redirect_stdout(out_buf), redirect_stderr(err_buf):
            rc_q = cli_main(["query", "LoRA 低秩", "--format", "json", *base_args])
        self.assertEqual(rc_q, 0)
        parsed = json.loads(out_buf.getvalue())
        self.assertEqual(parsed["results"][0]["doc_id"], "doc-a")

        # export to file
        export_file = self.root / "bundle.md"
        out_buf = io.StringIO()
        with redirect_stdout(out_buf):
            rc_e = cli_main(["export", "叠加假说", "-o", str(export_file), *base_args])
        self.assertEqual(rc_e, 0)
        self.assertTrue(export_file.exists())
        self.assertIn("RAG 检索上下文包", export_file.read_text(encoding="utf-8"))

        # chain markdown & missing chain exit code 1
        out_buf = io.StringIO()
        with redirect_stdout(out_buf):
            rc_c = cli_main(["chain", "doc-b", "--format", "markdown", *base_args])
        self.assertEqual(rc_c, 0)
        self.assertIn("```mermaid", out_buf.getvalue())

        err_buf = io.StringIO()
        with redirect_stderr(err_buf):
            rc_c_miss = cli_main(["chain", "does-not-exist", *base_args])
        self.assertEqual(rc_c_miss, 1)

        # list & stats JSON
        out_buf = io.StringIO()
        with redirect_stdout(out_buf):
            rc_l = cli_main(["list", "--format", "json", *base_args])
        self.assertEqual(rc_l, 0)
        self.assertEqual(len(json.loads(out_buf.getvalue())), 2)

        out_buf = io.StringIO()
        with redirect_stdout(out_buf):
            rc_s = cli_main(["stats", "--format", "json", *base_args])
        self.assertEqual(rc_s, 0)
        self.assertEqual(json.loads(out_buf.getvalue())["total_docs"], 2)

        # export --unique-docs works cleanly
        out_buf = io.StringIO()
        with redirect_stdout(out_buf):
            rc_eu = cli_main(["export", "矩阵", "--unique-docs", *base_args])
        self.assertEqual(rc_eu, 0)
        self.assertIn("RAG 检索上下文包", out_buf.getvalue())

        # interactive --no-auto-index fails cleanly without creating DB
        missing_db = self.root / "never_created.db"
        err_buf = io.StringIO()
        with redirect_stderr(err_buf):
            rc_int = cli_main(
                ["interactive", "--no-auto-index", "--knowledge-dir", str(self.kb_dir), "--db", str(missing_db)]
            )
        self.assertEqual(rc_int, 1)
        self.assertFalse(missing_db.exists())

        # CLI index with duplicate doc_id returns exit code 1 with clean error (no exception leak)
        (self.kb_dir / "dup_cli.md").write_text(
            "---\nid: doc-a\ntitle: Dup CLI\n---\n## Dup\nDup.\n",
            encoding="utf-8",
        )
        err_buf = io.StringIO()
        with redirect_stderr(err_buf):
            rc_dup = cli_main(["index", *base_args])
        self.assertEqual(rc_dup, 1)
        self.assertIn("Duplicate document id", err_buf.getvalue())


if __name__ == "__main__":
    unittest.main()
