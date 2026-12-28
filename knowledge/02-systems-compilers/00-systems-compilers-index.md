---
id: sys-00-index
title: 领域二索引：计算机系统、硬件架构、编译与数据库
stage: 2
domain: systems-compilers
status: complete
difficulty: intermediate
tags: [systems, hardware, os, containers, ebpf, gpu, compilers, llvm, mlir, postgres, sqlite, data-structures, storage, nvme, olap, lakehouse, iceberg, index, mindmap]
prerequisites: [atlas-00-radar]
related: [sys-00a-computer-arch-os-foundations, sys-00b-compilers-db-foundations, sys-01-os-vm-and-high-perf-io, sys-02-containers-virtualization-and-ebpf, sys-03-gpu-architecture-and-memory-wall, found-01-compilers-llvm-memory-models, net-04-postgres-supabase-internals, sys-06-sqlite-embedded-databases, sys-07-programming-languages-landscape, sys-08-data-structures-cache-algorithms, sys-09-storage-ssd-fs-object, sys-10-olap-vectorized-lakehouse, ai-00-index, net-00-index, sec-00-index, cw3-00-index, soc-00-index, found-00-index, swe-00-index, math-00-index]
summary: 领域二（计算机系统、硬件、编译、算法与存储数据库）文档索引与思维导图：涵盖组成原理/OS/编译/SQL 基础（00a–00b），以及虚拟内存与 IO、容器与 eBPF、GPU、LLVM/MLIR、PostgreSQL、SQLite、编程语言谱系、缓存感知数据结构、现代存储全栈与 OLAP 向量化分析引擎/湖仓一体（01–10）。
---

# 领域二索引：计算机系统、硬件架构、编译与数据库

本目录覆盖从硬件数据表示、CPU/OS 基础与编译/数据库基础，到虚拟内存与高性能 IO、容器虚拟化与 eBPF、GPU 架构、LLVM/MLIR 内存模型、缓存感知数据结构、NVMe/文件系统/对象存储底层，以及 PostgreSQL/SQLite 数据库内核与编程语言谱系的完整纵向技术栈。

## 1. 领域思维导图

```mermaid
mindmap
  root((02 计算机系统、编译与存储数据库))
    底层基石
      00a 组成原理与 OS 基础 — 补码与 IEEE 754 · CPU 流水线与缓存 · 进程线程锁 · VFS
      00b 编译与关系数据库基础 — AST 与链接与 GC · 范式 · B-Tree 最左前缀 · ACID
    操作系统与硬件物理
      01 虚拟内存与高性能 IO — 多级页表与 TLB · CoW 与 THP · epoll 与 io_uring · 零拷贝
      02 容器隔离与 eBPF — Namespaces · Cgroups v2 节流 · Firecracker 微虚机 · eBPF 与 XDP
      03 GPU 硬件与互连墙 — SM 与 Warp 发散 · SRAM 冲突 · Tensor Core · NVLink 与 RDMA
      09 存储硬件与对象存储 — NAND 与 FTL 写放大 · NVMe 与 PLP · ZFS 防腐烂 · RAID 与纠删码
    编译器、语言与工程算法
      04 LLVM 与硬件内存模型 — SSA 与 UB 陷阱 · MLIR · V8 去优化 · Store Buffer 与伪共享
      07 编程语言谱系与选型 — 代数类型 · 所有权与 GC · GIL 与协程 · FFI 与 WASM
      08 工程数据结构与算法 — 缓存友好 SoA · SwissTable SIMD · 跳表与 ART · 布隆与 HLL · Ring Buffer
    数据库内核引擎
      05 PostgreSQL 与 Supabase — 堆表 HOT · MVCC 与 Vacuum · WAL 与 CDC · RLS 与连接池
      06 SQLite 与嵌入式家族 — 单文件页 · WAL 与 BEGIN IMMEDIATE · STRICT 表 · DuckDB 与 RocksDB
      10 OLAP 向量化与湖仓一体 — 火山模型瓶颈 · SIMD 批执行 · 列编码与延迟物化 · Iceberg 快照与 Compaction
```

## 2. 因果思维演进链（从硬件约束到上层抽象）

```mermaid
flowchart TB
    F1["00a 组成原理与 OS 基础<br/>数据编码 / CPU 缓存 / 线程锁 / VFS"]
    F2["00b 编译原理与数据库基础<br/>AST-链接-GC / B-Tree-ACID"]
    OS["01 OS 虚拟内存与高性能 IO<br/>页表 / epoll / io_uring / Page Cache"]
    CONT["02 容器隔离、虚拟化与 eBPF<br/>Namespaces / Cgroups v2 / Firecracker / XDP"]
    GPU["03 GPU 物理与算力互连墙<br/>SM / Warp / SRAM / HBM / NVLink"]
    COMP["04 LLVM/MLIR 与内存模型<br/>SSA / UB / JIT / Acquire-Release"]
    DB["05 PostgreSQL 与 Supabase<br/>B+Tree / MVCC / WAL / RLS / 连接池"]
    SQLITE["06 SQLite 与嵌入式数据库<br/>WAL 并发 / BEGIN IMMEDIATE / DuckDB"]
    LANG["07 编程语言谱系与选型<br/>类型 / 内存与并发模型 / FFI-WASM"]
    DSA["08 工程数据结构与缓存算法<br/>SoA / SwissTable / Bloom-HLL / Ring Buffer"]
    STOR["09 存储全栈：SSD、FS 与对象存储<br/>NAND FTL-WAF / PLP / ZFS / RAID / 纠删码"]
    OLAP["10 OLAP 向量化与湖仓一体<br/>SIMD 批执行 / 延迟物化 / Iceberg 快照"]

    F1 -->|"理解硬件后衔接代码翻译与持久化"| F2
    F1 -->|"虚拟地址与高并发 IO 深水区"| OS
    F1 -->|"单核延迟架构转向大规模并行吞吐"| GPU
    F1 -->|"缓存行物理决定真实算法快慢"| DSA
    OS -->|"内核共享下的多租户隔离与可编程观测"| CONT
    OS -->|"Page Cache 与 fsync 落盘到底层闪存介质"| STOR
    STOR -->|"块设备持久化支撑事务日志与数据页"| DB
    STOR -->|"单文件落盘与对象存储流式备份"| SQLITE
    F2 -->|"从前端语法深入 SSA 优化与 CPU 乱序内存序"| COMP
    F2 -->|"从 SQL 抽象下潜到存储引擎内核"| DB
    F2 -->|"从独立服务下潜到进程内嵌入式内核"| SQLITE
    F2 -->|"语言范式与运行时的系统性权衡"| LANG
    COMP -->|"MLIR 与内存模型支撑算子编译与多语言"| GPU
    COMP -->|"并发内存序与零成本抽象基础"| LANG
    DSA -->|"内存索引与概率结构支撑数据库引擎"| DB
    DSA -->|"缓存行填充与无锁队列依赖内存模型"| COMP
    STOR -->|"对象存储强一致支撑开放湖仓元数据树"| OLAP
    DSA -->|"SIMD 与列式缓存布局加速亿级扫描"| OLAP
```

## 3. 文档清单与排障推理路径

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
| 08 | 进阶 | [工程数据结构与缓存感知算法：内存布局、概率结构与高并发索引](08-engineering-data-structures-and-cache-aware-algorithms.md) | 指针追逐与 SoA、SwissTable SIMD 哈希、B-Tree/跳表/ART、Bloom/Cuckoo/HyperLogLog/CMS、无锁 Ring Buffer 与时间轮 |
| 09 | 进阶 | [现代存储全栈底层：NVMe SSD、文件系统日志、RAID 与对象存储架构](09-storage-hardware-ssd-filesystems-and-object-storage.md) | NAND 物理与 FTL/GC/TRIM/写放大、NVMe 队列与断电电容 PLP、ext4 日志 vs ZFS 防 Bit Rot、RAID 5 URE 陷阱、S3 纠删码与强一致性 |
| 10 | 进阶 | [OLAP 向量化分析引擎、列式压缩执行与开放湖仓一体架构（Iceberg / DuckDB / ClickHouse）](10-olap-vectorized-engines-and-lakehouse-architecture.md) | 火山模型瓶颈与向量化 SIMD 批执行、Dictionary/RLE/Bit-Packing 压缩、延迟物化与 Zone Maps、Apache Iceberg 快照树 ACID 与 Compaction |

### 典型实战思维链（按问题直达）

- **数据库/磁盘突然周期性卡顿或丢数排查链**：`05` / `06`（查 WAL / Vacuum / Checkpoint 饥饿）→ `01`（查 Page Cache `vm.dirty_ratio` 与 `fsync` 延迟悬崖、THP CoW）→ `09`（查 SSD 满盘 FTL 写放大 WAF、缺 TRIM 或无 PLP 断电电容）。
- **单机程序 CPU/内存性能极限压榨链**：`07`（语言运行时 GIL / GC 模型边界）→ `08`（消除指针追逐、切 SoA/SwissTable/概率结构/无锁队列）→ `04`（检查伪共享、SIMD 自动向量化与 JIT 去优化）→ `01`（切 `io_uring` 与零拷贝）。
- **容器隔离安全与线上延迟抖动排查链**：`02`（查 Cgroups v2 CFS 节流、Exit 137 OOMKilled、多租户改 Firecracker）→ `01`（查物理页回收与缺页抖动）→ 跨领域 `swe-05`（Dockerfile 与运行时加固）。

## 4. 关联领域

- **全局入口**：[跨领域知识总览](../00-atlas/00-unknown-unknowns-radar.md) · [全量文档索引](../00-atlas/01-five-stage-roadmap.md)
- **其他领域**：
  - [领域一：AI 与大模型](../01-ai-llm/00-ai-llm-index.md)
  - [领域三：网络协议与 Web 数据工程](../03-network-data/00-network-data-index.md)
  - [领域四：信息安全与密码学](../04-security-trust/00-security-trust-index.md)
  - [领域五：分布式系统与 Web3](../05-distributed-web3/00-distributed-web3-index.md)
  - [领域六：金融清算与市场微观结构](../06-finance-markets/00-finance-markets-index.md)
  - [领域七：能源电力与半导体产业](../07-energy-industry/00-energy-industry-index.md)
  - [领域八：软件架构、前后端工程与上线边界](../08-software-engineering/00-software-engineering-index.md)
  - [领域九：应用统计、排队论、控制论与决策科学](../09-math-stats-decisions/00-math-stats-decisions-index.md)
