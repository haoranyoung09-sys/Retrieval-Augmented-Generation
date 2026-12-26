---
id: atlas-01-roadmap
title: 五阶段个人知识库演进清单与各阶段盲区地图
stage: 1
domain: atlas
status: complete
difficulty: foundational-meta
tags: [roadmap, curriculum, ai-llm, networking, vps, supabase, security, systems, gpu, finance]
prerequisites: [atlas-00-radar]
related: [ai-00-index, ai-01-higher-matrices, ai-02-multilayer-geometry, ai-03-attention-long-context, ai-04-training-inference, ai-05-modern-rag, net-00-index, net-01-tcp-udp-congestion-quic, net-02-bgp-dns-nat-traversal, net-03-vps-netstack-reverse-proxy, net-04-postgres-supabase-internals, sec-00-index, sec-01-trust-boundary-zero-trust, sec-02-applied-crypto-pki-tls, sec-03-auth-oauth-jwt-passkeys, sec-04-system-vulns-and-defense, sec-05-adversary-models-detection-ir, sys-00-index, sys-01-os-vm-and-high-perf-io, sys-02-containers-virtualization-and-ebpf, sys-03-gpu-architecture-and-memory-wall, soc-00-index, soc-01-money-and-global-clearing, soc-02-consensus-and-mechanism-design, soc-03-tech-standards-and-chip-supply-chain, web-00-index, web-01-compliant-crawling-rag-ingestion, web-02-bot-defense-attestation, found-00-index, found-01-compilers-llvm-memory-models, found-02-power-grids-electricity-markets, found-03-market-microstructure-amm, cw3-00-index, cw3-01-llm-quantization, cw3-02-distillation-moe-frontiers, cw3-03-blockchain-zk-rollups]
summary: 明确本个人 RAG 仓库从阶段 1 到阶段 5 的完整知识演进清单，定义每个阶段“跳过的大众基础”与“重点沉淀的隐藏深层机制”，让后续多阶段持续扩充有清晰骨架。
---

# 五阶段个人知识库演进清单与各阶段盲区地图

本文是整座个人 RAG 知识库的施工蓝图。每一阶段都严格遵循**“跳过 101，只记录改变认知维度与工程破局能力的高阶链条”**原则。

## 0. 五阶段演进路线图

```mermaid
flowchart LR
    S1["阶段 1（已交付）<br/>AI / 大模型深层原理链<br/>+ 离线本地检索工具"]
    S2["阶段 2（已交付）<br/>现代网络、基础设施<br/>与后端底层架构"]
    S3["阶段 3（已交付）<br/>网络安全与攻防底层认知<br/>（防御与机制视角）"]
    S4["阶段 4（已交付）<br/>现代计算机系统<br/>与算力硬件栈"]
    S5["阶段 5（已交付）<br/>现代社会与金融/科技<br/>运转的隐性机制"]

    S1 --> S2 --> S3 --> S4 --> S5
```

| 阶段 | 专题目录 | 当前状态 | 核心目标 |
| :--- | :--- | :--- | :--- |
| **阶段 1** | `knowledge/00-atlas/` + `knowledge/01-ai-llm/` + `rag_tool/` | **已交付** | 建立全局盲区雷达、打通大模型从高阶矩阵到 RAG 系统的完整底层链，并交付零依赖离线检索引擎 |
| **阶段 2** | `knowledge/02-network-infra/` | **已交付** | 彻底看穿协议栈、公网路由、NAT 穿透、VPS 组网与 Supabase 类现代后端的数据库内核机制 |
| **阶段 3** | `knowledge/03-security-trust/` | **已交付** | 从系统防御与信任边界视角打通零信任建模、现代密码学与 PKI/TLS、OAuth/OIDC/JWT/Passkeys 认证授权链与系统级漏洞纵深防护 |
| **阶段 4** | `knowledge/04-systems-hardware/` | **已交付** | 贯通 OS 虚拟内存与高性能 IO、容器隔离与虚拟化边界及 eBPF、GPU SIMT 微架构与显存/互连物理墙，闭环解释软件性能撞上硬件天花板的物理真相 |
| **阶段 5** | `knowledge/05-society-finance/` | **已交付** | 揭示现代货币创造与全球清算、分布式共识与拜占庭博弈、以及技术标准、开源协议与半导体算力供应链的隐性权力拓扑 |

---

## 阶段 1：AI / 大模型深层原理链（已完整交付）

- **跳过的基础**：矩阵加法/乘法定义、导数/链式法则、反向传播入门、Python/PyTorch 基础 API、“什么是 Transformer”科普图。
- **已交付深层模块**：
  1. [AI / 大模型深层原理总导图](../01-ai-llm/00-ai-llm-index.md) (`ai-00-index`)
  2. [高阶矩阵、张量变换与低秩分解机制](../01-ai-llm/01-higher-order-matrices-and-tensors.md) (`ai-01-higher-matrices`) — 张量步长与 Einsum、SVD/有效秩与 LoRA 本征维度、SwiGLU 门控双线性、谱范数/条件数、高维鞍点与 Hessian 几何。
  3. [多层矩阵堆叠、残差流与表示几何](../01-ai-llm/02-multilayer-matrices-and-representation-geometry.md) (`ai-02-multilayer-geometry`) — 残差流共享总线视角、Logit Lens、叠加假说（Superposition）与稀疏自编码器（SAE）、归纳头（Induction Heads）与 QK/OV 回路、LayerNorm/RMSNorm 超球面几何。
  4. [注意力动力学、位置几何与长上下文突破](../01-ai-llm/03-attention-geometry-and-long-context.md) (`ai-03-attention-long-context`) — QKV 双线性内容寻址、Attention Sink、FlashAttention 的 SRAM/HBM IO 复杂度革命、RoPE 复平面旋转与 YaRN/NTK 外推、MHA→MQA→GQA→MLA（DeepSeek 低秩 KV 与吸收矩阵）、SSM/Mamba 混合架构。
  5. [训练动力学、对齐链条与推理系统物理瓶颈](../01-ai-llm/04-training-alignment-and-inference-systems.md) (`ai-04-training-inference`) — Chinchilla Scaling Laws 与过度训练范式、Double Descent 与 Grokking、BF16 与 AdamW 显存账本、DP/ZeRO/TP/PP/MoE 并行切分、SFT→RLHF/PPO→DPO→GRPO 对齐链、Roofline 模型下 Prefill vs Decode 物理差异、KV Cache + PagedAttention + 投机采样 + 量化离群通道。
  6. [现代 RAG 深层架构、检索底层与幻觉控制](../01-ai-llm/05-modern-rag-retrieval-and-hallucination-control.md) (`ai-05-modern-rag`) — 朴素 RAG 失败剖析、BM25 vs Bi-Encoder vs ColBERT vs Cross-Encoder、混合检索与 RRF、HNSW 与 IVF-PQ 索引底层、Contextual/Parent-Child 分块与查询改写、幻觉机理与 RAG Triad 评估闭环。
  7. **离线检索引擎**：`rag.py` + `rag_tool/`（纯 Python 标准库，SQLite 增量索引，支持中英文混合检索、逻辑链追溯与 LLM 上下文导出）。

---

## 阶段 2：现代网络、基础设施与后端底层（已完整交付）

> 对应你提到的实战触发点：TCP/UDP、搭建 VPS、后端 Supabase 等。

- **跳过的基础**：IP 地址与子网掩码入门、TCP 三次握手背诵、HTTP 状态码表、基础 CRUD SQL 写法。
- **已交付深层模块**：
  1. [现代网络、基础设施与后端底层总导图](../02-network-infra/00-network-infra-index.md) (`net-00-index`)
  2. [传输层深水区：TCP/UDP 拥塞控制、队头阻塞与 QUIC 演进链](../02-network-infra/01-tcp-udp-congestion-and-quic.md) (`net-01-tcp-udp-congestion-quic`) — BDP 带宽时延积与双窗口约束、Bufferbloat 与 CUBIC vs BBR 状态机、两层 HOL 队头阻塞、中间盒僵化、QUIC/HTTP/3 独立多路流、0-RTT 重放边界与 CID 连接迁移。
  3. [公网路由、DNS 权威链与 NAT 穿透组网底层机制](../02-network-infra/02-bgp-dns-and-nat-traversal.md) (`net-02-bgp-dns-nat-traversal`) — AS 与 BGP 商业策略选路/Anycast 任播/RPKI 防劫持、DNS 递归权威链与 ECS/DoH/DoT/DNSSEC 分工、CGNAT 与 RFC 4787 锥型 vs 对称型 NAT、STUN/TURN/ICE 打洞状态机、WireGuard 加密路由与 Tailscale DERP 中继覆盖网。
  4. [VPS 生产网络栈、Netfilter/Conntrack 与反向代理流量治理](../02-network-infra/03-vps-netstack-and-reverse-proxy.md) (`net-03-vps-netstack-reverse-proxy`) — Netfilter 五钩子与 Docker 绕过 UFW 根因、`nftables` 与 `nf_conntrack` 表满丢包、SYN/Accept 双队列与 `TIME_WAIT` 端口耗尽、Nginx/Caddy/Envoy 的 TLS 终止与 SNI/ALPN/ECH 分流、AI SSE 流式缓冲大坑与零停机热重载。
  5. [现代后端与数据库内核：PostgreSQL 存储引擎、MVCC/WAL 与 Supabase 架构拆解](../02-network-infra/04-postgres-and-supabase-internals.md) (`net-04-postgres-supabase-internals`) — B+Tree vs LSM-Tree 与堆表/HOT 优化、MVCC 快照隔离/写偏斜/`VACUUM` 膨胀与 XID 回卷、WAL 崩溃恢复/物理复制/CDC 逻辑复制槽、Supabase（Kong/PostgREST/GoTrue/JWT+RLS/Supavisor 事务级连接池）及 `pgvector` + RLS 多租户 RAG 联动。

---

## 阶段 3：网络安全与攻防底层认知（已完整交付）

> **原则声明**：严格保持防御视角、信任模型与系统原理认知，旨在让你看穿漏洞产生的结构性原因并构建纵深防御，**绝不收录可武器化攻击脚本或违法利用工具**。

- **跳过的基础**：“密码要设复杂一点”、防火墙开关教程、什么是 SQL 注入的表面定义。
- **已交付深层模块**：
  1. [网络安全与攻防底层认知总导图](../03-security-trust/00-security-trust-index.md) (`sec-00-index`)
  2. [信任边界、威胁建模与零信任纵深防御体系](../03-security-trust/01-trust-boundary-and-zero-trust.md) (`sec-01-trust-boundary-zero-trust`) — 城堡护城河隐式信任谬误、攻击面分解与 STRIDE 威胁建模、NIST 零信任架构（PDP/PEP 解耦、BeyondCorp、SPIFFE/SPIRE）、纵深防御瑞士奶酪模型、Fail-Closed 失败关闭与爆炸半径隔离。
  3. [现代应用密码学工程与 PKI/TLS 信任链深解](../03-security-trust/02-applied-crypto-and-pki-tls.md) (`sec-02-applied-crypto-pki-tls`) — AEAD（AES-GCM / ChaCha20-Poly1305）与 Nonce 复用灾难、ECDH/X25519 与前向保密 PFS、TLS 1.3 握手与降级消除、PKI/CA 信任根缺陷与 CAA/证书透明度 CT/OCSP-CRL 吊销演化、mTLS、Argon2id/HKDF 与恒定时间防时序侧信道。
  4. [现代身份认证与授权信任链：OAuth/OIDC、JWT 陷阱、Passkeys 与权限模型](../03-security-trust/03-identity-oauth-jwt-and-access-control.md) (`sec-03-auth-oauth-jwt-passkeys`) — OAuth 2.0 授权委托 vs OIDC 身份认证与 PKCE、JWT 签名校验陷阱（`alg: none`、RS256/HS256 密钥混淆、`kid/jku`）、短命 Access Token + Refresh Token Rotation 复用检测与 BFF、WebAuthn/Passkeys Origin 绑定免疫 AiTM 钓鱼、RBAC/ABAC/ReBAC（Google Zanzibar 与 Zookie 一致性）。
  5. [攻防视角下的系统级漏洞机理与纵深防护](../03-security-trust/04-system-vulns-and-defense-mechanisms.md) (`sec-04-system-vulns-and-defense`) — 控制/数据通道混淆统一本质（SQL 参数化、命令 `execve`、SSTI 及 AI 时代 Indirect Prompt Injection 间接提示词注入）、云原生 SSRF 与 IMDSv2/解析后 IP 拦截、IDOR/BOLA 根治、浏览器 SOP/CORS/CSRF/SameSite/XSS-CSP 真实边界、软件供应链（依赖混淆、SBOM、SLSA/Sigstore 验签）与 WORM 哈希链防篡改审计。

---

## 阶段 4：现代计算机系统与算力硬件栈（已完整交付）

- **跳过的基础**：二进制换算、CPU 有控制器/运算器、线程与进程概念背诵、Docker 入门命令与基础 GPU 科普。
- **已交付深层模块**：
  1. [现代计算机系统与算力硬件栈总导图](../04-systems-hardware/00-systems-hardware-index.md) (`sys-00-index`)
  2. [操作系统内核、虚拟内存与高性能 IO 底层机制](../04-systems-hardware/01-os-virtual-memory-and-high-perf-io.md) (`sys-01-os-vm-and-high-perf-io`) — 多级页表/TLB/HugePages vs THP、缺页中断与写时复制 CoW（Redis `bgsave` 内存炸弹）、Syscall/上下文切换与 KPTI 代价、从 `select`/`poll` 到 `epoll`（红黑树/就绪链表/LT-ET/磁盘假异步）再到 `io_uring` 共享无锁环形队列、Page Cache 脏页回写风暴与 `fsync` 尾延迟、数据库双缓冲/`O_DIRECT`、以及 `sendfile`/`splice`/SG-DMA/kTLS 零拷贝路径。
  3. [容器不是虚拟机：Linux 隔离底层、虚拟化边界与 eBPF 革命](../04-systems-hardware/02-containers-virtualization-and-ebpf.md) (`sys-02-containers-virtualization-and-ebpf`) — Linux Namespaces（含用户命名空间 Rootless 边界）、Cgroups v2 统一层级/CFS CPU 节流抖动/OOM Killer（Exit Code 137）/PSI、OverlayFS 整文件 Copy-Up 与 inode 坑、Capabilities 与 `seccomp-bpf`、多租户不可信沙箱隔离光谱（容器 vs gVisor 用户态内核 vs Firecracker MicroVM / KVM VT-x+EPT 硬件虚拟化与 SMT 侧信道），以及 eBPF Verifier+JIT+CO-RE 在 XDP/Cilium（淘汰 `iptables`/`conntrack` 线性墙）与零侵入内核可观测性/BPF LSM 中的革命性机制。
  4. [GPU 硬件物理、SIMT 并行计算与算力互连墙](../04-systems-hardware/03-gpu-architecture-and-memory-wall.md) (`sys-03-gpu-architecture-and-memory-wall`) — CPU 延迟优化 vs GPU 吞吐优化硅片预算、SM/Warp 32 线程锁步与单周期硬件延迟隐藏、Warp Divergence 分支发散与 Occupancy/Register Spilling 悬崖、五级存储金字塔（Register → Shared Memory SRAM Bank Conflict 与填充错位/Swizzling → L2 → HBM3 Memory Coalescing 与 295 FLOPs/B Roofline 拐点 → NVLink/NVSwitch vs PCIe vs GPUDirect RDMA），以及 Tensor Core MMA/TMA 与 Kernel Fusion/Triton 算子融合，直接从硅片物理闭环阶段 1 的 FlashAttention、张量步长、Decode 带宽墙与分布式并行通信边界。

---

## 阶段 5：现代社会与金融/科技运转的隐性机制（已完整交付）

- **跳过的基础**：基础供需曲线、个人记账理财常识、区块链表面科普、商业新闻叙事。
- **已交付深层模块**：
  1. [现代社会与金融/科技运转的隐性机制总导图](../05-society-finance/00-society-finance-index.md) (`soc-00-index`)
  2. [现代货币创造与全球清算金融基础设施](../05-society-finance/01-modern-money-and-global-clearing.md) (`soc-01-money-and-global-clearing`) — 商业银行“贷款创造存款”复式记账真相与 Basel III 资本/流动性约束、双层货币及利率走廊/Repo/久期错配挤兑、清算与结算最终性、跨境报文流与多级清算代理行体系、跨时区外汇同步交收、以及 T+1/T+2 证券中央对手方多边净额与违约瀑布。
  3. [分布式系统共识、拜占庭博弈与机制设计](../05-society-finance/02-distributed-consensus-and-mechanism-design.md) (`soc-02-consensus-and-mechanism-design`) — FLP 不可能性、CAP 真实含义与 PACELC 延迟权衡、Raft/Multi-Paxos 状态机复制与线性一致性踩坑、异步拜占庭容错节点下限的鸽巢证明、无许可女巫攻击与 PoW/PoS 经济惩罚博弈、以及激励相容机制设计与链上排序权博弈对比高频交易。
  4. [现代科技生态隐性权力结构与全球半导体算力供应链](../05-society-finance/03-tech-standards-and-chip-supply-chain.md) (`soc-03-tech-standards-and-chip-supply-chain`) — 国际技术标准权与标准必要专利池、开源许可证商业法律边界与云托管博弈、网络效应/数据引力/不对称出网费与计算软件生态锁定、以及全球半导体制造与先进封装算力供应链卡脖子拓扑，彻底闭环阶段 1 算力格局与阶段 4 硅片物理。

---

## 阶段 6：现代 Web 数据采集工程、Bot 防护架构与合规 RAG 入库链（已交付扩展）

- **跳过的基础**：入门 HTTP 请求库与 HTML 选择器语法、各类灰色反爬绕过技巧（严格不收录）。
- **已交付深层模块与配套模板**：
  1. [现代 Web 数据采集工程与 Bot 防护架构总导图](../06-web-data-and-anti-abuse/00-web-data-index.md) (`web-00-index`)
  2. [合规网络采集工程、增量调度与 RAG 语料清洗入库链](../06-web-data-and-anti-abuse/01-compliant-web-crawling-and-rag-ingestion.md) (`web-01-compliant-crawling-rag-ingestion`) — 结构化数据源优先、采集礼貌调度、条件缓存增量同步、海量近重复内容去重与样板去噪入库；配套零依赖脚本模板 [polite_crawler_template.py](../../scripts/polite_crawler_template.py)。
  3. [现代 Web Bot 防护、验证挑战与密码学身份证明架构](../06-web-data-and-anti-abuse/02-web-bot-defense-and-attestation-architecture.md) (`web-02-bot-defense-attestation`) — 纯防御与原理视角解析跨层风险评分、协议栈被动指纹、经济算力阻尼与下一代隐私通行证/合法机器人认证协议。
  4. **阶段 3 防御体系补充**：[安全评估框架、检测工程与应急响应底层体系](../03-security-trust/05-adversary-models-detection-and-ir.md) (`sec-05-adversary-models-detection-ir`) — 威胁分类学热力图、权限图谱剪枝、漏洞优先级收敛、行为检测与应急取证生命周期。

---

## 阶段 7：现代文明三大极隐秘深层底座与三路稠密向量检索升级（已交付扩展）

- **跳过的基础**：词法/语法树 101、串并联电路常识、K 线形态与股票入门。
- **已交付深层模块与检索引擎升级**：
  1. [现代文明三大极隐秘深层底座总导图](../07-deep-foundations/00-deep-foundations-index.md) (`found-00-index`)
  2. [编译器底层、LLVM/MLIR、JIT 优化与硬件内存模型](../07-deep-foundations/01-compilers-llvm-jit-and-memory-models.md) (`found-01-compilers-llvm-memory-models`) — SSA 静态单赋值与优化通道、未定义行为安全隐患、多层 AI 编译方言、动态语言投机优化与硬件多核缓存一致模型。
  3. [现代交流电网物理、同步惯量、节点电力市场与 AI 算力电力墙](../07-deep-foundations/02-power-grids-inertia-and-electricity-markets.md) (`found-02-power-grids-electricity-markets`) — 交流同步频率与惯量缓冲、无功电压稳定、电力现货边际出清定价，以及百兆瓦级 AI 集群并网与电力墙约束。
  4. [金融市场微观结构：限价订单簿、做市商逆向选择、冲击成本与 AMM LVR](../07-deep-foundations/03-financial-market-microstructure-and-amm.md) (`found-03-market-microstructure-amm`) — 订单簿价差经济学、做市商库存与信息不对称博弈、大单执行冲击模型，以及链上自动做市的再平衡损失本质。
  5. **三路混合检索引擎升级（`rag_tool/embeddings.py`）**：零外部依赖原生接入本地 **Ollama** 与云端 **OpenAI 兼容 / Gemini** Embedding 接口，在保留纯离线默认模式的同时支持 `python rag.py embed` 增量计算与 `--dense` 三路 RRF 语义融合。

---

## 阶段 8：大模型极致压缩工程（量化/蒸馏/MoE）与现代区块链底层全栈（已交付扩展）

- **跳过的基础**：FP16/INT8 字节换算、基础问答微调概念、比特币总量 2100 万等入门科普。
- **已交付深层模块**：
  1. [大模型极致压缩工程与现代区块链底层全栈总导图](../08-compression-and-web3/00-compression-and-web3-index.md) (`cw3-00-index`)
  2. [大模型低比特量化底层物理](../08-compression-and-web3/01-llm-quantization-and-extreme-bit-compression.md) (`cw3-01-llm-quantization`) — 分组与分位数量化、离群通道驯服（平滑迁移、逆海森补偿、激活显著权重与正交旋转消除）、微缩放浮点与极低比特三值网络及反量化硬件墙。
  3. [模型蒸馏深层机理、MoE 稀疏专家架构与前沿模型压缩全景](../08-compression-and-web3/02-model-distillation-moe-and-compression-frontiers.md) (`cw3-02-distillation-moe-frontiers`) — 暗知识软标签、正反向 KL 散度几何、在线与推理链蒸馏及模型坍塌；细粒度/共享专家与无辅助损失均衡路由；2:4 硬件稀疏、零训练模型合并、稀疏升级与动态深度计算。
  4. [现代区块链底层全栈：状态树、EVM 物理、零知识证明与模块化 Rollup 架构](../08-compression-and-web3/03-blockchain-internals-zk-and-modular-rollups.md) (`cw3-03-blockchain-zk-rollups`) — 状态机并发权衡、状态树与向量承诺无状态证明、虚拟机存储与合约安全机理、模块化四层解耦、防欺诈与零知识算术多项式证明直觉、数据可用性采样与跨链桥信任模型。

---

## 阶段 9+ 自定义专题扩充流程（零摩擦增量演进）

原始五阶段知识蓝图已全部交付闭环。今后每当你希望扩充新的前沿专题（如生物计算、能源电网、量化微观结构、法域合规等），只需按以下三步平滑扩展仓库，无需改动检索引擎代码：

1. 在新建专题目录（如 `knowledge/06-custom-topic/`）中复制 [TEMPLATE.md](../TEMPLATE.md) 创建新文档。
2. 正确填写 Frontmatter 中的 `id`、`stage`（如 `6`）、`domain`、`tags`、`prerequisites`、`related`（注意删除 `index: false`）。
3. 如涉及新的中英核心术语，按需在 `rag_tool/synonyms.json` 中补充无跨组冲突的双语概念映射，然后执行：
   ```bash
   python rag.py index
   ```
   本地 SQLite 引擎会自动计算文件 SHA-256 哈希，仅增量解析新增或变更文档，并立即将其纳入混合检索与知识逻辑链图谱。
