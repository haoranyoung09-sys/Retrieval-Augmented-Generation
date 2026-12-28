# 计算机与现代技术体系知识库（带本地混合 RAG 检索引擎）

结构化 Markdown 知识库与纯 Python 标准库本地检索引擎（零外部依赖，兼容 GitHub / Obsidian / VS Code 阅读与离线检索）。

## 1. 仓库特性

- **8 个独立领域分区 + 全局思维导图/思维链中枢**：共包含 **71 篇可检索文档**（11 篇基础篇 + 49 篇进阶篇 + 8 篇带全景 `mindmap` 与因果演进链的领域索引 + 3 篇全局总览与思维链索引），每篇文档带 YAML Frontmatter（`id` / `domain` / `tags` / `prerequisites` / `related`）与带因果标注的 Mermaid 逻辑图，形成可追溯的前置依赖与排障推理图谱。
- **本地混合检索**：默认使用纯 Python 3 标准库实现 BM25+、字符 N-gram TF-IDF 与 RRF 融合检索，支持 SHA-256 增量 SQLite 索引、中英双语同义词桥接、行号溯源及 LLM 上下文导出。
- **可选稠密向量融合**：通过 `rag_tool/embeddings.py` 可选接入本地 Ollama 或 OpenAI 兼容 / Gemini Embedding 接口，开启三路 RRF 混合检索。

```mermaid
flowchart LR
    MD["knowledge/ 8 大领域 + 思维导图与思维链<br/>基础篇 00a-00b -> 进阶篇 01-10"] --> IDX["rag.py index<br/>结构分块 + SHA-256 增量 SQLite 索引"]
    IDX --> RET["rag.py query / export / chain<br/>BM25+ / N-gram TF-IDF / RRF 融合<br/>中英同义词桥接 + 依赖链 Mermaid 生成"]
    RET --> HUMAN["本地离线阅读<br/>返回源文件行号与上下游逻辑链"]
    RET --> LLM["导出带溯源标注的上下文包<br/>供本地或云端 LLM 使用"]
```

---

## 2. 知识库目录

- **全局索引与思维导图**
  - [跨领域知识总览与常见故障根因对照](knowledge/00-atlas/00-unknown-unknowns-radar.md)
  - [知识库目录结构与全量文档索引](knowledge/00-atlas/01-five-stage-roadmap.md)
  - [全局知识思维导图与跨领域端到端思维链条](knowledge/00-atlas/02-global-mindmap-and-thinking-chains.md)

| 编号 | 目录 | `domain` | 篇数（基础+进阶） | 覆盖范围 |
| :---: | :--- | :--- | :---: | :--- |
| **01** | `knowledge/01-ai-llm/` | `ai-llm` | 2 + 10 = 12 | 数学优化、标准 Transformer、高阶矩阵与 LoRA、残差流几何、注意力与长上下文、训练推理系统、RAG、量化、蒸馏/MoE、对齐拒答几何、AI Agent 上下文工程与评测、多模态与流匹配生成 |
| **02** | `knowledge/02-systems-compilers/` | `systems-compilers` | 2 + 9 = 11 | 组成原理、OS 并发、编译与关系数据库基础、虚拟内存与高性能 IO、容器与 eBPF、GPU、LLVM/MLIR、PostgreSQL、SQLite、编程语言谱系、缓存感知数据结构与算法、NVMe SSD/文件系统/RAID/对象存储 |
| **03** | `knowledge/03-network-data/` | `network-data` | 1 + 5 = 6 | TCP/IP 与 HTTP 基础、拥塞控制与 QUIC、BGP/DNS/NAT 穿透、VPS 网络栈与反向代理、合规 Web 采集、CDN 边缘加速/REST-gRPC-GraphQL 协议与 WebRTC 实时通信 |
| **04** | `knowledge/04-security-trust/` | `security-trust` | 1 + 7 = 8 | CIA 与密码学原语、零信任与威胁建模、AEAD 与 PKI/TLS、OAuth/OIDC/JWT/Passkeys、系统漏洞与纵深防护、检测与应急响应、Web Bot 防护与证明、密钥管理/KMS-HSM/机密计算 TEE 与隐私增强计算 |
| **05** | `knowledge/05-distributed-web3/` | `distributed-web3` | 1 + 4 = 5 | 分布式故障/时钟/复制分片与哈希账本基础、共识算法/BFT/机制设计、区块链状态树/EVM/零知识证明/模块化 Rollup、分布式缓存 Redis/消息队列 Kafka/Outbox-Saga、分布式存储分片/Spanner-HLC 事务与 CRDT |
| **06** | `knowledge/06-finance-markets/` | `finance-markets` | 1 + 3 = 4 | 复式记账/货币分层/利率债券与订单基础、现代货币创造与全球清算、金融市场微观结构（CLOB/做市商/冲击成本/AMM LVR）、衍生品定价/Greeks/CVaR 凯利公式与去杠杆流动性螺旋 |
| **07** | `knowledge/07-energy-industry/` | `energy-industry` | 2 + 3 = 5 | 电路与三相交流基础、半导体器件与平台经济基础、交流电网惯量/电力市场/AI 电力约束、技术标准/开源协议与半导体供应链、数据中心热力学液冷/储能核电基荷与 AI 算力 TCO 经济学 |
| **08** | `knowledge/08-software-engineering/` | `software-engineering` | 1 + 8 = 9 | 全栈交付基础、前端边界、后端 API 与并发可靠性、六类软件权限与安全、隐私合规与上线核查、Docker 容器工程、文件格式全景、可观测性/SRE/火焰图排障、Git 内核/模块化架构与 CI/CD 治理 |

### 文档直达

- **01｜AI 与大模型**：[索引与导图](knowledge/01-ai-llm/00-ai-llm-index.md) · [00a 数学与优化基础](knowledge/01-ai-llm/00a-ml-math-and-optimization-foundations.md) · [00b 神经网络与 Transformer](knowledge/01-ai-llm/00b-neural-networks-and-transformer-foundations.md) · [01 高阶矩阵与低秩](knowledge/01-ai-llm/01-higher-order-matrices-and-tensors.md) · [02 残差流与表示几何](knowledge/01-ai-llm/02-multilayer-matrices-and-representation-geometry.md) · [03 注意力与长上下文](knowledge/01-ai-llm/03-attention-geometry-and-long-context.md) · [04 训练对齐与推理系统](knowledge/01-ai-llm/04-training-alignment-and-inference-systems.md) · [05 现代 RAG](knowledge/01-ai-llm/05-modern-rag-retrieval-and-hallucination-control.md) · [06 低比特量化](knowledge/01-ai-llm/06-llm-quantization-and-extreme-bit-compression.md) · [07 蒸馏/MoE/压缩](knowledge/01-ai-llm/07-model-distillation-moe-and-compression-frontiers.md) · [08 对齐拒答几何与护栏](knowledge/01-ai-llm/08-alignment-refusal-geometry-and-representation-steering.md) · [09 Agent 上下文工程与评测](knowledge/01-ai-llm/09-ai-agents-tool-use-context-engineering-and-evals.md) · [10 多模态、扩散与流匹配](knowledge/01-ai-llm/10-multimodal-llms-vision-diffusion-and-flow-matching.md)
- **02｜计算机系统、编译与存储数据库**：[索引与导图](knowledge/02-systems-compilers/00-systems-compilers-index.md) · [00a 组成原理与 OS 基础](knowledge/02-systems-compilers/00a-computer-arch-and-os-foundations.md) · [00b 编译与关系数据库基础](knowledge/02-systems-compilers/00b-compilers-and-relational-db-foundations.md) · [01 OS 虚拟内存与 IO](knowledge/02-systems-compilers/01-os-virtual-memory-and-high-perf-io.md) · [02 容器/虚拟化/eBPF](knowledge/02-systems-compilers/02-containers-virtualization-and-ebpf.md) · [03 GPU 硬件架构](knowledge/02-systems-compilers/03-gpu-architecture-and-memory-wall.md) · [04 LLVM/MLIR 与内存模型](knowledge/02-systems-compilers/04-compilers-llvm-jit-and-memory-models.md) · [05 PostgreSQL 与 Supabase](knowledge/02-systems-compilers/05-postgres-and-supabase-internals.md) · [06 SQLite 与嵌入式数据库](knowledge/02-systems-compilers/06-sqlite-internals-and-embedded-databases.md) · [07 编程语言谱系与选型](knowledge/02-systems-compilers/07-programming-languages-paradigms-and-selection.md) · [08 工程数据结构与缓存算法](knowledge/02-systems-compilers/08-engineering-data-structures-and-cache-aware-algorithms.md) · [09 NVMe SSD、文件系统与对象存储](knowledge/02-systems-compilers/09-storage-hardware-ssd-filesystems-and-object-storage.md)
- **03｜网络协议与 Web 数据工程**：[索引与导图](knowledge/03-network-data/00-network-data-index.md) · [00a TCP/IP 与 HTTP 基础](knowledge/03-network-data/00a-networking-tcpip-and-http-foundations.md) · [01 TCP/BBR/QUIC](knowledge/03-network-data/01-tcp-udp-congestion-and-quic.md) · [02 BGP/DNS/NAT](knowledge/03-network-data/02-bgp-dns-and-nat-traversal.md) · [03 VPS 网络栈与反代](knowledge/03-network-data/03-vps-netstack-and-reverse-proxy.md) · [04 合规 Web 采集](knowledge/03-network-data/04-compliant-web-crawling-and-rag-ingestion.md) · [05 CDN 边缘、API 协议与 WebRTC](knowledge/03-network-data/05-cdn-edge-networking-api-protocols-and-realtime-media.md) · [采集脚本模板](scripts/polite_crawler_template.py)
- **04｜信息安全与密码学**：[索引与导图](knowledge/04-security-trust/00-security-trust-index.md) · [00a 安全与密码学基础](knowledge/04-security-trust/00a-security-crypto-and-web-trust-foundations.md) · [01 零信任与威胁建模](knowledge/04-security-trust/01-trust-boundary-and-zero-trust.md) · [02 应用密码学与 PKI/TLS](knowledge/04-security-trust/02-applied-crypto-and-pki-tls.md) · [03 OAuth/JWT/Passkeys](knowledge/04-security-trust/03-identity-oauth-jwt-and-access-control.md) · [04 系统漏洞与防护](knowledge/04-security-trust/04-system-vulns-and-defense-mechanisms.md) · [05 检测与应急响应](knowledge/04-security-trust/05-adversary-models-detection-and-ir.md) · [06 Web Bot 防护与证明](knowledge/04-security-trust/06-web-bot-defense-and-attestation-architecture.md) · [07 密钥管理、KMS/HSM 与机密计算 TEE](knowledge/04-security-trust/07-secrets-kms-hardware-trust-and-privacy-engineering.md)
- **05｜分布式系统与 Web3**：[索引与导图](knowledge/05-distributed-web3/00-distributed-web3-index.md) · [00a 分布式与区块链基础](knowledge/05-distributed-web3/00a-distributed-systems-and-blockchain-foundations.md) · [01 共识算法与机制设计](knowledge/05-distributed-web3/01-distributed-consensus-and-mechanism-design.md) · [02 区块链/ZK/Rollup](knowledge/05-distributed-web3/02-blockchain-internals-zk-and-modular-rollups.md) · [03 分布式缓存、消息队列与 Outbox/Saga](knowledge/05-distributed-web3/03-distributed-caching-messaging-and-event-driven-systems.md) · [04 分布式存储、分片事务与 CRDT](knowledge/05-distributed-web3/04-distributed-storage-replication-sharding-and-crdts.md)
- **06｜金融清算与市场微观结构**：[索引与导图](knowledge/06-finance-markets/00-finance-markets-index.md) · [00a 会计、货币与市场基础](knowledge/06-finance-markets/00a-accounting-money-and-financial-markets-foundations.md) · [01 货币创造与全球清算](knowledge/06-finance-markets/01-modern-money-and-global-clearing.md) · [02 市场微观结构与 AMM](knowledge/06-finance-markets/02-financial-market-microstructure-and-amm.md) · [03 衍生品定价、风险度量与流动性螺旋](knowledge/06-finance-markets/03-derivatives-pricing-risk-management-and-macro-cycles.md)
- **07｜能源电力与算力硬件产业**：[索引与导图](knowledge/07-energy-industry/00-energy-industry-index.md) · [00a 电学与电力系统基础](knowledge/07-energy-industry/00a-electricity-and-power-systems-foundations.md) · [00b 半导体物理与产业经济](knowledge/07-energy-industry/00b-semiconductor-physics-and-tech-economics-foundations.md) · [01 交流电网与电力市场](knowledge/07-energy-industry/01-power-grids-inertia-and-electricity-markets.md) · [02 技术标准与半导体供应链](knowledge/07-energy-industry/02-tech-standards-and-chip-supply-chain.md) · [03 机房液冷、储能核电与算力经济学](knowledge/07-energy-industry/03-datacenter-cooling-energy-storage-and-compute-economics.md)
- **08｜软件架构、前后端工程与上线边界**：[索引与导图](knowledge/08-software-engineering/00-software-engineering-index.md) · [00a 全栈交付基础](knowledge/08-software-engineering/00a-software-engineering-and-web-stack-foundations.md) · [01 前端与客户端边界](knowledge/08-software-engineering/01-frontend-architecture-and-client-boundaries.md) · [02 后端 API 与可靠性](knowledge/08-software-engineering/02-backend-api-data-flow-and-reliability.md) · [03 各类型软件权限与安全](knowledge/08-software-engineering/03-app-archetypes-permissions-and-boundaries.md) · [04 数据隐私与上线核查](knowledge/08-software-engineering/04-privacy-compliance-and-production-readiness.md) · [05 Docker 容器工程](knowledge/08-software-engineering/05-docker-containers-and-deployment-engineering.md) · [06 文件格式与序列化](knowledge/08-software-engineering/06-file-formats-encoding-and-serialization.md) · [07 可观测性、SRE 与性能排障](knowledge/08-software-engineering/07-observability-sre-incident-debugging-and-performance.md) · [08 Git 内核、模块化架构与 CI/CD](knowledge/08-software-engineering/08-git-internals-code-architecture-and-ci-cd-engineering.md)

---

## 3. 本地检索工具使用（Python 3.10+）

```powershell
# 1. 构建或增量更新本地 SQLite 索引
python rag.py index

# 2. 中英文混合检索
python rag.py query "Agent 约束解码 KV 前缀缓存 Context Rot pass^k"
python rag.py query "SSD FTL 写放大 WAF PLP 断电保护电容"
python rag.py query "Redis 缓存击穿 Singleflight Transactional Outbox Saga"
python rag.py query "OpenTelemetry 高基数爆炸 尾延迟放大 火焰图排障"

# 3. 按领域编号（--stage 1..8）与域名（--domain）过滤
python rag.py query "Flow Matching Rectified Flow DiT CFG" --stage 1 --domain ai-llm
python rag.py query "SwissTable HyperLogLog Bloom Filter Ring Buffer" --stage 2 --domain systems-compilers
python rag.py query "Origin Shield 缓存投毒 WebRTC SFU DTLS-SRTP" --stage 3 --domain network-data
python rag.py query "信封加密 KEK DEK 机密计算 TEE 差分隐私 FHE" --stage 4 --domain security-trust
python rag.py query "Spanner TrueTime Percolator HLC CRDT 离线协作" --stage 5 --domain distributed-web3
python rag.py query "Black-Scholes Gamma Squeeze CVaR 凯利公式 流动性螺旋" --stage 6 --domain finance-markets
python rag.py query "120kW 冷板液冷 DLC 鸭子曲线 核电 SMR MFU TCO" --stage 7 --domain energy-industry
python rag.py query "Git Merkle DAG bisect 模块化单体 康威定律 Feature Flags" --stage 8 --domain software-engineering

# 4. 导出上下文包与动态生成依赖链 Mermaid 导图
python rag.py export "为什么单并发大模型生成很慢，以及如何加速" -k 4
python rag.py chain ai-09-agents-context-evals --format markdown
python rag.py list
python rag.py stats
python rag.py interactive

# 5. （可选）接入稠密向量三路 RRF 检索（Ollama / OpenAI 兼容 / Gemini）
python rag.py embed --provider ollama --model bge-m3
python rag.py query "为什么编译器会把我的安全检查代码删掉" --dense --embed-provider ollama --embed-model bge-m3
```

---

## 4. 目录结构与测试

```text
.
├── README.md                    # 项目说明与全量文档索引
├── rag.py                       # 离线 RAG 命令行入口
├── knowledge/                   # 按领域组织的 Markdown 知识库
│   ├── TEMPLATE.md              # 文档编写与思维链模板
│   ├── 00-atlas/                # 全局雷达、全量索引、全景思维导图与跨领域思维链条
│   ├── 01-ai-llm/               # 领域 1：AI、Agent 与多模态（2 基础 + 10 进阶）
│   ├── 02-systems-compilers/    # 领域 2：系统、硬件、编译、算法、存储与数据库（2 基础 + 9 进阶）
│   ├── 03-network-data/         # 领域 3：网络协议、CDN/API/WebRTC 与合规采集（1 基础 + 5 进阶）
│   ├── 04-security-trust/       # 领域 4：安全、密码学、KMS/TEE 与 Bot 防护（1 基础 + 7 进阶）
│   ├── 05-distributed-web3/     # 领域 5：缓存/消息队列、分布式存储、共识与 Web3（1 基础 + 4 进阶）
│   ├── 06-finance-markets/      # 领域 6：货币清算、市场微观结构与衍生品风控（1 基础 + 3 进阶）
│   ├── 07-energy-industry/      # 领域 7：电网、芯片供应链、机房液冷与算力经济（2 基础 + 3 进阶）
│   └── 08-software-engineering/ # 领域 8：前后端、容器、文件格式、SRE 排障与 Git/CI-CD（1 基础 + 8 进阶）
├── scripts/
│   └── polite_crawler_template.py
├── rag_tool/                    # 纯 Python 标准库混合检索引擎
└── tests/                       # unittest 自动化测试套件
```

运行全量测试：

```powershell
python -m unittest discover -s tests -v
```
