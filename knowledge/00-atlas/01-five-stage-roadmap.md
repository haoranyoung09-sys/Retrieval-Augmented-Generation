---
id: atlas-01-roadmap
title: 个人知识库 7 大纯领域系统化架构清单（基础底座 → 进阶深潜）
stage: 1
domain: atlas
status: complete
difficulty: foundational-meta
tags: [roadmap, curriculum, taxonomy, foundations, ai-llm, systems, compilers, networking, security, distributed, web3, finance, energy]
prerequisites: [atlas-00-radar]
related: [ai-00-index, ai-00a-ml-math-optimization-foundations, ai-00b-neural-transformer-foundations, ai-01-higher-matrices, ai-02-multilayer-geometry, ai-03-attention-long-context, ai-04-training-inference, ai-05-modern-rag, cw3-01-llm-quantization, cw3-02-distillation-moe-frontiers, sys-00-index, sys-00a-computer-arch-os-foundations, sys-00b-compilers-db-foundations, sys-01-os-vm-and-high-perf-io, sys-02-containers-virtualization-and-ebpf, sys-03-gpu-architecture-and-memory-wall, found-01-compilers-llvm-memory-models, net-04-postgres-supabase-internals, net-00-index, net-00a-networking-tcpip-http-foundations, net-01-tcp-udp-congestion-quic, net-02-bgp-dns-nat-traversal, net-03-vps-netstack-reverse-proxy, web-01-compliant-crawling-rag-ingestion, sec-00-index, sec-00a-security-crypto-web-foundations, sec-01-trust-boundary-zero-trust, sec-02-applied-crypto-pki-tls, sec-03-auth-oauth-jwt-passkeys, sec-04-system-vulns-and-defense, sec-05-adversary-models-detection-ir, web-02-bot-defense-attestation, cw3-00-index, dist-00a-distributed-blockchain-foundations, soc-02-consensus-and-mechanism-design, cw3-03-blockchain-zk-rollups, soc-00-index, fin-00a-accounting-money-markets-foundations, soc-01-money-and-global-clearing, found-03-market-microstructure-amm, found-00-index, eng-00a-electricity-power-foundations, eng-00b-semiconductor-tech-econ-foundations, found-02-power-grids-electricity-markets, soc-03-tech-standards-and-chip-supply-chain]
summary: 本知识库按 7 大纯领域分区组织，并为每个领域补齐了 00a/00b 系统化基础底座，形成“10 篇基础底座 + 28 篇深水专题 + 7 篇领域总导图 + 2 篇全局地图”的完整纵向知识结构。
---

# 个人知识库 7 大纯领域系统化架构清单（基础底座 → 进阶深潜）

> **体系升级说明**：仓库已完成两轮架构跃迁——先将早期按交付批次混杂的 8 个目录收口为 **7 大纯领域分区**，随后为全部 7 个领域补齐 **10 篇系统化基础底座（`00a`/`00b`）**，通过 Frontmatter `prerequisites` 严格形成**总导图 → 基础底座 → 进阶深潜**的零断层逻辑图谱。

## 1. 7 大纯领域全景图

```mermaid
flowchart LR
    D1["01-ai-llm<br/>AI / 大模型与极致压缩（2 基础 + 7 深潜）"]
    D2["02-systems-compilers<br/>系统、硬件、编译与数据库（2 基础 + 5 深潜）"]
    D3["03-network-data<br/>网络协议与 Web 数据工程（1 基础 + 4 深潜）"]
    D4["04-security-trust<br/>安全、密码学与反滥用（1 基础 + 6 深潜）"]
    D5["05-distributed-web3<br/>分布式共识与 Web3 全栈（1 基础 + 2 深潜）"]
    D6["06-finance-markets<br/>现代金融与市场微观结构（1 基础 + 2 深潜）"]
    D7["07-energy-industry<br/>能源电网与半导体产业（2 基础 + 2 深潜）"]

    D2 --> D1
    D3 --> D1
    D4 --> D3
    D2 --> D5
    D5 --> D6
    D7 --> D2
```

| 领域编号 | 目录 | `domain` | 基础 + 深潜 | 核心覆盖 |
| :---: | :--- | :--- | :---: | :--- |
| **1** | `knowledge/01-ai-llm/` | `ai-llm` | 2 + 7 = 9 | 数学优化与标准 Transformer 基础；高阶矩阵、残差流几何、注意力长上下文、训练推理物理、RAG 与量化/蒸馏/MoE |
| **2** | `knowledge/02-systems-compilers/` | `systems-compilers` | 2 + 5 = 7 | 组成原理/OS 并发与编译/关系数据库基础；虚拟内存与 IO、容器/eBPF、GPU、LLVM/MLIR 与 PostgreSQL 内核 |
| **3** | `knowledge/03-network-data/` | `network-data` | 1 + 4 = 5 | TCP/IP 分层与 HTTP/Web 基础；TCP 拥塞与 QUIC、BGP/DNS/NAT、VPS 反代治理、合规 Web 采集与 RAG 入库 |
| **4** | `knowledge/04-security-trust/` | `security-trust` | 1 + 6 = 7 | CIA/密码学原语/Web 会话基础；零信任、AEAD/PKI/TLS、OAuth/JWT/Passkeys、系统漏洞防护、检测响应与 Bot 防护 |
| **5** | `knowledge/05-distributed-web3/` | `distributed-web3` | 1 + 2 = 3 | 分布式故障/逻辑时钟/复制分片与哈希账本基础；共识/BFT/机制设计、区块链状态树/EVM/ZK/Rollup |
| **6** | `knowledge/06-finance-markets/` | `finance-markets` | 1 + 2 = 3 | 复式记账/资金时间价值/金融工具基础；现代货币创造与全球清算、CLOB/做市商逆向选择与 AMM LVR |
| **7** | `knowledge/07-energy-industry/` | `energy-industry` | 2 + 2 = 4 | 电学三相交流与半导体物理/平台经济基础；50Hz 电网惯量/LMP/AI 电力墙、科技标准与全球半导体供应链 |

---

## 2. 全库专题直达目录

### 01｜AI / 大模型与极致压缩（`01-ai-llm/`）
- [总导图](../01-ai-llm/00-ai-llm-index.md) (`ai-00-index`)
- [00a｜机器学习数学基础：线性代数、概率信息论与梯度优化体系](../01-ai-llm/00a-ml-math-and-optimization-foundations.md) (`ai-00a-ml-math-optimization-foundations`)
- [00b｜深度学习与 Transformer 架构基础](../01-ai-llm/00b-neural-networks-and-transformer-foundations.md) (`ai-00b-neural-transformer-foundations`)
- [01｜高阶矩阵、张量变换与低秩分解机制](../01-ai-llm/01-higher-order-matrices-and-tensors.md) (`ai-01-higher-matrices`)
- [02｜多层矩阵堆叠、残差流与表示几何](../01-ai-llm/02-multilayer-matrices-and-representation-geometry.md) (`ai-02-multilayer-geometry`)
- [03｜注意力动力学、位置几何与长上下文突破链](../01-ai-llm/03-attention-geometry-and-long-context.md) (`ai-03-attention-long-context`)
- [04｜训练动力学、对齐链条与推理系统物理瓶颈](../01-ai-llm/04-training-alignment-and-inference-systems.md) (`ai-04-training-inference`)
- [05｜现代 RAG 深层架构、检索底层与幻觉控制链](../01-ai-llm/05-modern-rag-retrieval-and-hallucination-control.md) (`ai-05-modern-rag`)
- [06｜大模型低比特量化底层物理](../01-ai-llm/06-llm-quantization-and-extreme-bit-compression.md) (`cw3-01-llm-quantization`)
- [07｜模型蒸馏深层机理、MoE 稀疏专家架构与前沿模型压缩全景](../01-ai-llm/07-model-distillation-moe-and-compression-frontiers.md) (`cw3-02-distillation-moe-frontiers`)

### 02｜系统、硬件、编译与数据库内核（`02-systems-compilers/`）
- [总导图](../02-systems-compilers/00-systems-compilers-index.md) (`sys-00-index`)
- [00a｜计算机组成原理与操作系统基础](../02-systems-compilers/00a-computer-arch-and-os-foundations.md) (`sys-00a-computer-arch-os-foundations`)
- [00b｜编译原理与关系型数据库基础](../02-systems-compilers/00b-compilers-and-relational-db-foundations.md) (`sys-00b-compilers-db-foundations`)
- [01｜操作系统内核、虚拟内存与高性能 IO 底层机制](../02-systems-compilers/01-os-virtual-memory-and-high-perf-io.md) (`sys-01-os-vm-and-high-perf-io`)
- [02｜容器不是虚拟机：Linux 隔离底层、虚拟化边界与 eBPF 革命](../02-systems-compilers/02-containers-virtualization-and-ebpf.md) (`sys-02-containers-virtualization-and-ebpf`)
- [03｜GPU 硬件物理、SIMT 并行计算与算力互连墙](../02-systems-compilers/03-gpu-architecture-and-memory-wall.md) (`sys-03-gpu-architecture-and-memory-wall`)
- [04｜编译器底层、LLVM/MLIR、JIT 优化与硬件内存模型](../02-systems-compilers/04-compilers-llvm-jit-and-memory-models.md) (`found-01-compilers-llvm-memory-models`)
- [05｜现代后端与数据库内核：PostgreSQL 存储引擎、MVCC/WAL 与 Supabase 架构拆解](../02-systems-compilers/05-postgres-and-supabase-internals.md) (`net-04-postgres-supabase-internals`)

### 03｜现代网络协议与 Web 数据工程（`03-network-data/`）
- [总导图](../03-network-data/00-network-data-index.md) (`net-00-index`)
- [00a｜计算机网络与 Web 协议基础](../03-network-data/00a-networking-tcpip-and-http-foundations.md) (`net-00a-networking-tcpip-http-foundations`)
- [01｜传输层深水区：TCP/UDP 拥塞控制、队头阻塞与 QUIC 演进链](../03-network-data/01-tcp-udp-congestion-and-quic.md) (`net-01-tcp-udp-congestion-quic`)
- [02｜公网路由、DNS 权威链与 NAT 穿透组网底层机制](../03-network-data/02-bgp-dns-and-nat-traversal.md) (`net-02-bgp-dns-nat-traversal`)
- [03｜VPS 生产网络栈、Netfilter/Conntrack 与反向代理流量治理](../03-network-data/03-vps-netstack-and-reverse-proxy.md) (`net-03-vps-netstack-reverse-proxy`)
- [04｜合规网络采集工程、增量调度与 RAG 语料清洗入库链](../03-network-data/04-compliant-web-crawling-and-rag-ingestion.md) (`web-01-compliant-crawling-rag-ingestion`)
- 配套模板：[polite_crawler_template.py](../../scripts/polite_crawler_template.py)

### 04｜安全、应用密码学与信任边界（`04-security-trust/`）
- [总导图](../04-security-trust/00-security-trust-index.md) (`sec-00-index`)
- [00a｜信息安全与密码学基础](../04-security-trust/00a-security-crypto-and-web-trust-foundations.md) (`sec-00a-security-crypto-web-foundations`)
- [01｜信任边界、威胁建模与零信任纵深防御体系](../04-security-trust/01-trust-boundary-and-zero-trust.md) (`sec-01-trust-boundary-zero-trust`)
- [02｜现代应用密码学工程与 PKI/TLS 信任链深解](../04-security-trust/02-applied-crypto-and-pki-tls.md) (`sec-02-applied-crypto-pki-tls`)
- [03｜现代身份认证与授权信任链：OAuth/OIDC、JWT 陷阱、Passkeys 与权限模型](../04-security-trust/03-identity-oauth-jwt-and-access-control.md) (`sec-03-auth-oauth-jwt-passkeys`)
- [04｜攻防视角下的系统级漏洞机理与纵深防护](../04-security-trust/04-system-vulns-and-defense-mechanisms.md) (`sec-04-system-vulns-and-defense`)
- [05｜安全评估框架、检测工程与应急响应底层体系](../04-security-trust/05-adversary-models-detection-and-ir.md) (`sec-05-adversary-models-detection-ir`)
- [06｜现代 Web Bot 防护、验证挑战与密码学身份证明架构](../04-security-trust/06-web-bot-defense-and-attestation-architecture.md) (`web-02-bot-defense-attestation`)

### 05｜分布式共识与 Web3 全栈（`05-distributed-web3/`）
- [总导图](../05-distributed-web3/00-distributed-web3-index.md) (`cw3-00-index`)
- [00a｜分布式系统与区块链基础](../05-distributed-web3/00a-distributed-systems-and-blockchain-foundations.md) (`dist-00a-distributed-blockchain-foundations`)
- [01｜分布式系统共识、拜占庭博弈与机制设计](../05-distributed-web3/01-distributed-consensus-and-mechanism-design.md) (`soc-02-consensus-and-mechanism-design`)
- [02｜现代区块链底层全栈：状态树、EVM 物理、零知识证明与模块化 Rollup 架构](../05-distributed-web3/02-blockchain-internals-zk-and-modular-rollups.md) (`cw3-03-blockchain-zk-rollups`)

### 06｜现代金融与市场微观结构（`06-finance-markets/`）
- [总导图](../06-finance-markets/00-finance-markets-index.md) (`soc-00-index`)
- [00a｜会计账本、货币金融与市场基础](../06-finance-markets/00a-accounting-money-and-financial-markets-foundations.md) (`fin-00a-accounting-money-markets-foundations`)
- [01｜现代货币创造与全球清算金融基础设施](../06-finance-markets/01-modern-money-and-global-clearing.md) (`soc-01-money-and-global-clearing`)
- [02｜金融市场微观结构：限价订单簿、做市商逆向选择、冲击成本与 AMM LVR](../06-finance-markets/02-financial-market-microstructure-and-amm.md) (`found-03-market-microstructure-amm`)

### 07｜能源电网与半导体产业（`07-energy-industry/`）
- [总导图](../07-energy-industry/00-energy-industry-index.md) (`found-00-index`)
- [00a｜电学与现代电力系统基础](../07-energy-industry/00a-electricity-and-power-systems-foundations.md) (`eng-00a-electricity-power-foundations`)
- [00b｜半导体物理与科技产业经济学基础](../07-energy-industry/00b-semiconductor-physics-and-tech-economics-foundations.md) (`eng-00b-semiconductor-tech-econ-foundations`)
- [01｜现代交流电网物理、同步惯量、节点电力市场与 AI 算力电力墙](../07-energy-industry/01-power-grids-inertia-and-electricity-markets.md) (`found-02-power-grids-electricity-markets`)
- [02｜现代科技生态隐性权力结构与全球半导体算力供应链](../07-energy-industry/02-tech-standards-and-chip-supply-chain.md) (`soc-03-tech-standards-and-chip-supply-chain`)

---

## 3. 新增专题扩充流程

1. 将 [TEMPLATE.md](../TEMPLATE.md) 复制到最贴近的既有领域目录，或新建 `knowledge/08-<domain>/`。
2. 填写唯一 `id`、对应的 `stage`（领域编号 `1–7` 或新增编号）、`domain`、`tags`、`prerequisites` 与 `related`（移除 `index: false`）。
3. 如有新中英术语，补充到 `rag_tool/synonyms.json`，运行 `python rag.py index` 即可增量同步索引。
