---
id: atlas-00-radar
title: 跨领域知识总览与常见故障根因对照
stage: 1
domain: atlas
status: complete
difficulty: foundational-meta
tags: [knowledge-atlas, systems-thinking, leaky-abstractions, mental-models, cross-domain]
prerequisites: []
related: [atlas-01-roadmap, ai-00-index, sys-00-index, net-00-index, sec-00-index, cw3-00-index, soc-00-index, found-00-index, swe-00-index]
summary: 总结 AI、系统、网络、安全、分布式、金融、能源与软件工程八大领域的跨层耦合关系，并提供常见工程故障表象与底层根因的快速对照表。
---

# 跨领域知识总览与常见故障根因对照

## 1. 跨层耦合与抽象泄漏的常见来源

复杂工程问题往往发生在相邻技术层的接缝处，单纯停留在上层 API 或单一学科视角难以定位根因：

1. **术语索引断层**：底层机制通常压缩在高度精炼的专有术语背后（如 `RoPE`、`Roofline`、`BGP Anycast`、`ICE/NAT`、`PostgreSQL WAL`、`RLS`、`SSRF`、`LSM-Tree`、`RTGS/CLS`），缺少准确概念映射会导致检索与排查盲区。
2. **抽象泄漏（Leaky Abstractions）**：云平台（如 Supabase、托管推理服务）和框架（如 PyTorch）在常规负载下隐藏了底层细节；一旦触及高并发、长上下文、冷启动、跨域认证、内网穿透或数据一致性，底层实现约束便会直接暴露。
3. **跨层耦合效应**：
   - 大模型推理延迟往往不是算力不足，而是 **AI 算法（KV Cache）× 硬件物理（GPU HBM 显存带宽）× OS 内存管理（分页）** 共同作用的结果；
   - 现代 BaaS 实时同步与权限控制本质上是 **数据库存储引擎（WAL + 逻辑复制槽）× 认证授权（JWT Claims + RLS）** 的联动；
   - 跨境服务或内网连接异常往往涉及 **运营商 CGNAT × 内核状态防火墙（conntrack）× DNS 解析链 × TLS SNI 握手** 多层叠加。

## 2. 八大领域跨域依赖总图

```mermaid
flowchart TB
    D1["01｜AI 与大模型<br/>数学与 Transformer 基础 -> 高阶矩阵 / 残差流 / 注意力 / 训练推理 / RAG / 量化与 MoE"]
    D2["02｜计算机系统、编译与数据库<br/>组成原理与编译-SQL 基础 -> OS 虚拟内存与 IO / 容器与 eBPF / GPU / LLVM-MLIR / PostgreSQL"]
    D3["03｜网络协议与 Web 数据工程<br/>TCP-IP 与 HTTP 基础 -> BBR 与 QUIC / BGP-DNS-NAT / VPS 反代 / 合规 Web 采集"]
    D4["04｜信息安全与密码学<br/>CIA 与密码学原语 -> 零信任 / AEAD-TLS / OAuth-Passkeys / 漏洞防护 / IR / Bot 防护"]
    D5["05｜分布式系统与 Web3<br/>部分故障与默克尔树基础 -> FLP-CAP-Raft-BFT / 状态树-EVM-ZK-Rollup"]
    D6["06｜金融清算与市场微观结构<br/>复式记账与利率订单基础 -> 货币派生与全球清算 / CLOB-逆向选择-AMM LVR"]
    D7["07｜能源电力与半导体产业<br/>电学三相与半导体经济基础 -> 50Hz 电网惯量与电力市场 / 标准专利与芯片供应链"]
    D8["08｜软件架构、前后端工程与上线边界<br/>全栈交付基础 -> 前端边界 / 后端可靠性 / 六类软件权限安全 / 隐私合规与上线核查"]

    D2 -.->|"GPU 存储金字塔 / 编译优化 / OS 分页支撑推理与训练"| D1
    D3 -.->|"合规语料采集与 SSE 流式传输"| D1
    D4 -.->|"提示词注入防护与隔离边界"| D1
    D2 -.->|"eBPF/XDP 与内核事件循环支撑高并发网络"| D3
    D4 -.->|"TLS/mTLS 与 Bot 身份证明保护传输与接入层"| D3
    D2 -.->|"WAL 持久化与低延迟并发支撑复制状态机"| D5
    D3 -.->|"网络分区与广播时延决定共识边界"| D5
    D4 -.->|"签名与零知识证明支撑链上安全"| D5
    D5 -.->|"MEV/PBS 与链上结算衔接金融交易"| D6
    D7 -.->|"电力并网墙与 CoWoS/HBM 产能决定算力上限"| D2
    D4 -.->|"鉴权加密与威胁模型落地到各类型软件边界"| D8
    D2 -.->|"数据库事务与容器沙箱支撑后端可靠性与隔离"| D8
    D3 -.->|"HTTP 缓存、SSE 与反向代理支撑前后端交付"| D8
```

## 3. 常见工程问题与底层根因对照表

| 常见现象 | 常见误判 | 底层根因 | 关联文档 |
| :--- | :--- | :--- | :--- |
| 单并发运行大模型时 `nvidia-smi` 利用率高但吐字很慢 | 认为显卡浮点算力不足 | 自回归 **Decode 阶段受限于显存带宽（Memory-Bandwidth-Bound）**，算术强度远低于 H100 **295 FLOPs/B Roofline 拐点**，瓶颈在权重与 KV Cache 从 HBM 搬运 | `ai-04` × `sys-03` |
| RAG 接入强 Embedding 模型后，搜型号、专有名词与代码仍不准 | 认为向量模型维度不够 | 稠密双塔（Bi-Encoder）将文本压缩为单向量会丢失精确词面信号；需结合 **BM25 稀疏检索 + 稠密检索 + RRF 融合 + Reranker** | `ai-05` |
| 长文本塞入 128K 上下文后，模型漏掉中段关键条款 | 认为提示词写法有问题 | **Lost in the Middle**、**RoPE 频段外推衰减**与**注意力熵稀释**导致中段权重衰减 | `ai-03`, `ai-05` |
| LoRA 改动极少参数即可适配风格，却难以注入大量新事实 | 认为 rank 太小需调大十倍 | 微调主要在低**本征维度**子空间内调整已有表示路由；注入新事实应采用 **RAG** 或持续预训练，盲目增大 rank 易引发灾难性遗忘 | `ai-01`, `ai-04` |
| 两台主机均可访问公网，却无法 P2P 直连 | 认为 Socket 代码有误 | 运营商 **CGNAT / 对称型 NAT** 动态改写端口映射，需 **STUN / TURN / ICE** 打洞或 **WireGuard + DERP** 中继 | `net-02` |
| 跨洋 VPS 跑不满带宽、随机丢包，或 AI 流式输出整段卡顿 | 认为线路限速或接口故障 | 丢包驱动 **CUBIC + Bufferbloat** 需切换 **BBR+fq**；**`nf_conntrack` 表满** / **Accept 队列溢出**；Nginx 默认 **`proxy_buffering on`** 缓冲 SSE 流 | `net-01`, `net-03` |
| 前端直连 Supabase 数据库查询无返回结果，或担心权限暴露 | 认为前端直连不安全需重写后端 | Supabase 通过 **PostgREST + JWT Claims + PostgreSQL RLS（行级安全）** 在数据库内核层执行行级权限裁剪 | `net-04` × `sec-03` |
| 接口已做登录校验，仍被读取他人数据或探测到云内网 | 认为登录中间件即可防护 | **IDOR / BOLA（对象级越权）**、**SSRF 访问云元数据 `169.254.169.254`（需 IMDSv2）** 与信任边界错位 | `sec-01`, `sec-04` |
| 数据库/Redis 正常响应 2ms，定期或 `bgsave` 时卡顿数秒甚至 OOM | 认为磁盘故障或内存泄漏 | **Page Cache 脏页撞上 `vm.dirty_ratio` 与 `fsync` 延迟悬崖**；**写时复制（CoW）+ 透明大页（THP）**将单字节修改放大为 2MB 整页拷贝 | `sys-01` × `net-04` |
| 宿主机 CPU 空闲但容器周期性延迟飙升，或不可信代码沙箱评审不通过 | 认为 GC 停顿或非 root 容器已够安全 | **Cgroups v2 CFS 节流**配额耗尽被冻结；普通容器共享宿主机内核，多租户不可信代码需 **gVisor / Firecracker MicroVM** | `sys-02` × `sec-01` |
| 跨境银行汇款耗时长、中转费高 | 认为银行系统陈旧网速慢 | **SWIFT 报文流（MT103/ISO 20022）**与**代理行 Nostro/Vostro 头寸结算流 + RTGS**分离，涉及合规筛查与跨法域结算最终性 | `soc-01` |
| 分布式锁发生双写脏数据，或纸面算力相当的替代卡实测落后 | 认为锁有 Bug 或硬件虚标 | 进程 GC 停顿击穿租约锁需服务端 **Fencing Token**；算力壁垒在 **CUDA 软件栈**，供给瓶颈在 **CoWoS 封装与 HBM 堆叠** | `soc-02`, `soc-03` × `sys-03` |

## 4. 使用说明

1. **分级阅读**：每个领域均按 `00a/00b`（基础）→ `01–07`（进阶）组织，可按需从基础顺读或直接查阅特定机制。
2. **检索与图谱追溯**：使用 `python rag.py query "<问题>"` 执行本地混合检索，使用 `python rag.py chain <doc_id>` 查看指定文档的完整前置依赖与关联节点。

## 5. 各领域入口

- **全量文档索引**：[01-five-stage-roadmap.md](./01-five-stage-roadmap.md)
- **领域 1（AI 与大模型）**：[索引](../01-ai-llm/00-ai-llm-index.md) (`ai-00-index`)
- **领域 2（计算机系统、编译与数据库）**：[索引](../02-systems-compilers/00-systems-compilers-index.md) (`sys-00-index`)
- **领域 3（网络协议与 Web 数据工程）**：[索引](../03-network-data/00-network-data-index.md) (`net-00-index`)
- **领域 4（信息安全与密码学）**：[索引](../04-security-trust/00-security-trust-index.md) (`sec-00-index`)
- **领域 5（分布式系统与 Web3）**：[索引](../05-distributed-web3/00-distributed-web3-index.md) (`cw3-00-index`)
- **领域 6（金融清算与市场微观结构）**：[索引](../06-finance-markets/00-finance-markets-index.md) (`soc-00-index`)
- **领域 7（能源电力与半导体产业）**：[索引](../07-energy-industry/00-energy-industry-index.md) (`found-00-index`)
- **领域 8（软件架构、前后端工程与上线边界）**：[索引](../08-software-engineering/00-software-engineering-index.md) (`swe-00-index`)
