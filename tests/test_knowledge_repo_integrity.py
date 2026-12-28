"""Integrity & end-to-end retrieval verification tests against the real knowledge/ repo."""

from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path

from rag_tool.config import DEFAULT_KNOWLEDGE_DIR, RAGConfig, REPO_ROOT
from rag_tool.parser import is_closing_fence, match_opening_fence, parse_markdown_file, parse_markdown_text
from rag_tool.retriever import HybridRetriever
from rag_tool.storage import SQLiteIndexStore


def _assert_balanced_fences_and_safe_mermaid(path: Path) -> None:
    lines = path.read_text(encoding="utf-8").replace("\r\n", "\n").split("\n")
    in_fence = False
    fence_char = ""
    fence_len = 0
    fence_is_mermaid = False
    opened_at = 0
    unquoted_node_re = re.compile(r"\b[A-Za-z0-9_]+\[([^\"\]\[]+)\]")
    raw_html_tag_re = re.compile(r"<(?!/?br\s*/?>)[a-zA-Z][^>]*>")
    subgraph_depth = 0
    for idx, line in enumerate(lines, start=1):
        if in_fence:
            if is_closing_fence(line, fence_char, fence_len):
                if fence_is_mermaid and subgraph_depth != 0:
                    raise AssertionError(
                        f"Unbalanced Mermaid subgraph/end (depth={subgraph_depth}) in {path} opened at line {opened_at}"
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
                        raise AssertionError(f"Unexpected Mermaid 'end' at {path}:{idx}")
                if stripped.count('"') % 2 != 0:
                    raise AssertionError(f"Unbalanced quotes in Mermaid line at {path}:{idx}: {stripped}")
                if raw_html_tag_re.search(stripped):
                    raise AssertionError(f"Unsafe raw HTML tag in Mermaid label at {path}:{idx}: {stripped}")
                cleaned_br = re.sub(r"</?br\s*/?>", "", stripped, flags=re.IGNORECASE)
                if "<" in cleaned_br:
                    raise AssertionError(f"Raw '<' character in Mermaid line at {path}:{idx}: {stripped}")
                unquoted_part = re.sub(r'"[^"]*"', '""', stripped)
                if " & " in unquoted_part:
                    raise AssertionError(
                        f"Mermaid v10-only '&' multi-edge syntax (use explicit edges) at {path}:{idx}: {stripped}"
                    )
                for m in unquoted_node_re.finditer(line):
                    label = m.group(1)
                    if any(ch in label for ch in ("/", "+", ":", "(", ")")):
                        raise AssertionError(
                            f"Unquoted Mermaid node label with special chars at {path}:{idx}: {line.strip()}"
                        )
            continue
        opened = match_opening_fence(line)
        if opened is not None:
            fence_char, fence_len, fence_info = opened
            in_fence = True
            fence_is_mermaid = fence_info.lower().startswith("mermaid")
            opened_at = idx
            subgraph_depth = 0
    if in_fence:
        raise AssertionError(f"Unclosed code/Mermaid fence in {path} opened at line {opened_at}")


class TestRealKnowledgeRepoIntegrity(unittest.TestCase):
    def test_frontmatter_metadata_unique_ids_and_valid_graph_refs(self) -> None:
        md_files = sorted(DEFAULT_KNOWLEDGE_DIR.rglob("*.md"))
        self.assertGreaterEqual(
            len(md_files),
            86,
            "Expected 3 atlas docs + template + 9 domain indexes + 12 foundations + 61 deep monographs",
        )

        parsed_docs = [parse_markdown_file(p, DEFAULT_KNOWLEDGE_DIR) for p in md_files]
        indexed_docs = [d for d in parsed_docs if d.meta.index_enabled]
        non_indexed_docs = [d for d in parsed_docs if not d.meta.index_enabled]

        # TEMPLATE.md must stay non-indexed
        self.assertTrue(
            any(d.meta.rel_path.endswith("TEMPLATE.md") for d in non_indexed_docs),
            "knowledge/TEMPLATE.md should have index: false",
        )

        id_map = {}
        for doc in indexed_docs:
            m = doc.meta
            self.assertNotIn(m.doc_id, id_map, f"Duplicate doc_id: {m.doc_id}")
            id_map[m.doc_id] = doc
            self.assertTrue(m.title, f"Missing title in {m.rel_path}")
            self.assertGreaterEqual(m.stage, 1, f"Expected stage >= 1 in {m.rel_path}")
            self.assertTrue(m.domain, f"Missing domain in {m.rel_path}")
            self.assertTrue(m.tags, f"Missing tags in {m.rel_path}")
            self.assertTrue(m.summary, f"Missing summary in {m.rel_path}")
            self.assertGreater(len(doc.sections), 0, f"No sections in {m.rel_path}")

        # Verify all prerequisites & related IDs resolve to existing indexed documents
        for doc in indexed_docs:
            for ref in doc.meta.prerequisites + doc.meta.related:
                self.assertIn(
                    ref,
                    id_map,
                    f"Broken graph reference '{ref}' in {doc.meta.rel_path}",
                )

    def test_all_relative_markdown_links_and_code_fences_valid(self) -> None:
        all_md = [REPO_ROOT / "README.md", *sorted(DEFAULT_KNOWLEDGE_DIR.rglob("*.md"))]
        for path in all_md:
            _assert_balanced_fences_and_safe_mermaid(path)
            rel = path.relative_to(REPO_ROOT).as_posix()
            parsed = parse_markdown_text(path.read_text(encoding="utf-8"), rel)
            for link in parsed.links:
                if link.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                target_part = link.split("#", 1)[0]
                if not target_part:
                    continue
                resolved = (path.parent / target_part).resolve()
                self.assertTrue(
                    resolved.exists(),
                    f"Broken relative link '{link}' in {rel} (resolved: {resolved})",
                )

    def test_end_to_end_bilingual_retrieval_on_real_knowledge_base(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "real_test.db"
            cfg = RAGConfig(knowledge_dir=DEFAULT_KNOWLEDGE_DIR, db_path=db_path)
            store = SQLiteIndexStore(cfg)
            stats = store.index_directory(full=True)

            self.assertEqual(stats.total_docs, 85)
            self.assertEqual(stats.skipped_non_index, 1)
            self.assertGreaterEqual(stats.total_chunks, 900)

            # Verify zero garbage/HR/orphan-heading chunks and accurate file line numbers
            with store.connect() as conn:
                rows = conn.execute(
                    """
                    SELECT c.chunk_id, d.rel_path, c.start_line, c.end_line, c.content
                    FROM chunks c JOIN documents d ON c.doc_id = d.doc_id
                    """
                ).fetchall()
            for r in rows:
                content = r["content"].strip()
                self.assertGreaterEqual(
                    len(content), 40, f"Unexpected tiny/garbage chunk {r['chunk_id']}: {content!r}"
                )
                self.assertNotEqual(content, "---", f"HR-only chunk {r['chunk_id']}")
                flines = (DEFAULT_KNOWLEDGE_DIR / r["rel_path"]).read_text(encoding="utf-8").replace("\r\n", "\n").split("\n")
                self.assertGreaterEqual(r["start_line"], 1)
                self.assertLessEqual(r["end_line"], len(flines))
                self.assertEqual(content.splitlines()[0].strip(), flines[r["start_line"] - 1].strip())

            retriever = HybridRetriever(store)

            # High-precision Top-1 bilingual retrieval checks across all Stage 1 monographs
            cases = [
                ("为什么 LoRA 低秩微调只改很少参数就有效", "ai-01-higher-matrices"),
                ("SwiGLU 门控双线性 为什么淘汰 ReLU MLP", "ai-01-higher-matrices"),
                ("高维空间里为什么不容易掉进局部极小值", "ai-01-higher-matrices"),
                ("多层矩阵 残差流 叠加假说 归纳头", "ai-02-multilayer-geometry"),
                ("superposition polysemanticity sparse autoencoder", "ai-02-multilayer-geometry"),
                ("FlashAttention 为什么更快 SRAM HBM 显存墙", "ai-03-attention-long-context"),
                ("DeepSeek MLA 矩阵吸收 RoPE 外推 YaRN", "ai-03-attention-long-context"),
                ("为什么前几个词会吸走大部分注意力", "ai-03-attention-long-context"),
                ("Roofline Prefill Decode 显存带宽 PagedAttention 投机采样", "ai-04-training-inference"),
                ("BF16 指数位 AdamW 显存账本 Grokking 顿悟 GRPO", "ai-04-training-inference"),
                ("为什么单人跑大模型吐字那么慢", "ai-04-training-inference"),
                ("BM25 RRF HNSW 朴素RAG 为什么翻车 幻觉控制", "ai-05-modern-rag"),
                ("hybrid search reciprocal rank fusion hallucination triad", "ai-05-modern-rag"),
                ("为什么模型回答总是编造不存在的内容", "ai-05-modern-rag"),
                # High-precision Top-1 bilingual & colloquial retrieval checks across all Stage 2 monographs
                ("为什么千兆宽带连海外服务器还是很慢", "net-01-tcp-udp-congestion-quic"),
                ("Bufferbloat CUBIC BBR 拥塞控制 带宽时延积", "net-01-tcp-udp-congestion-quic"),
                ("HTTP/2 队头阻塞 为什么 QUIC HTTP/3 要基于 UDP", "net-01-tcp-udp-congestion-quic"),
                ("congestion control", "net-01-tcp-udp-congestion-quic"),
                ("congestion control bufferbloat bandwidth delay product", "net-01-tcp-udp-congestion-quic"),
                ("为什么开网页慢但是下载速度很快", "net-01-tcp-udp-congestion-quic"),
                ("QUIC connection migration 0-RTT replay attack", "net-01-tcp-udp-congestion-quic"),
                ("BGP", "net-02-bgp-dns-nat-traversal"),
                ("为什么上海连东京 VPS 绕道美国 BGP Anycast RPKI", "net-02-bgp-dns-nat-traversal"),
                ("EDNS Client Subnet DoH DoT DNSSEC 区别", "net-02-bgp-dns-nat-traversal"),
                ("CGNAT STUN WireGuard 打洞", "net-02-bgp-dns-nat-traversal"),
                ("为什么两台设备不能 P2P 直连", "net-02-bgp-dns-nat-traversal"),
                ("symmetric nat hole punching stun turn ice", "net-02-bgp-dns-nat-traversal"),
                ("WireGuard Cryptokey Routing Tailscale DERP 中继", "net-02-bgp-dns-nat-traversal"),
                ("为什么开启 UFW 防火墙 Docker 还是把端口暴露到公网", "net-03-vps-netstack-reverse-proxy"),
                ("nf_conntrack table full 丢包 SYN Queue Accept Queue somaxconn", "net-03-vps-netstack-reverse-proxy"),
                ("TIME_WAIT 端口耗尽 Cannot assign requested address Keep-Alive", "net-03-vps-netstack-reverse-proxy"),
                ("为什么大模型打字机流式输出上 Nginx 后卡住整段蹦出来", "net-03-vps-netstack-reverse-proxy"),
                ("VPS TLS 终止 SNI ALPN ECH", "net-03-vps-netstack-reverse-proxy"),
                ("TLS 终止", "net-03-vps-netstack-reverse-proxy"),
                ("nginx reverse proxy sni alpn tls termination", "net-03-vps-netstack-reverse-proxy"),
                ("Supabase GoTrue JWT Claims", "net-04-postgres-supabase-internals"),
                ("JWT RLS 权限隔离", "net-04-postgres-supabase-internals"),
                ("B+Tree vs LSM-Tree 写放大 PostgreSQL 堆表 HOT 优化", "net-04-postgres-supabase-internals"),
                ("PostgreSQL MVCC 写偏斜 Write Skew Vacuum 表膨胀 XID 回卷", "net-04-postgres-supabase-internals"),
                ("Supabase RLS PostgreSQL WAL", "net-04-postgres-supabase-internals"),
                ("为什么 Supabase 前端查表返回空数组却不报错", "net-04-postgres-supabase-internals"),
                ("为什么数据库硬盘每天被日志写满宕机", "net-04-postgres-supabase-internals"),
                ("Supavisor PgBouncer Transaction Pooling prepared statement 报错", "net-04-postgres-supabase-internals"),
                ("supabase row level security postgrest transaction pooling", "net-04-postgres-supabase-internals"),
                ("pgvector RLS multi-tenant RAG isolation", "net-04-postgres-supabase-internals"),
                # High-precision Top-1 bilingual & colloquial retrieval checks across all Stage 3 monographs
                ("为什么内网即安全是致命幻觉 城堡护城河 零信任", "sec-01-trust-boundary-zero-trust"),
                ("STRIDE 威胁建模 攻击面 信任边界", "sec-01-trust-boundary-zero-trust"),
                ("zero trust pdp pep beyondcorp spiffe blast radius fail-closed", "sec-01-trust-boundary-zero-trust"),
                ("为什么权限中心超时不能降级放行", "sec-01-trust-boundary-zero-trust"),
                ("TLS", "sec-02-applied-crypto-pki-tls"),
                ("TLS1.3", "sec-02-applied-crypto-pki-tls"),
                ("TLS1.2", "sec-02-applied-crypto-pki-tls"),
                ("HNDL", "sec-08-memory-safety-pqc-migration"),
                ("OCSP Stapling", "sec-02-applied-crypto-pki-tls"),
                ("CAA", "sec-02-applied-crypto-pki-tls"),
                ("CRLite", "sec-02-applied-crypto-pki-tls"),
                ("XChaCha20-Poly1305", "sec-02-applied-crypto-pki-tls"),
                ("AES-GCM-SIV", "sec-02-applied-crypto-pki-tls"),
                ("为什么 AES-GCM Nonce 绝对不能复用", "sec-02-applied-crypto-pki-tls"),
                ("AEAD ChaCha20-Poly1305 Padding Oracle Forbidden Attack", "sec-02-applied-crypto-pki-tls"),
                ("为什么 TLS 1.3 砍掉静态 RSA 密钥交换 ECDH X25519 PFS", "sec-02-applied-crypto-pki-tls"),
                ("PKI CA 证书透明度 CT OCSP Soft-Fail 吊销缺陷 mTLS", "sec-02-applied-crypto-pki-tls"),
                ("为什么不能用 SHA-256 存用户密码 Argon2id HKDF 时序侧信道", "sec-02-applied-crypto-pki-tls"),
                ("为什么证书吊销了浏览器还是照常信任", "sec-02-applied-crypto-pki-tls"),
                ("为什么普通等号比对签名会泄露密钥", "sec-02-applied-crypto-pki-tls"),
                ("constant-time hmac timing side-channel aead nonce reuse", "sec-02-applied-crypto-pki-tls"),
                ("JWT", "sec-03-auth-oauth-jwt-passkeys"),
                ("OAuth2.0", "sec-03-auth-oauth-jwt-passkeys"),
                ("alg: none", "sec-03-auth-oauth-jwt-passkeys"),
                ("Login CSRF state", "sec-03-auth-oauth-jwt-passkeys"),
                ("BFF", "sec-03-auth-oauth-jwt-passkeys"),
                ("app_metadata user_metadata", "sec-03-auth-oauth-jwt-passkeys"),
                ("New Enemy Problem", "sec-03-auth-oauth-jwt-passkeys"),
                ("Zookie", "sec-03-auth-oauth-jwt-passkeys"),
                ("OAuth 2.0 为什么不是认证协议 OIDC PKCE 混淆代理人", "sec-03-auth-oauth-jwt-passkeys"),
                ("JWT alg none RS256 HS256 密钥混淆 Refresh Token Rotation", "sec-03-auth-oauth-jwt-passkeys"),
                ("为什么员工离职后 JWT 依然能调接口 不可撤回", "sec-03-auth-oauth-jwt-passkeys"),
                ("为什么短信验证码和 TOTP 挡不住实时钓鱼 WebAuthn Passkeys", "sec-03-auth-oauth-jwt-passkeys"),
                ("RBAC ABAC ReBAC Google Zanzibar 角色爆炸 Zookie", "sec-03-auth-oauth-jwt-passkeys"),
                ("oauth oidc pkce jwt key confusion webauthn passkeys rebac", "sec-03-auth-oauth-jwt-passkeys"),
                ("为什么 SQL 注入 命令注入 SSTI 和提示词注入本质相同", "sec-04-system-vulns-and-defense"),
                ("SQL 注入", "sec-04-system-vulns-and-defense"),
                ("DNS 重绑定", "sec-04-system-vulns-and-defense"),
                ("为什么正则黑名单防不住 DNS 重绑定", "sec-04-system-vulns-and-defense"),
                ("Trusted Types", "sec-04-system-vulns-and-defense"),
                ("Rekor", "sec-04-system-vulns-and-defense"),
                ("RAG Agent 间接提示词注入 Indirect Prompt Injection 为什么仅靠 System Prompt 防不住", "sec-04-system-vulns-and-defense"),
                ("SSRF 云元数据 IMDS 凭证泄露", "sec-04-system-vulns-and-defense"),
                ("为什么正则黑名单防不住 SSRF DNS 重绑定 IMDSv2", "sec-04-system-vulns-and-defense"),
                ("IDOR BOLA 对象级越权 为什么换成 UUID 不能根治", "sec-04-system-vulns-and-defense"),
                ("SOP CORS CSRF SameSite Lax 盲区 XSS Strict CSP", "sec-04-system-vulns-and-defense"),
                ("为什么前端加了跨域头结果数据反而被黑客网站读走了", "sec-04-system-vulns-and-defense"),
                ("软件供应链安全 依赖混淆 SBOM SLSA Sigstore WORM 防篡改日志", "sec-04-system-vulns-and-defense"),
                ("indirect prompt injection ssrf imdsv2 idor bola cors samesite csp sbom", "sec-04-system-vulns-and-defense"),
                ("tensor stride einsum 内存步长", "ai-01-higher-matrices"),
                ("张量步长", "ai-01-higher-matrices"),
                # High-precision Top-1 bilingual & colloquial retrieval checks across all Stage 4 monographs
                ("虚拟内存 多级页表 TLB HugePages", "sys-01-os-vm-and-high-perf-io"),
                ("虚拟内存", "sys-01-os-vm-and-high-perf-io"),
                ("页表", "sys-01-os-vm-and-high-perf-io"),
                ("HugePages", "sys-01-os-vm-and-high-perf-io"),
                ("为什么数据库要关闭透明大页 THP", "sys-01-os-vm-and-high-perf-io"),
                ("为什么 Redis bgsave 快照时内存瞬间暴涨 OOM", "sys-01-os-vm-and-high-perf-io"),
                ("写时复制 CoW 缺页中断 Page Fault", "sys-01-os-vm-and-high-perf-io"),
                ("系统调用 用户态 内核态切换 KPTI Meltdown", "sys-01-os-vm-and-high-perf-io"),
                ("为什么一连接一线程会在高并发 C10K 崩盘 上下文切换缓存污染", "sys-01-os-vm-and-high-perf-io"),
                ("epoll", "sys-01-os-vm-and-high-perf-io"),
                ("epoll 水平触发 LT 边缘触发 ET EAGAIN", "sys-01-os-vm-and-high-perf-io"),
                ("为什么 epoll 不能异步读本地磁盘文件", "sys-01-os-vm-and-high-perf-io"),
                ("io_uring", "sys-01-os-vm-and-high-perf-io"),
                ("io_uring 共享环形队列 SQ CQ SQPOLL 异步 IO", "sys-01-os-vm-and-high-perf-io"),
                ("Page Cache 脏页回写 vm.dirty_ratio fsync 尾延迟抖动", "sys-01-os-vm-and-high-perf-io"),
                ("为什么数据库写入会突然卡死几秒", "sys-01-os-vm-and-high-perf-io"),
                ("sendfile splice SG-DMA 零拷贝 kTLS", "sys-01-os-vm-and-high-perf-io"),
                ("为什么开 HTTPS 后 Nginx sendfile 零拷贝会失效", "sys-01-os-vm-and-high-perf-io"),
                ("virtual memory page table tlb hugepages copy-on-write epoll io_uring sendfile", "sys-01-os-vm-and-high-perf-io"),
                ("容器为什么不是虚拟机 Linux Namespaces Cgroups v2", "sys-02-containers-virtualization-and-ebpf"),
                ("Namespaces", "sys-02-containers-virtualization-and-ebpf"),
                ("Cgroups v2", "sys-02-containers-virtualization-and-ebpf"),
                ("为什么宿主机 CPU 很空闲但 K8s 容器却每 100ms 延迟飙升 CFS 节流", "sys-02-containers-virtualization-and-ebpf"),
                ("OOM Killer", "sys-02-containers-virtualization-and-ebpf"),
                ("容器 Exit Code 137 OOMKilled memory.max PSI", "sys-02-containers-virtualization-and-ebpf"),
                ("OverlayFS", "sys-02-containers-virtualization-and-ebpf"),
                ("OverlayFS 写时复制 Copy-Up 为什么数据库不能放容器层", "sys-02-containers-virtualization-and-ebpf"),
                ("Linux Capabilities CAP_SYS_ADMIN seccomp-bpf 系统调用过滤", "sys-02-containers-virtualization-and-ebpf"),
                ("seccomp-bpf", "sys-02-containers-virtualization-and-ebpf"),
                ("为什么多租户不可信代码不能只用 Docker 容器隔离 gVisor Firecracker MicroVM KVM", "sys-02-containers-virtualization-and-ebpf"),
                ("Firecracker MicroVM", "sys-02-containers-virtualization-and-ebpf"),
                ("gVisor", "sys-02-containers-virtualization-and-ebpf"),
                ("eBPF", "sys-02-containers-virtualization-and-ebpf"),
                ("eBPF Verifier JIT CO-RE XDP Cilium", "sys-02-containers-virtualization-and-ebpf"),
                ("为什么 Cilium eBPF 和 XDP 可以绕过 iptables conntrack 瓶颈", "sys-02-containers-virtualization-and-ebpf"),
                ("linux namespaces cgroups v2 cfs throttling overlayfs seccomp firecracker microvm ebpf xdp cilium", "sys-02-containers-virtualization-and-ebpf"),
                ("为什么 CPU 擅长低延迟而 GPU 擅长高吞吐 延迟隐藏", "sys-03-gpu-architecture-and-memory-wall"),
                ("SM Warp SIMT 分支发散 Warp Divergence", "sys-03-gpu-architecture-and-memory-wall"),
                ("Warp Divergence", "sys-03-gpu-architecture-and-memory-wall"),
                ("Occupancy Register Spilling 寄存器溢出 Local Memory", "sys-03-gpu-architecture-and-memory-wall"),
                ("为什么 100% Occupancy 不一定最快", "sys-03-gpu-architecture-and-memory-wall"),
                ("GPU 存储金字塔 Register Shared Memory SRAM L2 HBM", "sys-03-gpu-architecture-and-memory-wall"),
                ("Memory Coalescing", "sys-03-gpu-architecture-and-memory-wall"),
                ("内存合并访问", "sys-03-gpu-architecture-and-memory-wall"),
                ("Shared Memory Bank Conflict 存储体冲突 Padding Swizzling", "sys-03-gpu-architecture-and-memory-wall"),
                ("Bank Conflict", "sys-03-gpu-architecture-and-memory-wall"),
                ("Tensor Core MMA TMA Kernel Fusion Triton 算子融合", "sys-03-gpu-architecture-and-memory-wall"),
                ("为什么打开 torch.compile 算子融合能提速好几倍", "sys-03-gpu-architecture-and-memory-wall"),
                ("为什么 nvidia-smi 显示 GPU 利用率 99% 但推理还是极慢", "sys-03-gpu-architecture-and-memory-wall"),
                ("为什么张量并行 TP 不能跨机 NVLink PCIe GPUDirect RDMA", "sys-03-gpu-architecture-and-memory-wall"),
                ("gpu simt warp divergence occupancy shared memory bank conflict memory coalescing tensor core triton nvlink rdma", "sys-03-gpu-architecture-and-memory-wall"),
                # Adversarial dotted-identifier, cross-stage OOM, and terse Stage 4 regression checks
                ("memory.high", "sys-02-containers-virtualization-and-ebpf"),
                ("cpu.max", "sys-02-containers-virtualization-and-ebpf"),
                ("torch.compile", "sys-03-gpu-architecture-and-memory-wall"),
                ("tensor.transpose", "sys-03-gpu-architecture-and-memory-wall"),
                ("为什么容器会 OOM", "sys-02-containers-virtualization-and-ebpf"),
                ("为什么 Redis 会 OOM", "sys-01-os-vm-and-high-perf-io"),
                ("为什么训练大模型会爆显存 OOM", "ai-04-training-inference"),
                ("显存 OOM", "ai-04-training-inference"),
                ("GPU", "sys-03-gpu-architecture-and-memory-wall"),
                ("nvidia-smi", "sys-03-gpu-architecture-and-memory-wall"),
                ("Padding", "sys-03-gpu-architecture-and-memory-wall"),
                ("veth", "sys-02-containers-virtualization-and-ebpf"),
                ("UserNS", "sys-02-containers-virtualization-and-ebpf"),
                ("共享内存", "sys-03-gpu-architecture-and-memory-wall"),
                ("GPU 共享内存", "sys-03-gpu-architecture-and-memory-wall"),
                ("Shared Memory", "sys-03-gpu-architecture-and-memory-wall"),
                ("Latency Hiding", "sys-03-gpu-architecture-and-memory-wall"),
                ("延迟隐藏", "sys-03-gpu-architecture-and-memory-wall"),
                ("为什么大模型代码执行器不能直接跑在 Docker 里", "sys-02-containers-virtualization-and-ebpf"),
                ("为什么 transpose 不加 contiguous 会变慢", "sys-03-gpu-architecture-and-memory-wall"),
                # High-precision Top-1 bilingual, terse & colloquial retrieval checks across all Stage 5 monographs
                ("为什么跨境汇款要等好几天", "soc-01-money-and-global-clearing"),
                ("SWIFT 代理行清算", "soc-01-money-and-global-clearing"),
                ("SWIFT", "soc-01-money-and-global-clearing"),
                ("ISO 20022", "soc-01-money-and-global-clearing"),
                ("Nostro Vostro", "soc-01-money-and-global-clearing"),
                ("RTGS", "soc-01-money-and-global-clearing"),
                ("贷款创造存款", "soc-01-money-and-global-clearing"),
                ("为什么银行放贷不是先把存款凑齐再借出去", "soc-01-money-and-global-clearing"),
                ("Basel III CET1 RWA LCR NSFR", "soc-01-money-and-global-clearing"),
                ("利率走廊 IORB ON RRP Repo", "soc-01-money-and-global-clearing"),
                ("为什么硅谷银行买美国国债也会挤兑破产", "soc-01-money-and-global-clearing"),
                ("SVB 久期错配 HTM", "soc-01-money-and-global-clearing"),
                ("清算和结算的区别 结算最终性", "soc-01-money-and-global-clearing"),
                ("Herstatt 风险 CLS PvP", "soc-01-money-and-global-clearing"),
                ("CCP 中央对手方 多边净额 Novation 违约瀑布", "soc-01-money-and-global-clearing"),
                ("为什么美股不能直接改 T+0", "soc-01-money-and-global-clearing"),
                ("T+1 T+0 DVP", "soc-01-money-and-global-clearing"),
                ("loans create deposits basel iii swift nostro rtgs cls ccp", "soc-01-money-and-global-clearing"),
                ("拜占庭容错 Raft Paxos 分布式共识", "soc-02-consensus-and-mechanism-design"),
                ("FLP 不可能性", "soc-02-consensus-and-mechanism-design"),
                ("CAP 定理 PACELC", "soc-02-consensus-and-mechanism-design"),
                ("为什么 CAP 不是三选二", "soc-02-consensus-and-mechanism-design"),
                ("Raft", "soc-02-consensus-and-mechanism-design"),
                ("为什么集群不部署 4 个节点 多数派交集", "soc-02-consensus-and-mechanism-design"),
                ("Figure 8 Raft 前任期日志", "soc-02-consensus-and-mechanism-design"),
                ("ReadIndex Lease Read 线性一致性", "soc-02-consensus-and-mechanism-design"),
                ("Fencing Token 分布式锁 GC 停顿", "soc-02-consensus-and-mechanism-design"),
                ("为什么异步拜占庭容错 BFT 必须 3f+1", "soc-02-consensus-and-mechanism-design"),
                ("3f+1", "soc-02-consensus-and-mechanism-design"),
                ("PBFT HotStuff", "soc-02-consensus-and-mechanism-design"),
                ("女巫攻击 Sybil PoW PoS Slashing", "soc-02-consensus-and-mechanism-design"),
                ("激励相容 机制设计 VCG 二价拍卖", "math-03-causal-inference-game-optimization"),
                ("MEV 三明治攻击 PBS 高频交易 HFT", "soc-02-consensus-and-mechanism-design"),
                ("flp cap pacelc raft fencing token bft 3f+1 sybil slashing mev pbs", "soc-02-consensus-and-mechanism-design"),
                ("IETF IEEE W3C 3GPP 技术标准", "soc-03-tech-standards-and-chip-supply-chain"),
                ("SEP FRAND 标准必要专利 专利池", "soc-03-tech-standards-and-chip-supply-chain"),
                ("AV1 HEVC H.265 专利", "soc-03-tech-standards-and-chip-supply-chain"),
                ("MIT Apache-2.0 GPL AGPL BSL SSPL 开源协议区别", "soc-03-tech-standards-and-chip-supply-chain"),
                ("为什么 Redis MongoDB Terraform 放弃开源转 BSL SSPL", "soc-03-tech-standards-and-chip-supply-chain"),
                ("CLA 双许可", "soc-03-tech-standards-and-chip-supply-chain"),
                ("云厂商 Egress Fee 出网费 数据引力", "soc-03-tech-standards-and-chip-supply-chain"),
                ("为什么云厂商上传免费传出收天价费用", "soc-03-tech-standards-and-chip-supply-chain"),
                ("CUDA 生态锁定 PTX cuBLAS NCCL", "soc-03-tech-standards-and-chip-supply-chain"),
                ("为什么造出更快的显卡也打不过 NVIDIA CUDA", "soc-03-tech-standards-and-chip-supply-chain"),
                ("EDA Synopsys Cadence PDK", "soc-03-tech-standards-and-chip-supply-chain"),
                ("ASML EUV 13.5nm 蔡司反射镜 液态锡", "soc-03-tech-standards-and-chip-supply-chain"),
                ("FinFET GAA 纳米片 台积电 良率", "soc-03-tech-standards-and-chip-supply-chain"),
                ("CoWoS 硅中介层 TSV 先进封装 Chiplet", "soc-03-tech-standards-and-chip-supply-chain"),
                ("为什么今天卡住 AI 算力的是 CoWoS 和 HBM 堆叠", "soc-03-tech-standards-and-chip-supply-chain"),
                ("半导体供应链", "soc-03-tech-standards-and-chip-supply-chain"),
                ("芯片供应链", "soc-03-tech-standards-and-chip-supply-chain"),
                ("sep frand agpl bsl sspl egress fee cuda lock-in eda asml euv cowos tsv", "soc-03-tech-standards-and-chip-supply-chain"),
                # Stage 3 supplement (Defensive adversary models, detection engineering & IR)
                ("MITRE ATT&CK Cyber Kill Chain 紫队 遥测热力图", "sec-05-adversary-models-detection-ir"),
                ("CVSS EPSS CISA KEV 漏洞优先级", "sec-05-adversary-models-detection-ir"),
                ("痛点金字塔 Pyramid of Pain Sigma 金丝雀诱饵", "sec-05-adversary-models-detection-ir"),
                ("发现服务器被入侵为什么不能立刻重启 易失取证", "sec-05-adversary-models-detection-ir"),
                # Stage 6 (Compliant web crawling & defensive Web Bot / attestation architecture)
                ("RFC 9309 robots.txt URL Frontier 爬虫陷阱", "web-01-compliant-crawling-rag-ingestion"),
                ("ETag If-None-Match 304 SimHash MinHash 近重复去重", "web-01-compliant-crawling-rag-ingestion"),
                ("DOM 样板去噪 Boilerplate Removal RAG Markdown", "web-01-compliant-crawling-rag-ingestion"),
                ("TLS ClientHello JA3 JA4 HTTP/2 指纹 Bot 防护", "web-02-bot-defense-attestation"),
                ("Privacy Pass RFC 9576 盲签名 匿名通行证", "web-02-bot-defense-attestation"),
                ("FCrDNS Web Bot Auth RFC 9421 合法机器人认证", "web-02-bot-defense-attestation"),
                ("应用层 Proof-of-Work Hashcash 验证码 经济阻尼", "web-02-bot-defense-attestation"),
                # Stage 7 (Compilers/LLVM, Power Grids/Markets, Financial Market Microstructure/AMM)
                ("LLVM SSA Phi 节点 别名分析 SIMD 自动向量化 MLIR", "found-01-compilers-llvm-memory-models"),
                ("为什么未定义行为 UB 会把安全检查代码删掉", "found-01-compilers-llvm-memory-models"),
                ("V8 隐藏类 内联缓存 去优化 Deoptimization", "found-01-compilers-llvm-memory-models"),
                ("CPU Store Buffer Acquire-Release 伪共享 False Sharing", "found-01-compilers-llvm-memory-models"),
                ("交流电网 50Hz 旋转惯量 构网型逆变器 Grid-Forming", "found-02-power-grids-electricity-markets"),
                ("无功功率 电压崩溃 UFLS 低频减载 黑启动", "found-02-power-grids-electricity-markets"),
                ("电力市场 Merit Order 节点边际电价 LMP 负电价", "found-02-power-grids-electricity-markets"),
                ("AI 数据中心 5-7 年并网队列 脉冲负荷 电力墙", "found-02-power-grids-electricity-markets"),
                ("CLOB 限价订单簿 做市商 逆向选择 毒流 VPIN Avellaneda-Stoikov", "found-03-market-microstructure-amm"),
                ("平方根市场冲击定律 Almgren-Chriss TWAP VWAP 暗池", "found-03-market-microstructure-amm"),
                ("Uniswap 集中流动性 无常损失 LVR 再平衡损失", "found-03-market-microstructure-amm"),
                # Stage 8 (Quantization, Deep Distillation/MoE/Compression Frontiers, Blockchain/ZK/Rollups)
                ("NF4 双重量化 QuaRot SpinQuant Hadamard 旋转消除离群通道", "cw3-01-llm-quantization"),
                ("BitNet 1.58-bit QAT 直通估计器 STE MXFP8 NVFP4", "cw3-01-llm-quantization"),
                ("为什么 W4A16 单并发很快但大并发 Prefill 反倒变慢", "cw3-01-llm-quantization"),
                ("模型蒸馏 暗知识 Forward KL Reverse KL 区别", "cw3-02-distillation-moe-frontiers"),
                ("DeepSeek-R1 推理链蒸馏 On-Policy 蒸馏 Model Collapse 模型坍塌", "cw3-02-distillation-moe-frontiers"),
                ("MoE 细粒度 共享专家 路由坍塌 无辅助损失动态偏置", "cw3-02-distillation-moe-frontiers"),
                ("2:4 半结构化稀疏 Task Arithmetic TIES DARE 模型合并 Upcycling Minitron", "cw3-02-distillation-moe-frontiers"),
                ("UTXO Account 状态模型 MPT 状态爆炸 Verkle 树", "cw3-03-blockchain-zk-rollups"),
                ("EVM Storage Slot 重入漏洞 Reentrancy delegatecall EIP-1559", "cw3-03-blockchain-zk-rollups"),
                ("Optimistic Rollup 二分防欺诈 ZK-SNARK KZG ZK-STARK FRI 零知识证明", "cw3-03-blockchain-zk-rollups"),
                ("数据可用性 DA 扣留 2D 纠删码 DAS EIP-4844 Blobs ERC-4337 跨链桥", "cw3-03-blockchain-zk-rollups"),
                # Systematic foundational monographs across all 7 domains (00a/00b)
                ("为什么最小化交叉熵等价于最小化 KL 散度与最大似然估计 MLE", "ai-00a-ml-math-optimization-foundations"),
                ("反向传播 自动微分 链式法则 Momentum Adam 偏差方差权衡", "ai-00a-ml-math-optimization-foundations"),
                ("BPE 字节对编码 困惑度 Perplexity Top-p 核采样", "ai-00b-neural-transformer-foundations"),
                ("缩放点积自注意力 为什么除以根号 dk 因果掩码 残差连接", "ai-00b-neural-transformer-foundations"),
                ("IEEE 754 浮点数 补码 大小端 缓存行 局部性原理", "sys-00a-computer-arch-os-foundations"),
                ("死锁四个必要条件 互斥锁 自旋锁 竞态条件 进程线程协程 inode", "sys-00a-computer-arch-os-foundations"),
                ("词法分析 抽象语法树 AST 静态链接 动态链接 引用计数 垃圾回收 GC", "sys-00b-compilers-db-foundations"),
                ("B-Tree 复合索引 最左前缀原则 ACID 四种隔离级别 幻读 OLTP OLAP", "sys-00b-compilers-db-foundations"),
                ("CIDR 子网划分 最长前缀匹配 ARP MAC 地址 MTU", "net-00a-networking-tcpip-http-foundations"),
                ("为什么 TCP 建连需要三次握手 断连四次挥手 滑动窗口 SSE WebSocket", "net-00a-networking-tcpip-http-foundations"),
                ("CIA 三元组 AAA 认证授权审计 编码哈希加密区别 混合加密 数字签名 X.509", "sec-00a-security-crypto-web-foundations"),
                ("部分故障 超时二义性 Lamport 逻辑时钟 向量时钟 一致性哈希 两阶段提交 2PC", "dist-00a-distributed-blockchain-foundations"),
                ("哈希指针链 默克尔树 Merkle Proof 内存池 确定性智能合约", "dist-00a-distributed-blockchain-foundations"),
                ("复式记账 T型账户 偿付能力与流动性 资金时间价值 收益率曲线 债券久期", "fin-00a-accounting-money-markets-foundations"),
                ("限价单 市价单 买卖价差 恒定乘积做市商 x*y=k 滑点", "fin-00a-accounting-money-markets-foundations"),
                ("功率三角形 功率因数 三相交流电 高压输电降损 变压器 容量因子", "eng-00a-electricity-power-foundations"),
                ("MOSFET CMOS 摩尔定律 登纳德缩放失效 晶圆良率 商业秘密 转换成本", "eng-00b-semiconductor-tech-econ-foundations"),
                # Domain 8 (Software Engineering: Full-Stack Foundations, Frontend, Backend, App Archetypes, Privacy & Launch Readiness)
                ("Dev Staging Prod 环境隔离 依赖锁文件 密钥进 Git 怎么办 测试金字塔", "swe-00a-software-stack-foundations"),
                ("CSR SSR SSG RSC 水合不匹配 Hydration Mismatch 服务端状态串话", "swe-01-frontend-client-boundaries"),
                ("NEXT_PUBLIC VITE_ 环境变量泄露 DOMPurify 富文本净化 index.html 缓存白屏", "swe-01-frontend-client-boundaries"),
                ("先查后改 TOCTOU 并发超卖 幂等键 乐观锁 批量赋值 Mass Assignment", "swe-02-backend-api-reliability"),
                ("Webhook Raw Body HMAC 验签 死信队列 DLQ Presigned URL 预签名上传 Expand-Contract 零停机迁移", "swe-02-backend-api-reliability"),
                ("多租户 SaaS 租户隔离 移动端 IAP 内购服务端验单 Keychain Keystore Deep Link", "swe-03-app-archetypes-boundaries"),
                ("Electron contextIsolation nodeIntegration IPC 沙箱 本地 127.0.0.1 服务 Tauri", "swe-03-app-archetypes-boundaries"),
                ("浏览器扩展 Content Script activeTab CLI 路径穿越 Path Traversal Zip Slip AI 工具调用人工确认", "swe-03-app-archetypes-boundaries"),
                ("PII 个人敏感信息分级 日志脱敏 GDPR PIPL 账号彻底删除 加密粉碎 Crypto-Shredding", "swe-04-privacy-compliance-production"),
                ("外部大模型 API 隐私 Zero Data Retention 云费用爆炸硬上限 RPO RTO 恢复演练 上线核查清单", "swe-04-privacy-compliance-production"),
                # 5 new domain-placed monographs (AI refusal geometry, SQLite, Programming Languages, Docker, File Formats)
                ("开源模型过度拒答 Over-Refusal 残差流拒答方向 Abliteration 正交投影消融 Llama Guard", "ai-08-refusal-geometry-steering"),
                ("SQLite WAL 模式 SQLITE_BUSY BEGIN DEFERRED 读升写死锁 BEGIN IMMEDIATE foreign_keys STRICT 表", "sys-06-sqlite-embedded-databases"),
                ("FTS5 Litestream DuckDB RocksDB LMDB 嵌入式数据库选型", "sys-06-sqlite-embedded-databases"),
                ("编程语言 类型系统 代数数据类型 Rust 借用检查 Python GIL Node.js 事件循环 Go Goroutines", "sys-07-programming-languages-landscape"),
                ("Dockerfile 多阶段构建 BuildKit secret Alpine musl vs glibc PID 1 SIGTERM 优雅停机", "swe-05-docker-deployment-engineering"),
                ("Docker Compose healthcheck service_healthy Named Volume UID 权限 Podman Kubernetes 选型", "swe-05-docker-deployment-engineering"),
                ("文件魔数 Magic Bytes UTF-8 BOM CRLF 乱码 JSON 64位整数精度 YAML safe_load CSV 公式注入", "swe-06-file-formats-and-serialization"),
                ("Protobuf Parquet Arrow Pickle 执行风险 Safetensors GGUF tar ZIP zstd JPEG EXIF SVG PDF", "swe-06-file-formats-and-serialization"),
                # 13 new completeness monographs + global mindmap & thinking chains
                ("全局知识思维导图 跨领域端到端思维链条 逆向排障决策树 架构演进决策链", "atlas-02-mindmap-thinking-chains"),
                ("AI Agent 约束解码 Constrained Decoding FSM MCP Context Rot KV 前缀缓存 pass^k LLM-as-a-Judge", "ai-09-agents-context-evals"),
                ("多模态 SigLIP NaViT 2D RoPE RVQ 语音 Flow Matching Rectified Flow DiT CFG", "ai-10-multimodal-diffusion-flow"),
                ("指针追逐 AoS SoA SwissTable SIMD Bloom Filter Cuckoo HyperLogLog Count-Min Sketch SkipList Ring Buffer 时间轮", "sys-08-data-structures-cache-algorithms"),
                ("NAND Flash FTL 垃圾回收 TRIM 写放大 NVMe PLP 断电电容 ZFS Bit Rot RAID 5 URE 纠删码", "sys-09-storage-ssd-fs-object"),
                ("CDN Origin Shield 回源合并 缓存投毒 Cache Deception gRPC L4 粘连 GraphQL N+1 WebRTC SFU DTLS-SRTP Jitter Buffer", "net-05-cdn-api-protocols-webrtc"),
                ("信封加密 Envelope Encryption KEK DEK KMS HSM FIPS 140-3 OIDC Workload Identity Intel TDX AMD SEV-SNP 远程证明 差分隐私 MPC FHE", "sec-07-secrets-kms-tee-pets"),
                ("Redis 缓存穿透 缓存击穿 Singleflight 缓存雪崩 W-TinyLFU Kafka 零拷贝 ISR Transactional Outbox Saga 补偿", "dist-03-caching-messaging-event-driven"),
                ("主从复制延迟 写后读 Read-Your-Writes Sloppy Quorum Multi-Raft Percolator Spanner TrueTime HLC CRDT Yjs", "dist-04-distributed-storage-sharding-crdt"),
                ("无套利复制 永续合约资金费率 Black-Scholes Greeks Gamma Squeeze CVaR 凯利公式 Margin Call 流动性螺旋 不可能三角", "fin-03-derivatives-risk-macro-cycles"),
                ("数据中心 PUE WUE 120kW 机柜 冷板液冷 DLC 浸没式液冷 鸭子曲线 LFP 核电 SMR 硬件折旧 TCO MFU", "eng-03-datacenter-cooling-storage-economics"),
                ("OpenTelemetry 高基数爆炸 Cardinality Explosion 尾延迟放大 SLI SLO 错误预算 Full Jitter 熔断器 舱壁 On-CPU Off-CPU 火焰图 无责复盘", "swe-07-observability-sre-debugging"),
                ("Git Merkle DAG Blob Tree Commit reflog bisect 原子化提交 模块化单体 康威定律 绞杀者模式 Build Once Deploy Many Feature Flags", "swe-08-git-architecture-cicd"),
                # 14 new monographs across Domains 01-08 & Brand-New Domain 09 (Math, Stats & Decisions)
                ("FSDP Zero-Bubble Ring Attention Prefill-Decode 分离推理 静默错算 SDC", "ai-11-distributed-training-disaggregated-serving"),
                ("为什么 GBDT XGBoost 表格数据强于深度学习 双塔召回 SRM 样本比例失衡", "ai-12-classical-ml-recsys-ab-testing"),
                ("OLAP 向量化执行 SIMD 延迟物化 Late Materialization Apache Iceberg Lakehouse", "sys-10-olap-vectorized-lakehouse"),
                ("云 VPC VXLAN MTU 黑洞 Maglev DSR 负载均衡 Ambient Mesh 5G RRC 耗电", "net-06-cloud-vpc-lb-mesh-wireless"),
                ("Use-After-Free ASLR CFI ARM PAC MTE Fuzzing 后量子密码 ML-KEM ML-DSA", "sec-08-memory-safety-pqc-migration"),
                ("Apache Flink Event Time Watermark 水位线 空闲分区 Chandy-Lamport 快照", "dist-05-stream-processing-watermarks-snapshots"),
                ("Kubernetes Reconciliation Loop 调谐循环 Informer etcd Watch PDB QoS Terraform Drift GitOps", "dist-06-kubernetes-control-plane-scheduling"),
                ("企业价值 DCF WACC 优先清算权 Liquidation Preference SaaS NDR Rule of 40 现金转换周期", "fin-04-corporate-finance-valuation-unit-econ"),
                ("单调时钟 夏令时 闰秒 银行家舍入 字素簇 Grapheme Cluster Property-Based Testing TLA+ 形式化验证", "swe-09-time-money-unicode-verification"),
                ("贝叶斯基率谬误 Base Rate Fallacy 辛普森悖论 p 值 多重检验 FDR", "math-00a-probability-stats-foundations"),
                ("排队论 Little Law M/M/1 Kingman 公式 利用率拐点 LIFO CoDel 亚稳态故障 Load Shedding", "math-01-queuing-theory-capacity"),
                ("控制论 PID 控制器 积分饱和 Integral Windup 时滞振荡 相位裕度 长鞭效应 Bullwhip Effect 迟滞死区", "math-02-control-theory-feedback-stability"),
                ("因果推断 DAG 混杂因子 对撞偏倚 Collider Berkson 悖论 双重差分 DiD 纳什均衡 线性规划 影子价格", "math-03-causal-inference-game-optimization"),
            ]
            for query, expected_doc_id in cases:
                hits = retriever.search(query, top_k=3)
                self.assertGreaterEqual(len(hits), 1, f"Zero hits for query: {query}")
                self.assertEqual(
                    hits[0].doc_id,
                    expected_doc_id,
                    f"Query '{query}' expected top-1 '{expected_doc_id}', got '{hits[0].doc_id}' "
                    f"(top3: {[h.doc_id for h in hits]})",
                )

            # Terse Stage 3 & Stage 4 queries must land on substantive monograph chunks (never tiny intro stubs or index/footer chunks)
            for substantive_query, expected_doc_id in (
                ("Nonce 复用", "sec-02-applied-crypto-pki-tls"),
                ("STRIDE 威胁建模", "sec-01-trust-boundary-zero-trust"),
                ("PKI CA", "sec-02-applied-crypto-pki-tls"),
                ("软件供应链", "sec-04-system-vulns-and-defense"),
                ("攻击面", "sec-01-trust-boundary-zero-trust"),
                ("虚拟内存", "sys-01-os-vm-and-high-perf-io"),
                ("HugePages", "sys-01-os-vm-and-high-perf-io"),
                ("io_uring", "sys-01-os-vm-and-high-perf-io"),
                ("缓存侧信道", "sys-01-os-vm-and-high-perf-io"),
                ("OOM Killer", "sys-02-containers-virtualization-and-ebpf"),
                ("seccomp-bpf", "sys-02-containers-virtualization-and-ebpf"),
                ("eBPF", "sys-02-containers-virtualization-and-ebpf"),
                ("内核可观测性", "sys-02-containers-virtualization-and-ebpf"),
                ("Warp Divergence", "sys-03-gpu-architecture-and-memory-wall"),
                ("Memory Coalescing", "sys-03-gpu-architecture-and-memory-wall"),
                ("Bank Conflict", "sys-03-gpu-architecture-and-memory-wall"),
                ("NVLink", "sys-03-gpu-architecture-and-memory-wall"),
                ("memory.high", "sys-02-containers-virtualization-and-ebpf"),
                ("veth", "sys-02-containers-virtualization-and-ebpf"),
                ("UserNS", "sys-02-containers-virtualization-and-ebpf"),
                ("GPU", "sys-03-gpu-architecture-and-memory-wall"),
                ("nvidia-smi", "sys-03-gpu-architecture-and-memory-wall"),
                ("Padding", "sys-03-gpu-architecture-and-memory-wall"),
                ("SWIFT", "soc-01-money-and-global-clearing"),
                ("Basel III", "soc-01-money-and-global-clearing"),
                ("Herstatt", "soc-01-money-and-global-clearing"),
                ("CCP", "soc-01-money-and-global-clearing"),
                ("T+0", "soc-01-money-and-global-clearing"),
                ("FLP", "soc-02-consensus-and-mechanism-design"),
                ("PACELC", "soc-02-consensus-and-mechanism-design"),
                ("Fencing Token", "soc-02-consensus-and-mechanism-design"),
                ("3f+1", "soc-02-consensus-and-mechanism-design"),
                ("Slashing", "soc-02-consensus-and-mechanism-design"),
                ("MEV", "soc-02-consensus-and-mechanism-design"),
                ("FRAND", "soc-03-tech-standards-and-chip-supply-chain"),
                ("AGPL", "soc-03-tech-standards-and-chip-supply-chain"),
                ("Egress Fee", "soc-03-tech-standards-and-chip-supply-chain"),
                ("ASML", "soc-03-tech-standards-and-chip-supply-chain"),
                ("CoWoS", "soc-03-tech-standards-and-chip-supply-chain"),
                ("半导体供应链", "soc-03-tech-standards-and-chip-supply-chain"),
            ):
                top_hit = retriever.search(substantive_query, top_k=1)[0]
                self.assertEqual(top_hit.doc_id, expected_doc_id)
                self.assertGreaterEqual(
                    len(top_hit.content),
                    300,
                    f"Query {substantive_query!r} returned short stub chunk {top_hit.chunk_id} ({len(top_hit.content)} chars)",
                )
                self.assertNotIn("上下游逻辑链", top_hit.heading)

            # Verify zero short intro stubs (<300 chars) inside foundational (00a/00b), Domain 8, and key deep monographs
            for r in rows:
                if (
                    "/00a-" in r["rel_path"]
                    or "/00b-" in r["rel_path"]
                    or r["rel_path"].startswith(
                        (
                            "00-atlas/02-",
                            "01-ai-llm/08-",
                            "01-ai-llm/09-",
                            "01-ai-llm/10-",
                            "01-ai-llm/11-",
                            "01-ai-llm/12-",
                            "02-systems-compilers/01-",
                            "02-systems-compilers/02-",
                            "02-systems-compilers/03-",
                            "02-systems-compilers/06-",
                            "02-systems-compilers/07-",
                            "02-systems-compilers/08-",
                            "02-systems-compilers/09-",
                            "02-systems-compilers/10-",
                            "03-network-data/05-",
                            "03-network-data/06-",
                            "04-security-trust/07-",
                            "04-security-trust/08-",
                            "05-distributed-web3/03-",
                            "05-distributed-web3/04-",
                            "05-distributed-web3/05-",
                            "05-distributed-web3/06-",
                            "06-finance-markets/01-",
                            "06-finance-markets/03-",
                            "06-finance-markets/04-",
                            "07-energy-industry/02-",
                            "07-energy-industry/03-",
                            "08-software-engineering/0",
                            "09-math-stats-decisions/0",
                        )
                    )
                ) and not r["rel_path"].endswith("-index.md"):
                    self.assertGreaterEqual(
                        len(r["content"].strip()),
                        300,
                        f"Short stub chunk detected in monograph: {r['chunk_id']} ({len(r['content'].strip())} chars)",
                    )

            # Cross-domain shared terms (TLS & JWT for Network/Systems/Security; HNDL for PQC/TLS; SRAM/HBM/Roofline/虚拟内存/OOM for AI/Systems)
            hndl_unique = [h.doc_id for h in retriever.search("HNDL", top_k=3, unique_docs=True)]
            self.assertEqual(hndl_unique[0], "sec-08-memory-safety-pqc-migration")
            self.assertIn("sec-02-applied-crypto-pki-tls", hndl_unique)
            mech_unique = [h.doc_id for h in retriever.search("机制设计 VCG 二价拍卖", top_k=3, unique_docs=True)]
            self.assertIn("math-03-causal-inference-game-optimization", mech_unique)
            self.assertIn("soc-02-consensus-and-mechanism-design", mech_unique)
            self.assertEqual(retriever.search("机制设计 VCG", top_k=1, stage=5)[0].doc_id, "soc-02-consensus-and-mechanism-design")
            self.assertEqual(retriever.search("机制设计 VCG", top_k=1, stage=9)[0].doc_id, "math-03-causal-inference-game-optimization")
            tls_unique = [h.doc_id for h in retriever.search("TLS", top_k=3, unique_docs=True)]
            self.assertEqual(tls_unique[0], "sec-02-applied-crypto-pki-tls")
            self.assertIn("net-03-vps-netstack-reverse-proxy", tls_unique)
            self.assertEqual(retriever.search("TLS", top_k=1, stage=3)[0].doc_id, "net-03-vps-netstack-reverse-proxy")
            self.assertEqual(retriever.search("TLS", top_k=1, stage=4)[0].doc_id, "sec-02-applied-crypto-pki-tls")

            jwt_unique = [h.doc_id for h in retriever.search("JWT", top_k=3, unique_docs=True)]
            self.assertEqual(jwt_unique[0], "sec-03-auth-oauth-jwt-passkeys")
            self.assertIn("net-04-postgres-supabase-internals", jwt_unique)
            self.assertEqual(retriever.search("JWT", top_k=1, stage=2)[0].doc_id, "net-04-postgres-supabase-internals")
            self.assertEqual(retriever.search("JWT", top_k=1, stage=4)[0].doc_id, "sec-03-auth-oauth-jwt-passkeys")

            sram_unique = [h.doc_id for h in retriever.search("SRAM", top_k=3, unique_docs=True)]
            self.assertIn("ai-03-attention-long-context", sram_unique)
            self.assertIn("sys-03-gpu-architecture-and-memory-wall", sram_unique)
            self.assertEqual(retriever.search("SRAM", top_k=1, stage=1)[0].doc_id, "ai-03-attention-long-context")
            self.assertEqual(retriever.search("SRAM", top_k=1, stage=2)[0].doc_id, "sys-03-gpu-architecture-and-memory-wall")

            hbm_unique = [h.doc_id for h in retriever.search("HBM", top_k=3, unique_docs=True)]
            self.assertEqual(hbm_unique[0], "sys-03-gpu-architecture-and-memory-wall")
            self.assertIn("ai-03-attention-long-context", hbm_unique)
            self.assertEqual(retriever.search("HBM", top_k=1, stage=1)[0].doc_id, "ai-03-attention-long-context")
            self.assertEqual(retriever.search("HBM", top_k=1, stage=2)[0].doc_id, "sys-03-gpu-architecture-and-memory-wall")
            self.assertEqual(retriever.search("HBM", top_k=1, stage=7)[0].doc_id, "soc-03-tech-standards-and-chip-supply-chain")
            self.assertEqual(retriever.search("供应链", top_k=1, stage=4)[0].doc_id, "sec-04-system-vulns-and-defense")
            self.assertEqual(retriever.search("供应链", top_k=1, stage=7)[0].doc_id, "soc-03-tech-standards-and-chip-supply-chain")
            self.assertEqual(retriever.search("CUDA", top_k=1, stage=2)[0].doc_id, "sys-03-gpu-architecture-and-memory-wall")
            self.assertEqual(retriever.search("CUDA", top_k=1, stage=7)[0].doc_id, "soc-03-tech-standards-and-chip-supply-chain")

            roof_unique = [h.doc_id for h in retriever.search("Roofline", top_k=3, unique_docs=True)]
            self.assertEqual(roof_unique[0], "ai-04-training-inference")
            self.assertIn("sys-03-gpu-architecture-and-memory-wall", roof_unique)
            self.assertEqual(retriever.search("Roofline", top_k=1, stage=1)[0].doc_id, "ai-04-training-inference")
            self.assertEqual(retriever.search("Roofline", top_k=1, stage=2)[0].doc_id, "sys-03-gpu-architecture-and-memory-wall")

            self.assertEqual(retriever.search("虚拟内存分页", top_k=1)[0].doc_id, "ai-04-training-inference")
            self.assertEqual(retriever.search("虚拟内存", top_k=1)[0].doc_id, "sys-01-os-vm-and-high-perf-io")
            self.assertEqual(retriever.search("OOM", top_k=1, stage=1)[0].doc_id, "ai-04-training-inference")
            self.assertEqual(retriever.search("OOM", top_k=1, stage=2)[0].doc_id, "sys-02-containers-virtualization-and-ebpf")
            self.assertEqual(retriever.search("OOM Killer", top_k=1)[0].doc_id, "sys-02-containers-virtualization-and-ebpf")
            container_oom_hit = retriever.search("为什么容器会 OOM", top_k=1)[0]
            self.assertEqual(container_oom_hit.doc_id, "sys-02-containers-virtualization-and-ebpf")
            self.assertIn("Cgroups v2", container_oom_hit.heading)

            # Domain & stage metadata filtering isolates all 7 pure domains cleanly
            d1_hits = retriever.search("LoRA FlashAttention QuaRot MoE", top_k=5, stage=1, domain="ai-llm")
            self.assertGreaterEqual(len(d1_hits), 1)
            self.assertTrue(all(h.stage == 1 and h.domain == "ai-llm" for h in d1_hits))
            d2_hits = retriever.search("io_uring Firecracker eBPF LLVM MVCC", top_k=5, stage=2, domain="systems-compilers")
            self.assertGreaterEqual(len(d2_hits), 1)
            self.assertTrue(all(h.stage == 2 and h.domain == "systems-compilers" for h in d2_hits))
            d3_hits = retriever.search("BBR QUIC NAT robots.txt", top_k=5, stage=3, domain="network-data")
            self.assertGreaterEqual(len(d3_hits), 1)
            self.assertTrue(all(h.stage == 3 and h.domain == "network-data" for h in d3_hits))
            d4_hits = retriever.search("AEAD OIDC PKCE IMDSv2 Privacy Pass", top_k=5, stage=4, domain="security-trust")
            self.assertGreaterEqual(len(d4_hits), 1)
            self.assertTrue(all(h.stage == 4 and h.domain == "security-trust" for h in d4_hits))
            d5_hits = retriever.search("Raft Slashing ZK-STARK Rollup", top_k=5, stage=5, domain="distributed-web3")
            self.assertGreaterEqual(len(d5_hits), 1)
            self.assertTrue(all(h.stage == 5 and h.domain == "distributed-web3" for h in d5_hits))
            d6_hits = retriever.search("SWIFT RTGS CLOB AMM LVR", top_k=5, stage=6, domain="finance-markets")
            self.assertGreaterEqual(len(d6_hits), 1)
            self.assertTrue(all(h.stage == 6 and h.domain == "finance-markets" for h in d6_hits))
            d7_hits = retriever.search("50Hz 同步惯量 LMP CoWoS EUV", top_k=5, stage=7, domain="energy-industry")
            self.assertGreaterEqual(len(d7_hits), 1)
            self.assertTrue(all(h.stage == 7 and h.domain == "energy-industry" for h in d7_hits))
            d8_hits = retriever.search("Hydration Presigned URL Electron IPC PII 日志脱敏", top_k=5, stage=8, domain="software-engineering")
            self.assertGreaterEqual(len(d8_hits), 1)
            self.assertTrue(all(h.stage == 8 and h.domain == "software-engineering" for h in d8_hits))
            d9_hits = retriever.search("排队论 Little Law PID 积分饱和 因果 DAG 影子价格", top_k=5, stage=9, domain="math-stats-decisions")
            self.assertGreaterEqual(len(d9_hits), 1)
            self.assertTrue(all(h.stage == 9 and h.domain == "math-stats-decisions" for h in d9_hits))
            self.assertEqual(retriever.search("Crypto-Shredding", stage=1, domain="ai-llm"), [])
            self.assertEqual(retriever.search("Electron IPC", stage=6, domain="finance-markets"), [])

            # Cross-domain negative boundary checks
            self.assertEqual(retriever.search("LoRA FlashAttention", stage=3, domain="network-data"), [])
            self.assertEqual(retriever.search("Grokking SmoothQuant", stage=3, domain="network-data"), [])
            self.assertEqual(retriever.search("LoRA FlashAttention", stage=4, domain="security-trust"), [])
            self.assertEqual(retriever.search("Grokking SmoothQuant", stage=4, domain="security-trust"), [])
            self.assertEqual(retriever.search("BGP RPKI Anycast", stage=1, domain="ai-llm"), [])
            self.assertEqual(retriever.search("BGP RPKI Anycast", stage=2, domain="systems-compilers"), [])
            self.assertEqual(retriever.search("WireGuard DERP", stage=1, domain="ai-llm"), [])
            self.assertEqual(retriever.search("Argon2id", stage=1, domain="ai-llm"), [])
            self.assertEqual(retriever.search("Argon2id", stage=3, domain="network-data"), [])
            self.assertEqual(retriever.search("IMDSv2", stage=1, domain="ai-llm"), [])
            self.assertEqual(retriever.search("Sigstore", stage=1, domain="ai-llm"), [])
            self.assertEqual(retriever.search("Herstatt", stage=1, domain="ai-llm"), [])
            self.assertEqual(retriever.search("Herstatt", stage=7, domain="energy-industry"), [])
            self.assertEqual(retriever.search("ASML", stage=1, domain="ai-llm"), [])
            self.assertEqual(retriever.search("ASML", stage=6, domain="finance-markets"), [])
            self.assertEqual(retriever.search("ZK-STARK", stage=6, domain="finance-markets"), [])

            # Overview queries resolve directly to the right domain
            sys_overview = retriever.search("io_uring epoll Namespace Cgroups GPU Warp", top_k=3)
            self.assertGreaterEqual(len(sys_overview), 1)
            self.assertEqual(sys_overview[0].stage, 2)

            fin_overview = retriever.search("SWIFT 代理行 RTGS CLOB AMM LVR", top_k=3)
            self.assertGreaterEqual(len(fin_overview), 1)
            self.assertEqual(fin_overview[0].stage, 6)

            for s5_query, expected_s5_doc in (
                ("为什么跨境汇款要等好几天", "soc-01-money-and-global-clearing"),
                ("SWIFT 代理行清算", "soc-01-money-and-global-clearing"),
                ("拜占庭容错 Raft Paxos 分布式共识", "soc-02-consensus-and-mechanism-design"),
            ):
                hits = retriever.search(s5_query, top_k=3)
                self.assertGreaterEqual(len(hits), 1, f"Zero hits for query: {s5_query}")
                self.assertEqual(
                    hits[0].doc_id,
                    expected_s5_doc,
                    f"Query '{s5_query}' expected top-1 '{expected_s5_doc}', got '{hits[0].doc_id}'",
                )

            # Logic chain traversal for Stage 1 ai-04 should reach upstream ai-01/02/03 and downstream ai-05
            chain = retriever.get_logic_chain("ai-04-training-inference")
            self.assertIsNotNone(chain)
            up_ids = {item["doc_id"] for item in chain["upstream_prerequisites"]}
            down_ids = {item["doc_id"] for item in chain["downstream_dependents"]}
            self.assertTrue({"ai-01-higher-matrices", "ai-02-multilayer-geometry", "ai-03-attention-long-context"}.issubset(up_ids))
            self.assertIn("ai-05-modern-rag", down_ids)

            # Logic chain traversal for Stage 2 net-03 should reach upstream net-00/01/02 and downstream net-04
            net_chain = retriever.get_logic_chain("net-03-vps-netstack-reverse-proxy")
            self.assertIsNotNone(net_chain)
            net_up = {item["doc_id"] for item in net_chain["upstream_prerequisites"]}
            net_down = {item["doc_id"] for item in net_chain["downstream_dependents"]}
            self.assertTrue(
                {"net-00-index", "net-01-tcp-udp-congestion-quic", "net-02-bgp-dns-nat-traversal"}.issubset(net_up)
            )
            self.assertIn("net-04-postgres-supabase-internals", net_down)

            # Cross-stage related links between Stage 1 RAG, Stage 2 Infra/DB, and Stage 3 Security
            pg_chain = retriever.get_logic_chain("net-04-postgres-supabase-internals")
            self.assertIsNotNone(pg_chain)
            pg_related = {item["doc_id"] for item in pg_chain["related"]}
            self.assertIn("ai-05-modern-rag", pg_related)
            self.assertIn("sec-03-auth-oauth-jwt-passkeys", pg_related)
            self.assertIn("sec-04-system-vulns-and-defense", pg_related)

            rag_chain = retriever.get_logic_chain("ai-05-modern-rag")
            self.assertIsNotNone(rag_chain)
            rag_related = {item["doc_id"] for item in rag_chain["related"]}
            self.assertIn("net-04-postgres-supabase-internals", rag_related)
            self.assertIn("sec-04-system-vulns-and-defense", rag_related)

            # Logic chain traversal for Stage 3 sec-03 should reach upstream sec-00/01/02 & net-03 and downstream sec-04
            sec_chain = retriever.get_logic_chain("sec-03-auth-oauth-jwt-passkeys")
            self.assertIsNotNone(sec_chain)
            sec_up = {item["doc_id"] for item in sec_chain["upstream_prerequisites"]}
            sec_down = {item["doc_id"] for item in sec_chain["downstream_dependents"]}
            sec_rel = {item["doc_id"] for item in sec_chain["related"]}
            self.assertTrue(
                {
                    "sec-00-index",
                    "sec-01-trust-boundary-zero-trust",
                    "sec-02-applied-crypto-pki-tls",
                    "net-03-vps-netstack-reverse-proxy",
                }.issubset(sec_up)
            )
            self.assertIn("sec-04-system-vulns-and-defense", sec_down)
            self.assertIn("net-04-postgres-supabase-internals", sec_rel)

            # Symmetric cross-stage links for sec-02 <-> net-03 and sec-04 <-> ai-05
            sec02_chain = retriever.get_logic_chain("sec-02-applied-crypto-pki-tls")
            self.assertIsNotNone(sec02_chain)
            self.assertIn(
                "net-03-vps-netstack-reverse-proxy",
                {item["doc_id"] for item in sec02_chain["upstream_prerequisites"]},
            )
            net03_chain = retriever.get_logic_chain("net-03-vps-netstack-reverse-proxy")
            self.assertIsNotNone(net03_chain)
            self.assertIn("sec-02-applied-crypto-pki-tls", {item["doc_id"] for item in net03_chain["related"]})

            sec04_chain = retriever.get_logic_chain("sec-04-system-vulns-and-defense")
            self.assertIsNotNone(sec04_chain)
            sec04_rel = {item["doc_id"] for item in sec04_chain["related"]}
            self.assertIn("ai-05-modern-rag", sec04_rel)
            self.assertIn("ai-02-multilayer-geometry", sec04_rel)

            net02_chain = retriever.get_logic_chain("net-02-bgp-dns-nat-traversal")
            self.assertIsNotNone(net02_chain)
            net02_rel = {item["doc_id"] for item in net02_chain["related"]}
            self.assertIn("sec-01-trust-boundary-zero-trust", net02_rel)
            self.assertIn("sec-02-applied-crypto-pki-tls", net02_rel)

            # Logic chain traversal & bidirectional cross-stage links for Stage 4 (Systems & Hardware)
            sys01_chain = retriever.get_logic_chain("sys-01-os-vm-and-high-perf-io")
            self.assertIsNotNone(sys01_chain)
            sys01_down = {item["doc_id"] for item in sys01_chain["downstream_dependents"]}
            sys01_rel = {item["doc_id"] for item in sys01_chain["related"]}
            self.assertTrue(
                {"sys-02-containers-virtualization-and-ebpf", "sys-03-gpu-architecture-and-memory-wall"}.issubset(sys01_down)
            )
            self.assertTrue(
                {"ai-04-training-inference", "net-03-vps-netstack-reverse-proxy", "net-04-postgres-supabase-internals", "sec-02-applied-crypto-pki-tls"}.issubset(sys01_rel)
            )

            sys02_chain = retriever.get_logic_chain("sys-02-containers-virtualization-and-ebpf")
            self.assertIsNotNone(sys02_chain)
            sys02_up = {item["doc_id"] for item in sys02_chain["upstream_prerequisites"]}
            sys02_rel = {item["doc_id"] for item in sys02_chain["related"]}
            self.assertTrue(
                {"sys-00-index", "sys-01-os-vm-and-high-perf-io", "sec-01-trust-boundary-zero-trust"}.issubset(sys02_up)
            )
            self.assertTrue(
                {"net-03-vps-netstack-reverse-proxy", "sec-02-applied-crypto-pki-tls", "sec-04-system-vulns-and-defense"}.issubset(sys02_rel)
            )

            sys03_chain = retriever.get_logic_chain("sys-03-gpu-architecture-and-memory-wall")
            self.assertIsNotNone(sys03_chain)
            sys03_up = {item["doc_id"] for item in sys03_chain["upstream_prerequisites"]}
            sys03_rel = {item["doc_id"] for item in sys03_chain["related"]}
            self.assertTrue(
                {"sys-00-index", "sys-01-os-vm-and-high-perf-io", "ai-01-higher-matrices"}.issubset(sys03_up)
            )
            self.assertTrue({"ai-03-attention-long-context", "ai-04-training-inference"}.issubset(sys03_rel))

            # Symmetric reverse checks from Stage 1 / Stage 2 / Stage 3 / Atlas into Stage 4
            self.assertIn("sys-03-gpu-architecture-and-memory-wall", {item["doc_id"] for item in retriever.get_logic_chain("ai-01-higher-matrices")["related"]})
            self.assertIn("sys-03-gpu-architecture-and-memory-wall", {item["doc_id"] for item in retriever.get_logic_chain("ai-03-attention-long-context")["related"]})
            ai04_rel = {item["doc_id"] for item in retriever.get_logic_chain("ai-04-training-inference")["related"]}
            self.assertTrue({"sys-01-os-vm-and-high-perf-io", "sys-03-gpu-architecture-and-memory-wall"}.issubset(ai04_rel))
            self.assertIn("sys-01-os-vm-and-high-perf-io", {item["doc_id"] for item in retriever.get_logic_chain("net-04-postgres-supabase-internals")["related"]})
            self.assertIn("sys-02-containers-virtualization-and-ebpf", {item["doc_id"] for item in retriever.get_logic_chain("net-03-vps-netstack-reverse-proxy")["related"]})
            self.assertIn("sys-02-containers-virtualization-and-ebpf", {item["doc_id"] for item in retriever.get_logic_chain("sec-01-trust-boundary-zero-trust")["related"]})
            self.assertIn("sys-02-containers-virtualization-and-ebpf", {item["doc_id"] for item in retriever.get_logic_chain("sec-04-system-vulns-and-defense")["related"]})
            self.assertIn("sys-00-index", {item["doc_id"] for item in retriever.get_logic_chain("atlas-00-radar")["related"]})
            sys00_rel = {item["doc_id"] for item in retriever.get_logic_chain("sys-00-index")["related"]}
            self.assertTrue({"ai-00-index", "net-00-index", "sec-00-index"}.issubset(sys00_rel))
            for peer_idx in ("ai-00-index", "net-00-index", "sec-00-index"):
                self.assertIn("sys-00-index", {item["doc_id"] for item in retriever.get_logic_chain(peer_idx)["related"]})

            # Logic chain traversal & bidirectional cross-stage links for Stage 5 (Society, Finance & Tech Power)
            soc01_chain = retriever.get_logic_chain("soc-01-money-and-global-clearing")
            self.assertIsNotNone(soc01_chain)
            self.assertIn("soc-00-index", {item["doc_id"] for item in soc01_chain["upstream_prerequisites"]})
            self.assertTrue(
                {"soc-02-consensus-and-mechanism-design", "soc-03-tech-standards-and-chip-supply-chain", "atlas-00-radar", "net-04-postgres-supabase-internals", "sec-02-applied-crypto-pki-tls"}.issubset(
                    {item["doc_id"] for item in soc01_chain["related"]}
                )
            )

            soc02_chain = retriever.get_logic_chain("soc-02-consensus-and-mechanism-design")
            self.assertIsNotNone(soc02_chain)
            self.assertTrue(
                {"cw3-00-index", "net-02-bgp-dns-nat-traversal", "sec-02-applied-crypto-pki-tls"}.issubset(
                    {item["doc_id"] for item in soc02_chain["upstream_prerequisites"]}
                )
            )
            self.assertTrue(
                {"soc-01-money-and-global-clearing", "soc-03-tech-standards-and-chip-supply-chain", "net-04-postgres-supabase-internals", "sys-01-os-vm-and-high-perf-io"}.issubset(
                    {item["doc_id"] for item in soc02_chain["related"]}
                )
            )

            soc03_chain = retriever.get_logic_chain("soc-03-tech-standards-and-chip-supply-chain")
            self.assertIsNotNone(soc03_chain)
            self.assertTrue(
                {"found-00-index", "sys-03-gpu-architecture-and-memory-wall", "ai-04-training-inference"}.issubset(
                    {item["doc_id"] for item in soc03_chain["upstream_prerequisites"]}
                )
            )
            self.assertTrue(
                {"soc-01-money-and-global-clearing", "soc-02-consensus-and-mechanism-design", "sec-04-system-vulns-and-defense", "net-02-bgp-dns-nat-traversal"}.issubset(
                    {item["doc_id"] for item in soc03_chain["related"]}
                )
            )

            # Symmetric reverse checks from Stages 1-4 & Atlas into Stage 5
            self.assertIn("soc-03-tech-standards-and-chip-supply-chain", {item["doc_id"] for item in retriever.get_logic_chain("ai-04-training-inference")["related"]})
            self.assertIn("soc-03-tech-standards-and-chip-supply-chain", {item["doc_id"] for item in retriever.get_logic_chain("sys-03-gpu-architecture-and-memory-wall")["related"]})
            self.assertIn("soc-03-tech-standards-and-chip-supply-chain", {item["doc_id"] for item in retriever.get_logic_chain("sec-04-system-vulns-and-defense")["related"]})
            self.assertIn("soc-02-consensus-and-mechanism-design", {item["doc_id"] for item in retriever.get_logic_chain("sys-01-os-vm-and-high-perf-io")["related"]})
            self.assertTrue(
                {"soc-01-money-and-global-clearing", "soc-02-consensus-and-mechanism-design"}.issubset(
                    {item["doc_id"] for item in retriever.get_logic_chain("net-04-postgres-supabase-internals")["related"]}
                )
            )
            self.assertTrue(
                {"soc-01-money-and-global-clearing", "soc-02-consensus-and-mechanism-design"}.issubset(
                    {item["doc_id"] for item in retriever.get_logic_chain("sec-02-applied-crypto-pki-tls")["related"]}
                )
            )
            self.assertTrue(
                {"soc-02-consensus-and-mechanism-design", "soc-03-tech-standards-and-chip-supply-chain"}.issubset(
                    {item["doc_id"] for item in retriever.get_logic_chain("net-02-bgp-dns-nat-traversal")["related"]}
                )
            )

            # Full 9-domain symmetric clique across all 9 topic index docs + atlas radar & roadmap coverage
            all_topic_indices = (
                "ai-00-index",
                "sys-00-index",
                "net-00-index",
                "sec-00-index",
                "cw3-00-index",
                "soc-00-index",
                "found-00-index",
                "swe-00-index",
                "math-00-index",
            )
            radar_rel = {item["doc_id"] for item in retriever.get_logic_chain("atlas-00-radar")["related"]}
            self.assertTrue(set(all_topic_indices).issubset(radar_rel))
            roadmap_rel = {item["doc_id"] for item in retriever.get_logic_chain("atlas-01-roadmap")["related"]}
            self.assertTrue(
                {
                    "soc-00-index",
                    "soc-01-money-and-global-clearing",
                    "soc-02-consensus-and-mechanism-design",
                    "soc-03-tech-standards-and-chip-supply-chain",
                    "sec-05-adversary-models-detection-ir",
                    "web-01-compliant-crawling-rag-ingestion",
                    "web-02-bot-defense-attestation",
                    "found-00-index",
                    "found-01-compilers-llvm-memory-models",
                    "found-02-power-grids-electricity-markets",
                    "found-03-market-microstructure-amm",
                    "cw3-00-index",
                    "cw3-01-llm-quantization",
                    "cw3-02-distillation-moe-frontiers",
                    "cw3-03-blockchain-zk-rollups",
                    "ai-00a-ml-math-optimization-foundations",
                    "ai-00b-neural-transformer-foundations",
                    "sys-00a-computer-arch-os-foundations",
                    "sys-00b-compilers-db-foundations",
                    "net-00a-networking-tcpip-http-foundations",
                    "sec-00a-security-crypto-web-foundations",
                    "dist-00a-distributed-blockchain-foundations",
                    "fin-00a-accounting-money-markets-foundations",
                    "eng-00a-electricity-power-foundations",
                    "eng-00b-semiconductor-tech-econ-foundations",
                    "swe-00-index",
                    "swe-00a-software-stack-foundations",
                    "swe-01-frontend-client-boundaries",
                    "swe-02-backend-api-reliability",
                    "swe-03-app-archetypes-boundaries",
                    "swe-04-privacy-compliance-production",
                    "swe-05-docker-deployment-engineering",
                    "swe-06-file-formats-and-serialization",
                    "swe-07-observability-sre-debugging",
                    "swe-08-git-architecture-cicd",
                    "swe-09-time-money-unicode-verification",
                    "ai-08-refusal-geometry-steering",
                    "ai-09-agents-context-evals",
                    "ai-10-multimodal-diffusion-flow",
                    "ai-11-distributed-training-disaggregated-serving",
                    "ai-12-classical-ml-recsys-ab-testing",
                    "sys-06-sqlite-embedded-databases",
                    "sys-07-programming-languages-landscape",
                    "sys-08-data-structures-cache-algorithms",
                    "sys-09-storage-ssd-fs-object",
                    "sys-10-olap-vectorized-lakehouse",
                    "net-05-cdn-api-protocols-webrtc",
                    "net-06-cloud-vpc-lb-mesh-wireless",
                    "sec-07-secrets-kms-tee-pets",
                    "sec-08-memory-safety-pqc-migration",
                    "dist-03-caching-messaging-event-driven",
                    "dist-04-distributed-storage-sharding-crdt",
                    "dist-05-stream-processing-watermarks-snapshots",
                    "dist-06-kubernetes-control-plane-scheduling",
                    "fin-03-derivatives-risk-macro-cycles",
                    "fin-04-corporate-finance-valuation-unit-econ",
                    "eng-03-datacenter-cooling-storage-economics",
                    "math-00-index",
                    "math-00a-probability-stats-foundations",
                    "math-01-queuing-theory-capacity",
                    "math-02-control-theory-feedback-stability",
                    "math-03-causal-inference-game-optimization",
                    "atlas-02-mindmap-thinking-chains",
                }.issubset(roadmap_rel)
            )
            # Verify Foundation -> Deep Dive DAG prerequisites across all 8 domains
            for deep_id, expected_found_id in (
                ("ai-01-higher-matrices", "ai-00a-ml-math-optimization-foundations"),
                ("ai-02-multilayer-geometry", "ai-00b-neural-transformer-foundations"),
                ("ai-08-refusal-geometry-steering", "ai-02-multilayer-geometry"),
                ("ai-09-agents-context-evals", "ai-05-modern-rag"),
                ("ai-10-multimodal-diffusion-flow", "ai-00b-neural-transformer-foundations"),
                ("sys-01-os-vm-and-high-perf-io", "sys-00a-computer-arch-os-foundations"),
                ("found-01-compilers-llvm-memory-models", "sys-00b-compilers-db-foundations"),
                ("net-04-postgres-supabase-internals", "sys-00b-compilers-db-foundations"),
                ("sys-06-sqlite-embedded-databases", "sys-00b-compilers-db-foundations"),
                ("sys-07-programming-languages-landscape", "sys-00b-compilers-db-foundations"),
                ("sys-08-data-structures-cache-algorithms", "sys-00a-computer-arch-os-foundations"),
                ("sys-09-storage-ssd-fs-object", "sys-01-os-vm-and-high-perf-io"),
                ("net-01-tcp-udp-congestion-quic", "net-00a-networking-tcpip-http-foundations"),
                ("net-05-cdn-api-protocols-webrtc", "net-02-bgp-dns-nat-traversal"),
                ("sec-01-trust-boundary-zero-trust", "sec-00a-security-crypto-web-foundations"),
                ("sec-07-secrets-kms-tee-pets", "sec-02-applied-crypto-pki-tls"),
                ("soc-02-consensus-and-mechanism-design", "dist-00a-distributed-blockchain-foundations"),
                ("dist-03-caching-messaging-event-driven", "dist-00a-distributed-blockchain-foundations"),
                ("dist-04-distributed-storage-sharding-crdt", "soc-02-consensus-and-mechanism-design"),
                ("soc-01-money-and-global-clearing", "fin-00a-accounting-money-markets-foundations"),
                ("found-03-market-microstructure-amm", "fin-00a-accounting-money-markets-foundations"),
                ("fin-03-derivatives-risk-macro-cycles", "found-03-market-microstructure-amm"),
                ("found-02-power-grids-electricity-markets", "eng-00a-electricity-power-foundations"),
                ("soc-03-tech-standards-and-chip-supply-chain", "eng-00b-semiconductor-tech-econ-foundations"),
                ("eng-03-datacenter-cooling-storage-economics", "found-02-power-grids-electricity-markets"),
                ("swe-01-frontend-client-boundaries", "swe-00a-software-stack-foundations"),
                ("swe-02-backend-api-reliability", "swe-00a-software-stack-foundations"),
                ("swe-03-app-archetypes-boundaries", "swe-01-frontend-client-boundaries"),
                ("swe-04-privacy-compliance-production", "swe-03-app-archetypes-boundaries"),
                ("swe-05-docker-deployment-engineering", "sys-02-containers-virtualization-and-ebpf"),
                ("swe-06-file-formats-and-serialization", "sys-00a-computer-arch-os-foundations"),
                ("swe-07-observability-sre-debugging", "swe-02-backend-api-reliability"),
                ("swe-08-git-architecture-cicd", "swe-00a-software-stack-foundations"),
                ("swe-09-time-money-unicode-verification", "swe-06-file-formats-and-serialization"),
                ("ai-11-distributed-training-disaggregated-serving", "ai-04-training-inference"),
                ("ai-12-classical-ml-recsys-ab-testing", "ai-00a-ml-math-optimization-foundations"),
                ("sys-10-olap-vectorized-lakehouse", "sys-09-storage-ssd-fs-object"),
                ("net-06-cloud-vpc-lb-mesh-wireless", "net-03-vps-netstack-reverse-proxy"),
                ("sec-08-memory-safety-pqc-migration", "sec-02-applied-crypto-pki-tls"),
                ("dist-05-stream-processing-watermarks-snapshots", "dist-03-caching-messaging-event-driven"),
                ("dist-06-kubernetes-control-plane-scheduling", "soc-02-consensus-and-mechanism-design"),
                ("fin-04-corporate-finance-valuation-unit-econ", "fin-00a-accounting-money-markets-foundations"),
                ("math-01-queuing-theory-capacity", "math-00a-probability-stats-foundations"),
                ("math-02-control-theory-feedback-stability", "math-01-queuing-theory-capacity"),
                ("math-03-causal-inference-game-optimization", "math-00a-probability-stats-foundations"),
                ("atlas-02-mindmap-thinking-chains", "atlas-00-radar"),
            ):
                chain = retriever.get_logic_chain(deep_id)
                self.assertIsNotNone(chain)
                up = {item["doc_id"] for item in chain["upstream_prerequisites"]}
                self.assertIn(expected_found_id, up, f"{deep_id} missing foundational prerequisite {expected_found_id}")
            # Verify all 8 domain indexes and the global atlas mindmap monograph embed Mermaid mindmaps
            for mm_rel in (
                "00-atlas/02-global-mindmap-and-thinking-chains.md",
                "01-ai-llm/00-ai-llm-index.md",
                "02-systems-compilers/00-systems-compilers-index.md",
                "03-network-data/00-network-data-index.md",
                "04-security-trust/00-security-trust-index.md",
                "05-distributed-web3/00-distributed-web3-index.md",
                "06-finance-markets/00-finance-markets-index.md",
                "07-energy-industry/00-energy-industry-index.md",
                "08-software-engineering/00-software-engineering-index.md",
                "09-math-stats-decisions/00-math-stats-decisions-index.md",
            ):
                mm_text = (DEFAULT_KNOWLEDGE_DIR / mm_rel).read_text(encoding="utf-8")
                self.assertIn("```mermaid\nmindmap", mm_text, f"Missing Mermaid mindmap in {mm_rel}")
            for idx_id in all_topic_indices:
                idx_rel = {item["doc_id"] for item in retriever.get_logic_chain(idx_id)["related"]}
                expected_peers = set(all_topic_indices) - {idx_id}
                self.assertTrue(
                    expected_peers.issubset(idx_rel),
                    f"Topic index {idx_id} missing symmetric links to {expected_peers - idx_rel}",
                )


if __name__ == "__main__":
    unittest.main()
