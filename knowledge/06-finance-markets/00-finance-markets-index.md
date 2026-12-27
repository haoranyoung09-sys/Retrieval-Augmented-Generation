---
id: soc-00-index
title: 领域六总导图：现代货币、全球清算与金融市场微观结构
stage: 6
domain: finance-markets
status: complete
difficulty: advanced
tags: [finance, money, banking, clearing, swift, clob, market-microstructure, amm, lvr, index]
prerequisites: [atlas-00-radar]
related: [soc-01-money-and-global-clearing, found-03-market-microstructure-amm, ai-00-index, sys-00-index, net-00-index, sec-00-index, cw3-00-index, found-00-index]
summary: 领域六（现代金融与市场微观结构）总导图：合并原阶段 5 的现代货币派生与全球清算基础设施、以及原阶段 7 的限价订单簿/做市商逆向选择/冲击成本/AMM LVR 微观结构，打通宏观账本到微观撮合的完整金融机制。
---

# 领域六总导图：现代货币、全球清算与金融市场微观结构

> 本目录将**宏观货币与清算结算最终性**与**微观撮合、做市商逆向选择及链上 AMM 成本**整合在同一领域，清晰对应金融世界的“结算层”与“交易层”。

## 1. 领域因果逻辑图

```mermaid
flowchart LR
    F1["01 现代货币创造与全球清算<br/>贷款创造存款 / Basel III / SWIFT / RTGS / CLS / CCP"] --> F2["02 金融市场微观结构与 AMM<br/>CLOB / 逆向选择 VPIN / 平方根冲击 / Uniswap LVR"]
```

## 2. 专题导航

| 编号 | 文档 | 核心机制与隐性壁垒 |
| :---: | :--- | :--- |
| 01 | [现代货币创造与全球清算金融基础设施](01-modern-money-and-global-clearing.md) | 复式记账“贷款创造存款”、Basel III、双层货币/利率走廊/SVB 挤兑、SWIFT/代理行/RTGS、CLS PvP 与证券 CCP |
| 02 | [金融市场微观结构：限价订单簿、做市商逆向选择、冲击成本与 AMM LVR](02-financial-market-microstructure-and-amm.md) | CLOB 价差三分解、毒流 VPIN、Avellaneda-Stoikov、平方根冲击定律/暗池、集中流动性与 LVR |

## 3. 跨领域联动

- **全局入口**：[全局“未知的未知”知识总地图](../00-atlas/00-unknown-unknowns-radar.md) · [知识库演进清单](../00-atlas/01-five-stage-roadmap.md)
- **相邻领域**：
  - [领域一：AI / 大模型与极致压缩](../01-ai-llm/00-ai-llm-index.md)
  - [领域二：计算机系统、编译与数据库内核](../02-systems-compilers/00-systems-compilers-index.md)（账本一致性与低延迟撮合）
  - [领域三：现代网络与 Web 数据工程](../03-network-data/00-network-data-index.md)
  - [领域四：安全、密码学与信任边界](../04-security-trust/00-security-trust-index.md)
  - [领域五：分布式共识与 Web3 全栈](../05-distributed-web3/00-distributed-web3-index.md)（DeFi/AMM、MEV/PBS 与跨链结算）
  - [领域七：能源电网与半导体产业](../07-energy-industry/00-energy-industry-index.md)（节点电力市场 LMP 定价对照）
