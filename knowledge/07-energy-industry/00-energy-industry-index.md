---
id: found-00-index
title: 领域七索引：能源电力与算力硬件产业
stage: 7
domain: energy-industry
status: complete
difficulty: advanced
tags: [energy, power-grid, lmp, inertia, semiconductor, asml, euv, cowos, tech-standards, cuda, datacenter, liquid-cooling, nuclear, economics, index, mindmap]
prerequisites: [atlas-00-radar]
related: [eng-00a-electricity-power-foundations, eng-00b-semiconductor-tech-econ-foundations, found-02-power-grids-electricity-markets, soc-03-tech-standards-and-chip-supply-chain, eng-03-datacenter-cooling-storage-economics, ai-00-index, sys-00-index, net-00-index, sec-00-index, cw3-00-index, soc-00-index, swe-00-index, math-00-index]
summary: 领域七（能源电力与算力硬件产业）文档索引与思维导图：涵盖电学三相交流与半导体物理/产业经济基础（00a–00b），以及现代交流电网同步惯量与电力市场（01）、技术标准与算力芯片供应链（02）、数据中心液冷热力学/储能核电与 AI 算力经济学（03）。
---

# 领域七索引：能源电力与算力硬件产业

本目录覆盖电学与三相交流输电基础、半导体器件物理与产业经济学基础，以及现代交流电网稳定与电力市场定价、技术标准专利与芯片制造封装生态，以及数据中心热力学散热、储能核电基荷供给与 AI 算力全生命周期经济学。

## 1. 领域思维导图

```mermaid
mindmap
  root((07 能源电力与算力硬件产业))
    物理与产业基石
      00a 电学与电力系统基础 — 欧姆定律 · 交流 RMS · 功率三角形与因数 · 三相高压降损 · 容量因子
      00b 半导体物理与科技经济 — MOSFET 与 CMOS · 登纳德缩放失效 · 晶圆良率 · 专利与商业秘密 · 转换成本
    电力系统与芯片供给链
      01 交流电网与电力市场 — 50Hz 同步惯量 · 构网型逆变器 · 电压崩溃与黑启动 · Merit Order 与 LMP 负电价 · AI 并网墙
      02 技术标准与半导体供应链 — IETF 与 SEP-FRAND · 开源协议 BSL-SSPL 博弈 · Egress Fee 与 CUDA 锁定 · EDA 到 EUV 到 CoWoS-HBM
    算力机房物理与单位经济学
      03 机房液冷、储能与算力经济 — PUE 与 WUE · 120kW 机柜风冷极限 · 冷板 DLC 与浸没液冷 · 风光鸭子曲线与 LFP 与核电 SMR · 折旧 TCO 与 MFU
```

## 2. 因果思维演进链（从电子与硅片到 GW 级 AI 算力经济）

```mermaid
flowchart LR
    F1["00a 电学与电力系统基础<br/>欧姆定律 / 三相交流 / 功率因数"] -->|"新能源替代同步机引发频率惯量与并网瓶颈"| E1["01 交流电网与电力市场<br/>50Hz 惯量 / LMP 负电价 / 并网队列"]
    F2["00b 半导体与科技经济基础<br/>MOSFET / 功耗 CV^2f / 良率 / 转换成本"] -->|"极端资本壁垒造就单点生态垄断与封装瓶颈"| E2["02 技术标准与半导体供应链<br/>SEP-FRAND / CUDA 锁定 / EUV-CoWoS-HBM"]
    E1 -->|"电力成为算力集群选址与扩张的第一物理硬约束"| E3["03 机房液冷、储能与算力经济<br/>DLC 液冷 / LFP-核电 SMR / TCO-MFU"]
    E2 -->|"千瓦级芯片紧耦合封装撞上风冷热力学墙并主导折旧成本"| E3
```

## 3. 文档清单与产业推理路径

| 编号 | 层级 | 文档 | 覆盖内容 |
| :---: | :---: | :--- | :--- |
| 00a | 基础 | [电学与现代电力系统基础](00a-electricity-and-power-systems-foundations.md) | 电压/电流/功率与能量、直流 vs 交流 RMS、复阻抗与功率三角形、三相交流与高压降损、发输变配与容量因子 |
| 00b | 基础 | [半导体物理与科技产业经济学基础](00b-semiconductor-physics-and-tech-economics-foundations.md) | 硅掺杂与 MOSFET/CMOS、摩尔定律与登纳德缩放失效、晶圆工序与面积良率、固定/边际成本、专利/版权/商业秘密与平台经济 |
| 01 | 进阶 | [现代交流电网物理、同步惯量、节点电力市场与 AI 算力电力墙](01-power-grids-inertia-and-electricity-markets.md) | 50Hz/60Hz 同步惯量、构网型逆变器、无功电压崩溃、UFLS 与黑启动、Merit Order/LMP、AI 集群并网队列 |
| 02 | 进阶 | [现代科技生态隐性权力结构与全球半导体算力供应链](02-tech-standards-and-chip-supply-chain.md) | IETF/3GPP 与 SEP/FRAND、MIT/GPL/BSL/SSPL 博弈、Egress Fee 与 CUDA 锁定、EDA→EUV→代工→CoWoS/HBM |
| 03 | 进阶 | [算力基础设施物理底座：数据中心热力学、液冷革命、能源储能与 AI 算力经济学](03-datacenter-cooling-energy-storage-and-compute-economics.md) | PUE/WUE 账本、120kW+ 机柜风冷天花板、冷板 DLC vs 浸没液冷、风光鸭子曲线与 LFP/燃气/核电 SMR、集群折旧 TCO 与 MFU 单 Token 成本 |

### 典型实战思维链（按问题直达）

- **分析 AI 算力扩张为何卡在电与冷而非只看流片链**：`00b`（登纳德缩放失效导致芯片功耗暴涨）→ `02`（CoWoS 封装与 HBM 供给约束）→ `01`（5–7 年电网并网队列与脉冲负荷）→ `03`（120kW 机柜逼出 DLC 液冷、核电/燃气自建电源与折旧 TCO 盈亏）。
- **评估软件与芯片护城河及技术路线商业可行性链**：`00b`（固定/边际成本与转换成本）→ `02`（SEP/FRAND 专利池、开源协议演化、云 Egress Fee 与 CUDA 生态锁死）→ `03`（用 MFU、量化与 MoE 杠杆估算真实单位推理经济性）。

## 4. 关联领域

- **全局入口**：[跨领域知识总览](../00-atlas/00-unknown-unknowns-radar.md) · [全量文档索引](../00-atlas/01-five-stage-roadmap.md)
- **其他领域**：
  - [领域一：AI 与大模型](../01-ai-llm/00-ai-llm-index.md)
  - [领域二：计算机系统、编译与数据库](../02-systems-compilers/00-systems-compilers-index.md)
  - [领域三：网络协议与 Web 数据工程](../03-network-data/00-network-data-index.md)
  - [领域四：信息安全与密码学](../04-security-trust/00-security-trust-index.md)
  - [领域五：分布式系统与 Web3](../05-distributed-web3/00-distributed-web3-index.md)
  - [领域六：金融清算与市场微观结构](../06-finance-markets/00-finance-markets-index.md)
  - [领域八：软件架构、前后端工程与上线边界](../08-software-engineering/00-software-engineering-index.md)
  - [领域九：应用统计、排队论、控制论与决策科学](../09-math-stats-decisions/00-math-stats-decisions-index.md)
