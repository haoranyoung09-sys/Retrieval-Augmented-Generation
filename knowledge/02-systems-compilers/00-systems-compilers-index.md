---
id: sys-00-index
title: 领域二总导图：计算机系统、硬件架构、编译与数据库内核完整体系
stage: 2
domain: systems-compilers
status: complete
difficulty: intermediate
tags: [systems, hardware, os, containers, ebpf, gpu, compilers, llvm, mlir, postgres, supabase, index]
prerequisites: [atlas-00-radar]
related: [sys-00a-computer-arch-os-foundations, sys-00b-compilers-db-foundations, sys-01-os-vm-and-high-perf-io, sys-02-containers-virtualization-and-ebpf, sys-03-gpu-architecture-and-memory-wall, found-01-compilers-llvm-memory-models, net-04-postgres-supabase-internals, ai-00-index, net-00-index, sec-00-index, cw3-00-index, soc-00-index, found-00-index]
summary: 领域二（系统、硬件、编译与数据库内核）总导图：整合计算机组成/OS 并发与编译/SQL 基础底座（00a–00b），以及虚拟内存与 IO、容器与 eBPF、GPU 物理、LLVM/MLIR 编译优化和 PostgreSQL 存储内核（01–05）共 7 篇专题。
---

# 领域二总导图：计算机系统、硬件架构、编译与数据库内核完整体系

> 本目录系统贯通**计算机组成原理、OS 抽象、编译管线与关系型数据库基础**，向上无缝衔接**高性能 IO、微虚拟机/eBPF、GPU 物理、LLVM/MLIR 内存模型与 PostgreSQL/Supabase 存储内核**。

## 1. 领域因果逻辑图

```mermaid
flowchart TB
    F1["00a 计算机组成与 OS 基础<br/>补码-IEEE 754 / 流水线-缓存 / 进程线程锁 / VFS"]
    F2["00b 编译原理与关系数据库基础<br/>词法-AST-IR-链接-GC / 范式-B-Tree-ACID"]
    OS["01 OS 虚拟内存与高性能 IO<br/>页表 / TLB / epoll / io_uring / Page Cache"]
    CONT["02 容器隔离、虚拟化与 eBPF<br/>Namespaces / Cgroups v2 / Firecracker / XDP"]
    GPU["03 GPU 物理与算力互连墙<br/>SM / Warp / SRAM / HBM / NVLink"]
    COMP["04 编译器、LLVM/MLIR 与内存模型<br/>SSA / UB / JIT / Acquire-Release"]
    DB["05 PostgreSQL 与 Supabase 内核<br/>B+Tree / MVCC / WAL / RLS / 连接池"]

    F1 --> F2
    F1 --> OS
    F1 --> GPU
    OS --> CONT
    OS --> DB
    F2 --> COMP
    F2 --> DB
    COMP --> GPU
```

## 2. 专题导航

| 编号 | 层级 | 文档 | 核心机制与知识主干 |
| :---: | :---: | :--- | :--- |
| 00a | 基础底座 | [计算机组成原理与操作系统基础](00a-computer-arch-and-os-foundations.md) | 补码与 IEEE 754、字节序、ISA/流水线、L1-L3 缓存局部性、进程/线程/协程、互斥锁与死锁、特权级与 VFS/inode |
| 00b | 基础底座 | [编译原理与关系型数据库基础](00b-compilers-and-relational-db-foundations.md) | 词法/AST/类型检查/链接/GC、关系范式、SQL 代价优化器、B-Tree 最左前缀、ACID 四级隔离与 OLTP/OLAP |
| 01 | 进阶深潜 | [操作系统内核、虚拟内存与高性能 IO 底层机制](01-os-virtual-memory-and-high-perf-io.md) | 多级页表/TLB/HugePages/CoW、`epoll` 与 `io_uring`、Page Cache 脏页与 `fsync`、零拷贝 DMA/kTLS |
| 02 | 进阶深潜 | [容器不是虚拟机：Linux 隔离底层、虚拟化边界与 eBPF 革命](02-containers-virtualization-and-ebpf.md) | Namespaces/Cgroups v2/CFS 节流/OOM Killer、OverlayFS Copy-Up、gVisor vs Firecracker MicroVM、eBPF/XDP/Cilium |
| 03 | 进阶深潜 | [GPU 硬件物理、SIMT 并行计算与算力互连墙](03-gpu-architecture-and-memory-wall.md) | SM/Warp 分支发散、SRAM Bank Conflict、HBM Memory Coalescing、Tensor Core/Triton、NVLink/GPUDirect RDMA |
| 04 | 进阶深潜 | [编译器底层、LLVM/MLIR、JIT 优化与硬件内存模型](04-compilers-llvm-jit-and-memory-models.md) | SSA/Phi、别名分析与 SIMD、UB 优化陷阱、MLIR AI 编译方言、V8/JVM 去优化、Store Buffer 与伪共享 |
| 05 | 进阶深潜 | [现代后端与数据库内核：PostgreSQL 存储引擎、MVCC/WAL 与 Supabase 架构拆解](05-postgres-and-supabase-internals.md) | B+Tree vs LSM-Tree、堆表 HOT、MVCC/写偏斜/Vacuum、WAL/CDC、PostgREST/JWT+RLS、Supavisor 与 `pgvector` |

## 3. 跨领域联动

- **全局入口**：[全局“未知的未知”知识总地图](../00-atlas/00-unknown-unknowns-radar.md) · [知识库演进清单](../00-atlas/01-five-stage-roadmap.md)
- **相邻领域**：
  - [领域一：AI / 大模型与极致压缩](../01-ai-llm/00-ai-llm-index.md)（Roofline、FlashAttention、CUDA/Triton、RAG 向量存储）
  - [领域三：现代网络与 Web 数据工程](../03-network-data/00-network-data-index.md)（Netfilter/Conntrack 与反向代理）
  - [领域四：安全、密码学与信任边界](../04-security-trust/00-security-trust-index.md)（微虚拟机隔离、RLS 越权防线）
  - [领域五：分布式共识与 Web3 全栈](../05-distributed-web3/00-distributed-web3-index.md)
  - [领域六：现代金融与市场微观结构](../06-finance-markets/00-finance-markets-index.md)
  - [领域七：能源电网与半导体产业](../07-energy-industry/00-energy-industry-index.md)
