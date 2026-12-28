---
id: cw3-00-index
title: 领域五索引：分布式系统与 Web3 全栈
stage: 5
domain: distributed-web3
status: complete
difficulty: advanced
tags: [distributed-systems, consensus, raft, bft, blockchain, evm, zk, rollups, redis, kafka, outbox, saga, spanner, crdt, stream-processing, flink, kubernetes, gitops, index, mindmap]
prerequisites: [atlas-00-radar]
related: [dist-00a-distributed-blockchain-foundations, soc-02-consensus-and-mechanism-design, cw3-03-blockchain-zk-rollups, dist-03-caching-messaging-event-driven, dist-04-distributed-storage-sharding-crdt, dist-05-stream-processing-watermarks-snapshots, dist-06-kubernetes-control-plane-scheduling, ai-00-index, sys-00-index, net-00-index, sec-00-index, soc-00-index, found-00-index, swe-00-index, math-00-index]
summary: 领域五（分布式系统与 Web3）文档索引与思维导图：涵盖部分故障/逻辑时钟与哈希账本基础（00a），以及分布式共识与 BFT（01）、区块链全栈与 ZK/Rollup（02）、分布式缓存/消息队列（03）、分布式存储/分片与 CRDT（04）、流计算水位线与分布式快照（05）及 Kubernetes 声明式控制面与集群调度（06）。
---

# 领域五索引：分布式系统与 Web3 全栈

本目录覆盖分布式系统容错基础、复制状态机与共识协议、拜占庭博弈与机制设计、高并发分布式缓存/消息流与事件一致性、大规模分布式数据库与 CRDT 离线协同，以及现代区块链执行层、零知识证明与模块化 Rollup 架构。

## 1. 领域思维导图

```mermaid
mindmap
  root((05 分布式系统与 Web3 全栈))
    分布式容错基石
      00a 分布式与区块链基础 — 部分故障与超时二义性 · 逻辑与向量时钟 · 一致性哈希 · 2PC · Merkle 树
    高并发分布式后端中间件
      03 缓存、消息队列与事件驱动 — Redis 单线程与四大风暴 · W-TinyLFU · Kafka 零拷贝与 ISR · Outbox 与 Saga
      04 分布式存储、分片与 CRDT — 复制延迟异常 · Dynamo 法定人数 · Multi-Raft 分片 · Percolator 与 TrueTime · CRDT 离线协同
      05 流计算水位线与快照 — Event Time · Watermark 空闲分区 · RocksDB 状态 · Chandy-Lamport Barrier · Exactly-Once
      06 K8s 控制面、调度与 GitOps — 水平触发调谐循环 · etcd Informer · 装箱与 PDB-QoS · Terraform Drift 与 GitOps
    分布式共识与拜占庭博弈
      01 共识算法与机制设计 — FLP 不可能性 · CAP 与 PACELC · Raft 与 Fencing Token · BFT 3f+1 · PoW 与 PoS 罚没 · MEV 与 PBS
    区块链全栈与零知识证明
      02 区块链、ZK 与模块化 Rollup — UTXO vs Account · MPT 与 Verkle · EVM 与重入 · SNARK 与 STARK · 2D 纠删码 DAS 与 Blobs
```

## 2. 因果思维演进链（从单机部分故障到全球共识与无协调收敛）

```mermaid
flowchart LR
    F0["00a 分布式与区块链基础<br/>部分故障 / 逻辑时钟 / 2PC / Merkle 树"] -->|"网络分区下如何安全选主并防脑裂"| C1["01 分布式共识、BFT 与机制设计<br/>FLP / CAP-PACELC / Raft / 3f+1 / MEV"]
    F0 -->|"高并发读卸载、写削峰与消除跨库双写"| C3["03 分布式缓存、消息队列与事件驱动<br/>Redis / Kafka / Outbox+CDC / Saga"]
    C1 -->|"把多节点共识扩展到海量分片数据与跨洲时钟"| C4["04 分布式存储、分片、事务与 CRDT<br/>复制异常 / Dynamo / Percolator-TrueTime / Yjs"]
    C3 -->|"从异步事件最终一致对比跨分片强一致与无协调协同"| C4
    C3 -->|"在无界乱序事件流上实现有状态精确计算"| C5["05 分布式流计算内核<br/>Event Time / Watermark / Chandy-Lamport"]
    C1 -->|"用 Raft 与声明式控制循环编排海量容器集群"| C6["06 K8s 控制面、调度与 GitOps<br/>Reconciliation / Informer / PDB / Terraform"]
    C1 -->|"从许可集群崩溃容错跃迁到开放抗拜占庭账本"| C2["02 区块链全栈、ZK 与模块化 Rollup<br/>UTXO-Account / EVM / SNARK-STARK / DAS"]
```

## 3. 文档清单与选型推理路径

| 编号 | 层级 | 文档 | 覆盖内容 |
| :---: | :---: | :--- | :--- |
| 00a | 基础 | [分布式系统与区块链基础](00a-distributed-systems-and-blockchain-foundations.md) | 部分故障与超时二义性、Lamport/向量时钟、主从/无主复制、一致性哈希、幂等性与 2PC、哈希链/默克尔树与智能合约基础 |
| 01 | 进阶 | [分布式系统共识、拜占庭博弈与机制设计](01-distributed-consensus-and-mechanism-design.md) | FLP 不可能性、CAP/PACELC、Raft 与 Fencing Token、BFT $3f+1$、PoW/PoS Slashing、MEV/PBS |
| 02 | 进阶 | [现代区块链底层全栈：状态树、EVM 物理、零知识证明与模块化 Rollup 架构](02-blockchain-internals-zk-and-modular-rollups.md) | UTXO vs Account、MPT/Verkle、EVM Storage/重入、Optimistic vs ZK-SNARK/STARK、2D 纠删码 DAS/EIP-4844、ERC-4337 与跨链桥 |
| 03 | 进阶 | [分布式缓存、消息队列与事件驱动一致性架构](03-distributed-caching-messaging-and-event-driven-systems.md) | Redis 事件循环与 W-TinyLFU、穿透/击穿 Singleflight/雪崩/热键、Kafka 分区零拷贝与 ISR、Outbox+CDC 与 Saga 补偿 |
| 04 | 进阶 | [分布式数据系统底层：复制异常、分片再平衡、分布式事务与 CRDT 协同](04-distributed-storage-replication-sharding-and-crdts.md) | 写后读/单调读异常、Dynamo Quorum 陷阱、Hash vs Range 分片、Multi-Raft、Percolator/HLC/TrueTime 与 CRDT 离线协作 |
| 05 | 进阶 | [分布式流计算底层内核：事件时间、水位线、状态后端与 Chandy-Lamport 快照](05-stream-processing-watermarks-and-distributed-snapshots.md) | Event Time vs Processing Time、Watermark 与空闲分区卡死、窗口与 RocksDB 增量状态、Chandy-Lamport 对齐/非对齐快照与 Exactly-Once |
| 06 | 进阶 | [Kubernetes 控制面底层内核：声明式调谐循环、集群调度、IaC 与 GitOps 治理](06-kubernetes-control-plane-reconciliation-and-scheduling.md) | 水平触发 Reconciliation Loop、API Server/etcd Watch/Informer 缓存、调度装箱与 QoS/PDB 驱逐保护、Terraform State/Drift 与 GitOps |

### 典型实战思维链（按问题直达）

- **高并发系统读扛不住、跨服务状态不同步排查链**：`03`（Redis 缓存击穿 Singleflight + Cache-Aside/CDC 失效 + Outbox 消除 DB/MQ 双写分裂 + 消费端幂等）→ `04`（排查从库复制延迟导致写后读不到）→ `01`（分布式锁 GC 停顿加服务端 Fencing Token）。
- **数据规模撑爆单机数据库后的架构演进链**：先看 `net-04`（单机垂直扩容 + 读写分离）→ `04`（Hash/Range 分片权衡、Multi-Raft 与 Percolator/HLC 跨分片事务）→ 明确无需强全局不变量时评估 `04`（离线优先 CRDT 零延迟收敛）。
- **开放网络去信任账本与扩容原理链**：`00a`（哈希链与 Merkle 树）→ `01`（BFT $3f+1$、女巫防线与 MEV/PBS 博弈）→ `02`（EVM 状态树、ZK-SNARK/STARK 与 EIP-4844 数据可用性采样）。

## 4. 关联领域

- **全局入口**：[跨领域知识总览](../00-atlas/00-unknown-unknowns-radar.md) · [全量文档索引](../00-atlas/01-five-stage-roadmap.md)
- **其他领域**：
  - [领域一：AI 与大模型](../01-ai-llm/00-ai-llm-index.md)
  - [领域二：计算机系统、编译与数据库](../02-systems-compilers/00-systems-compilers-index.md)
  - [领域三：网络协议与 Web 数据工程](../03-network-data/00-network-data-index.md)
  - [领域四：信息安全与密码学](../04-security-trust/00-security-trust-index.md)
  - [领域六：金融清算与市场微观结构](../06-finance-markets/00-finance-markets-index.md)
  - [领域七：能源电力与半导体产业](../07-energy-industry/00-energy-industry-index.md)
  - [领域八：软件架构、前后端工程与上线边界](../08-software-engineering/00-software-engineering-index.md)
  - [领域九：应用统计、排队论、控制论与决策科学](../09-math-stats-decisions/00-math-stats-decisions-index.md)
