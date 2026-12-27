---
id: found-00-index
title: 领域七总导图：能源电网、技术标准与全球算力硬件产业
stage: 7
domain: energy-industry
status: complete
difficulty: advanced
tags: [energy, power-grid, lmp, inertia, semiconductor, asml, euv, cowos, tech-standards, cuda, index]
prerequisites: [atlas-00-radar]
related: [found-02-power-grids-electricity-markets, soc-03-tech-standards-and-chip-supply-chain, ai-00-index, sys-00-index, net-00-index, sec-00-index, cw3-00-index, soc-00-index]
summary: 领域七（能源电网与产业供应链）总导图：收口现代交流电网物理与 AI 电力墙、以及科技标准专利/开源协议博弈与全球半导体算力供应链（EDA→EUV→CoWoS→HBM）共 2 篇宏观物理约束专题。
---

# 领域七总导图：能源电网、技术标准与全球算力硬件产业

> 本目录聚焦制约 AI 与现代数字文明的**物理与产业硬边界**：一端是**瓦特与电网并网墙**，另一端是**光刻、封装与生态锁定墙**。

## 1. 领域因果逻辑图

```mermaid
flowchart LR
    E1["01 现代交流电网与电力市场<br/>50Hz 同步惯量 / LMP 负电价 / AI 并网队列"] --> E2["02 科技标准与半导体算力供应链<br/>SEP-FRAND / 开源博弈 / CUDA 锁定 / EUV-CoWoS-HBM"]
```

## 2. 专题导航

| 编号 | 文档 | 核心机制与隐性壁垒 |
| :---: | :--- | :--- |
| 01 | [现代交流电网物理、同步惯量、节点电力市场与 AI 算力电力墙](01-power-grids-inertia-and-electricity-markets.md) | 50Hz/60Hz 同步惯量、构网型逆变器、无功电压崩溃、UFLS 与黑启动、Merit Order/LMP、AI 集群并网队列 |
| 02 | [现代科技生态隐性权力结构与全球半导体算力供应链](02-tech-standards-and-chip-supply-chain.md) | IETF/3GPP 与 SEP/FRAND、MIT/GPL/BSL/SSPL 博弈、Egress Fee 与 CUDA 锁定、EDA→EUV→代工→CoWoS/HBM |

## 3. 跨领域联动

- **全局入口**：[全局“未知的未知”知识总地图](../00-atlas/00-unknown-unknowns-radar.md) · [知识库演进清单](../00-atlas/01-five-stage-roadmap.md)
- **相邻领域**：
  - [领域一：AI / 大模型与极致压缩](../01-ai-llm/00-ai-llm-index.md)（训练推理成本、算力墙与压缩动机）
  - [领域二：计算机系统、编译与数据库内核](../02-systems-compilers/00-systems-compilers-index.md)（GPU 架构、HBM/NVLink 硬件物理）
  - [领域三：现代网络与 Web 数据工程](../03-network-data/00-network-data-index.md)
  - [领域四：安全、密码学与信任边界](../04-security-trust/00-security-trust-index.md)（供应链安全对照）
  - [领域五：分布式共识与 Web3 全栈](../05-distributed-web3/00-distributed-web3-index.md)
  - [领域六：现代金融与市场微观结构](../06-finance-markets/00-finance-markets-index.md)
