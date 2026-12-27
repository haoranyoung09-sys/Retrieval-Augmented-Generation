# 个人前沿知识 RAG 仓库（从第一性原理底座到“未知的未知”深层机制）

> **核心理念**：真正的知识体系既不能浮在半空没有地基，也不能止步于零碎的 101 科普。本仓库按 **7 大纯领域**组织，为每个领域补齐**系统化基础底座（`00a`/`00b`）**并逐层直连**高杠杆、跨层耦合的深水机制（`01`–`07`）**，同时内置**零依赖、本地离线可运行**的混合 RAG 检索引擎与逻辑链图谱。

## 1. 仓库形态与设计特点

- **双态合一**：既是用标准 Markdown + Mermaid 导图组织的结构化知识库（兼容 GitHub / Obsidian / VS Code 零门槛阅读），又自带纯 Python 3 标准库实现的离线混合检索引擎（无需 `pip install`，无需付费 API）。
- **基础底座 → 进阶深潜系统闭环**：覆盖 **7 大纯领域**，共 **47 篇可检索文档（10 篇系统基础底座 + 28 篇进阶深潜专题 + 7 篇领域总导图 + 2 篇全局地图）**，通过 `prerequisites` 与 `related` 形成零断层学习与检索图谱。
- **可选三路混合检索**：默认零依赖本地 BM25+ + 字符 N-gram TF-IDF + RRF 融合；按需支持通过 `rag_tool/embeddings.py` 接入 Ollama / OpenAI 兼容 / Gemini 稠密向量。

```mermaid
flowchart LR
    MD["knowledge/ 7 大领域系统知识库<br/>基础底座 00a-00b -> 进阶深潜 01-07"] --> IDX["rag.py index<br/>结构感知分块 + SHA-256 增量 SQLite 索引"]
    IDX --> RET["rag.py query / export / chain<br/>BM25+ + 字符 N-gram TF-IDF + RRF 融合<br/>+ 中英概念桥接 + 逻辑链图谱追溯"]
    RET --> HUMAN["直接离线阅读<br/>定位精确行号与前置依赖"]
    RET --> LLM["一键导出防幻觉上下文包<br/>粘贴给任意本地/云端 LLM"]
```

---

## 2. 7 大纯领域系统导航

- **全局地图与架构说明**
  - [全局“未知的未知”知识总地图与隐性壁垒雷达](knowledge/00-atlas/00-unknown-unknowns-radar.md)
  - [个人知识库 7 大纯领域系统化架构清单](knowledge/00-atlas/01-five-stage-roadmap.md)

| 编号 | 领域目录 | `domain` | 篇数（基础+深潜） | 核心覆盖 |
| :---: | :--- | :--- | :---: | :--- |
| **01** | `knowledge/01-ai-llm/` | `ai-llm` | 2 + 7 = 9 | 数学优化与 Transformer 基础；高阶矩阵、残差流几何、注意力长上下文、训练推理物理、RAG、量化与蒸馏/MoE |
| **02** | `knowledge/02-systems-compilers/` | `systems-compilers` | 2 + 5 = 7 | 组成原理/OS 并发与编译/关系数据库基础；OS 虚拟内存与 IO、容器/eBPF、GPU 物理、LLVM/MLIR 与 PostgreSQL 内核 |
| **03** | `knowledge/03-network-data/` | `network-data` | 1 + 4 = 5 | TCP/IP 分层与 HTTP 基础；TCP/BBR/QUIC、BGP/DNS/NAT、VPS 网络栈与反向代理、合规 Web 采集与 RAG 入库 |
| **04** | `knowledge/04-security-trust/` | `security-trust` | 1 + 6 = 7 | CIA/密码学原语/Web 会话基础；零信任、应用密码学与 PKI/TLS、OAuth/JWT/Passkeys、系统漏洞防护、检测响应与 Bot 防护 |
| **05** | `knowledge/05-distributed-web3/` | `distributed-web3` | 1 + 2 = 3 | 分布式故障/逻辑时钟/复制分片与哈希账本基础；分布式共识/BFT/机制设计、区块链状态树/EVM/ZK/Rollup |
| **06** | `knowledge/06-finance-markets/` | `finance-markets` | 1 + 2 = 3 | 复式记账/资金时间价值/金融工具基础；现代货币创造与全球清算、金融市场微观结构（CLOB/逆向选择/AMM LVR） |
| **07** | `knowledge/07-energy-industry/` | `energy-industry` | 2 + 2 = 4 | 电学三相交流与半导体物理/平台经济基础；交流电网同步惯量/LMP/AI 电力墙、科技标准与全球半导体供应链 |

### 直达链接

- **01｜AI / 大模型与极致压缩**：[总导图](knowledge/01-ai-llm/00-ai-llm-index.md) · [00a 数学优化基础](knowledge/01-ai-llm/00a-ml-math-and-optimization-foundations.md) · [00b 神经网络与 Transformer](knowledge/01-ai-llm/00b-neural-networks-and-transformer-foundations.md) · [01 矩阵与低秩](knowledge/01-ai-llm/01-higher-order-matrices-and-tensors.md) · [02 残差流与几何](knowledge/01-ai-llm/02-multilayer-matrices-and-representation-geometry.md) · [03 注意力与长上下文](knowledge/01-ai-llm/03-attention-geometry-and-long-context.md) · [04 训练对齐与推理](knowledge/01-ai-llm/04-training-alignment-and-inference-systems.md) · [05 现代 RAG](knowledge/01-ai-llm/05-modern-rag-retrieval-and-hallucination-control.md) · [06 低比特量化](knowledge/01-ai-llm/06-llm-quantization-and-extreme-bit-compression.md) · [07 蒸馏/MoE/压缩前沿](knowledge/01-ai-llm/07-model-distillation-moe-and-compression-frontiers.md)
- **02｜系统、硬件、编译与数据库内核**：[总导图](knowledge/02-systems-compilers/00-systems-compilers-index.md) · [00a 组成原理与 OS 基础](knowledge/02-systems-compilers/00a-computer-arch-and-os-foundations.md) · [00b 编译与关系数据库基础](knowledge/02-systems-compilers/00b-compilers-and-relational-db-foundations.md) · [01 OS 虚拟内存与 IO](knowledge/02-systems-compilers/01-os-virtual-memory-and-high-perf-io.md) · [02 容器/虚拟化/eBPF](knowledge/02-systems-compilers/02-containers-virtualization-and-ebpf.md) · [03 GPU 硬件物理](knowledge/02-systems-compilers/03-gpu-architecture-and-memory-wall.md) · [04 LLVM/MLIR 与内存模型](knowledge/02-systems-compilers/04-compilers-llvm-jit-and-memory-models.md) · [05 PostgreSQL 与 Supabase](knowledge/02-systems-compilers/05-postgres-and-supabase-internals.md)
- **03｜现代网络协议与 Web 数据工程**：[总导图](knowledge/03-network-data/00-network-data-index.md) · [00a 网络与 Web 协议基础](knowledge/03-network-data/00a-networking-tcpip-and-http-foundations.md) · [01 TCP/BBR/QUIC](knowledge/03-network-data/01-tcp-udp-congestion-and-quic.md) · [02 BGP/DNS/NAT](knowledge/03-network-data/02-bgp-dns-and-nat-traversal.md) · [03 VPS 网络栈与反代](knowledge/03-network-data/03-vps-netstack-and-reverse-proxy.md) · [04 合规 Web 采集](knowledge/03-network-data/04-compliant-web-crawling-and-rag-ingestion.md) · [脚本模板](scripts/polite_crawler_template.py)
- **04｜安全、应用密码学与信任边界**：[总导图](knowledge/04-security-trust/00-security-trust-index.md) · [00a 安全与密码学基础](knowledge/04-security-trust/00a-security-crypto-and-web-trust-foundations.md) · [01 零信任](knowledge/04-security-trust/01-trust-boundary-and-zero-trust.md) · [02 密码学与 PKI/TLS](knowledge/04-security-trust/02-applied-crypto-and-pki-tls.md) · [03 OAuth/JWT/Passkeys](knowledge/04-security-trust/03-identity-oauth-jwt-and-access-control.md) · [04 漏洞机理与防护](knowledge/04-security-trust/04-system-vulns-and-defense-mechanisms.md) · [05 检测与应急响应](knowledge/04-security-trust/05-adversary-models-detection-and-ir.md) · [06 Web Bot 防护与证明](knowledge/04-security-trust/06-web-bot-defense-and-attestation-architecture.md)
- **05｜分布式共识与 Web3 全栈**：[总导图](knowledge/05-distributed-web3/00-distributed-web3-index.md) · [00a 分布式与区块链基础](knowledge/05-distributed-web3/00a-distributed-systems-and-blockchain-foundations.md) · [01 分布式共识与博弈](knowledge/05-distributed-web3/01-distributed-consensus-and-mechanism-design.md) · [02 区块链/ZK/Rollup](knowledge/05-distributed-web3/02-blockchain-internals-zk-and-modular-rollups.md)
- **06｜现代金融与市场微观结构**：[总导图](knowledge/06-finance-markets/00-finance-markets-index.md) · [00a 会计、货币与市场基础](knowledge/06-finance-markets/00a-accounting-money-and-financial-markets-foundations.md) · [01 货币创造与全球清算](knowledge/06-finance-markets/01-modern-money-and-global-clearing.md) · [02 市场微观结构与 AMM](knowledge/06-finance-markets/02-financial-market-microstructure-and-amm.md)
- **07｜能源电网与半导体产业**：[总导图](knowledge/07-energy-industry/00-energy-industry-index.md) · [00a 电学与电力系统基础](knowledge/07-energy-industry/00a-electricity-and-power-systems-foundations.md) · [00b 半导体物理与科技经济基础](knowledge/07-energy-industry/00b-semiconductor-physics-and-tech-economics-foundations.md) · [01 交流电网与 AI 电力墙](knowledge/07-energy-industry/01-power-grids-inertia-and-electricity-markets.md) · [02 科技标准与芯片供应链](knowledge/07-energy-industry/02-tech-standards-and-chip-supply-chain.md)

---

## 3. 本地离线检索工具快速上手（仅需 Python 3.10+）

```powershell
# 1. 构建 / 增量同步本地 SQLite 索引
python rag.py index

# 2. 中英文混合检索（覆盖基础底座与进阶深潜）
python rag.py query "交叉熵损失 KL 散度与最大似然估计为什么等价"
python rag.py query "为什么 TCP 建连需要三次握手而不是两次"
python rag.py query "为什么市场利率上升存量债券价格会下跌"
python rag.py query "为什么高压输电可以大幅降低线路发热损耗"

# 3. 按领域编号（--stage 1..7）与域名（--domain）过滤
python rag.py query "QuaRot 旋转量化" --stage 1 --domain ai-llm
python rag.py query "IEEE 754 浮点数 补码" --stage 2 --domain systems-compilers
python rag.py query "CIDR 最长前缀匹配 ARP" --stage 3 --domain network-data
python rag.py query "CIA 三元组 数字签名 HMAC" --stage 4 --domain security-trust
python rag.py query "Lamport 逻辑时钟 一致性哈希 默克尔树" --stage 5 --domain distributed-web3
python rag.py query "复式记账 偿付能力 流动性 收益率曲线" --stage 6 --domain finance-markets
python rag.py query "功率因数 三相交流电 MOSFET 登纳德缩放" --stage 7 --domain energy-industry

# 4. 导出上下文包 / 追踪从基础底座到进阶专题的完整逻辑链
python rag.py export "为什么单并发大模型生成很慢，以及如何加速" -k 4
python rag.py chain ai-04-training-inference --format markdown
python rag.py list
python rag.py stats
python rag.py interactive

# 5. （可选）三路混合稠密向量检索（Ollama / OpenAI 兼容 / Gemini）
python rag.py embed --provider ollama --model bge-m3
python rag.py query "为什么编译器会把我的安全检查代码删掉" --dense --embed-provider ollama --embed-model bge-m3
```

---

## 4. 目录结构与自动化测试

```text
.
├── README.md                    # 项目入口与 7 大领域系统导航
├── rag.py                       # 零依赖离线 RAG 命令行入口
├── knowledge/                   # 按纯领域组织的系统化 Markdown 知识库
│   ├── TEMPLATE.md              # 新增专题文档标准模板
│   ├── 00-atlas/                # 全局未知的未知地图与 7 领域系统架构清单
│   ├── 01-ai-llm/               # 领域 1：AI / 大模型与极致压缩（2 基础 + 7 深潜）
│   ├── 02-systems-compilers/    # 领域 2：OS、容器/eBPF、GPU、编译器、PostgreSQL（2 基础 + 5 深潜）
│   ├── 03-network-data/         # 领域 3：网络协议栈与合规 Web 数据采集（1 基础 + 4 深潜）
│   ├── 04-security-trust/       # 领域 4：安全、密码学、信任边界与 Bot 防护（1 基础 + 6 深潜）
│   ├── 05-distributed-web3/     # 领域 5：分布式共识、拜占庭博弈与区块链 Web3（1 基础 + 2 深潜）
│   ├── 06-finance-markets/      # 领域 6：现代货币、全球清算与市场微观结构（1 基础 + 2 深潜）
│   └── 07-energy-industry/      # 领域 7：交流电网、电力市场与半导体供应链（2 基础 + 2 深潜）
├── scripts/
│   └── polite_crawler_template.py
├── rag_tool/                    # 纯 Python 标准库混合检索引擎
└── tests/                       # 零依赖 unittest 自动化测试套件
```

运行全量自动化测试：

```powershell
python -m unittest discover -s tests -v
```
