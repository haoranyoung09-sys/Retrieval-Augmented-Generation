# 个人前沿知识 RAG 仓库（打破“未知的未知”知识壁垒）

> **核心理念**：现代社会真正的知识不平权，往往不是“搜不到基础定义”，而是**根本不知道某个底层机制存在，因此提不出那个关键问题**。本仓库刻意跳过随手可查的 101 科普，专门沉淀**高杠杆、跨层耦合、带知识导图与因果逻辑链**的深层技术与现代运转机制，并自带**零依赖、本地离线可运行**的混合 RAG 检索引擎。

## 1. 仓库形态与设计特点

- **双态合一**：既是用标准 Markdown + Mermaid 导图组织的结构化知识库（兼容 GitHub / Obsidian / VS Code 零门槛阅读），又自带纯 Python 3 标准库实现的离线混合检索引擎（无需 `pip install`，无需付费 API）。
- **直击高阶链条**：每篇专题文档均显式列出「跳过的基础 vs 深挖的隐藏层」、Mermaid 因果图谱、精确数值/几何直觉与真实工程卡壳诊断，并通过 Frontmatter 元数据（`prerequisites` / `related`）自动串联成可追溯的知识逻辑链图谱。
- **为多阶段持续生长而设计**：本地 SQLite 索引支持基于 SHA-256 的增量更新——后续阶段新增文档后只需执行 `python rag.py index`，毫秒级完成同步。

```mermaid
flowchart LR
    MD["knowledge/ 深度 Markdown 知识库<br/>Frontmatter + Mermaid 导图 + 语义分块"] --> IDX["rag.py index<br/>结构感知分块 + SHA-256 增量 SQLite 索引"]
    IDX --> RET["rag.py query / export / chain<br/>BM25+ + 字符 N-gram TF-IDF + RRF 融合<br/>+ 中英概念桥接 + 逻辑链图谱追溯"]
    RET --> HUMAN["直接离线阅读<br/>定位精确行号与前置依赖"]
    RET --> LLM["一键导出防幻觉上下文包<br/>粘贴给任意本地/云端 LLM"]
```

---

## 2. 五阶段演进蓝图与当前进度

| 阶段 | 目录 | 状态 | 覆盖内容 |
| :---: | :--- | :---: | :--- |
| **阶段 1** | `knowledge/00-atlas/`<br/>`knowledge/01-ai-llm/`<br/>`rag_tool/` | **已交付** | 全局“未知的未知”知识总地图、五阶段盲区清单、**AI / 大模型深层原理链（5 篇深潜 + 总导图）**、离线混合 RAG 工具 |
| **阶段 2** | `knowledge/02-network-infra/` | **已交付** | 现代网络协议深水区（BDP / BBR / QUIC）、BGP/DNS/NAT 穿透与 WireGuard-DERP、VPS 网络栈与反向代理、PostgreSQL 内核与 Supabase 底层（MVCC/WAL/RLS/连接池） |
| **阶段 3** | `knowledge/03-security-trust/` | **已交付** | 信任边界与零信任（STRIDE / PDP-PEP / 爆炸半径）、现代应用密码学与 PKI/TLS/mTLS、OAuth/OIDC/PKCE/JWT/Passkeys 与 RBAC-ABAC-ReBAC、系统级漏洞机理与防护（含 AI 间接提示词注入、云 SSRF/IMDSv2、浏览器边界与供应链安全；严格防御视角，不收录攻击武器） |
| **阶段 4** | `knowledge/04-systems-hardware/` | **已交付** | OS 虚拟内存（多级页表/TLB/HugePages/CoW）、`epoll`/`io_uring`、Page Cache 脏页/`fsync` 与零拷贝 DMA；Linux 容器隔离（Namespaces/Cgroups v2/OverlayFS/seccomp-bpf）、gVisor vs Firecracker MicroVM/KVM 与 eBPF（Verifier+JIT/XDP/Cilium）；GPU SIMT/SM/Warp/分支发散、SRAM Bank Conflict/HBM Memory Coalescing、Tensor Core/Kernel Fusion/Triton 与 NVLink/RDMA 互连墙 |
| **阶段 5** | `knowledge/05-society-finance/` | **已交付** | 现代货币派生（贷款创造存款/Basel III/双层货币与利率走廊/SVB 挤兑）与全球清算（SWIFT/代理行 Nostro-Vostro/RTGS/CLS PvP/证券 CCP）、分布式共识与拜占庭博弈（FLP/CAP-PACELC/Raft-Fencing Token/BFT $3f+1$/PoW-PoS Slashing/MEV-PBS 对比 HFT）、科技生态权力结构与全球半导体供应链（SEP-FRAND/开源协议云博弈/Egress Fee 与 CUDA 锁定/EDA→EUV→代工→CoWoS-HBM） |
| **阶段 6** | `knowledge/06-web-data-and-anti-abuse/`<br/>`scripts/polite_crawler_template.py` | **已交付** | 合规 Web 采集与 RAG 语料清洗入库链（API/RSS/Sitemap/RFC 9309 `robots.txt`/URL Frontier/`ETag` 304/SimHash-MinHash/DOM 去噪）、纯防御与原理视角的现代 Web Bot 防护与密码学证明架构（JA3-JA4/HTTP2 指纹/PoW 阻尼/Privacy Pass 盲签名/Web Bot Auth）、配套零依赖合规采集模板，以及阶段 3 补充的检测工程与应急响应体系（`sec-05`） |
| **阶段 7** | `knowledge/07-deep-foundations/`<br/>`rag_tool/embeddings.py` | **已交付** | 现代文明三大极隐秘深层底座（**编译器/LLVM-MLIR/JIT/内存模型**、**交流电网同步惯量/LMP 电力市场/AI 电力墙**、**金融微观结构 CLOB/逆向选择/冲击成本/AMM LVR**），以及**可选本地 Ollama / 云端 OpenAI-Gemini 稠密向量三路 RRF 融合升级** |
| **阶段 8** | `knowledge/08-compression-and-web3/` | **已交付** | **大模型极致压缩工程**（AWQ/GPTQ/SmoothQuant/QuaRot Hadamard 旋转/BitNet 1.58-bit 量化；暗知识、正反向 KL、On-Policy 与 R1 推理链蒸馏；MoE 细粒度+共享专家与无辅助损失路由；2:4 稀疏、TIES/DARE 模型合并、Upcycling/Minitron/MoD）与**现代区块链全栈底层**（UTXO vs Account、MPT/Verkle、EVM 存储与重入、Optimistic vs ZK-SNARK/STARK、2D 纠删码 DAS/EIP-4844 Blobs、ERC-4337 与跨链桥） |

### 阶段 1 已交付知识直达导航

- **全局地图与蓝图**
  - [全局“未知的未知”知识总地图与隐性壁垒雷达](knowledge/00-atlas/00-unknown-unknowns-radar.md)
  - [五阶段个人知识库演进清单与各阶段盲区地图](knowledge/00-atlas/01-five-stage-roadmap.md)
- **专题一：AI / 大模型深层原理链**
  - [00｜专题一总导图：AI / 大模型完整因果链](knowledge/01-ai-llm/00-ai-llm-index.md)
  - [01｜高阶矩阵、张量变换与低秩分解机制](knowledge/01-ai-llm/01-higher-order-matrices-and-tensors.md)（Einsum 步长、SVD/LoRA 本征维度、SwiGLU、谱范数与鞍点）
  - [02｜多层矩阵堆叠、残差流与表示几何](knowledge/01-ai-llm/02-multilayer-matrices-and-representation-geometry.md)（残差流总线、Logit Lens、叠加假说 Superposition & SAE、归纳头、RMSNorm 几何）
  - [03｜注意力动力学、位置几何与长上下文突破链](knowledge/01-ai-llm/03-attention-geometry-and-long-context.md)（Attention Sink、FlashAttention 显存搬运墙、RoPE/YaRN、MHA→GQA→MLA 矩阵吸收、SSM/Mamba）
  - [04｜训练动力学、对齐链条与推理系统物理瓶颈](knowledge/01-ai-llm/04-training-alignment-and-inference-systems.md)（Scaling Laws、Grokking、BF16/AdamW 显存账本、分布式并行、DPO/GRPO、Roofline 模型、PagedAttention、投机采样、量化离群通道）
  - [05｜现代 RAG 深层架构、检索底层与幻觉控制链](knowledge/01-ai-llm/05-modern-rag-retrieval-and-hallucination-control.md)（BM25+RRF、HNSW/IVF-PQ、ColBERT/Rerank、父子分块、幻觉防线、RAG Triad）

### 阶段 2 已交付知识直达导航

- **专题二：现代网络、基础设施与后端底层**
  - [00｜专题二总导图：现代网络、基础设施与后端底层完整因果链](knowledge/02-network-infra/00-network-infra-index.md)
  - [01｜传输层深水区：TCP/UDP 拥塞控制、队头阻塞与 QUIC 演进链](knowledge/02-network-infra/01-tcp-udp-congestion-and-quic.md)（BDP 带宽时延积、Bufferbloat、CUBIC vs BBR、两层 HOL、QUIC/HTTP/3、0-RTT 与连接迁移）
  - [02｜公网路由、DNS 权威链与 NAT 穿透组网底层机制](knowledge/02-network-infra/02-bgp-dns-and-nat-traversal.md)（AS/BGP 策略选路、Anycast/RPKI、DNS 权威链与 ECS/DoH/DNSSEC、CGNAT/对称型 NAT 打洞、STUN/TURN/ICE、WireGuard 与 DERP）
  - [03｜VPS 生产网络栈、Netfilter/Conntrack 与反向代理流量治理](knowledge/02-network-infra/03-vps-netstack-and-reverse-proxy.md)（Netfilter 五钩子与 Docker 绕过 UFW、`nf_conntrack`、SYN/Accept 队列、`TIME_WAIT`、SNI/ALPN/ECH、SSE 流式缓冲大坑与热重载）
  - [04｜现代后端与数据库内核：PostgreSQL 存储引擎、MVCC/WAL 与 Supabase 架构拆解](knowledge/02-network-infra/04-postgres-and-supabase-internals.md)（B+Tree vs LSM-Tree、堆表与 HOT、MVCC/写偏斜/Vacuum 膨胀、WAL 与 CDC 复制槽、PostgREST/JWT+RLS/Supavisor 连接池与 `pgvector` 多租户 RAG）

### 阶段 3 已交付知识直达导航

- **专题三：网络安全与攻防底层认知（防御与机制视角）**
  - [00｜专题三总导图：网络安全与攻防底层认知完整因果链](knowledge/03-security-trust/00-security-trust-index.md)
  - [01｜信任边界、威胁建模与零信任纵深防御体系](knowledge/03-security-trust/01-trust-boundary-and-zero-trust.md)（隐式信任谬误、攻击面拆解、STRIDE 威胁建模、NIST 零信任 PDP/PEP 与 SPIFFE/BeyondCorp、Fail-Closed 与爆炸半径隔离）
  - [02｜现代应用密码学工程与 PKI/TLS 信任链深解](knowledge/03-security-trust/02-applied-crypto-and-pki-tls.md)（AEAD 与 Nonce 复用灾难、ECDH/X25519 与 PFS、TLS 1.3 握手与降级消除、PKI/CA/CT/OCSP 缺陷与 mTLS、Argon2id/HKDF 与时序侧信道防线）
  - [03｜现代身份认证与授权信任链：OAuth/OIDC、JWT 陷阱、Passkeys 与权限模型](knowledge/03-security-trust/03-identity-oauth-jwt-and-access-control.md)（OAuth 2.0 + OIDC + PKCE、JWT 签名陷阱与密钥混淆、Refresh Token Rotation + 复用检测与 BFF、WebAuthn/Passkeys 防钓鱼、RBAC/ABAC/ReBAC 与 Zanzibar Zookie）
  - [04｜攻防视角下的系统级漏洞机理与纵深防护](knowledge/03-security-trust/04-system-vulns-and-defense-mechanisms.md)（代码与数据通道隔离及 AI Indirect Prompt Injection、云 SSRF 与 IMDSv2、IDOR/BOLA、SOP/CORS/CSRF/SameSite/XSS-CSP 真实边界、供应链 SBOM/SLSA/Sigstore 与防篡改审计）
  - [05｜安全评估框架、检测工程与应急响应底层体系](knowledge/03-security-trust/05-adversary-models-detection-and-ir.md)（Cyber Kill Chain 与 MITRE ATT&CK 防守覆盖映射、身份权限图谱剪枝、CVSS vs EPSS/KEV、痛点金字塔与 Sigma/金丝雀诱饵、NIST 应急响应与易失取证）

### 阶段 4 已交付知识直达导航

- **专题四：现代计算机系统与算力硬件栈**
  - [00｜专题四总导图：现代计算机系统与算力硬件栈完整因果链](knowledge/04-systems-hardware/00-systems-hardware-index.md)
  - [01｜操作系统内核、虚拟内存与高性能 IO 底层机制](knowledge/04-systems-hardware/01-os-virtual-memory-and-high-perf-io.md)（多级页表/TLB/HugePages/CoW、Syscall 与 KPTI、`epoll` LT/ET 到 `io_uring` 共享环形队列、Page Cache 脏页与 `fsync` 尾延迟、`sendfile`/SG-DMA/kTLS 零拷贝）
  - [02｜容器不是虚拟机：Linux 隔离底层、虚拟化边界与 eBPF 革命](knowledge/04-systems-hardware/02-containers-virtualization-and-ebpf.md)（Namespaces、Cgroups v2 CFS 节流/OOM Killer/PSI、OverlayFS Copy-Up、Capabilities/seccomp-bpf、gVisor vs Firecracker MicroVM/KVM、eBPF Verifier+JIT 与 XDP/Cilium）
  - [03｜GPU 硬件物理、SIMT 并行计算与算力互连墙](knowledge/04-systems-hardware/03-gpu-architecture-and-memory-wall.md)（CPU 延迟 vs GPU 吞吐、SM/Warp/分支发散/Occupancy、Register→SRAM Bank Conflict→L2→HBM Memory Coalescing、Tensor Core MMA、Kernel Fusion/Triton 与 NVLink/GPUDirect RDMA）

### 阶段 5 已交付知识直达导航（五阶段蓝图全量收官）

- **专题五：现代社会与金融/科技运转的隐性机制**
  - [00｜专题五总导图：现代社会与金融/科技运转的隐性机制完整因果链](knowledge/05-society-finance/00-society-finance-index.md)
  - [01｜现代货币创造与全球清算金融基础设施](knowledge/05-society-finance/01-modern-money-and-global-clearing.md)（商业银行“贷款创造存款”复式记账与 Basel III 约束、双层货币与利率走廊/Repo/久期错配挤兑、清算 vs 结算最终性、SWIFT 报文 vs 代理行 Nostro/Vostro 与 RTGS、Herstatt 风险与 CLS PvP、T+1/T+2 证券 CCP 清算所）
  - [02｜分布式系统共识、拜占庭博弈与机制设计](knowledge/05-society-finance/02-distributed-consensus-and-mechanism-design.md)（FLP 不可能性、CAP 真实含义与 PACELC 定理、Raft/Multi-Paxos 多数派交集与 ReadIndex/Lease Read/Fencing Token、BFT $3f+1$ 鸽巢证明、女巫攻击与 PoW/PoS Slashing、激励相容机制设计与 MEV/PBS 对比传统 HFT）
  - [03｜现代科技生态隐性权力结构与全球半导体算力供应链](knowledge/05-society-finance/03-tech-standards-and-chip-supply-chain.md)（IETF/IEEE/W3C/3GPP 与 SEP/FRAND 专利池、MIT/Apache-2.0/GPL/AGPL/BSL/SSPL 与云巨头博弈、网络效应/数据引力/Egress Fee 与 CUDA 生态锁定、EDA→EUV 光刻→先进代工→CoWoS 封装与 HBM 堆叠拓扑）

### 阶段 6 已交付扩展导航（Web 采集工程、Bot 防护架构与合规模板）

- **专题六：现代 Web 数据采集工程、Bot 防护架构与合规 RAG 入库链**
  - [00｜专题六总导图：现代 Web 数据采集工程与 Bot 防护架构](knowledge/06-web-data-and-anti-abuse/00-web-data-index.md)
  - [01｜合规网络采集工程、增量调度与 RAG 语料清洗入库链](knowledge/06-web-data-and-anti-abuse/01-compliant-web-crawling-and-rag-ingestion.md)（API/RSS/Sitemap/JSON-LD 优先、RFC 9309 `robots.txt`、URL Frontier 礼貌限速、HTTP `ETag`/`304` 增量同步、SimHash/MinHash 去重与 DOM 去噪）
  - [02｜现代 Web Bot 防护、验证挑战与密码学身份证明架构](knowledge/06-web-data-and-anti-abuse/02-web-bot-defense-and-attestation-architecture.md)（纯防御与原理视角：IP/ASN、TLS JA3/JA4 与 HTTP/2 指纹、CAPTCHA 与应用层 PoW 阻尼、Privacy Pass RFC 9576 盲签名与 FCrDNS/Web Bot Auth）
  - **可运行合规脚本模板**：[scripts/polite_crawler_template.py](scripts/polite_crawler_template.py)（零依赖 Python 标准库实现：严格遵守 `robots.txt`、令牌桶限速、`ETag` 304 缓存、`429 Retry-After` 退避、遇 `401`/`403`/验证挑战页立即合规中止、导出待审阅 RAG Frontmatter Markdown）

### 阶段 7 已交付扩展导航（三大深层底座 + 稠密向量检索升级）

- **专题七：现代文明三大极隐秘深层底座**
  - [00｜专题七总导图：编译器、能源电网与金融微观结构](knowledge/07-deep-foundations/00-deep-foundations-index.md)
  - [01｜编译器底层、LLVM/MLIR、JIT 优化与硬件内存模型](knowledge/07-deep-foundations/01-compilers-llvm-jit-and-memory-models.md)（SSA/Phi、别名分析与 SIMD、UB 优化陷阱、MLIR AI 编译方言、V8/JVM 内联缓存去优化、Store Buffer / Acquire-Release 与 False Sharing）
  - [02｜现代交流电网物理、同步惯量、节点电力市场与 AI 算力电力墙](knowledge/07-deep-foundations/02-power-grids-inertia-and-electricity-markets.md)（50Hz/60Hz 同步惯量、构网型逆变器、无功电压崩溃、UFLS 与黑启动、Merit Order/LMP/负电价、AI 集群并网队列与百兆瓦脉冲负荷）
  - [03｜金融市场微观结构：限价订单簿、做市商逆向选择、冲击成本与 AMM LVR](knowledge/07-deep-foundations/03-financial-market-microstructure-and-amm.md)（CLOB 价差三分解、逆向选择与毒流 VPIN、Avellaneda-Stoikov 库存偏斜、平方根冲击定律与 Almgren-Chriss/暗池、Uniswap 集中流动性与 LVR 再平衡损失）

### 阶段 8 已交付扩展导航（大模型极致压缩与现代区块链底层全栈）

- **专题八：大模型极致压缩工程（量化/蒸馏/MoE）与现代区块链底层全栈**
  - [00｜专题八总导图：模型压缩工程与现代区块链底层全栈](knowledge/08-compression-and-web3/00-compression-and-web3-index.md)
  - [01｜大模型低比特量化底层物理：离群通道、AWQ/GPTQ/SmoothQuant、旋转消除与 1.58-bit](knowledge/08-compression-and-web3/01-llm-quantization-and-extreme-bit-compression.md)（NF4 双重量化、6.7B+ 激活离群通道、SmoothQuant/GPTQ/AWQ、QuaRot/SpinQuant Hadamard 旋转消除、QAT/STE、MXFP8/NVFP4/BitNet 1.58-bit 与反量化 Roofline）
  - [02｜模型蒸馏深层机理、MoE 稀疏专家架构与前沿模型压缩全景](knowledge/08-compression-and-web3/02-model-distillation-moe-and-compression-frontiers.md)（暗知识软标签、Forward vs Reverse KL、On-Policy 与 R1 推理链蒸馏、模型坍塌；MoE 细粒度+共享专家、路由坍塌与无辅助损失动态偏置、显存悖论；2:4 硬件稀疏、ShortGPT、Task Arithmetic/TIES/DARE 零训练模型合并、Sparse Upcycling、Minitron 与 MoD）
  - [03｜现代区块链底层全栈：状态树、EVM 物理、零知识证明与模块化 Rollup 架构](knowledge/08-compression-and-web3/03-blockchain-internals-zk-and-modular-rollups.md)（UTXO vs Account、MPT 状态爆炸与 Verkle 树、EVM Storage Slot/Gas/重入/`delegatecall`、Optimistic 二分防欺诈 vs ZK-Rollup、ZK-SNARK/KZG vs ZK-STARK/FRI 第一性直觉、DA 扣留与 2D 纠删码 DAS/EIP-4844 Blobs、ERC-4337 账户抽象与跨链桥安全模型）

---

## 3. 本地离线检索工具快速上手（仅需 Python 3.10+）

无需安装任何第三方依赖包，在仓库根目录直接运行：

```powershell
# 1. 首次构建（或后续新增文档后增量同步）本地 SQLite 索引
python rag.py index

# 2. 中英文混合检索（自动返回源文件精确行号 + 前置/下游知识逻辑链）
python rag.py query "为什么 LoRA 低秩微调只改很少参数就有效"
python rag.py query "FlashAttention 为什么更快" -k 3 --context
python rag.py query "residual stream superposition" --format markdown

# 3. 按阶段 / 领域 / 标签精准过滤
python rag.py query "显存带宽瓶颈" --stage 1 --domain ai-llm --tag roofline
python rag.py query "为什么两台设备不能 P2P 直连" --stage 2 --domain network-infra
python rag.py query "为什么 AES-GCM Nonce 绝对不能复用" --stage 3 --domain security-trust
python rag.py query "为什么多租户不可信代码不能只用 Docker 容器隔离" --stage 4 --domain systems-hardware
python rag.py query "GPU Shared Memory Bank Conflict Memory Coalescing" --stage 4 --domain systems-hardware
python rag.py query "为什么跨境汇款要等两三天且层层扣费 SWIFT 代理行" --stage 5 --domain society-finance
python rag.py query "为什么异步拜占庭容错 BFT 必须 3f+1 节点" --stage 5 --domain society-finance
python rag.py query "CoWoS 硅中介层 EUV 光刻机 CUDA 生态锁定" --stage 5 --domain society-finance

# 4. 导出可直接粘贴给任意大模型的防幻觉溯源 RAG 上下文包
python rag.py export "为什么单并发大模型生成很慢，以及如何加速" -k 4

# 5. 追踪任意知识节点的完整上下游逻辑链（支持输出 Mermaid 图）
python rag.py chain ai-02-multilayer-geometry --format markdown
python rag.py chain net-04-postgres-supabase-internals --format markdown
python rag.py chain sec-04-system-vulns-and-defense --format markdown
python rag.py chain sys-03-gpu-architecture-and-memory-wall --format markdown
python rag.py chain soc-03-tech-standards-and-chip-supply-chain --format markdown

# 6. 查看全部文档清单、索引统计，或进入离线交互式检索台
python rag.py list
python rag.py stats
python rag.py interactive

# 7. （可选）升级三路混合稠密向量检索（零 pip 依赖，原生支持本地 Ollama / OpenAI 兼容 / Gemini）
# 方式 A：本地 Ollama（推荐先执行 `ollama pull bge-m3` 或 `ollama pull nomic-embed-text`）
python rag.py embed --provider ollama --model bge-m3
python rag.py query "为什么编译器会把我的安全检查代码删掉" --dense --embed-provider ollama --embed-model bge-m3

# 方式 B：云端 OpenAI 兼容端点（支持 OpenAI / SiliconFlow / DashScope / vLLM 等）
# $env:OPENAI_API_KEY="sk-..."
python rag.py embed --provider openai --model text-embedding-3-small --base-url https://api.openai.com/v1
python rag.py query "AI 数据中心为什么卡在电力并网而不是显卡" --dense --embed-provider openai --embed-model text-embedding-3-small

# 方式 C：Google Gemini Embedding API
# $env:GEMINI_API_KEY="AIza..."
python rag.py embed --provider gemini --model text-embedding-004
python rag.py interactive --dense --embed-provider gemini --embed-model text-embedding-004
```

---

## 4. 后续自定义专题扩充方式（阶段 6+）

原始五阶段蓝图已全部交付闭环；你随时可以按以下三步平滑扩展个人自定义专题（如生物医药、能源电网、法律合规、量化交易等）：

1. 复制 [knowledge/TEMPLATE.md](knowledge/TEMPLATE.md) 到新建专题目录（如 `knowledge/06-custom-topic/`），移除 `index: false` 并填写唯一 `id`、`stage: 6`、`domain`、`prerequisites` 与 `related`。
2. 如引入全新中英核心术语，按需在 `rag_tool/synonyms.json` 补充同义桥接词组（注意避免与现有词组跨组冲突）。
3. 运行 `python rag.py index` 即可自动增量更新索引并接入全局逻辑链图谱（如需强制全量重建可加 `--full`）。

---

## 5. 目录结构与自动化测试

```text
.
├── README.md                  # 项目入口与快速上手指南
├── rag.py                     # 零依赖离线 RAG 命令行入口
├── knowledge/                 # 结构化 Markdown 知识库（五阶段全量交付）
│   ├── TEMPLATE.md            # 阶段 6+ 自定义专题文档编写标准模板
│   ├── 00-atlas/              # 全局未知的未知地图与 5 阶段蓝图
│   ├── 01-ai-llm/             # 阶段 1：AI / 大模型深层原理链
│   ├── 02-network-infra/      # 阶段 2：现代网络、基础设施与后端底层
│   ├── 03-security-trust/     # 阶段 3：网络安全与攻防底层认知（防御视角）
│   ├── 04-systems-hardware/   # 阶段 4：现代计算机系统与算力硬件栈
│   ├── 05-society-finance/    # 阶段 5：现代社会与金融/科技运转的隐性机制
│   ├── 06-web-data-and-anti-abuse/ # 阶段 6：合规 Web 采集、Bot 防护架构与 RAG 入库链
│   ├── 07-deep-foundations/   # 阶段 7：编译器/LLVM、能源电网与金融微观结构
│   └── 08-compression-and-web3/ # 阶段 8：大模型极致压缩（量化/蒸馏/MoE）与区块链底层全栈
├── scripts/                   # 零依赖配套工程脚本
│   └── polite_crawler_template.py # 合规网页采集与 RAG Markdown 草稿导出模板
├── rag_tool/                  # 纯 Python 标准库混合检索引擎
│   ├── config.py              # 检索权重、分块阈值与停用词
│   ├── embeddings.py          # 零依赖本地 Ollama / OpenAI 兼容 / Gemini 稠密向量客户端
│   ├── synonyms.json          # 可扩展中英双语概念映射词典
│   ├── tokenizer.py           # 中英双语词元化 + 字符 N-gram + 概念桥接
│   ├── parser.py              # Markdown Frontmatter / 标题树 / 代码块保护解析器
│   ├── chunker.py             # 结构感知分层分块与上下文前置注入
│   ├── storage.py             # SQLite 持久化与 SHA-256 增量索引
│   ├── retriever.py           # BM25+ + TF-IDF Cosine + RRF + 逻辑链图谱 + 导出
│   └── cli.py                 # 完整子命令与交互式终端
└── tests/                     # 零依赖 unittest 自动化测试套件
```

运行全量自动化测试（检验解析器边界、分块、双语检索排序、增量索引更新/删除以及整个知识库链接与元数据完整性）：

```powershell
python -m unittest discover -s tests -v
```
