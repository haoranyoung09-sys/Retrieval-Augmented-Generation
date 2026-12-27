---
id: cw3-00-index
title: 领域五总导图：分布式共识、拜占庭博弈与现代区块链 Web3 全栈
stage: 5
domain: distributed-web3
status: complete
difficulty: advanced
tags: [distributed-systems, consensus, raft, bft, blockchain, evm, zk, rollups, data-availability, index]
prerequisites: [atlas-00-radar]
related: [soc-02-consensus-and-mechanism-design, cw3-03-blockchain-zk-rollups, ai-00-index, sys-00-index, net-00-index, sec-00-index, soc-00-index, found-00-index]
summary: 领域五（分布式共识与 Web3 全栈）总导图：将原阶段 5 的分布式共识/拜占庭博弈/机制设计与原阶段 8 的区块链状态树/EVM/零知识证明/模块化 Rollup 整合为同一套从理论到工程的完整因果链。
---

# 领域五总导图：分布式共识、拜占庭博弈与现代区块链 Web3 全栈

> 本目录消除原仓库将共识理论放在“社会金融”、将区块链底层放在“模型压缩与 Web3”的割裂问题，完整呈现**分布式状态机复制 → 拜占庭博弈 → EVM/ZK/Rollup 模块化栈**。

## 1. 领域因果逻辑图

```mermaid
flowchart LR
    C1["01 分布式共识、BFT 与机制设计<br/>FLP / CAP-PACELC / Raft / 3f+1 / MEV-PBS"] --> C2["02 区块链全栈、ZK 与模块化 Rollup<br/>UTXO-Account / Verkle / EVM / SNARK-STARK / DAS"]
```

## 2. 专题导航

| 编号 | 文档 | 核心机制与隐性壁垒 |
| :---: | :--- | :--- |
| 01 | [分布式系统共识、拜占庭博弈与机制设计](01-distributed-consensus-and-mechanism-design.md) | FLP 不可能性、CAP/PACELC、Raft 与 Fencing Token、BFT $3f+1$、PoW/PoS Slashing、MEV/PBS |
| 02 | [现代区块链底层全栈：状态树、EVM 物理、零知识证明与模块化 Rollup 架构](02-blockchain-internals-zk-and-modular-rollups.md) | UTXO vs Account、MPT/Verkle、EVM Storage/重入、Optimistic vs ZK-SNARK/STARK、2D 纠删码 DAS/EIP-4844、ERC-4337 与跨链桥 |

## 3. 跨领域联动

- **全局入口**：[全局“未知的未知”知识总地图](../00-atlas/00-unknown-unknowns-radar.md) · [知识库演进清单](../00-atlas/01-five-stage-roadmap.md)
- **相邻领域**：
  - [领域一：AI / 大模型与极致压缩](../01-ai-llm/00-ai-llm-index.md)
  - [领域二：计算机系统、编译与数据库内核](../02-systems-compilers/00-systems-compilers-index.md)（WAL 复制、状态机持久化与零拷贝）
  - [领域三：现代网络与 Web 数据工程](../03-network-data/00-network-data-index.md)（P2P 广播与传播时延）
  - [领域四：安全、密码学与信任边界](../04-security-trust/00-security-trust-index.md)（签名、承诺方案与密码学原语）
  - [领域六：现代金融与市场微观结构](../06-finance-markets/00-finance-markets-index.md)（MEV-PBS 与 HFT、AMM 与 LVR）
  - [领域七：能源电网与半导体产业](../07-energy-industry/00-energy-industry-index.md)
