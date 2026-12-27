---
id: net-04-postgres-supabase-internals
title: 现代后端与数据库内核：PostgreSQL 存储引擎、MVCC/WAL 与 Supabase 架构拆解
stage: 2
domain: systems-compilers
status: complete
difficulty: advanced
tags: [postgresql, supabase, b-tree, lsm-tree, heap-table, hot-update, mvcc, snapshot-isolation, write-skew, vacuum, bloat, wal, cdc, replication-slot, postgrest, gotrue, jwt, rls, pgbouncer, supavisor, pgvector]
prerequisites: [net-03-vps-netstack-reverse-proxy, sys-00b-compilers-db-foundations]
related: [net-00-index, ai-05-modern-rag, atlas-00-radar, atlas-01-roadmap, sec-03-auth-oauth-jwt-passkeys, sec-04-system-vulns-and-defense, sys-01-os-vm-and-high-perf-io, soc-01-money-and-global-clearing, soc-02-consensus-and-mechanism-design]
summary: 彻底看穿以 Supabase 为代表的现代后端黑盒，深入 PostgreSQL 数据库内核：对比 B+Tree 与 LSM-Tree 读写放大权衡、堆表与 HOT 更新机制、MVCC 多版本并发与 Vacuum 膨胀/事务回卷风险、WAL 预写日志驱动崩溃恢复与 CDC 实时订阅，并拆解 PostgREST + JWT Claims + RLS 行级安全、Supavisor 事务级连接池陷阱与 pgvector 多租户 RAG 架构。
---

# 现代后端与数据库内核：PostgreSQL 存储引擎、MVCC/WAL 与 Supabase 架构拆解

## 0. 知识边界：跳过的基础 vs 深挖的隐藏层

| 网上随手可查的基础（本文跳过） | 大多数人不知道但决定数据库与现代后端生死的底层机制（本文深挖） |
| :--- | :--- |
| `SELECT / INSERT / JOIN` 语法与主键外键定义 | **存储引擎物理权衡**：**B+Tree vs LSM-Tree** 读写放大三角（RUM 猜想），以及 PostgreSQL **堆表（Heap Table + CTID）与 HOT 优化**为何与 MySQL InnoDB 截然不同 |
| “事务满足 ACID、四个隔离级别背诵” | **MVCC（`xmin/xmax`）如何实现读写不阻塞**、快照隔离仍防不住的**写偏斜（Write Skew）**、长事务引发 **`VACUUM` 表膨胀**与 **32 位 XID 事务回卷停机** |
| “数据库崩溃能自动恢复，Supabase Realtime 会推送” | 一根 **WAL（预写日志）** 如何同时撑起崩溃恢复、物理流复制与 **CDC 逻辑复制槽**（以及失效复制槽撑爆磁盘的经典事故） |
| “在 Supabase 点点鼠标建表、前端调 SDK 查数据” | **Supabase 架构解包**：`Kong → PostgREST + GoTrue JWT Claims → PostgreSQL RLS` 内核级权限裁剪、**RLS 查出 0 行与百倍慢查询陷阱**、**Supavisor Transaction Pooling** 坑点与 **`pgvector` + RLS 多租户 RAG** |

## 1. 知识导图与因果逻辑链

```mermaid
flowchart TB
    CLI["前端 / Serverless / Edge Function<br/>携带 GoTrue 签发的 JWT Token"] --> GW["边缘网关 Kong 与协议转换层<br/>PostgREST 编译 URL 为原生 SQL<br/>Realtime 订阅逻辑变更流"]
    GW --> POOL["连接池层：Supavisor / PgBouncer<br/>Transaction Pooling 复用有限后端进程<br/>代价：不支持跨语句会话状态"]

    POOL --> RLS["PostgreSQL 查询规划器与 RLS 引擎<br/>SET LOCAL role + request.jwt.claims<br/>自动将 Policy 注入 WHERE 条件"]
    RLS --> MVCC["并发与存储引擎核心<br/>MVCC xmin/xmax 快照可见性<br/>Heap Table + B+Tree + HOT / pgvector HNSW"]

    MVCC --> VAC["后台回收：Autovacuum<br/>清理死元组防 Bloat 膨胀<br/>定期 Freeze 防 32 位 XID 回卷"]
    MVCC --> WAL["核心脊柱：WAL 预写日志（顺序写盘）"]

    WAL --> REC["能力 1：崩溃恢复 Crash Recovery<br/>fsync 保障 ACID 持久性"]
    WAL --> REP["能力 2：物理流复制<br/>高可用主从读写分离"]
    WAL --> CDC["能力 3：逻辑复制槽 Logical Replication<br/>解码行变更驱动 Supabase Realtime CDC"]
```

---

## 2. 存储引擎第一性原理：B+Tree vs LSM-Tree 与 PostgreSQL 堆表真相

### 2.1 B+Tree vs LSM-Tree 的读写放大三角（RUM 猜想）

数据库存储引擎在**读开销（Read）、更新/写开销（Update）、空间开销（Memory/Space）**三者之间存在铁律——你只能三选二：

| 维度 | **B+Tree**（PostgreSQL / MySQL InnoDB / SQLite） | **LSM-Tree**（RocksDB / Cassandra / Pebble / TiKV） |
| :--- | :--- | :--- |
| **物理写入方式** | **原地更新（Update-in-Place）**：定位到对应 8KB/16KB 数据页就地修改，随机 IO 为主 | **仅追加（Append-Only）**：先写内存有序结构 **MemTable** + WAL，满后顺序刷成不可变 **SSTable**，后台持续归并压缩（**Compaction**） |
| **核心优势** | 点查与范围扫描路径极短（通常 3–4 层即可定位亿级数据），**读取尾延迟极低且稳定** | 把随机写彻底变成**顺序磁盘写**，写吞吐比 B+Tree 高一个数量级，空间碎片极少 |
| **隐藏代价** | **写放大与页分裂**：改一个字节可能要写回整页 8KB（加防半页撕裂的 Full Page Write）；频繁随机插入会导致页分裂与碎片 | **读放大 + Compaction 抖动**：查一条数据可能要翻多层 SSTable（必须靠 **Bloom Filter 布隆过滤器**快速排除不存在的文件）；后台 Compaction 吃满磁盘 IO 时会引爆周期性尾延迟毛刺 |

### 2.2 PostgreSQL 堆表（Heap Table）vs MySQL 聚簇索引：著名的“写放大分歧”

很多人以为 PostgreSQL 和 MySQL InnoDB 底层差不多，其实它们在行存储布局上走了两条截然相反的路线：
- **MySQL InnoDB（聚簇索引 Clustered Index）**：表数据本身就挂在主键 B+Tree 的叶子节点里，二级索引叶子节点存的是**主键值**（因此查二级索引要“回表”查一次主键树；但更新非索引字段时，所有二级索引完全不用动！）。
- **PostgreSQL（堆表 Heap Table + 物理地址 `ctid`）**：表数据无序存放在 8KB 堆页里，每行有一个物理坐标 **`ctid = (页号, 页内偏移)`**；**包括主键在内的所有索引，叶子节点都直接指向 `ctid`**！
  - **隐藏写放大隐患**：由于 PostgreSQL 更新一行是“插入新版本元组（产生新的 `ctid`）+ 标记旧版本失效”，如果某张表有 8 个索引，哪怕你只 `UPDATE` 了一个**完全没建索引的 `last_login_at` 字段**，因为新版本的 `ctid` 变了，传统情况下 8 棵索引树全都要插一条新指针！这正是 2016 年 Uber 工程博客讨论从 PostgreSQL 迁往 MySQL 时引爆行业的核心物理原因。
  - **PostgreSQL 的精妙救场 —— HOT（Heap-Only Tuple）优化**：只要**本次更新没改任何索引列**，且**同一个 8KB 数据页里还有足够空闲空间放下新版本行**，PostgreSQL 就在页内用一条链指针把旧 `ctid` 指向新版本，**所有索引都纹丝不动，零索引写放大**！因此对高频更新表，老手会显式调低表填充因子 **`fillfactor = 70~80`**（每页刻意预留 20%–30% 空位给 HOT 更新），让热点更新性能瞬间翻倍。

---

## 3. MVCC、快照隔离与 `VACUUM` 膨胀危机

### 3.1 读写互不阻塞的秘密：`xmin` / `xmax` 多版本快照

PostgreSQL 之所以能做到高并发下**“读不阻塞写、写不阻塞读”**，核心不是靠锁，而是 **MVCC（Multi-Version Concurrency Control，多版本并发控制）**：
- 每条数据元组头部都藏着系统隐式字段：**`xmin`**（创建该版本的事务 ID）和 **`xmax`**（删除或更新该版本的事务 ID，存活行默认为 0）。
- 执行 `DELETE` 不会立刻抹掉磁盘数据，只是把该行 `xmax` 标为当前事务 ID；执行 `UPDATE` 等价于 **`DELETE 旧版本 + INSERT 新版本`**。
- 每个查询开始时获取一张当前活跃事务列表快照（Snapshot）：只看那些 `xmin` 已提交且 `xmax` 尚未提交（或无效）的行版本。因此即使写事务正在疯狂修改某行，并发读事务依然丝滑地读着旧版本快照，互不加锁等待。

### 3.2 隔离级别隐蔽死穴：快照隔离仍防不住“写偏斜（Write Skew）”

PostgreSQL 的默认隔离级别是 **`Read Committed`**（每条 SQL 语句独立拍一次新快照），而将隔离级别升到 **`Repeatable Read`** 时，PostgreSQL 实现的其实是 **Snapshot Isolation（快照隔离）**——整个事务共享开头那一刻的快照，已经彻底消灭了不可重复读与经典幻读，但仍然存在一种极其隐蔽的并发 Bug —— **写偏斜（Write Skew）**：

- **经典事故场景（值班医生 / 账户总余额防透支）**：医院规定“急诊科任何时刻至少保留 1 名值班医生”，当前 Alice 和 Bob 同时在岗。两人几乎同时提交请假事务：
  1. 事务 A 查快照看到有 2 名医生在岗，满足 $\ge 2$，于是 `UPDATE` 把 **Alice** 设为休假；
  2. 事务 B 查同一时刻快照也看到有 2 名医生在岗，于是 `UPDATE` 把 **Bob** 设为休假；
  3. 两人改的是**两行不同的数据**，没有任何行锁冲突，双双成功提交！最终结果：**值班医生变成 0 人，业务不变量被彻底击穿！**
- **正确解法**：对涉及跨行不变量的强一致业务（金融扣款、库存超卖、排班约束），要么显式用 **`SELECT ... FOR UPDATE`** 串行化锁定关联行（或父级汇总行），要么将该事务隔离级别提升至 **`SERIALIZABLE`**（PostgreSQL 采用先进的 **SSI 可串行化快照隔离**，通过追踪读写依赖环检测写偏斜并自动回滚冲突一方，应用层捕获 `40001` 重试即可）。

### 3.3 `VACUUM`、表膨胀（Bloat）与 32 位事务 ID 回卷停机

MVCC 带来的最大债务是**垃圾回收**：被更新或删除的旧版本叫**死元组（Dead Tuples）**，它们依然占着磁盘页和索引条目，必须由后台 **`autovacuum`** 扫描标记为可复用空间。这里埋着两颗毁灭级生产地雷：
1. **长事务阻塞清理引发“表膨胀（Table Bloat）”**：只要数据库连接池里挂着一个 3 小时没提交的 **`idle in transaction`**（或者慢分析大查询），它的老快照就会像大坝一样死死卡住全局最老活跃事务水位线（`xmin horizon`）——`autovacuum` **不敢清理该水位线之后产生的任何死元组**！高写入表几小时就能膨胀 10 倍，全表扫描和索引体积暴涨拖垮整库。
2. **32 位 XID 事务回卷（Transaction ID Wraparound）**：PostgreSQL 事务 ID（XID）是 32 位无符号环形计数器（可用空间约 21 亿）。如果某张历史老表长期没做过 **`VACUUM FREEZE`**（把老行 `xmin` 标记为永久冻结可见），当全库事务号逼近 20 亿回卷边界时，**老数据在环形比较下会突然变成“来自未来而不可见”**！为防数据凭空消失，PostgreSQL 在临界前会**直接拒绝一切写入并强制停库保命**（必须定期监控 `age(datfrozenxid)` 并配置激进的 `autovacuum` 参数）。

---

## 4. 一根脊柱撑起三大能力：WAL（Write-Ahead Logging 预写日志）

PostgreSQL 所有的持久性、高可用与实时订阅，全部长在同一根脊柱——**WAL（预写日志）**之上：

1. **崩溃恢复与性能优化（Crash Recovery）**：直接把内存里散落在各处的脏数据页随机刷回磁盘既慢又怕断电写坏半页。PostgreSQL 严格遵守 **WAL 铁律**：**在任何数据页修改真正落盘之前，必须先把“怎么改的日志记录”顺序追加写入 WAL 文件并 `fsync` 刷盘**。顺序写极快，且一旦断电重启，内核只需从最近的 **Checkpoint（检查点）** 位置往后重放 WAL，即可分毫不差地恢复所有已提交事务，保证 ACID 持久性。
2. **物理流复制（Physical Streaming Replication）**：主库把生成的 WAL 字节流实时推送给从库，从库逐块重放——实现毫秒级延迟的主从高可用（HA）与只读扩展。
3. **逻辑复制与 CDC（Logical Replication & Change Data Capture）**：通过配置 `wal_level = logical`，数据库能把底层的二进制物理页修改反向解码成结构化的行级事件（`INSERT / UPDATE / DELETE` 含具体列值）并推送给订阅者——**这正是 Supabase Realtime、Debezium 与 Kafka CDC 的真正发动机！**
   - **生产级夺命大坑 —— 失联复制槽（Replication Slot）撑爆磁盘**：为了保证消费者断线重连不丢消息，主库用 **Replication Slot** 记住下游消费到了哪条 WAL LSN，并**强制保留该位置之后的所有历史 WAL 段永不删除**。一旦下游 Realtime 服务挂掉或测试环境删了消费者却忘了删 Slot，主库硬盘会在几天内被 WAL 日志彻底写满至 100% 导致整库宕机！生产上务必配置 **`max_slot_wal_keep_size`** 设为安全硬上限。

---

## 5. 解剖 Supabase 真实架构：PostgreSQL 生态的精密组合体

很多开发者误以为 Supabase 是“另一个自研数据库”或者“把数据库暴露给前端的不安全捷径”。掀开盖子看，Supabase 压根没有另造数据库，而是围绕**原生 PostgreSQL 内核**编排了一套极高杠杆的开源微服务矩阵：

| 组件 | 核心职责 | 隐藏底层机制 |
| :--- | :--- | :--- |
| **Kong** | 边缘 API 网关 | 统一入口路由、CORS、API Key 校验与限流 |
| **Supabase Auth（原 GoTrue）** | 身份认证服务 | 登录/OAuth 后签发带 `sub`（用户 ID）、`role`（`authenticated` / `anon`）、自定义 claims 的 **JWT** |
| **PostgREST** | 自动 REST API 引擎 | 启动时内省数据库 Schema（表/视图/RPC 函数），把 HTTP 查询 URL 直接编译成**单条高效原生 SQL**，零 ORM 额外开销 |
| **PostgreSQL RLS** | 数据库内核级行权限引擎 | 真正的权限防线——把每条权限策略直接编译进 SQL 查询执行计划 |
| **Realtime** | 实时 WebSocket 推送引擎 | 消费 PostgreSQL **WAL 逻辑复制槽**，结合当前用户 JWT 验权（遵守 RLS！）广播变更 |
| **Supavisor** | 分布式云原生连接池（Elixir） | 替代传统 PgBouncer，扛住 Serverless / Edge Function 动辄数万并发短连接 |

### 5.1 为什么前端直接带 `anon key` 调 Supabase 却不会裸奔？—— `JWT Claims + RLS` 执行链

当浏览器带着登录后的 JWT 发起 `supabase.from('notes').select('*')` 时，**PostgREST 在同一个数据库事务内做了三件极其精妙的事**：
```sql
BEGIN;
-- 1. 把当前数据库连接临时降权到普通受限数据库角色（绝非超级用户！）
SET LOCAL ROLE authenticated;
-- 2. 把已验签的 JWT Payload 注入本次事务的局部配置变量（is_local = true；三段式自定义参数直接用 SET LOCAL 时需加双引号）
SELECT set_config(
  'request.jwt.claims',
  '{"sub":"user-uuid-123","role":"authenticated","tenant_id":"org-42"}',
  true
);
-- 3. 执行用户查询；PostgreSQL 规划器自动把 RLS Policy 拼接到 WHERE 条件里！
SELECT * FROM public.notes;
COMMIT;
```
假设你在表上定义了 RLS 策略：`CREATE POLICY "own_rows" ON notes FOR SELECT USING ((SELECT auth.uid()) = user_id);`。PostgreSQL 查询重写器会在内核层强制将其改写为只扫描 `user_id = 'user-uuid-123'` 的行，真正落实数据库内核级 **JWT + RLS 权限隔离**——哪怕恶意用户手动改前端代码去掉了 `.eq('user_id', ...)` 过滤，数据库内核也绝不会吐出别人的任何一行数据！

### 5.2 RLS 生产级三大深坑（90% 开发者必中招）

1. **开了 RLS 却没写 Policy → 查出空数组 `[]` 却不报错！** PostgreSQL RLS 遵循“默认全部拒绝（Default Deny）”零信任哲学；很多新手开启 RLS 后前端突然一条数据也查不出来（但 HTTP 状态码依然是 200），以为是 SDK 坏了。
2. **把 `service_role` Key 放进前端环境变量 → 全库直接裸奔！** `anon` key 仅对应低权限 `anon` 角色，公开在前端是设计使然；但 `service_role` 角色拥有 **`BYPASSRLS`** 特权，专门给可信后端服务器用，一旦泄露到浏览器端，所有 RLS 策略瞬间形同虚设！
3. **RLS 性能雪崩（查询慢 100 倍的隐形真凶）**：
   - 错误写法：`USING (auth.uid() = user_id)` —— 当表有 100 万行时，规划器可能对**每一行都重复调用一次 `auth.uid()` 函数**且无法下推索引！
   - 正确写法：用标量子查询包裹 **`USING ((SELECT auth.uid()) = user_id)`**，触发 PostgreSQL 优化器的 **`initPlan` 缓存**（整条语句只算 1 次 JWT UID，直接走 `user_id` 上的 B+Tree 索引！），同时**务必为所有出现在 RLS 条件里的列（`user_id`、`tenant_id`）建立索引**，并避免在 RLS 策略里嵌套跨表复杂 `JOIN`（改用 `SECURITY DEFINER` 辅助函数或把 `tenant_id` 放进 JWT `app_metadata` Claims）。

### 5.3 连接池暗礁：为什么 Serverless 必须用 Transaction Pooling，又有哪些坑？

- **PostgreSQL 进程模型的硬约束**：与多线程数据库不同，PostgreSQL 是**每连接一个独立 OS 进程（Process-per-Connection）**。每个连接吃掉数 MB 内存外加活跃连接过多时的全局快照/锁争用，单机有效活跃连接上限通常只有几百个。而 Vercel / Cloudflare Workers 这类 Serverless 突发流量瞬间就能打出几千个并发连接，直连必报 `FATAL: sorry, too many clients already`。
- **Session Pooling vs Transaction Pooling（PgBouncer / Supavisor 6543 端口）**：
  - **Session 模式**：客户端连多久就霸占一条真实 PG 进程多久，根本扛不住海量闲置长连接；
  - **Transaction 模式**：仅在一条数据库事务 `BEGIN...COMMIT` 执行的几毫秒内分配一条真实 PG 连接，事务一提交立刻归还池子给别人复用——几万前端/Serverless 并发只需 50 条真实 PG 连接即可稳如泰山！
  - **致命陷阱（必须牢记）**：因为你的连续两条 SQL 很可能被分派到**两条不同的底层 PG 进程**上，一切**依赖会话生命周期的特性在 Transaction Pooling 下都极易失效或错乱**：包括**命名预处理语句（Named Prepared Statements——尽管新版 PgBouncer 1.21+ / Supavisor 已逐步加入协议层预处理语句跟踪，但驱动版本或池参数不匹配时仍频繁触发 `already exists` 冲突，使用 Prisma/pg 驱动时最稳妥的做法仍是加 `?pgbouncer=true` 或关闭 `prepare`！）**、跨事务的 `SET` 参数、临时表（`CREATE TEMP TABLE`）、`LISTEN / NOTIFY` 与会话级咨询锁（Session Advisory Locks）。

---

## 6. 跨阶段高杠杆联动：用 PostgreSQL + `pgvector` + RLS 打造生产级多租户 RAG

回到阶段 1 专题五（[现代 RAG 深层架构与幻觉控制](../01-ai-llm/05-modern-rag-retrieval-and-hallucination-control.md)）留下的生产难题：当企业上线多租户 RAG 系统（不同公司/不同部门员工只能检索自己有权看的私有文档）时，把文档同步到独立外部向量数据库（如 Pinecone/Milvus）最大的噩梦是**权限同步漂移**——业务库里刚撤回了某员工对机密合同的访问权限，向量库里还没同步删掉，AI 依然把合同内容搜出来答给了他！

而基于 **PostgreSQL 原生底座**，你可以在单次 ACID 事务里闭环解决全部问题：
1. **原生混合检索**：同一张 `chunks` 表里同时存原文、`tsvector`（全文词法索引，配合 GIN 索引做稀疏检索）和 `vector(1024)`（`pgvector` 的 **HNSW** 向量索引），在数据库里用一条 SQL CTE 直接完成 **稀疏 + 稠密 + RRF 融合**；
2. **内核级权限硬隔离**：表上直接挂 PostgreSQL **RLS Policy（`tenant_id` + 文档级 ACL）**，每次 RAG 检索自动带着用户的 JWT Claims 过滤，**从数据库内核层面保证绝不可能跨租户串漏哪怕一个分块**；
3. **过滤断图缓解**：配合 `pgvector 0.8+` 的 **Iterative Index Scan（迭代扫描）** 特性，当 RLS 过滤后命中比例极低时，引擎自动扩展 HNSW 搜索范围直至凑齐 Top-K，彻底化解阶段 1 提到的“HNSW 带复杂过滤条件结果为空”的经典痛点！

---

## 7. 真实工程卡壳现场诊断矩阵

| 线上诡异症状 | 大众常见误判 | 真正的数据库/Supabase 内核隐藏根因 | 排查与破局手段 |
| :--- | :--- | :--- | :--- |
| Supabase 前端查询返回 `200 OK` 和空数组 `[]`，明明后台表里有几万条数据 | “SDK 参数写错了或前端缓存没刷新” | 表开启了 **RLS（行级安全）** 但未定义对应 `SELECT` Policy，或 JWT 未正确随请求发送导致落入 `anon` 角色触发默认拒绝 | 检查表 RLS 策略与角色绑定，在 SQL Editor 用 `SET LOCAL ROLE authenticated` + `EXPLAIN` 模拟真实请求验证 |
| 接了 Supabase / Neon 连接池（6543 端口）后，ORM 随机报错 `prepared statement "s0" already exists` | “ORM 版本有 Bug” | 连接池运行在 **Transaction Pooling** 模式，两条语句落到不同后端进程导致命名预处理语句状态串味 | 在客户端/ORM 连接串关闭命名预处理语句（如 Prisma 加 `?pgbouncer=true`，`postgres.js` 设 `prepare: false`） |
| 某张高频更新的业务表只有 20 万行，磁盘却占了 40GB 且查询慢如蜗牛 | “索引建少了” | 长期挂起的 `idle in transaction` 阻塞了 **`autovacuum`** 清理 MVCC 死元组，引发严重**表膨胀（Bloat）** | 查 `pg_stat_activity` 查杀长事务并设 `idle_in_transaction_session_timeout`；对热点更新表调优 `fillfactor` 启用 **HOT**，用 `pg_repack` 在线瘦身 |
| 数据库主库业务量不大，磁盘占用却每天暴涨直到写满宕机 | “日志级别开太高” | 某个失效的 **Logical Replication Slot（逻辑复制槽）** 停止消费，死死锁住历史 **WAL 日志段**无法回收 | 查 `pg_replication_slots` 的 `active = false` 与 `pg_wal_lsn_diff` 积压量，清理废弃 Slot 并配置 `max_slot_wal_keep_size` |
| 给 Supabase 表加上 RLS 权限后，原本 5ms 的列表查询突然飙到 800ms | “RLS 性能天生很差，只能关掉” | Policy 中直接写 `auth.uid()` 未包 `(SELECT auth.uid())` 导致逐行重算，或 `user_id / tenant_id` 缺少索引 | 用 `EXPLAIN (ANALYZE, BUFFERS)` 检查 Filter 与 Seq Scan，套用 `(SELECT auth.uid())` 触发 `initPlan` 缓存并为权限过滤列建索引 |

---

## 8. 上下游逻辑链

- **前置基础**：[03-vps-netstack-and-reverse-proxy.md](../03-network-data/03-vps-netstack-and-reverse-proxy.md) (`net-03-vps-netstack-reverse-proxy`) —— 理解反向代理/边缘网关、Keep-Alive 连接池与背压限流如何保护后端数据库。
- **所属专题总图**：[专题二总导图](00-systems-compilers-index.md) (`sys-00-index`)
- **跨阶段回连（专题一 RAG 落地）**：[现代 RAG 深层架构、检索底层与幻觉控制](../01-ai-llm/05-modern-rag-retrieval-and-hallucination-control.md) (`ai-05-modern-rag`) —— 查看混合检索、RRF 与 HNSW 过滤断图如何与 PostgreSQL `pgvector` + RLS 形成生产级闭环。
- **跨阶段延伸（阶段 3 安全与认证链）**：[现代身份认证与授权信任链](../04-security-trust/03-identity-oauth-jwt-and-access-control.md) (`sec-03-auth-oauth-jwt-passkeys`)（深入 OAuth/OIDC/PKCE、JWT 签名陷阱、服务端与客户端元数据权限边界及 ReBAC 权限模型）及 [系统级漏洞机理与纵深防护](../04-security-trust/04-system-vulns-and-defense-mechanisms.md) (`sec-04-system-vulns-and-defense`)（用 RLS 根治 IDOR/BOLA 与多租户 RAG 串漏）。
- **跨阶段内核底座（阶段 4 OS 与 IO）**：[操作系统内核、虚拟内存与高性能 IO](01-os-virtual-memory-and-high-perf-io.md) (`sys-01-os-vm-and-high-perf-io`) —— 深入 PostgreSQL 多进程 `shared_buffers` 与 OS Page Cache 双缓冲、WAL `fsync` 脏页尾延迟抖动以及 HugePages 对大内存库 TLB 缺失的调优机理。
- **跨阶段宏观延伸（阶段 5 复式账本与共识）**：[现代货币创造与全球清算金融基础设施](../06-finance-markets/01-modern-money-and-global-clearing.md) (`soc-01-money-and-global-clearing`)（银行复式记账引擎与结算最终性对照）及 [分布式系统共识、拜占庭博弈与机制设计](../05-distributed-web3/01-distributed-consensus-and-mechanism-design.md) (`soc-02-consensus-and-mechanism-design`)（对比主从 WAL 异步复制与 Raft/Paxos 多副本状态机复制）。
