---
id: cw3-00-index
title: 领域五总导图：分布式系统、拜占庭博弈与现代区块链 Web3 全栈体系
stage: 5
domain: distributed-web3
status: complete
difficulty: advanced
tags: [distributed-systems, consensus, raft, bft, blockchain, evm, zk, rollups, data-availability, index]
prerequisites: [atlas-00-radar]
related: [dist-00a-distributed-blockchain-foundations, soc-02-consensus-and-mechanism-design, cw3-03-blockchain-zk-rollups, ai-00-index, sys-00-index, net-00-index, sec-00-index, soc-00-index, found-00-index]
summary: 领域五（分布式共识与 Web3 全栈）总导图：完整贯通部分故障/逻辑时钟/复制分片与哈希账本基础（00a），直抵分布式共识/BFT/机制设计（01）与区块链状态树/EVM/零知识证明/模块化 Rollup（02）共 3 篇专题。
---

# 领域五总导图：分布式系统、拜占庭博弈与现代区块链 Web3 全栈体系

> 本目录从**部分故障、逻辑时钟、复制分片与默克尔树账本基元**起步，向上构建完整的**分布式共识理论 → 拜占庭博弈 → EVM/ZK/Rollup 模块化栈**。

## 1. 领域因果逻辑图

```mermaid
flowchart LR
    F0["00a 分布式系统与区块链基础<br/>部分故障 / 逻辑时钟 / 复制与一致性哈希 / Merkle 树与内存池"] --> C1["01 分布式共识、BFT 与机制设计<br/>FLP / CAP-PACELC / Raft / 3f+1 / MEV-PBS"]
    C1 --> C2["02 区块链全栈、ZK 与模块化 Rollup<br/>UTXO-Account / Verkle / EVM / SNARK-STARK / DAS"]
```

## 2. 专题导航

| 编号 | 层级 | 文档 | 核心机制与知识主干 |
| :---: | :---: | :--- | :--- |
| 00a | 基础底座 | [分布式系统与区块链基础](00a-distributed-systems-and-blockchain-foundations.md) | 部分故障与超时二义性、Lamport/向量时钟、主从/无主复制、一致性哈希、幂等性与 2PC、哈希链/默克尔树与智能合约基础 |
| 01 | 进阶深潜 | [分布式系统共识、拜占庭博弈与机制设计](01-distributed-consensus-and-mechanism-design.md) | FLP 不可能性、CAP/PACELC、Raft 与 Fencing Token、BFT $3f+1$、PoW/PoS Slashing、MEV/PBS |
| 02 | 进阶深潜 | [现代区块链底层全栈：状态树、EVM 物理、零知识证明与模块化 Rollup 架构](02-blockchain-internals-zk-and-modular-rollups.md) | UTXO vs Account、MPT/Verkle、EVM Storage/重入、Optimistic vs ZK-SNARK/STARK、2D 纠删码 DAS/EIP-4844、ERC-4337 与跨链桥 |

## 3. 跨领域联动

- **全局入口**：[全局“未知的未知”知识总地图](../00-atlas/00-unknown-unknowns-radar.md) · [知识库演进清单](../00-atlas/01-five-stage-roadmap.md)
- **相邻领域**：
  - [领域一：AI / 大模型与极致压缩](../01-ai-llm/00-ai-llm-index.md)
  - [领域二：计算机系统、编译与数据库内核](../02-systems-compilers/00-systems-compilers-index.md)（WAL 复制、状态机持久化与零拷贝）
  - [领域三：现代网络与 Web 数据工程](../03-network-data/00-network-data-index.md)（P2P 广播与传播时延）
  - [领域四：安全、密码学与信任边界](../04-security-trust/00-security-trust-index.md)（签名、承诺方案与密码学原语）
  - [领域六：现代金融与市场微观结构](../06-finance-markets/00-finance-markets-index.md)（MEV-PBS 与 HFT、AMM 与 LVR）
  - [领域七：能源电网与半导体产业](../07-energy-industry/00-energy-industry-index.md)
