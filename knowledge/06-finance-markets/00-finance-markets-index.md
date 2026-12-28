---
id: soc-00-index
title: 领域六索引：金融清算与市场微观结构
stage: 6
domain: finance-markets
status: complete
difficulty: advanced
tags: [finance, money, banking, clearing, swift, clob, market-microstructure, amm, lvr, derivatives, black-scholes, risk-management, corporate-finance, valuation, saas-metrics, index, mindmap]
prerequisites: [atlas-00-radar]
related: [fin-00a-accounting-money-markets-foundations, soc-01-money-and-global-clearing, found-03-market-microstructure-amm, fin-03-derivatives-risk-macro-cycles, fin-04-corporate-finance-valuation-unit-econ, ai-00-index, sys-00-index, net-00-index, sec-00-index, cw3-00-index, found-00-index, swe-00-index, math-00-index]
summary: 领域六（金融清算与市场微观结构）文档索引与思维导图：涵盖复式记账、货币与金融工具基础（00a），以及现代货币创造与全球清算（01）、限价订单簿/做市商/AMM LVR（02）、衍生品定价/尾部风险/去杠杆流动性螺旋（03），及公司金融/DCF 估值/VC 资本结构与科技单位经济学（04）。
---

# 领域六索引：金融清算与市场微观结构

本目录覆盖复式记账、资金时间价值与债券利率基础，宏观货币创造与全球清算结算基础设施，微观限价订单簿、做市商逆向选择与链上 AMM 成本模型，以及衍生品无套利定价、尾部风险度量与宏观流动性危机传导机制。

## 1. 领域思维导图

```mermaid
mindmap
  root((06 金融清算与市场微观结构))
    会计与金融工具基石
      00a 会计、货币与市场基础 — 复式记账与 T 型账户 · 偿付能力 vs 流动性 · M0-M1-M2 · 债券久期与收益率曲线 · 盘口与 x*y=k
    宏观货币与全球清算管网
      01 现代货币创造与全球清算 — 贷款创造存款 · Basel III 约束 · 利率走廊与 SVB 久期挤兑 · SWIFT 代理行 · RTGS 与 CLS 与 CCP
    微观撮合与流动性物理
      02 市场微观结构与 AMM — CLOB 价差三分解 · 毒流 VPIN · Avellaneda-Stoikov · 平方根冲击与暗池 · 集中流动性与 LVR
    资产定价、公司估值与系统性风险
      03 衍生品、风险与宏观螺旋 — 无套利基差与资金费率 · Black-Scholes 与 Greeks · Gamma Squeeze · VaR vs CVaR 与凯利公式 · Margin Call 流动性螺旋与不可能三角
      04 公司金融、估值与单位经济 — EV 与自由现金流 DCF · WACC 终值陷阱 · 期权池与优先清算权 · SaaS 与 AI 毛利 NDR 与负 CCC
```

## 2. 因果思维演进链（从复式记账到全球清算与危机传导）

```mermaid
flowchart LR
    F0["00a 会计、货币与市场基础<br/>复式记账 / 久期 / 限价单与 x*y=k"] -->|"从个人账本放大到银行信用派生与跨国结算"| F1["01 现代货币创造与全球清算<br/>贷款创造存款 / Basel III / SWIFT / RTGS / CCP"]
    F0 -->|"从静态盘口报价深入高频信息博弈"| F2["02 金融市场微观结构与 AMM<br/>CLOB / 逆向选择 VPIN / 平方根冲击 / LVR"]
    F1 -->|"清算最终性与 Repo 融资支撑二级市场流动性"| F2
    F2 -->|"从线性现货撮合跃迁到非线性波动率定价与动态对冲"| F3["03 衍生品定价、风控与宏观螺旋<br/>Black-Scholes / Gamma Squeeze / CVaR / 去杠杆"]
    F1 -->|"隔夜回购折价率与央行利率主导全市场去杠杆周期"| F3
    F0 -->|"从三张财务报表切入企业估值、股权结构与单位经济学"| F4["04 公司金融、估值与单位经济<br/>DCF-WACC / 优先清算权 / LTV-CAC / 负 CCC"]
    F1 -->|"无风险利率贴现率重估长久期成长企业估值"| F4
```

## 3. 文档清单与事件推理路径

| 编号 | 层级 | 文档 | 覆盖内容 |
| :---: | :---: | :--- | :--- |
| 00a | 基础 | [会计账本、货币金融与市场基础](00a-accounting-money-and-financial-markets-foundations.md) | 复式记账与三大报表、偿付能力 vs 流动性、M0/M1/M2、贴现 NPV 与债券久期/收益率曲线、股债汇衍生品与盘口价差 |
| 01 | 进阶 | [现代货币创造与全球清算金融基础设施](01-modern-money-and-global-clearing.md) | 商业银行贷款创造存款、Basel III、双层货币/利率走廊/SVB 挤兑、SWIFT/代理行/RTGS、CLS PvP 与证券 CCP |
| 02 | 进阶 | [金融市场微观结构：限价订单簿、做市商逆向选择、冲击成本与 AMM LVR](02-financial-market-microstructure-and-amm.md) | CLOB 价差三分解、毒流 VPIN、Avellaneda-Stoikov、平方根冲击定律/暗池、集中流动性与 LVR |
| 03 | 进阶 | [衍生品定价、风险度量、杠杆流动性螺旋与宏观利率传导机制](03-derivatives-pricing-risk-management-and-macro-cycles.md) | 远期基差与资金费率、Black-Scholes 动态复制与 Greeks、Gamma Squeeze、VaR vs CVaR、凯利公式、Margin Call 螺旋与不可能三角 |
| 04 | 进阶 | [公司金融、企业估值、资本结构与科技商业单位经济学](04-corporate-finance-valuation-and-tech-unit-economics.md) | 企业价值 EV 与 FCF/DCF/WACC 终值敏感度、VC 融资稀释与优先清算权陷阱、SaaS/AI 毛利与 Token COGS、LTV/CAC、NDR、Rule of 40 与负现金转换周期 |

### 典型实战思维链（按问题直达）

- **看懂银行挤兑与跨境汇款慢的底层账本链**：`00a`（T 型账户区分偿付能力与流动性 + 债券久期利率敏感度）→ `01`（SVB HTM 久期错配 + SWIFT 报文与代理行头寸分离 + RTGS/CLS 结算最终性）。
- **分析大单交易滑点、做市商亏损与 DeFi LP 暗亏链**：`00a`（盘口价差与 $x\cdot y=k$）→ `02`（做市商逆向选择毒流 VPIN、平方根冲击成本、AMM LVR）→ `03`（将 AMM LP 理解为持续卖出负 Gamma 期权）。
- **剖析市场闪崩、逼空与股债金齐跌链**：`03`（Gamma Squeeze 做市商被动对冲 + Margin Call 抛售优质资产致相关性趋近 1 + 不可能三角汇率冲击）→ `01`（Repo 隔夜融资市场与央行最后贷款人救市工具）。

## 4. 关联领域

- **全局入口**：[跨领域知识总览](../00-atlas/00-unknown-unknowns-radar.md) · [全量文档索引](../00-atlas/01-five-stage-roadmap.md)
- **其他领域**：
  - [领域一：AI 与大模型](../01-ai-llm/00-ai-llm-index.md)
  - [领域二：计算机系统、编译与数据库](../02-systems-compilers/00-systems-compilers-index.md)
  - [领域三：网络协议与 Web 数据工程](../03-network-data/00-network-data-index.md)
  - [领域四：信息安全与密码学](../04-security-trust/00-security-trust-index.md)
  - [领域五：分布式系统与 Web3](../05-distributed-web3/00-distributed-web3-index.md)
  - [领域七：能源电力与半导体产业](../07-energy-industry/00-energy-industry-index.md)
  - [领域八：软件架构、前后端工程与上线边界](../08-software-engineering/00-software-engineering-index.md)
  - [领域九：应用统计、排队论、控制论与决策科学](../09-math-stats-decisions/00-math-stats-decisions-index.md)
