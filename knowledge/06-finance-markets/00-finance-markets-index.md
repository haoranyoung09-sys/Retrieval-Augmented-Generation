---
id: soc-00-index
title: 领域六索引：金融清算与市场微观结构
stage: 6
domain: finance-markets
status: complete
difficulty: advanced
tags: [finance, money, banking, clearing, swift, clob, market-microstructure, amm, lvr, index]
prerequisites: [atlas-00-radar]
related: [fin-00a-accounting-money-markets-foundations, soc-01-money-and-global-clearing, found-03-market-microstructure-amm, ai-00-index, sys-00-index, net-00-index, sec-00-index, cw3-00-index, found-00-index, swe-00-index]
summary: 领域六（金融清算与市场微观结构）文档索引：涵盖复式记账、货币分层与金融工具基础（00a），以及现代货币创造与全球清算（01）和限价订单簿/做市商/AMM LVR 微观结构（02）。
---

# 领域六索引：金融清算与市场微观结构

本目录覆盖复式记账、资金时间价值与债券利率基础，宏观货币创造与全球清算结算基础设施，以及微观限价订单簿、做市商逆向选择与链上 AMM 交易成本模型。

## 1. 知识结构图

```mermaid
flowchart LR
    F0["00a 会计账本、货币金融与市场基础<br/>复式记账 / 资金时间价值 / 债券久期 / 市价限价单与 x*y=k"] --> F1["01 现代货币创造与全球清算<br/>贷款创造存款 / Basel III / SWIFT / RTGS / CLS / CCP"]
    F0 --> F2["02 金融市场微观结构与 AMM<br/>CLOB / 逆向选择 VPIN / 平方根冲击 / Uniswap LVR"]
    F1 --> F2
```

## 2. 文档清单

| 编号 | 层级 | 文档 | 覆盖内容 |
| :---: | :---: | :--- | :--- |
| 00a | 基础 | [会计账本、货币金融与市场基础](00a-accounting-money-and-financial-markets-foundations.md) | 复式记账与三大报表、偿付能力 vs 流动性、M0/M1/M2、贴现 NPV 与债券久期/收益率曲线、股债汇衍生品与盘口价差 |
| 01 | 进阶 | [现代货币创造与全球清算金融基础设施](01-modern-money-and-global-clearing.md) | 商业银行贷款创造存款、Basel III、双层货币/利率走廊/SVB 挤兑、SWIFT/代理行/RTGS、CLS PvP 与证券 CCP |
| 02 | 进阶 | [金融市场微观结构：限价订单簿、做市商逆向选择、冲击成本与 AMM LVR](02-financial-market-microstructure-and-amm.md) | CLOB 价差三分解、毒流 VPIN、Avellaneda-Stoikov、平方根冲击定律/暗池、集中流动性与 LVR |

## 3. 关联领域

- **全局入口**：[跨领域知识总览](../00-atlas/00-unknown-unknowns-radar.md) · [全量文档索引](../00-atlas/01-five-stage-roadmap.md)
- **其他领域**：
  - [领域一：AI 与大模型](../01-ai-llm/00-ai-llm-index.md)
  - [领域二：计算机系统、编译与数据库](../02-systems-compilers/00-systems-compilers-index.md)
  - [领域三：网络协议与 Web 数据工程](../03-network-data/00-network-data-index.md)
  - [领域四：信息安全与密码学](../04-security-trust/00-security-trust-index.md)
  - [领域五：分布式系统与 Web3](../05-distributed-web3/00-distributed-web3-index.md)
  - [领域七：能源电力与半导体产业](../07-energy-industry/00-energy-industry-index.md)
  - [领域八：软件架构、前后端工程与上线边界](../08-software-engineering/00-software-engineering-index.md)
