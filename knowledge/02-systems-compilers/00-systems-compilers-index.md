---
id: sys-00-index
title: 领域二索引：计算机系统、硬件架构、编译与数据库
stage: 2
domain: systems-compilers
status: complete
difficulty: intermediate
tags: [systems, hardware, os, containers, ebpf, gpu, compilers, llvm, mlir, postgres, supabase, index]
prerequisites: [atlas-00-radar]
related: [sys-00a-computer-arch-os-foundations, sys-00b-compilers-db-foundations, sys-01-os-vm-and-high-perf-io, sys-02-containers-virtualization-and-ebpf, sys-03-gpu-architecture-and-memory-wall, found-01-compilers-llvm-memory-models, net-04-postgres-supabase-internals, sys-06-sqlite-embedded-databases, sys-07-programming-languages-landscape, ai-00-index, net-00-index, sec-00-index, cw3-00-index, soc-00-index, found-00-index, swe-00-index]
summary: 领域二（计算机系统、硬件、编译与数据库）文档索引：涵盖组成原理/OS 并发与编译/SQL 基础（00a–00b），以及虚拟内存与高性能 IO、容器与 eBPF、GPU 架构、LLVM/MLIR 编译优化、PostgreSQL 与 SQLite 数据库内核及编程语言谱系（01–07）。
---

# 领域二索引：计算机系统、硬件架构、编译与数据库

本目录覆盖从硬件数据表示、CPU/OS 基础与编译/关系数据库基础，到虚拟内存与高性能 IO、容器虚拟化与 eBPF、GPU 架构、LLVM/MLIR 内存模型及 PostgreSQL 内核的纵向技术栈。

## 1. 知识结构图

```mermaid
flowchart TB
    F1["00a 计算机组成与 OS 基础<br/>补码-IEEE 754 / 流水线-缓存 / 进程线程锁 / VFS"]
    F2["00b 编译原理与关系数据库基础<br/>词法-AST-IR-链接-GC / 范式-B-Tree-ACID"]
    OS["01 OS 虚拟内存与高性能 IO<br/>页表 / TLB / epoll / io_uring / Page Cache"]
    CONT["02 容器隔离、虚拟化与 eBPF<br/>Namespaces / Cgroups v2 / Firecracker / XDP"]
    GPU["03 GPU 物理与算力互连墙<br/>SM / Warp / SRAM / HBM / NVLink"]
    COMP["04 编译器、LLVM/MLIR 与内存模型<br/>SSA / UB / JIT / Acquire-Release"]
    DB["05 PostgreSQL 与 Supabase 内核<br/>B+Tree / MVCC / WAL / RLS / 连接池"]
    SQLITE["06 SQLite 与嵌入式数据库<br/>WAL 并发 / BEGIN IMMEDIATE / STRICT / DuckDB"]
    LANG["07 编程语言谱系与选型<br/>类型系统 / 内存与并发模型 / FFI-WASM"]

    F1 --> F2
    F1 --> OS
    F1 --> GPU
    OS --> CONT
    OS --> DB
    OS --> SQLITE
    F2 --> COMP
    F2 --> DB
    F2 --> SQLITE
    F2 --> LANG
    COMP --> GPU
    COMP --> LANG
```

## 2. 文档清单

| 编号 | 层级 | 文档 | 覆盖内容 |
| :---: | :---: | :--- | :--- |
| 00a | 基础 | [计算机组成原理与操作系统基础](00a-computer-arch-and-os-foundations.md) | 补码与 IEEE 754、字节序、ISA/流水线、L1-L3 缓存局部性、进程/线程/协程、互斥锁与死锁、特权级与 VFS/inode |
| 00b | 基础 | [编译原理与关系型数据库基础](00b-compilers-and-relational-db-foundations.md) | 词法/AST/类型检查/链接/GC、关系范式、SQL 代价优化器、B-Tree 最左前缀、ACID 四级隔离与 OLTP/OLAP |
| 01 | 进阶 | [操作系统内核、虚拟内存与高性能 IO 底层机制](01-os-virtual-memory-and-high-perf-io.md) | 多级页表/TLB/HugePages/CoW、`epoll` 与 `io_uring`、Page Cache 脏页与 `fsync`、零拷贝 DMA/kTLS |
| 02 | 进阶 | [容器不是虚拟机：Linux 隔离底层、虚拟化边界与 eBPF 革命](02-containers-virtualization-and-ebpf.md) | Namespaces/Cgroups v2/CFS 节流/OOM Killer、OverlayFS Copy-Up、gVisor vs Firecracker MicroVM、eBPF/XDP/Cilium |
| 03 | 进阶 | [GPU 硬件物理、SIMT 并行计算与算力互连墙](03-gpu-architecture-and-memory-wall.md) | SM/Warp 分支发散、SRAM Bank Conflict、HBM Memory Coalescing、Tensor Core/Triton、NVLink/GPUDirect RDMA |
| 04 | 进阶 | [编译器底层、LLVM/MLIR、JIT 优化与硬件内存模型](04-compilers-llvm-jit-and-memory-models.md) | SSA/Phi、别名分析与 SIMD、UB 优化陷阱、MLIR AI 编译方言、V8/JVM 去优化、Store Buffer 与伪共享 |
| 05 | 进阶 | [现代后端与数据库内核：PostgreSQL 存储引擎、MVCC/WAL 与 Supabase 架构拆解](05-postgres-and-supabase-internals.md) | B+Tree vs LSM-Tree、堆表 HOT、MVCC/写偏斜/Vacuum、WAL/CDC、PostgREST/JWT+RLS、Supavisor 与 `pgvector` |
| 06 | 进阶 | [SQLite 内核架构、WAL 并发调优与嵌入式数据库选型](06-sqlite-internals-and-embedded-databases.md) | 单文件 B-Tree 页、WAL 并发与 Checkpoint、`BEGIN IMMEDIATE` 解锁升级死锁、`STRICT` 表、FTS5/Litestream 及 DuckDB/RocksDB/LMDB 对比 |
| 07 | 进阶 | [编程语言谱系：类型系统、内存与并发模型及工程选型指南](07-programming-languages-paradigms-and-selection.md) | 代数数据类型、手动/所有权/GC/引用计数、GIL/事件循环/Goroutines/Actor、主流语言对比与 FFI/WASM 多语言协同 |

## 3. 关联领域

- **全局入口**：[跨领域知识总览](../00-atlas/00-unknown-unknowns-radar.md) · [全量文档索引](../00-atlas/01-five-stage-roadmap.md)
- **其他领域**：
  - [领域一：AI 与大模型](../01-ai-llm/00-ai-llm-index.md)
  - [领域三：网络协议与 Web 数据工程](../03-network-data/00-network-data-index.md)
  - [领域四：信息安全与密码学](../04-security-trust/00-security-trust-index.md)
  - [领域五：分布式系统与 Web3](../05-distributed-web3/00-distributed-web3-index.md)
  - [领域六：金融清算与市场微观结构](../06-finance-markets/00-finance-markets-index.md)
  - [领域七：能源电力与半导体产业](../07-energy-industry/00-energy-industry-index.md)
  - [领域八：软件架构、前后端工程与上线边界](../08-software-engineering/00-software-engineering-index.md)
