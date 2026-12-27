---
id: found-00-index
title: 领域七索引：能源电力与算力硬件产业
stage: 7
domain: energy-industry
status: complete
difficulty: advanced
tags: [energy, power-grid, lmp, inertia, semiconductor, asml, euv, cowos, tech-standards, cuda, index]
prerequisites: [atlas-00-radar]
related: [eng-00a-electricity-power-foundations, eng-00b-semiconductor-tech-econ-foundations, found-02-power-grids-electricity-markets, soc-03-tech-standards-and-chip-supply-chain, ai-00-index, sys-00-index, net-00-index, sec-00-index, cw3-00-index, soc-00-index, swe-00-index]
summary: 领域七（能源电力与算力硬件产业）文档索引：涵盖电学三相交流与半导体物理/平台经济基础（00a–00b），以及现代交流电网同步惯量与电力市场（01）、技术标准与算力芯片产业格局（02）。
---

# 领域七索引：能源电力与算力硬件产业

本目录覆盖电学与三相交流输电基础、半导体器件物理与产业经济学基础，以及现代交流电网稳定与电力市场定价、技术标准专利与芯片制造封装生态。

## 1. 知识结构图

```mermaid
flowchart LR
    F1["00a 电学与电力系统基础<br/>欧姆定律 / 三相交流 / 功率因数 / 高压降损"] --> E1["01 现代交流电网与电力市场<br/>50Hz 同步惯量 / LMP 负电价 / AI 并网队列"]
    F2["00b 半导体物理与科技经济基础<br/>MOSFET-CMOS / 功耗 CV^2f / 晶圆良率 / 专利与平台经济"] --> E2["02 技术标准与算力芯片产业<br/>SEP-FRAND / 开源博弈 / CUDA 锁定 / EUV-CoWoS-HBM"]
    E1 --> E2
```

## 2. 文档清单

| 编号 | 层级 | 文档 | 覆盖内容 |
| :---: | :---: | :--- | :--- |
| 00a | 基础 | [电学与现代电力系统基础](00a-electricity-and-power-systems-foundations.md) | 电压/电流/功率与能量、直流 vs 交流 RMS、复阻抗与功率三角形、三相交流与高压降损、发输变配与容量因子 |
| 00b | 基础 | [半导体物理与科技产业经济学基础](00b-semiconductor-physics-and-tech-economics-foundations.md) | 硅掺杂与 MOSFET/CMOS、摩尔定律与登纳德缩放失效、晶圆工序与面积良率、固定/边际成本、专利/版权/商业秘密与平台经济 |
| 01 | 进阶 | [现代交流电网物理、同步惯量、节点电力市场与 AI 算力电力墙](01-power-grids-inertia-and-electricity-markets.md) | 50Hz/60Hz 同步惯量、构网型逆变器、无功电压崩溃、UFLS 与黑启动、Merit Order/LMP、AI 集群并网队列 |
| 02 | 进阶 | [现代科技生态隐性权力结构与全球半导体算力供应链](02-tech-standards-and-chip-supply-chain.md) | IETF/3GPP 与 SEP/FRAND、MIT/GPL/BSL/SSPL 博弈、Egress Fee 与 CUDA 锁定、EDA→EUV→代工→CoWoS/HBM |

## 3. 关联领域

- **全局入口**：[跨领域知识总览](../00-atlas/00-unknown-unknowns-radar.md) · [全量文档索引](../00-atlas/01-five-stage-roadmap.md)
- **其他领域**：
  - [领域一：AI 与大模型](../01-ai-llm/00-ai-llm-index.md)
  - [领域二：计算机系统、编译与数据库](../02-systems-compilers/00-systems-compilers-index.md)
  - [领域三：网络协议与 Web 数据工程](../03-network-data/00-network-data-index.md)
  - [领域四：信息安全与密码学](../04-security-trust/00-security-trust-index.md)
  - [领域五：分布式系统与 Web3](../05-distributed-web3/00-distributed-web3-index.md)
  - [领域六：金融清算与市场微观结构](../06-finance-markets/00-finance-markets-index.md)
  - [领域八：软件架构、前后端工程与上线边界](../08-software-engineering/00-software-engineering-index.md)
