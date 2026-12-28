---
id: sys-10-olap-vectorized-lakehouse
title: OLAP 向量化分析引擎、列式压缩执行与开放湖仓一体架构（Iceberg / DuckDB / ClickHouse）
stage: 2
domain: systems-compilers
status: complete
difficulty: advanced
tags: [olap, vectorized-execution, simd, columnar-engine, late-materialization, compression, clickhouse, duckdb, velox, lakehouse, apache-iceberg, delta-lake, compaction]
prerequisites: [sys-00-index, sys-00b-compilers-db-foundations, sys-08-data-structures-cache-algorithms, sys-09-storage-ssd-fs-object]
related: [net-04-postgres-supabase-internals, sys-06-sqlite-embedded-databases, swe-06-file-formats-and-serialization, dist-05-stream-processing-watermarks-snapshots]
summary: 拆解现代分析型数据库与开放湖仓（Lakehouse）的核心底层架构：为何传统行存火山模型（Volcano Tuple-at-a-Time）在亿级聚合上慢百倍、向量化 SIMD 批执行（DuckDB/ClickHouse/Velox）vs 编译代码生成（LLVM Codegen）、列式轻量编码（Dictionary/RLE/Bit-Packing/Delta）与延迟物化（Late Materialization）及 Zone Maps 裁剪，以及 Apache Iceberg / Delta Lake 如何在不可变对象存储 S3 上借元数据快照树实现 ACID 事务、时间旅行与小文件 Compaction 治理。
---

# OLAP 向量化分析引擎、列式压缩执行与开放湖仓一体架构（Iceberg / DuckDB / ClickHouse）

## 0. 范围与核心内容

| 前置基础（参见基础篇与进阶篇） | 本篇核心内容 |
| :--- | :--- |
| 关系代数查询计划、B+Tree 行存索引与编译原理基础（`sys-00b`） | **分析执行引擎范式革命**：解剖经典火山模型（Volcano）逐行虚调用与分支失误为何在亿级聚合上慢 50–100 倍，对比**向量化 SIMD 批执行**（DuckDB / ClickHouse / Velox）与 **LLVM JIT 编译代码生成**（HyPer / Umbra） |
| CPU 缓存行局部性、SIMD 向量指令与分支预测（`sys-08`） | **列式轻量压缩执行与延迟物化**：拆解字典编码、RLE、Bit-Packing 与 Delta/FoR 如何在压缩域直接跑 SIMD 计算，剖析 **Zone Maps 块裁剪**与 **延迟物化（Late Materialization）** 省下 99% 无效 I/O 的机理 |
| NVMe SSD、日志/CoW 文件系统与 S3 不可变对象存储强一致性（`sys-09`） | **开放湖仓一体表格式（Apache Iceberg / Delta Lake）**：揭示“S3 上裸放 Hive Parquet 目录”的 ACID 崩溃与 `LIST` 灾难，深挖 Iceberg 三层不可变元数据树、时间旅行、**CoW vs MoR 删除权衡**与 Compaction/Z-Order 治理 |
| “数据只要上亿行就必须搭 Hadoop/Spark 分布式大集群” | **典型 OLAP 引擎边界抉择**：对比实时分布式高吞吐列存 **ClickHouse MergeTree（排序键稀疏索引）** 与单机零依赖进程内分析神器 **DuckDB** 的微架构定位与适用边界 |

## 1. 思维导图与因果逻辑链

```mermaid
flowchart TB
    subgraph EXEC["第一层：CPU 微架构友好型执行引擎"]
        VOL["火山迭代模型瓶颈<br/>逐行虚函数调用 + 分支预测频繁失效 + 缓存行浪费"]
        VEC["向量化 SIMD 批执行<br/>1024-4096 行列块驻留 L1-L2 缓存 + AVX2-AVX512 紧凑循环"]
        JIT["数据中心 LLVM JIT 编译<br/>跨算子融合流水线让元组全程停留在 CPU 寄存器"]
        VOL -->|"摊薄千倍调度开销激活硬件向量化"| VEC
        VOL -->|"消除算子边界落盘追求极致寄存器局部性"| JIT
    end

    subgraph COL["第二层：列式压缩存储与延迟物化裁剪"]
        ENC["轻量列式编码<br/>Dictionary + RLE + Bit-Packing + Delta-FoR 支持压缩域直算"]
        PRUNE["元数据与稀疏索引裁剪<br/>Zone Maps 极值跳块 + Bloom 索引 + ClickHouse MergeTree 稀疏主键"]
        LATE["延迟物化与选择向量<br/>先过滤单列产出命中行号 Selection Vector 再按需回读他列"]
        VEC -->|"高带宽列块喂饱 SIMD 流水线"| ENC
        ENC -->|"配合数据物理排序跳过 95% 无关块"| PRUNE
        PRUNE -->|"避免提前拼接宽表行大幅削减解压 I-O"| LATE
    end

    subgraph LAKE["第三层：S3 开放湖仓表格式与元数据 ACID"]
        HIVE["裸放 Hive Parquet 致命缺陷<br/>无多文件原子提交 + 昂贵 S3 LIST 扫描 + Schema 演化崩溃"]
        ICE["Iceberg 三层不可变元数据树<br/>Catalog CAS 原子指针 + Metadata 快照 + Manifest 文件级统计"]
        MAINT["行级变更与湖仓生命周期治理<br/>CoW 写放大 vs MoR 读放大 + 后台 Compaction 与 Z-Order 聚簇"]
        LATE -->|"将列式分析延伸至廉价无限对象存储"| HIVE
        HIVE -->|"借 S3 强一致与不可变快照树实现事务"| ICE
        ICE -->|"防止流式小文件与删除文件拖垮查询"| MAINT
    end
```

---

## 2. 执行引擎革命：火山模型、向量化 SIMD 与 LLVM 代码生成

### 2.1 为什么经典火山模型（Volcano Tuple-at-a-Time）在分析查询上慢 50–100 倍？

传统事务型关系数据库（如 PostgreSQL、MySQL，参见 `net-04`）的核心执行框架诞生于磁盘 I/O 绝对主导的年代，采用经典的**火山迭代模型（Volcano / Iterator Model）**：每个物理算子（Scan、Filter、Project、HashAggregate）实现统一的 `open() / next() / close()` 接口，顶层算子像拉面一样反复调用下层 `next()`，**每次仅向上传递 1 行完整元组（Tuple-at-a-Time）**。在点查几十行的 OLTP 场景下，这种高度解耦的模型优雅且够用；但在全表扫描数亿行的 OLAP 分析查询中，当数据已经驻留高速 NVMe 或内存后，CPU 立刻成为硬瓶颈，火山模型会暴露出三大微架构级灾难（参见 `sys-08`）：

1. **虚函数调度与解释开销淹没真正计算**：每扫描过滤 1 行数据，都要穿过 4–6 层算子树触发数次 C++/C 间接虚函数跳转与栈帧操作。真正做一次 `price * qty` 乘法只需 1–3 个时钟周期，而把这 1 行从扫描算子挪到聚合算子却要消耗 50–100 个周期——超过 90% 的 CPU 指令都在空转于“循环框架杂活”而非计算数据！
2. **指令缓存（I-Cache）抖动与分支预测失误（Branch Misprediction）**：执行控制流在多个算子函数之间逐行高频跳跃，挤占 L1 指令缓存；而在过滤条件 `if (discount > 0.1)` 选择率接近 50% 时，现代超标量 CPU 的分支预测器频繁猜错，每次误预测被迫冲刷长达 15–20 级的指令流水线，白白浪费数十个周期。
3. **彻底无缘 SIMD 向量化与空间局部性**：按行交错存储（Row-oriented）让 64 字节的 L1 Cache Line 塞满了查询压根不用的几十个冗余列；且逐行标量处理破坏了连续内存访问模式，编译器完全无法生成 AVX2/AVX-512 单指令多数据（SIMD）流水线。

### 2.2 向量化执行（Vectorized Execution）vs 数据中心代码生成（LLVM JIT Codegen）

为榨干现代多核 CPU 的每瓦算力，学术界与工业界演化出两条殊途同归的高性能执行路线：

- **向量化批执行（Vectorized Execution，源自 MonetDB/X100 → DuckDB / ClickHouse / Meta Velox / Apache DataFusion）**：
  - 保留算子解耦的清晰拉模式框架，但把 `next()` 每次传递的单位从 **1 行升级为一批紧致列向量（Vector / DataChunk，典型批量为 1024–4096 行）**。这一批量选择蕴含精妙的硬件黄金平衡点：批量足够大，将虚函数调度与解释开销直接摊薄 1000 倍以上；同时批量又足够小（单列 2048 个 4 字节整型仅占 8 KB），确保当前活跃列向量**全程稳稳驻留在超高速 CPU L1/L2 缓存中而不溢出到慢速主存 DRAM**！
  - 每个算子内部退化为极其纯粹的同构数组紧密循环（Tight Loop），配合**无分支位掩码（Branchless Selection）**彻底消除分支误预测，并直接触发 **AVX2（256-bit）/ AVX-512（512-bit）/ ARM NEON** 硬件 SIMD 指令，一条指令同时完成 8–16 个数值的比较或累加。
- **数据中心编译执行（Data-Centric LLVM JIT Codegen，以 HyPer / Umbra 为代表）**：
  - 颠覆拉模式为**推模式（Push-based）**，把一条无阻塞算子链（如 Scan → Filter → Arithmetic → Hash Probe）直接通过 **LLVM 即时编译（JIT）** 融合成一整段原生机器码。单条元组被读入后，尽可能一路留在 **CPU 通用/向量寄存器**里跑完所有算子，直到撞上必须物化的管道断点（Pipeline Breaker，如哈希表构建或全局排序）才写回内存，实现理论上的零算子边界内存往返。
- **工业界架构收敛**：纯 LLVM JIT 虽然在极简纯内存扫描上可略胜一筹，但面对上百列表达式存在数十至数百毫秒的编译启动延迟、极难调试剖析且难以适配五花八门的列式压缩直算微内核；而**向量化执行**（配合自适应编译微内核或局部表达式编译，如 Databricks Photon / DuckDB / Velox）零编译延迟、极易与轻量列压缩及磁盘外溢结合，性能与手写 C++ 代码相差无几，因此成为了当代云原生 OLAP 与湖仓计算引擎的绝对主流共识。

---

## 3. 列式压缩执行、延迟物化与分析引擎索引设计

### 3.1 列式存储轻量编码与直接压缩域计算

分析型查询普遍呈现“百列宽表、仅查三五列、动辄扫亿行”的访问模式。**列式存储（Columnar Storage，如 Parquet / ORC / ClickHouse Native）** 将同一列的物理字节连续紧挨存放：一来只读涉及的那 3 列即可把磁盘与网络 I/O 直接砍掉 95%；二来同列数据类型一致、相邻取值高度相似或重复，为极致压缩打开大门。

现代分析引擎将压缩明确区分为两层：外层可选用通用块压缩（**LZ4 / Zstd / Snappy**）压低冷存储与对象存储网络带宽；内层则优先采用 **CPU 友好的轻量列式编码（Lightweight Encodings）**，其核心魔力在于**解压速度高达每秒数十 GB，甚至无需完全解压即可直接在压缩态上执行 SIMD 过滤与聚合**：
1. **字典编码（Dictionary Encoding）**：针对低基数长字符串（如 `country_code`、`device_os`、`event_type`），在数据块头部构建唯一值字典，数据区只存紧凑的整型编码 ID。过滤 `WHERE device_os = 'iOS'` 时，引擎只需在字典里查一次找到对应 ID（例如 `2`），整块数百万行的字符串比对瞬间退化为单周期整数比对！
2. **游程编码（RLE, Run-Length Encoding）**：当数据按维度排序后存在大量连续重复值时，仅存储 `(value, run_length)` 二元组。执行 `SUM` 或 `COUNT` 时无需展开成原始数组，直接乘以游程长度即可出结果。
3. **参考帧与增量位打包（Frame-of-Reference / Delta + Bit-Packing）**：时间戳或递增订单 ID 相邻差值极小（Delta），或某数据块内所有金额均落在 $[10000, 10255]$ 区间（FoR 减去基准值 10000）。原本占 64 bit 的整数瞬间只需 **8 bit 紧密位打包（Bit-Packing）**存储——空间压缩 8 倍，且单条 512-bit AVX-512 指令可一口气并行解包并比对 64 个数值，彻底击穿内存带宽墙！

### 3.2 Zone Maps 裁剪、延迟物化（Late Materialization）与 ClickHouse / DuckDB 对比

在列式轻量编码之上，现代 OLAP 引擎叠加了三项把“少读字节、少做无用功”推到极致的底层机制：

1. **元数据裁剪（Zone Maps / Min-Max Pruning & Bloom Index）**：无论 Parquet 的 Row Group、DuckDB 的 Row Group 还是 ClickHouse 的 Granule，均在块头极低成本地维护每列的 **Zone Map（最小值 Min、最大值 Max、空值数 NullCount）** 及可选的 **布隆过滤器（Bloom Filter，专治高基数等值点查）**。当执行 `WHERE created_at >= '2026-12-01' AND amount > 5000` 时，若某块的 `Max(created_at) < '2026-12-01'`，引擎连该块的数据页都不碰直接整块跳过！由此推导出一项核心调优规律：**数据物理排序（Sorting）与 Zone Maps 存在指数级协同效应**——乱序写入下每块的 Min/Max 都横跨全年导致裁剪率归零，而按时间或租户 ID 排序后裁剪率动辄高达 99%。

2. **延迟物化（Late Materialization）与选择向量（Selection Vector）**：假设执行 `SELECT user_id, comment, amount FROM logs WHERE status = 500 AND latency_ms > 2000`（命中率仅 0.2%）。传统做法是先读出全部四列拼成完整行再过滤，导致 99.8% 的大字符串 `comment` 被白白从磁盘读出并解压！现代列存引擎执行**延迟物化**：先只扫描压缩比最高、选择性最强的 `status` 列，产出紧凑的命中行号数组——**选择向量（Selection Vector）**；仅针对选择向量里存活的行去读并过滤 `latency_ms`，再次收窄选择向量；直到最终输出前才按极少数存活行号去精准回读沉重的 `comment` 列，直接削减 95% 以上无效列解码与内存拷贝。

3. **两大现象级分析引擎微架构定位对比**：
   - **ClickHouse MergeTree（高吞吐实时分布式热分析）**：底层借鉴 LSM-Tree 思想，写入批次落地为按 `ORDER BY` 排序键排好序的不可变列式数据片段（Data Part），后台异步合并（Merge）消除碎片。其主键并非占满内存的 B+Tree，而是**极轻量稀疏主索引（Sparse Primary Index）**——每 8192 行（1 个 Granule）仅在常驻内存中记录第 1 行的排序键值（10 亿行表主索引仅占几 MB！），查询时内存二分定位命中的 Granule 范围再顺序扫列块。因此 `ORDER BY` 排序键的列顺序（通常遵循低基数高过滤列在前、时间戳在后，兼顾跳块与压缩率）直接决定 ClickHouse 性能的十倍生死线。
   - **DuckDB（“OLAP 界的 SQLite”——单机进程内零拷贝分析）**：彻底摒弃独立服务端进程与跨网络序列化（C/S 通信常比计算本身更慢），直接嵌入 Python/C++/Rust/Node 进程内部运行，通过 **Apache Arrow 零拷贝协议**直接向量化计算 Pandas/Polars 内存表或直连 S3 远程 Parquet/Iceberg 文件（支持 HTTP Range 精准按列按 Row Group 拉取）。配合全栈向量化、乐观多版本并发（MVCC）与优雅的磁盘外溢（Out-of-Core Hash Join/Sort 防止内存打爆），DuckDB 让单台多核大内存机器就能在几秒内吞吐数百 GB 至 TB 级分析作业，重塑了中小规模数据栈的架构范式。

---

## 4. 开放湖仓一体架构（Apache Iceberg / Delta Lake）与治理

### 4.1 为什么“S3 上裸放 Hive Parquet 目录”撑不起生产数仓？

过去十年企业普遍将数据低成本存入云端对象存储 S3（参见 `sys-09`），按传统 Hive 规范以文件夹路径模拟分区（如 `s3://lake/orders/dt=2026-12-01/part-0001.parquet`）。然而，当业务尝试在此之上进行并发写入、行级合规删除（GDPR）与实时分析时，“裸放 Parquet 目录”暴露出四大致命结构缺陷：
1. **彻底丧失多文件 ACID 原子性**：一次 ETL 写入要产出 500 个 Parquet 文件，写到第 213 个节点崩溃，S3 上没有目录级事务回滚，下游查询直接读到半截脏数据甚至因 `INSERT OVERWRITE` 先删旧目录而读出空表；两个作业并发写同一分区更是直接相互踩踏。
2. **灾难级的 `LIST` 目录枚举瓶颈**：对象存储没有真实目录索引，Hive 查询规划前必须递归向 S3 发起成千上万次按前缀 `LIST` 请求（每次分页仅返 1000 个对象）。当表积累了上万个分区与百万文件时，还没开始算一行数据，光规划文件列表就要耗掉几分钟并产生巨额 API 请求账单。
3. **脆弱的 Schema 演化与隐式分区陷阱**：Hive 按列位置或列名绑定 Parquet，一旦重命名列或调整嵌套字段类型，极易导致历史旧文件读出全 `NULL` 或错列静默污染；此外，用户必须死记硬背物理目录列并在 SQL 里显式手写 `WHERE dt = '2026-12-01'`，若只写了业务时间戳 `WHERE event_ts >= '2026-12-01'`，引擎直接退化为全湖全量扫描！

### 4.2 Apache Iceberg 三层不可变元数据树、ACID 事务与 CoW / MoR 权衡

为了在**不可变对象存储（仅支持整对象写与原子条件写，不支持原地改写字节）**上构建真正的企业级 ACID 数据湖仓（Lakehouse），以 **Apache Iceberg**（以及理念同源、采用有序 `_delta_log/` 事务日志的 **Delta Lake**）为代表的开放表格式（Open Table Formats）引入了**不可变快照树 + 单点原子切换**的精妙架构，实现存储彻底开放（Spark / Flink / Trino / DuckDB / ClickHouse 均可无缝共读同一份 S3 数据，终结厂商数据锁定）：

1. **Iceberg 三层不可变元数据树**：
   - **Catalog 原子指针层**：轻量级目录服务（Iceberg REST Catalog / Hive Metastore / S3 条件写 `If-None-Match`）只存一个极小映射：`table_name → 当前最新 metadata-vN.json 路径`，通过单点原子 **Compare-And-Swap（CAS）** 实现所有写入事务的线性化提交。
   - **Table Metadata JSON（表元数据与快照层）**：记录表 Schema（为每列分配全局永久唯一的 **Column ID**，改名与演化彻底安全）、**隐藏分区规范（Hidden Partitioning，如直接定义 `days(event_ts)`，引擎自动把用户对 `event_ts` 的范围查询翻译为精准分区裁剪，且支持不重写旧数据的在线分区演化 Partition Evolution）**，以及历次提交生成的不可变 **Snapshot 快照链**——由此零成本解锁**时间旅行（Time Travel，按时间戳或快照 ID 瞬间回查历史版本）**、故障一键回滚与零拷贝数据分支（WAP：Write-Audit-Publish 审计发布流水线）。
   - **Manifest List（清单列表）→ Manifest Files（清单文件）→ Data Parquet Files**：每个快照指向一个 Avro 格式的 Manifest List，内含各分区汇总统计；下挂的每个 Manifest File 不仅登记数据文件绝对路径，更直接记录**每个 Parquet 文件内部所有列的 Min/Max/NullCount 统计信息**！查询规划时引擎彻底告别 S3 `LIST`，只需读几个 MB 的 Avro 元数据即可在毫秒级完成分区级 + 文件级双层裁剪，直奔真正包含目标数据的极少数 Parquet 文件。
2. **乐观并发控制（OCC）与行级更新权衡（CoW vs MoR）**：
   - 并发写入采用 **乐观并发控制（OCC）**：写作业在不加锁的情况下独立写出新 Parquet 与新 Manifest 文件，最后生成新 Metadata JSON 并向 Catalog 发起原子 CAS；若期间已有其他作业抢先提交，则拉取最新快照校验冲突范围——若修改的文件集无交集（如写入不同分区或纯追加），直接重试合并元数据指针即可成功提交。
   - 因为 S3 对象不可原地修改，执行行级 `UPDATE` / `DELETE` / `MERGE` 存在根本的读写放大权衡，Iceberg/Delta 提供两种模式供按表定制：
     - **写时复制（CoW, Copy-on-Write）**：哪怕仅修改 1 行，也把包含该行的整块 256 MB Parquet 文件读出、合并修改并重写成全新文件，新快照替换旧文件引用。**优点是读取零额外开销（分析查询最快），缺点是高频小变更时写放大极其惨烈**。
     - **读时合并（MoR, Merge-on-Read）**：完全不动原有大 Parquet 文件，仅快速追加极小的 **Delete File（Position Delete 记录“某文件路径 + 第几行已删”，或 Equality Delete 记录被删主键值）**，由查询引擎在读取瞬间动态执行反连接过滤合并。**优点是支持分钟级甚至秒级流式 CDC（参见 `dist-05`）低延迟入湖，缺点是累积大量 Delete Files 后查询性能会严重退化**。
3. **湖仓核心运维生命线：Compaction、聚簇与快照过期清理**：湖仓绝非“建表即永逸”，流式写入与 MoR 删除会迅速制造数以万计的小文件与删除补丁。生产级湖仓必须配置自动化后台维护服务：（1）**Bin-Pack Compaction** 定期将几百 KB 的碎片小文件合并为 128–512 MB 黄金块，并将累积的 MoR Delete Files 重写消化；（2）**排序与多维聚簇（Sort / Z-Order / Liquid Clustering）** 按高频多维过滤列协同重排物理行序，让每个文件的 Min/Max 区间高度收敛，成倍放大 Zone Maps 跳过率；（3）**Expire Snapshots（过期旧快照）+ Remove Orphan Files（清理孤儿文件）**，因为不可变写与时间旅行默认永久保留历史文件，不定期过期清理会让 S3 存储费用无止境膨胀。

### 4.3 OLAP 引擎与开放湖仓高频生产故障排查表

| 线上 OLAP / 湖仓故障现象 | 常见误判 | 底层存储与执行根因 | 工程根治动作 |
| :--- | :--- | :--- | :--- |
| ClickHouse 亿级聚合查询 CPU 打满、耗时数十秒，但返回结果仅几百行 | 认为集群机器太少、CPU 算力不够 | `ORDER BY` 排序键设计倒置（如把超高基数 UUID 放第一列）导致**稀疏主索引完全失效**，几乎扫描了 100% Granule 与全量未过滤列 | 重构排序键遵循「高频低基数过滤列 → 时间戳 → 聚合维度」次序；对高频高基数点查列补充布隆过滤跳数索引（Skipping Index）并核查 `EXPLAIN indexes=1` |
| Flink 流式持续写入 Iceberg / Delta 湖仓一周后，原本 2 秒的查询飙升到 90 秒且规划阶段卡死 | 认为 S3 网络抖动或查询引擎内存泄漏 | **小文件灾难（Small-File Problem）**：每分钟 Checkpoint 吐出海量几百 KB 小 Parquet，导致 Manifest 元数据树剧烈膨胀、并发 S3 GET 建连与 Parquet Footer 读取开销反超计算本身 | 调大流式刷盘周期或引入写入前预聚批；配置自动化后台 **Compaction 合并作业** 将数据文件归并至 128–512 MB 并合并膨胀的 Manifest Files |
| Iceberg 湖表接入数据库高频 CDC `UPSERT` 后，要么写入任务严重积压（CoW），要么下游报表查询超时（MoR） | 认为湖仓根本不适合承载变更数据 | 错配了 **CoW（巨额写放大）** 与 **MoR（未及时合并的 Delete Files 读放大）** 的负载边界，尤其 Equality Delete 在读时触发昂贵的全文件键值过滤 | CDC 实时入湖表切至 MoR 模式承接高频写入，配合高频异步局部 Compaction 持续消化 Position/Equality Delete Files；低频 T+1 批汇总表则坚定选用 CoW 换取极致读速 |
| 使用 DuckDB / Spark 读取 S3 上 200 列的宽表只统计 3 个指标，网络带宽仍打满且节点频繁 OOM | 认为数据总量太大、必须重金扩容大内存集群 | 底层文件误存为行式（JSON/CSV/Avro）或 Parquet Row Group 过大且未启用列投影下推/延迟物化，或发生了未裁剪的乱序全表扫描与高基数 Hash Join 倾斜 | 统一转换为 Zstd + 字典/RLE 编码的列式 Parquet（合理设置 64–256 MB Row Group）；按核心过滤维度做 **Z-Order/排序写入** 激活 Zone Maps 裁剪；开启 DuckDB 外溢临时目录防止单机 OOM |
| 湖仓业务有效数据量稳定在 20 TB，但云端 S3 存储账单却以每月 +15 TB 的速度线性暴涨 | 认为有人偷偷往同个桶里塞了日志垃圾 | Iceberg / Delta 不可变快照机制会为 **Time Travel** 保留每一次 CoW 重写与 Compaction 前的旧版本 Parquet 文件，且失败作业遗留了未被 Metadata 引用的**孤儿文件（Orphan Files）** | 按合规诉求制定保留窗口（如保留 7 天快照），定期调度 **`expire_snapshots`** 释放历史文件，并周期运行 **`remove_orphan_files`**（预留大于最长写任务耗时的安全宽限期以防误删在写文件） |

---

## 5. 上下游逻辑链

- **所属领域索引**：[领域二索引：计算机系统、硬件架构、编译与数据库](00-systems-compilers-index.md) (`sys-00-index`)
- **前置依赖**：
  - [00b｜编译原理与关系型数据库基础](00b-compilers-and-relational-db-foundations.md) (`sys-00b-compilers-db-foundations`)（传统火山迭代计划、关系代数下推与编译管线）
  - [08｜工程数据结构与缓存感知算法](08-engineering-data-structures-and-cache-aware-algorithms.md) (`sys-08-data-structures-cache-algorithms`)（L1/L2 缓存行局部性、无分支预测与 SIMD 向量指令）
  - [09｜现代存储全栈底层：NVMe SSD、文件系统与对象存储](09-storage-hardware-ssd-filesystems-and-object-storage.md) (`sys-09-storage-ssd-fs-object`)（S3 不可变对象语义与强读写一致性支撑 Iceberg/Delta 湖仓）
- **跨领域关联**：
  - [05｜PostgreSQL 与 Supabase 内核](05-postgres-and-supabase-internals.md) (`net-04-postgres-supabase-internals`)（对照 OLTP 行存堆表与 OLAP 向量化列存设计分叉）
  - [06｜SQLite 与嵌入式数据库选型](06-sqlite-internals-and-embedded-databases.md) (`sys-06-sqlite-embedded-databases`)（对比嵌入式行存 SQLite 与嵌入式列存 DuckDB）
  - [领域八：常见文件格式与序列化全景](../08-software-engineering/06-file-formats-encoding-and-serialization.md) (`swe-06-file-formats-and-serialization`)（Parquet/Arrow 布局、列编码与零拷贝互操作）
  - [领域五：分布式流计算水位线与快照](../05-distributed-web3/05-stream-processing-watermarks-and-distributed-snapshots.md) (`dist-05-stream-processing-watermarks-snapshots`)（Flink 实时入湖与 Iceberg MoR/Compaction 协同）
