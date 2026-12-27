---
id: soc-00-index
title: 领域六总导图：现代货币、全球清算与金融市场微观结构完整体系
stage: 6
domain: finance-markets
status: complete
difficulty: advanced
tags: [finance, money, banking, clearing, swift, clob, market-microstructure, amm, lvr, index]
prerequisites: [atlas-00-radar]
related: [fin-00a-accounting-money-markets-foundations, soc-01-money-and-global-clearing, found-03-market-microstructure-amm, ai-00-index, sys-00-index, net-00-index, sec-00-index, cw3-00-index, found-00-index]
summary: 领域六（现代金融与市场微观结构）总导图：串联复式记账/资金时间价值/金融工具基础（00a），直抵宏观货币创造与全球清算结算最终性（01）及微观订单簿/做市商博弈/AMM LVR（02）共 3 篇专题。
---

# 领域六总导图：现代货币、全球清算与金融市场微观结构完整体系

> 本目录从**复式记账恒等式、M0–M2 货币分层、利率债券久期与订单买卖价差**起步，完整打通现代金融世界的“账本基元 → 宏观清算层 → 微观交易撮合层”。

## 1. 领域因果逻辑图

```mermaid
flowchart LR
    F0["00a 会计账本、货币金融与市场基础<br/>复式记账 / 资金时间价值 / 债券久期 / 市价限价单与 x*y=k"] --> F1["01 现代货币创造与全球清算<br/>贷款创造存款 / Basel III / SWIFT / RTGS / CLS / CCP"]
    F0 --> F2["02 金融市场微观结构与 AMM<br/>CLOB / 逆向选择 VPIN / 平方根冲击 / Uniswap LVR"]
    F1 --> F2
```

## 2. 专题导航

| 编号 | 层级 | 文档 | 核心机制与知识主干 |
| :---: | :---: | :--- | :--- |
| 00a | 基础底座 | [会计账本、货币金融与市场基础](00a-accounting-money-and-financial-markets-foundations.md) | 复式记账与三大报表、偿付能力 vs 流动性、M0/M1/M2、贴现 NPV 与债券久期/收益率曲线、股债汇衍生品与盘口价差 |
| 01 | 进阶深潜 | [现代货币创造与全球清算金融基础设施](01-modern-money-and-global-clearing.md) | 复式记账“贷款创造存款”、Basel III、双层货币/利率走廊/SVB 挤兑、SWIFT/代理行/RTGS、CLS PvP 与证券 CCP |
| 02 | 进阶深潜 | [金融市场微观结构：限价订单簿、做市商逆向选择、冲击成本与 AMM LVR](02-financial-market-microstructure-and-amm.md) | CLOB 价差三分解、毒流 VPIN、Avellaneda-Stoikov、平方根冲击定律/暗池、集中流动性与 LVR |

## 3. 跨领域联动

- **全局入口**：[全局“未知的未知”知识总地图](../00-atlas/00-unknown-unknowns-radar.md) · [知识库演进清单](../00-atlas/01-five-stage-roadmap.md)
- **相邻领域**：
  - [领域一：AI / 大模型与极致压缩](../01-ai-llm/00-ai-llm-index.md)
  - [领域二：计算机系统、编译与数据库内核](../02-systems-compilers/00-systems-compilers-index.md)（账本一致性与低延迟撮合）
  - [领域三：现代网络与 Web 数据工程](../03-network-data/00-network-data-index.md)
  - [领域四：安全、密码学与信任边界](../04-security-trust/00-security-trust-index.md)
  - [领域五：分布式共识与 Web3 全栈](../05-distributed-web3/00-distributed-web3-index.md)（DeFi/AMM、MEV/PBS 与跨链结算）
  - [领域七：能源电网与半导体产业](../07-energy-industry/00-energy-industry-index.md)（节点电力市场 LMP 定价对照）
