---
id: sys-06-sqlite-embedded-databases
title: SQLite 内核架构、WAL 并发调优与嵌入式数据库选型
stage: 2
domain: systems-compilers
status: complete
difficulty: intermediate
tags: [sqlite, embedded-database, wal-mode, sqlite-busy, begin-immediate, strict-tables, fts5, litestream, duckdb, rocksdb, lmdb]
prerequisites: [sys-00-index, sys-00b-compilers-db-foundations, sys-01-os-vm-and-high-perf-io]
related: [net-04-postgres-supabase-internals, swe-02-backend-api-reliability, swe-03-app-archetypes-boundaries]
summary: 系统解析 SQLite 进程内嵌入式数据库内核机制与生产调优：单文件 B-Tree 页存储布局、Rollback Journal 与 WAL 并发模式及 Checkpoint 饥饿、SQLITE_BUSY 锁升级死锁与 BEGIN IMMEDIATE 解法、生产必配 PRAGMA 与 STRICT 表防动态类型陷阱、FTS5 全文索引与 Litestream 备份，以及 SQLite/DuckDB/RocksDB/LMDB 嵌入式存储选型谱系。
---

# SQLite 内核架构、WAL 并发调优与嵌入式数据库选型

## 0. 范围与核心内容

| 前置基础（参见基础篇与进阶篇） | 本篇核心内容 |
| :--- | :--- |
| 关系模型、SQL 执行管线、B-Tree 索引与 ACID 事务（`sys-00b`）；Page Cache 与 `fsync`（`sys-01`） | SQLite 进程内无网络开销架构、单文件 B-Tree 页物理格式、`WITHOUT ROWID` 与 `VACUUM` 原理 |
| PostgreSQL 客户端-服务端多进程模型（`net-04`） | Rollback Journal vs WAL 模式并发机制、`SQLITE_BUSY` 锁升级死锁根因（`BEGIN DEFERRED` vs `BEGIN IMMEDIATE`）与网络文件系统禁区 |
| 常见默认建库即用 SQLite 的原型写法 | 生产必配 PRAGMA 清单（`foreign_keys=ON`、`synchronous=NORMAL`）、动态类型亲和陷阱与 `STRICT` 表、FTS5、Litestream，以及 DuckDB/RocksDB/LMDB 对比选型 |

## 1. 知识导图与核心机制

```mermaid
flowchart TB
    subgraph ARCH["第一层：进程内单文件存储架构"]
        INP["进程内函数库<br/>零 TCP-IPC 延迟 / 零独立守护进程 / 跨平台单文件格式"]
        PAGE["物理页布局<br/>100 字节文件头 / 4KB B-Tree 页 / 溢出页 / WITHOUT ROWID"]
        INP --> PAGE
    end

    subgraph CONC["第二层：WAL 并发模型与锁升级陷阱"]
        WAL["WAL 模式（journal_mode=WAL）<br/>读写互不阻塞 / 单写者串行 / -wal 追加帧 + -shm 哈希索引"]
        LOCK["SQLITE_BUSY 根因<br/>BEGIN DEFERRED 读升写直接死锁 -> 改用 BEGIN IMMEDIATE"]
        CHK["Checkpoint 饥饿<br/>长读事务钉死旧快照导致 -wal 文件无限膨胀"]
        WAL --> LOCK
        WAL --> CHK
    end

    subgraph PROD["第三层：生产调优与嵌入式家族选型"]
        PRAG["必配防坑项<br/>foreign_keys=ON / busy_timeout / STRICT 表防脏类型"]
        ECO["扩展与高可用<br/>FTS5 全文检索引擎 / JSONB / Litestream WAL 流式备份 S3"]
        SPEC["嵌入式选型谱系<br/>SQLite（OLTP） vs DuckDB（OLAP 列存） vs RocksDB-LMDB（KV）"]
        PRAG --> ECO --> SPEC
    end

    PAGE --> WAL
    CHK --> PRAG
```

---

## 2. 进程内架构与单文件物理格式

### 2.1 SQLite 为什么能同时做到“极简部署”与“微秒级点查”？

与 PostgreSQL / MySQL 需要启动独立服务器进程、走 TCP Socket 序列化协议和连接池不同，**SQLite 是一个直接链接进应用程序进程的 C 语言函数库**。一次查询就是一次本地函数调用加直接读写操作系统 Page Cache——没有网络往返（RTT = 0）、没有跨进程上下文切换。这带来了两个反直觉的工程特性：
1. **单机读吞吐极高，N+1 查询开销大幅下降**：在 PostgreSQL 中循环发 200 次小查询会累加 200 次网络往返耗时，而在 SQLite 进程内执行 200 次主键点查往往只需不到 1 毫秒。因此对于桌面客户端、移动端本地存储、CLI/本地 RAG 工具以及中小规模单机 Web 服务（每秒数千至上万读、数百写），SQLite 往往比独立数据库更简单且延迟更低。
2. **硬上限在于单写者串行与单机水平扩展**：任何时刻一个 SQLite 数据库文件最多只允许**一个写事务**提交，且文件与计算进程强绑定在同一台宿主机本地磁盘上，不适合多节点同时直接共享写入的分布式场景。

### 2.2 单文件内部结构：固定大小 B-Tree 页与 `WITHOUT ROWID`

整个 SQLite 数据库（全部表、索引、视图、触发器）完整存储在一个跨平台兼容的二进制文件中，按固定页大小切分（默认 `4096` 字节，与 OS 虚拟内存页对齐）：
- **第 1 页前 100 字节**为魔数头（`SQLite format 3\0`）与全局元数据（页大小、编码、schema 版本、变更计数）；
- **表 B-Tree（Table B-Tree）**：默认情况下每张表是一棵以 64 位有符号整数 `rowid` 为主键的聚簇 B+Tree，完整行数据存于叶节点；若行数据超过单页阈值，超出部分链入**溢出页（Overflow Pages）**；
- **索引 B-Tree（Index B-Tree）**：存储索引列值加对应 `rowid`，查询非覆盖列时再按 `rowid` 回表查表 B-Tree；
- **`WITHOUT ROWID` 表**：如果表本身已有紧凑的非整数主键（如复合主键 `(word, doc_id)` 或 UUID），声明 `WITHOUT ROWID` 可将整行直接按业务主键聚簇存储，省去额外主键索引与二次回表，体积与查询速度均大幅优化；
- **空间回收与 `VACUUM`**：删除大量行后，空闲页会被标记进内部空闲链表（Freelist）供后续写入复用，磁盘文件体积默认不会自动缩小；需显式执行 `VACUUM`（重建整库压缩碎片，期间需要约 2 倍磁盘空间）或提前启用 `PRAGMA auto_vacuum = INCREMENTAL`。

---

## 3. 并发锁机制、WAL 模式与 `SQLITE_BUSY` 根治

### 3.1 从 Rollback Journal 升级到 WAL 模式（必开项）

SQLite 默认使用古老的 **Rollback Journal（`DELETE` 模式）**：写事务先把修改前的旧页拷贝到回滚日志，再直接改写主库文件，期间持有排他锁导致**写阻塞所有读、读阻塞所有写**，在多并发 Web/多线程场景下极易频繁报错 `database is locked`。

现代生产环境几乎都应开启 **WAL 模式（`PRAGMA journal_mode = WAL;`）**：
- 写事务不再直接覆盖主库页，而是把修改后的新页顺序追加到旁路 **`-wal` 日志文件**，并在 **`-shm` 共享内存文件**中维护内存哈希索引；
- 读事务启动时记录当前 WAL 尾标（Read Mark），读取某页时先查 `-shm` 找到不晚于自身尾标的最新版本，找不到再读主库——从而实现 **多读者与单写者完全并发、互不阻塞**，且顺序追加写大幅减少磁盘随机 I/O；
- **Checkpoint（检查点合并）与饥饿风险**：默认当 `-wal` 累积到 1000 页（约 4MB）时，SQLite 自动执行 `PASSIVE` Checkpoint 把已提交帧写回主库并重置 `-wal`。但如果存在一个**长时间不关闭的读事务**（例如忘了关闭游标或开启了耗时统计快照），该读事务会钉住旧快照点，阻止 Checkpoint 回收后续所有新写入，导致 `-wal` 文件暴涨到数 GB 拖垮读性能！
- **绝对禁区：禁止把 WAL 模式 SQLite 放到 NFS / SMB / EFS 等网络挂载盘上**。WAL 依赖 `-shm` 文件的本机内核 `mmap` 共享内存与字节范围锁语义，网络文件系统跨主机无法提供一致的共享内存锁，极易直接造成数据库静默损坏。

### 3.2 `SQLITE_BUSY` 死锁陷阱：`BEGIN DEFERRED` vs `BEGIN IMMEDIATE`

许多开发者明明配置了 `PRAGMA busy_timeout = 5000`，高并发写入时依然毫秒级抛出 `SQLITE_BUSY`！根因在于 SQLite 的默认事务模式是 **`BEGIN DEFERRED`**：
1. 事务 A 与事务 B 同时执行 `BEGIN`，都先执行了一条 `SELECT`（各自获取了**共享读锁**）；
2. 紧接着事务 A 和 B 都试图执行 `UPDATE`（需要把读锁**升级为唯一写锁**）；
3. 此时 A 等 B 释放读锁、B 等 A 释放读锁——形成经典死锁！SQLite 检测到这种**读升写死锁**时，为了避免白等，**会直接忽略 `busy_timeout`，瞬间向其中一方返回 `SQLITE_BUSY`！**
- **彻底解法**：凡是预期包含写操作的事务，一律显式使用 **`BEGIN IMMEDIATE`**（在事务第一行就预先排队申请写锁，此时 `busy_timeout` 会正常生效等待前一个写事务提交），配合应用中维持**单写连接池（1 Writer）+ 多读连接池（N Readers）**，可将写冲突降至接近零。

---

## 4. 生产必配 PRAGMA、动态类型陷阱与嵌入式数据库选型

### 4.1 每个 SQLite 连接打开后必须检查的六项配置

SQLite 为了向后兼容二十年前的历史代码，多个关键安全与性能开关默认处于关闭或保守状态。注意部分 `PRAGMA` 是**连接级（Per-Connection）**的，每次新建连接都必须设置：
1. **`PRAGMA foreign_keys = ON;`（连接级，默认关闭！）**：不开启时，建表语句里写的 `REFERENCES ... ON DELETE CASCADE` 会被静默忽略，完全不校验外键完整性！
2. **`PRAGMA journal_mode = WAL;`（库级持久化）**：开启读写并发与顺序写加速；
3. **`PRAGMA synchronous = NORMAL;`（连接级）**：配合 WAL 模式，无需每次提交都对主库与 WAL 两次 `fsync`，在进程崩溃下完全保持 ACID（仅在极端整机断电时可能丢失最后几毫秒尚未 Checkpoint 的提交），写吞吐提升数倍；对金融账本级严格防断电丢数可保持 `FULL`；
4. **`PRAGMA busy_timeout = 5000;`（连接级）**：锁竞争时自动退避重试最多 5 秒而非立刻报错；
5. **`PRAGMA cache_size = -64000;`（负数代表 KB，即 64MB 页缓存）与 `PRAGMA temp_store = MEMORY;`**（排序与临时索引放内存）；
6. **防动态类型脏数据 —— `STRICT` 表**：SQLite 传统上采用极其宽松的**类型亲和（Type Affinity）**——即使列定义为 `age INTEGER`，你执行 `INSERT INTO users(age) VALUES ('not_a_number')` 也会成功写入字符串而不报错！SQLite 3.37+ 新增了建表修饰符 **`CREATE TABLE users (id INT PRIMARY KEY, age INT) STRICT;`**，强制严格类型校验，强烈建议所有新表默认启用 `STRICT`。

### 4.2 FTS5、Litestream 与嵌入式数据库选型谱系

- **内置高价值能力**：**FTS5** 是 SQLite 原生内置的倒排全文检索引擎（自带 BM25 排序与前缀匹配，极适合本地桌面软件与离线搜索）；**`sqlite-vec`** 扩展可在同一单文件内叠加向量检索；生产单机部署可用 **Litestream** 实时监听 WAL 帧持续流式增量复制到 S3/R2，实现秒级 RPO 零停机灾备，而 **Turso / libSQL** 提供边缘只读副本扩展。
- **常见嵌入式存储引擎如何选型？**

| 引擎 | 存储结构与模型 | 最擅长负载 | 典型应用场景与局限 |
| :--- | :--- | :--- | :--- |
| **SQLite** | 行存 B+Tree，完整 SQL + ACID | 混合点查、事务读写（OLTP） | 移动端/桌面端本地库、CLI、中小规模单机 Web、元数据索引；不适合多机并发写与亿行全表聚合 |
| **DuckDB** | 列存向量化执行，完整 SQL | 亿级本地分析聚合（OLAP），直接查询 Parquet/CSV/Arrow/JSON | 数据科学、本地 BI、日志分析、ETL；非高并发高频单行事务库 |
| **RocksDB** | LSM-Tree 键值存储（无 SQL） | 极高吞吐随机写入、大体积写密集型键值与范围扫描 | 区块链状态存储、消息队列与分布式存储底层引擎（如 TiKV/CockroachDB） |
| **LMDB** | 写时复制 B+Tree + `mmap` 键值 | 极致零拷贝只读并发、内存映射瞬时启动 | 机器学习特征缓存、本地只读元数据字典、LDAP 目录；写入需预先声明映射上限 |

---

## 5. 上下游逻辑链

- **所属领域索引**：[领域二索引：计算机系统、硬件架构、编译与数据库](00-systems-compilers-index.md) (`sys-00-index`)
- **前置依赖**：
  - [00b｜编译原理与关系型数据库基础](00b-compilers-and-relational-db-foundations.md) (`sys-00b-compilers-db-foundations`)
  - [01｜操作系统内核、虚拟内存与高性能 IO 底层机制](01-os-virtual-memory-and-high-perf-io.md) (`sys-01-os-vm-and-high-perf-io`)
- **横向与跨领域对照**：
  - [05｜PostgreSQL 存储引擎、MVCC/WAL 与 Supabase 架构拆解](05-postgres-and-supabase-internals.md) (`net-04-postgres-supabase-internals`)（对照客户端-服务端架构与多写并发）
  - [领域八：后端 API 可靠性与零停机迁移](../08-software-engineering/02-backend-api-data-flow-and-reliability.md) (`swe-02-backend-api-reliability`)
  - [领域八：各类型软件的本地存储边界](../08-software-engineering/03-app-archetypes-permissions-and-boundaries.md) (`swe-03-app-archetypes-boundaries`)
