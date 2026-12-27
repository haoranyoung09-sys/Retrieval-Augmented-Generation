---
id: atlas-01-roadmap
title: 知识库目录结构与全量文档索引
stage: 1
domain: atlas
status: complete
difficulty: foundational-meta
tags: [roadmap, curriculum, taxonomy, foundations, ai-llm, systems, compilers, networking, security, distributed, web3, finance, energy]
prerequisites: [atlas-00-radar]
related: [ai-00-index, ai-00a-ml-math-optimization-foundations, ai-00b-neural-transformer-foundations, ai-01-higher-matrices, ai-02-multilayer-geometry, ai-03-attention-long-context, ai-04-training-inference, ai-05-modern-rag, cw3-01-llm-quantization, cw3-02-distillation-moe-frontiers, ai-08-refusal-geometry-steering, sys-00-index, sys-00a-computer-arch-os-foundations, sys-00b-compilers-db-foundations, sys-01-os-vm-and-high-perf-io, sys-02-containers-virtualization-and-ebpf, sys-03-gpu-architecture-and-memory-wall, found-01-compilers-llvm-memory-models, net-04-postgres-supabase-internals, sys-06-sqlite-embedded-databases, sys-07-programming-languages-landscape, net-00-index, net-00a-networking-tcpip-http-foundations, net-01-tcp-udp-congestion-quic, net-02-bgp-dns-nat-traversal, net-03-vps-netstack-reverse-proxy, web-01-compliant-crawling-rag-ingestion, sec-00-index, sec-00a-security-crypto-web-foundations, sec-01-trust-boundary-zero-trust, sec-02-applied-crypto-pki-tls, sec-03-auth-oauth-jwt-passkeys, sec-04-system-vulns-and-defense, sec-05-adversary-models-detection-ir, web-02-bot-defense-attestation, cw3-00-index, dist-00a-distributed-blockchain-foundations, soc-02-consensus-and-mechanism-design, cw3-03-blockchain-zk-rollups, soc-00-index, fin-00a-accounting-money-markets-foundations, soc-01-money-and-global-clearing, found-03-market-microstructure-amm, found-00-index, eng-00a-electricity-power-foundations, eng-00b-semiconductor-tech-econ-foundations, found-02-power-grids-electricity-markets, soc-03-tech-standards-and-chip-supply-chain, swe-00-index, swe-00a-software-stack-foundations, swe-01-frontend-client-boundaries, swe-02-backend-api-reliability, swe-03-app-archetypes-boundaries, swe-04-privacy-compliance-production, swe-05-docker-deployment-engineering, swe-06-file-formats-and-serialization]
summary: 本知识库按 8 个领域目录组织，汇总全部 58 篇可检索文档（11 篇基础篇、37 篇进阶篇、8 篇领域索引、2 篇全局索引）的归属结构与扩充方式。
---

# 知识库目录结构与全量文档索引

本知识库按 8 个独立领域目录组织，每个领域由 `00-*-index.md`（领域索引）、`00a/00b`（基础篇）与 `01–07`（进阶篇）组成，通过 Frontmatter 的 `prerequisites` 与 `related` 维护文档间依赖关系。

## 1. 领域分区总览

```mermaid
flowchart LR
    D1["01-ai-llm<br/>AI 与大模型（2 基础 + 8 进阶）"]
    D2["02-systems-compilers<br/>系统、编译、语言与数据库（2 基础 + 7 进阶）"]
    D3["03-network-data<br/>网络协议与 Web 数据（1 基础 + 4 进阶）"]
    D4["04-security-trust<br/>信息安全与密码学（1 基础 + 6 进阶）"]
    D5["05-distributed-web3<br/>分布式与 Web3（1 基础 + 2 进阶）"]
    D6["06-finance-markets<br/>金融清算与市场微观结构（1 基础 + 2 进阶）"]
    D7["07-energy-industry<br/>能源电力与半导体产业（2 基础 + 2 进阶）"]
    D8["08-software-engineering<br/>前后端、容器与文件格式（1 基础 + 6 进阶）"]

    D2 --> D1
    D3 --> D1
    D4 --> D3
    D2 --> D5
    D5 --> D6
    D7 --> D2
    D4 --> D8
    D2 --> D8
```

| 编号 | 目录 | `domain` | 基础 + 进阶 | 覆盖内容 |
| :---: | :--- | :--- | :---: | :--- |
| **1** | `knowledge/01-ai-llm/` | `ai-llm` | 2 + 8 = 10 | 数学优化与标准 Transformer 基础；高阶矩阵、残差流几何、注意力与长上下文、训练推理系统、RAG、量化、蒸馏/MoE 与对齐拒答几何 |
| **2** | `knowledge/02-systems-compilers/` | `systems-compilers` | 2 + 7 = 9 | 组成原理、OS 并发、编译与关系数据库基础；虚拟内存与 IO、容器/eBPF、GPU、LLVM/MLIR、PostgreSQL、SQLite 嵌入式数据库与编程语言谱系 |
| **3** | `knowledge/03-network-data/` | `network-data` | 1 + 4 = 5 | TCP/IP 与 HTTP 基础；拥塞控制与 QUIC、BGP/DNS/NAT、VPS 反代治理、合规 Web 采集与 RAG 入库 |
| **4** | `knowledge/04-security-trust/` | `security-trust` | 1 + 6 = 7 | CIA/密码学原语/Web 会话基础；零信任、AEAD/PKI/TLS、OAuth/JWT/Passkeys、系统漏洞防护、检测响应与 Bot 防护 |
| **5** | `knowledge/05-distributed-web3/` | `distributed-web3` | 1 + 2 = 3 | 分布式故障/时钟/复制分片与哈希账本基础；共识/BFT/机制设计、区块链状态树/EVM/ZK/Rollup |
| **6** | `knowledge/06-finance-markets/` | `finance-markets` | 1 + 2 = 3 | 复式记账/资金时间价值/金融工具基础；现代货币创造与全球清算、CLOB/做市商逆向选择与 AMM LVR |
| **7** | `knowledge/07-energy-industry/` | `energy-industry` | 2 + 2 = 4 | 电学三相交流与半导体物理/平台经济基础；50Hz 电网惯量/LMP/AI 电力约束、技术标准与全球半导体供应链 |
| **8** | `knowledge/08-software-engineering/` | `software-engineering` | 1 + 6 = 7 | 全栈交付与环境隔离基础；前端渲染与客户端边界、后端 API 与并发可靠性、六类软件权限与安全防护、隐私合规与上线核查、Docker 容器部署与常见文件格式 |

---

## 2. 全量文档清单

### 01｜AI 与大模型（`01-ai-llm/`）
- [领域索引](../01-ai-llm/00-ai-llm-index.md) (`ai-00-index`)
- [00a｜机器学习数学基础：线性代数、概率信息论与梯度优化体系](../01-ai-llm/00a-ml-math-and-optimization-foundations.md) (`ai-00a-ml-math-optimization-foundations`)
- [00b｜深度学习与 Transformer 架构基础](../01-ai-llm/00b-neural-networks-and-transformer-foundations.md) (`ai-00b-neural-transformer-foundations`)
- [01｜高阶矩阵、张量变换与低秩分解机制](../01-ai-llm/01-higher-order-matrices-and-tensors.md) (`ai-01-higher-matrices`)
- [02｜多层矩阵堆叠、残差流与表示几何](../01-ai-llm/02-multilayer-matrices-and-representation-geometry.md) (`ai-02-multilayer-geometry`)
- [03｜注意力动力学、位置几何与长上下文突破链](../01-ai-llm/03-attention-geometry-and-long-context.md) (`ai-03-attention-long-context`)
- [04｜训练动力学、对齐链条与推理系统物理瓶颈](../01-ai-llm/04-training-alignment-and-inference-systems.md) (`ai-04-training-inference`)
- [05｜现代 RAG 深层架构、检索底层与幻觉控制链](../01-ai-llm/05-modern-rag-retrieval-and-hallucination-control.md) (`ai-05-modern-rag`)
- [06｜大模型低比特量化底层物理](../01-ai-llm/06-llm-quantization-and-extreme-bit-compression.md) (`cw3-01-llm-quantization`)
- [07｜模型蒸馏深层机理、MoE 稀疏专家架构与前沿模型压缩全景](../01-ai-llm/07-model-distillation-moe-and-compression-frontiers.md) (`cw3-02-distillation-moe-frontiers`)
- [08｜开源大模型对齐机制、拒答几何、表征干预与安全边界](../01-ai-llm/08-alignment-refusal-geometry-and-representation-steering.md) (`ai-08-refusal-geometry-steering`)

### 02｜计算机系统、编译与数据库（`02-systems-compilers/`）
- [领域索引](../02-systems-compilers/00-systems-compilers-index.md) (`sys-00-index`)
- [00a｜计算机组成原理与操作系统基础](../02-systems-compilers/00a-computer-arch-and-os-foundations.md) (`sys-00a-computer-arch-os-foundations`)
- [00b｜编译原理与关系型数据库基础](../02-systems-compilers/00b-compilers-and-relational-db-foundations.md) (`sys-00b-compilers-db-foundations`)
- [01｜操作系统内核、虚拟内存与高性能 IO 底层机制](../02-systems-compilers/01-os-virtual-memory-and-high-perf-io.md) (`sys-01-os-vm-and-high-perf-io`)
- [02｜容器不是虚拟机：Linux 隔离底层、虚拟化边界与 eBPF 革命](../02-systems-compilers/02-containers-virtualization-and-ebpf.md) (`sys-02-containers-virtualization-and-ebpf`)
- [03｜GPU 硬件物理、SIMT 并行计算与算力互连墙](../02-systems-compilers/03-gpu-architecture-and-memory-wall.md) (`sys-03-gpu-architecture-and-memory-wall`)
- [04｜编译器底层、LLVM/MLIR、JIT 优化与硬件内存模型](../02-systems-compilers/04-compilers-llvm-jit-and-memory-models.md) (`found-01-compilers-llvm-memory-models`)
- [05｜现代后端与数据库内核：PostgreSQL 存储引擎、MVCC/WAL 与 Supabase 架构拆解](../02-systems-compilers/05-postgres-and-supabase-internals.md) (`net-04-postgres-supabase-internals`)
- [06｜SQLite 内核架构、WAL 并发调优与嵌入式数据库选型](../02-systems-compilers/06-sqlite-internals-and-embedded-databases.md) (`sys-06-sqlite-embedded-databases`)
- [07｜编程语言谱系：类型系统、内存与并发模型及工程选型指南](../02-systems-compilers/07-programming-languages-paradigms-and-selection.md) (`sys-07-programming-languages-landscape`)

### 03｜网络协议与 Web 数据工程（`03-network-data/`）
- [领域索引](../03-network-data/00-network-data-index.md) (`net-00-index`)
- [00a｜计算机网络与 Web 协议基础](../03-network-data/00a-networking-tcpip-and-http-foundations.md) (`net-00a-networking-tcpip-http-foundations`)
- [01｜TCP/UDP 拥塞控制、队头阻塞与 QUIC 演进](../03-network-data/01-tcp-udp-congestion-and-quic.md) (`net-01-tcp-udp-congestion-quic`)
- [02｜公网路由、DNS 权威链与 NAT 穿透组网底层机制](../03-network-data/02-bgp-dns-and-nat-traversal.md) (`net-02-bgp-dns-nat-traversal`)
- [03｜VPS 生产网络栈、Netfilter/Conntrack 与反向代理流量治理](../03-network-data/03-vps-netstack-and-reverse-proxy.md) (`net-03-vps-netstack-reverse-proxy`)
- [04｜合规网络采集工程、增量调度与 RAG 语料清洗入库链](../03-network-data/04-compliant-web-crawling-and-rag-ingestion.md) (`web-01-compliant-crawling-rag-ingestion`)
- 配套脚本：[polite_crawler_template.py](../../scripts/polite_crawler_template.py)

### 04｜信息安全与密码学（`04-security-trust/`）
- [领域索引](../04-security-trust/00-security-trust-index.md) (`sec-00-index`)
- [00a｜信息安全与密码学基础](../04-security-trust/00a-security-crypto-and-web-trust-foundations.md) (`sec-00a-security-crypto-web-foundations`)
- [01｜信任边界、威胁建模与零信任纵深防御体系](../04-security-trust/01-trust-boundary-and-zero-trust.md) (`sec-01-trust-boundary-zero-trust`)
- [02｜现代应用密码学工程与 PKI/TLS 信任链深解](../04-security-trust/02-applied-crypto-and-pki-tls.md) (`sec-02-applied-crypto-pki-tls`)
- [03｜现代身份认证与授权信任链：OAuth/OIDC、JWT 陷阱、Passkeys 与权限模型](../04-security-trust/03-identity-oauth-jwt-and-access-control.md) (`sec-03-auth-oauth-jwt-passkeys`)
- [04｜攻防视角下的系统级漏洞机理与纵深防护](../04-security-trust/04-system-vulns-and-defense-mechanisms.md) (`sec-04-system-vulns-and-defense`)
- [05｜安全评估框架、检测工程与应急响应底层体系](../04-security-trust/05-adversary-models-detection-and-ir.md) (`sec-05-adversary-models-detection-ir`)
- [06｜现代 Web Bot 防护、验证挑战与密码学身份证明架构](../04-security-trust/06-web-bot-defense-and-attestation-architecture.md) (`web-02-bot-defense-attestation`)

### 05｜分布式系统与 Web3（`05-distributed-web3/`）
- [领域索引](../05-distributed-web3/00-distributed-web3-index.md) (`cw3-00-index`)
- [00a｜分布式系统与区块链基础](../05-distributed-web3/00a-distributed-systems-and-blockchain-foundations.md) (`dist-00a-distributed-blockchain-foundations`)
- [01｜分布式系统共识、拜占庭博弈与机制设计](../05-distributed-web3/01-distributed-consensus-and-mechanism-design.md) (`soc-02-consensus-and-mechanism-design`)
- [02｜现代区块链底层全栈：状态树、EVM 物理、零知识证明与模块化 Rollup 架构](../05-distributed-web3/02-blockchain-internals-zk-and-modular-rollups.md) (`cw3-03-blockchain-zk-rollups`)

### 06｜金融清算与市场微观结构（`06-finance-markets/`）
- [领域索引](../06-finance-markets/00-finance-markets-index.md) (`soc-00-index`)
- [00a｜会计账本、货币金融与市场基础](../06-finance-markets/00a-accounting-money-and-financial-markets-foundations.md) (`fin-00a-accounting-money-markets-foundations`)
- [01｜现代货币创造与全球清算金融基础设施](../06-finance-markets/01-modern-money-and-global-clearing.md) (`soc-01-money-and-global-clearing`)
- [02｜金融市场微观结构：限价订单簿、做市商逆向选择、冲击成本与 AMM LVR](../06-finance-markets/02-financial-market-microstructure-and-amm.md) (`found-03-market-microstructure-amm`)

### 07｜能源电力与半导体产业（`07-energy-industry/`）
- [领域索引](../07-energy-industry/00-energy-industry-index.md) (`found-00-index`)
- [00a｜电学与现代电力系统基础](../07-energy-industry/00a-electricity-and-power-systems-foundations.md) (`eng-00a-electricity-power-foundations`)
- [00b｜半导体物理与科技产业经济学基础](../07-energy-industry/00b-semiconductor-physics-and-tech-economics-foundations.md) (`eng-00b-semiconductor-tech-econ-foundations`)
- [01｜现代交流电网物理、同步惯量、节点电力市场与 AI 算力电力墙](../07-energy-industry/01-power-grids-inertia-and-electricity-markets.md) (`found-02-power-grids-electricity-markets`)
- [02｜现代科技生态隐性权力结构与全球半导体算力供应链](../07-energy-industry/02-tech-standards-and-chip-supply-chain.md) (`soc-03-tech-standards-and-chip-supply-chain`)

### 08｜软件架构、前后端工程与上线边界（`08-software-engineering/`）
- [领域索引](../08-software-engineering/00-software-engineering-index.md) (`swe-00-index`)
- [00a｜软件工程与全栈开发基础](../08-software-engineering/00a-software-engineering-and-web-stack-foundations.md) (`swe-00a-software-stack-foundations`)
- [01｜前端工程与客户端边界](../08-software-engineering/01-frontend-architecture-and-client-boundaries.md) (`swe-01-frontend-client-boundaries`)
- [02｜后端架构、API 边界与生产可靠性工程](../08-software-engineering/02-backend-api-data-flow-and-reliability.md) (`swe-02-backend-api-reliability`)
- [03｜各类型软件的边界、权限与安全防护](../08-software-engineering/03-app-archetypes-permissions-and-boundaries.md) (`swe-03-app-archetypes-boundaries`)
- [04｜数据隐私保护、合规工程与上线前检查体系](../08-software-engineering/04-privacy-compliance-and-production-readiness.md) (`swe-04-privacy-compliance-production`)
- [05｜Docker 容器工程与部署实战](../08-software-engineering/05-docker-containers-and-deployment-engineering.md) (`swe-05-docker-deployment-engineering`)
- [06｜常见文件格式全景：字符编码、数据序列化、列式存储、压缩归档与多媒体容器](../08-software-engineering/06-file-formats-encoding-and-serialization.md) (`swe-06-file-formats-and-serialization`)

---

## 3. 新增文档流程

1. 将 [TEMPLATE.md](../TEMPLATE.md) 复制到目标领域目录，或新建 `knowledge/09-<domain>/`。
2. 填写唯一 `id`、对应的 `stage`、`domain`、`tags`、`prerequisites` 与 `related`（移除 `index: false`）。
3. 如有新增核心双语术语，补充到 `rag_tool/synonyms.json`，运行 `python rag.py index` 完成增量索引。
