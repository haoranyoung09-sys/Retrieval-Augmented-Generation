---
id: web-01-compliant-crawling-rag-ingestion
title: 合规网络采集工程、增量调度与 RAG 语料清洗入库链
stage: 6
domain: web-data-anti-abuse
status: complete
difficulty: advanced
tags: [web-crawling, crawler-architecture, robots-txt, rfc-9309, sitemap, json-ld, url-frontier, politeness, token-bucket, etag, conditional-get, simhash, minhash, lsh, boilerplate-removal, rag-ingestion]
prerequisites: [web-00-index, net-01-tcp-udp-congestion-quic]
related: [web-02-bot-defense-attestation, ai-05-modern-rag, net-03-vps-netstack-reverse-proxy, sys-01-os-vm-and-high-perf-io]
summary: 跳过基础 requests 教程，深入搜索引擎与生产级 RAG 语料采集管道的核心底层工程：结构化数据源优先策略（API/RSS/Sitemap/JSON-LD）、RFC 9309 robots.txt 协议细则、URL Frontier 礼貌调度与防爬虫陷阱规范化、HTTP ETag/Last-Modified 304 增量同步、SimHash 与 MinHash+LSH 海量近重复网页去重算法，以及 DOM 样板去噪转语义 Markdown 接入本仓库 RAG 索引的完整闭环。
---

# 合规网络采集工程、增量调度与 RAG 语料清洗入库链

## 0. 知识边界：跳过的基础 vs 深挖的隐藏层

> **合规工程边界**：本文聚焦面向公开可访问文档、开源站点与授权数据源的合规采集架构与个人 RAG 知识库语料构建，配套零依赖可运行脚本模板 [polite_crawler_template.py](../../scripts/polite_crawler_template.py)。绝不涉及绕过登录鉴权、付费墙或反爬验证码。

| 网上随手可查的基础（本文跳过） | 大多数人不知道但决定爬虫稳定性与 RAG 语料质量的工程底层（本文深挖） |
| :--- | :--- |
| `requests.get()` 发请求、`BeautifulSoup` 写 CSS 选择器 | **数据获取金字塔**：为何专业工程师把硬解析 HTML 排在最后，优先挖掘 **Official API / RSS-Atom / Sitemap XML / JSON-LD / `llms.txt`**？ |
| “写个 `for` 循环把页面抓下来、加个 `time.sleep(1)`” | **搜索引擎级 URL Frontier 架构**：**URL 规范化防爬虫陷阱（Spider Trap）**、按域名隔离的**礼貌队列 + 令牌桶限速**、`429/503 Retry-After` 带抖动退避、以及 **RFC 9309 `robots.txt`** 精确匹配规则 |
| “每次定时任务把整个网站重新抓一遍” | **HTTP 条件缓存增量同步协议**：用 **`ETag` / `If-None-Match`** 与 **`Last-Modified` / `If-Modified-Since`** 触发 `304 Not Modified`，砍掉 90%+ 冗余带宽与重复解析开销 |
| “用 URL 或 MD5 去重、把网页文字全塞进向量库” | **海量近重复去重算法（SimHash / MinHash + LSH）与 DOM 样板去噪（Boilerplate Removal）**：为何网页时间戳/侧边栏变化会击穿 MD5，以及如何保留标题层级输出高纯度 RAG Markdown |

## 1. 知识导图与因果逻辑链

```mermaid
flowchart TB
    SRC["阶段 A：数据发现与合规准入<br/>优先级：官方 API / RSS-Atom / Sitemap / JSON-LD -> 静态 HTML<br/>强制校验 RFC 9309 robots.txt 与 Crawl-Delay 边界"] --> NORM["阶段 B：URL 规范化与 Frontier 调度<br/>剥离 utm 跟踪参数与锚点 / 拦截日历与分页死循环陷阱<br/>按 Host 独立队列：礼貌限速（令牌桶）vs 新鲜度优先级"]

    NORM --> FETCH["阶段 C：礼貌抓取与 HTTP 条件增量<br/>透明 User-Agent + 连接复用 + If-None-Match ETag<br/>304 跳过重解析 / 429-503 遵守 Retry-After 退避<br/>遇 401-403 或验证挑战立即合规中止"]

    FETCH --> CLEAN["阶段 D：DOM 样板去噪与结构化抽取<br/>剥离 nav/footer/script 噪声 -> 保留 H1-H3、表格与代码块<br/>提取 canonical URL、标题与发布时间元数据"]

    CLEAN --> DEDUP["阶段 E：海量近重复内容去重<br/>MD5 仅防完全一致 -> Shingling + SimHash（汉明距离）<br/>与 MinHash + LSH（Jaccard）识别模板微调重复页"]

    DEDUP --> RAG["阶段 F：RAG 友好落盘与增量索引<br/>写入标准 Frontmatter Markdown（默认待审阅 index: false）<br/>审核后执行 python rag.py index 接入本地混合检索"]
```

---

## 2. 数据获取金字塔与 RFC 9309 `robots.txt` 协议真相

### 2.1 为什么资深工程师绝不优先硬爬 HTML？

大众想到收集网页知识，第一反应总是“写个正则或 XPath 去抠 HTML 标签”，结果页面前端一改版脚本全挂，而且抓回来一堆导航条和广告垃圾。现代采集工程严格遵循**从高信噪比到低信噪比的四级数据源金字塔**：

1. **Level 1 — 官方公开 API / 开放数据归档（如 GitHub API、arXiv Bulk Data、Wikimedia Dumps、公开数据集）**：结构严格稳定、无 DOM 噪声、有清晰的速率配额与授权协议；
2. **Level 2 — 机器可读订阅与站内地图（RSS / Atom / `sitemap.xml` / 面向 AI 的 `llms.txt` 规范）**：`sitemap.xml` 直接列出站点全量规范 URL 及 `lastmod` 最后修改时间，彻底免去盲目递归翻页，直接支撑精准增量更新；
3. **Level 3 — 页面内嵌结构化元数据（JSON-LD `application/ld+json`、OpenGraph、Microdata）**：绝大多数新闻、文档、学术与技术博客为了做好搜索引擎 SEO，会在 `<head>` 里嵌入极其干净的 **Schema.org JSON-LD** 结构化对象（直接包含精准标题、作者、发布/更新时间、摘要甚至正文结构），比手写 CSS 选择器脆弱抠标签稳健十倍！
4. **Level 4 — 静态 HTML 正文抽取（兜底方案）**：仅当上述三层缺失时，再对公开静态 HTML 执行样板去噪与语义 Markdown 转换。

### 2.2 RFC 9309 `robots.txt` 标准里 90% 人踩过的细节

2022 年 IETF 正式将历史沿用近 30 年的 `robots.txt` 标准化为 **RFC 9309（Robots Exclusion Protocol）**，有四条极其关键的工程规则常被粗糙爬虫写错：
- **按“源（Origin = Scheme + Host + Port）”严格隔离**：`https://docs.example.com/robots.txt` 与 `https://example.com/robots.txt` 完全独立，不能混用；
- **最长路径前缀优先（Longest-Match Wins）**：当 `Allow` 和 `Disallow` 同时匹配某路径时，**前缀字符数更长的那条规则胜出**（等长时 `Allow` 优先），而非按文件里出现的先后顺序；
- **异常状态码语义铁律**：
  - `4xx`（除 `429` 外，如 `404 Not Found`）：视为站点未设置 `robots.txt` 限制（仍需保持礼貌低速）；
  - **`5xx` 服务端故障或 `429` 限流**：RFC 9309 规定必须按**临时全部禁止（Temporary Full Disallow）**处理并退避重试，绝不能趁对方服务器报错时猛烈抓取！
- **单文件上限与 `Crawl-Delay`**：标准只保证解析前 500 KiB；部分站点声明非标准但广泛通用的 `Crawl-Delay: N`，合规调度器应主动取 `max(自身默认礼貌间隔, Crawl-Delay)`。

---

## 3. 搜索引擎级调度心脏：URL Frontier、防爬虫陷阱与 HTTP 条件缓存

### 3.1 URL 规范化（Canonicalization）与“爬虫陷阱（Spider Traps）”

一旦你的采集器开始沿页面超链接自动发现新页面，如果直接拿原始 URL 字符串做去重，很快就会陷入无限死循环——工程界称为 **Spider Trap（爬虫陷阱）**：
- **典型陷阱形态**：① 无限翻页日历（`/calendar/2099/12/31`）；② 筛选排序参数排列组合爆炸（`?sort=price&color=red&page=1` vs `?color=red&sort=price&page=1`）；③ 跟踪参数与锚点污染（`?utm_source=twitter&ref=home#section-2`）；④ 相对路径拼接错误导致无限嵌套（`/docs/docs/docs/docs/...`）。
- **四步硬核防线**：
  1. **URL 严格规范化**：协议与域名转小写、移除默认端口（`:80`/`:443`）、剥离 `#fragment` 片段、过滤 `utm_*`/`fbclid`/`gclid`/`spm` 等跟踪参数、对其余查询参数按键名排序、优先采用页面 `<link rel="canonical">` 声明的权威地址；
  2. **路径深度与重复段硬上限**：限制最大抓取深度（`max_depth`）并拦截同一路径段重复出现超过 2 次的畸形 URL；
  3. **单域名最大配额与预算**：给每个域名设明确 `max_pages_per_host` 上限，防止一个失控站点吃光整个调度队列。

### 3.2 URL Frontier 的双目标解耦：礼貌性（Politeness）× 新鲜度（Freshness）

工业级爬虫（如 Mercator / Heritrix 架构）把待抓队列 **URL Frontier** 拆成前后两级：
- **前级优先级队列（Front Queues）**：按页面更新频率、权威度或任务重要性分桶（解决“先抓高价值与常更新页面”的新鲜度目标）；
- **后级按域名分桶队列（Back Queues）+ 最小堆定时调度器**：**确保同一域名下的所有 URL 严丝合缝落在同一条串行/限流管道中**！哪怕系统开了 200 个异步并发协程，每个域名依然独立受**令牌桶限速（Token Bucket）**约束——**高并发靠的是“跨几百个不同域名同时抓”，绝不是“对着同一台小服务器开 200 线程发洪水”**！
- **自适应背压（Adaptive Backpressure）**：一旦目标返回 `429 Too Many Requests` 或 `503 Service Unavailable`，优先解析标准 **`Retry-After`** 响应头（支持秒数或 HTTP 日期格式），若缺失则执行**带随机抖动（Full Jitter）的指数退避**并动态拉长该域名的后续抓取间隔；若遇到 `401`/`403` 或验证挑战页，立即中止该资源并记录状态，绝不重试冲撞。

### 3.3 HTTP 条件缓存增量同步（`ETag` / `Last-Modified` → `304 Not Modified`）

知识库需要长期保鲜，但定期全量重抓既浪费对方带宽又重复消耗自身分块算力。HTTP/1.1 原生内置了零成本的**条件请求增量同步协议**：
1. 首次成功抓到文档（`200 OK`）时，在本地缓存表里持久化该 URL 返回的 **`ETag`**（资源版本强/弱校验标识）与 **`Last-Modified`**（最后修改时间戳）；
2. 下次巡检同步时，在请求头自动附上 **`If-None-Match: <保存的 ETag>`** 与 **`If-Modified-Since: <保存的时间>`**；
3. 如果远端文档一字未改，服务器毫秒级返回空包体 **`304 Not Modified`**（带宽消耗趋近于 0！），本地管道直接跳过 HTML 解析、正文抽取与 RAG 重索引——这与本仓库 `rag_tool/storage.py` 的本地 SHA-256 增量索引首尾呼应，构成端到端低成本增量知识同步链！

---

## 4. 海量语料去重算法（SimHash / MinHash+LSH）与 DOM 正文清洗

### 4.1 为什么 MD5 去重在真实网页里彻底失灵？—— SimHash 与 MinHash + LSH

两篇实质内容 99% 相同的技术文档（例如镜像站、带不同推荐阅读侧边栏、或页脚带当前日期时间戳），只要正文外相差**一个字节**，SHA-256 / MD5 的雪崩效应就会给出两个风马牛不相及的哈希值——导致同一篇文档被重复切片塞进 RAG 索引十次，检索 Top-5 全被同一篇文章霸屏！

现代大规模语料清洗（Google 爬虫与大模型预训练数据集 FineWeb/Dolma 标配）依赖两大**局部敏感哈希（Locality-Sensitive Hashing, LSH）近重复检测算法**：

| 算法 | 核心数学思想 | 相似度度量 | 工程权衡与典型适用场景 |
| :--- | :--- | :--- | :--- |
| **Shingling + SimHash**（Charikar / Google 网页去重） | 先把文本切成 $k$-gram 词片（Shingles）并加权（如 TF-IDF），对每个词片算 64-bit 哈希；按位累加（该位为 1 加权重、为 0 减权重），最终把正数压成 1、负数压成 0，得到 **64-bit 指纹** | **汉明距离（Hamming Distance）**（通常 $\le 3$ bit 判定近重复） | **极度省内存（每篇文档仅 8 字节！）**；利用鸽巢原理把 64-bit 切成 4 段 16-bit 建倒排表，可在亿级库中 $O(1)$ 毫秒级查出汉明距离 $\le 3$ 的全部近重复文档；适合中等及长文档去重 |
| **MinHash + LSH**（Broder / 大模型预训练语料去重） | 用 $m$ 个独立哈希函数分别扫描文档 Shingle 集合，各自取最小值组成长度为 $m$ 的签名向量——数学定理保证：**两文档某位 MinHash 相等的概率严格等于它们的 Jaccard 相似度** | **Jaccard 相似度** $|A \cap B| / |A \cup B|$（如阈值 $\ge 0.8$） | 配合 LSH 分带（Banding，$b$ 个带 × 每带 $r$ 行），可精确控制召回阈值曲线 $1 - (1 - s^r)^b$；对局部粘贴、段落复用和短文档的精度高于 SimHash |

### 4.2 DOM 样板去噪（Boilerplate Removal）与高质量 RAG Markdown 转换

把原始 HTML 直接 `.get_text()` 剥成一整坨无换行纯文本，是毁掉 RAG 分块质量（回连阶段 1 `ai-05`）的最大元凶——因为**标题层级（`<h1>`–`<h3>`）、代码块边界（`<pre><code>`）与表格结构全部丢失了**！

高质量 RAG 语料抽取流水线坚持三步走：
1. **结构语义剪枝**：先定位 `<main>` / `<article>` 语义容器（若无则按节点“文本字符数 / HTML 标签与超链接密度”打分，即 Readability / Boilerpipe 核心思想），硬剔除 `<script>`、`<style>`、`<noscript>`、`<nav>`、`<footer>`、`<aside>`、`<form>` 与弹窗广告节点；
2. **语义保真 Markdown 还原**：将 `<h1>`–`<h4>` 严格还原为 `#`–`####` 标题树（供本仓库 `rag_tool/parser.py` 生成完整面包屑路径！），将 `<pre><code>` 还原为围栏代码块，将 `<ul>`/`<ol>` 与 `<blockquote>` 保留层次缩进，并把相对链接基于页面基址转成规范绝对引用；
3. **溯源元数据注入与人工闸门**：自动生成含 `source_url`、`fetched_at`、`etag`、`content_sha256` 的标准 YAML Frontmatter，并默认写入 `index: false`（草稿态）——经个人快速核验内容质量与版权合规后去掉 `index: false`，一条 `python rag.py index` 即可零摩擦融入本个人 RAG 知识网络！

---

## 5. 配套零依赖工程模板实战说明

本仓库已在 [scripts/polite_crawler_template.py](../../scripts/polite_crawler_template.py) 提供一套**纯 Python 3 标准库、零第三方依赖、全离线单测覆盖**的合规采集模板，可直接用于学习协议调度与将公开文档转化为本仓库 RAG 草稿：

```powershell
# 查看模板全部合规开关与参数
python scripts/polite_crawler_template.py --help

# 示例：礼貌采集单个公开技术文档页（自动核验 robots.txt、启用 ETag 缓存、导出待审阅 Markdown）
python scripts/polite_crawler_template.py https://example.org/docs/guide --out-dir ./scraped_drafts --min-delay 1.5
```

- **内置五大硬合规保障**：① 默认强制校验目标站 `robots.txt`（禁止路径自动跳过并记录）；② 强制带清晰可识别的 `User-Agent`；③ 单域名令牌桶限速（自动尊重 `Crawl-Delay`）；④ 本地 JSON 条件缓存支持 `ETag`/`Last-Modified` 命中 `304`；⑤ 遇到 `401`/`403` 或验证码/反爬挑战页特征时**立刻合规中止，绝不尝试任何绕过**。

---

## 6. 真实采集与语料工程卡壳现场诊断矩阵

| 线上/构建语料诡异现场 | 大众常见误判 | 真正的采集工程与 RAG 清洗隐藏根因 | 排查与破局手段 |
| :--- | :--- | :--- | :--- |
| 爬虫挂后台跑了一夜，抓回 5 万个页面，打开一看全是同一个站点换了排序参数或未来年份的空日历 | “网站内容太丰富了，把硬盘加满继续抓” | 掉进了未做 URL 规范化的 **Spider Trap（爬虫陷阱）**（参数排列组合与无限日历路径） | 落位查询参数白名单/排序、剥离 `utm_*` 与 fragment、优先读 `<link rel="canonical">`、设置 `max_depth` 与单域最大页数硬配额 |
| 把几千篇爬回来的技术博客塞进 RAG 后，每次提问返回 Top-5 全是内容几乎一样的转载文章 | “Embedding 向量模型坏了，把重复的都召回了” | 仅靠 URL 或 MD5 去重无法识别换了标题栏/时间戳的转载与镜像站 | 入库前增加 **SimHash（汉明距离 $\le 3$）或 MinHash+LSH** 近重复去重过滤器，只保留权威原始来源 |
| 每天定时全量同步外部文档站，既把对方带宽打报警（频繁 `429`），自己重建索引又慢如蜗牛 | “加大并发线程数、多换几个定时点去抓” | 未使用 **HTTP 条件请求（`ETag` / `Last-Modified`）** 与 **Sitemap `lastmod`** 做增量同步，且未按单域令牌桶限速 | 持久化每页 `ETag`/`Last-Modified` 发 `If-None-Match` 命中 `304`；对 `429` 严格遵守 `Retry-After` 并切为按域隔离的令牌桶限流 |
| 抓回来的 HTML 塞进 RAG 后，搜索“联系我们”或普通技术词时，检索结果夹杂大量导航栏和无关推荐链接 | “大模型总结能力差，把无关文字读进去了” | 直接全页提取纯文本，未做 **DOM 样板去噪（Boilerplate Removal）**，导航/页脚污染了每个分块的 BM25 词频与向量语义 | 抓取阶段优先提取 `<main>`/`<article>`、剥离 `<nav>`/`<footer>`/`<aside>`/`<script>` 并保真还原 Markdown 标题层级与代码块 |

---

## 7. 上下游逻辑链

- **所属专题总图**：[专题六总导图：现代 Web 数据采集工程、Bot 防护架构与合规 RAG 入库链](./00-web-data-index.md) (`web-00-index`)
- **同专题下游延伸**：[02-web-bot-defense-and-attestation-architecture.md](./02-web-bot-defense-and-attestation-architecture.md) (`web-02-bot-defense-attestation`) —— 当采集请求抵达现代 Web 边缘网关时，看懂防守端如何通过多层信号、TLS/HTTP2 指纹、CAPTCHA/PoW 阻尼与 Privacy Pass / Web Bot Auth 区分恶意自动化与合法合规客户端。
- **跨阶段闭环**：
  - **阶段 1（现代 RAG 检索与幻觉防线）**：[现代 RAG 深层架构、检索底层与幻觉控制](../01-ai-llm/05-modern-rag-retrieval-and-hallucination-control.md) (`ai-05-modern-rag`) —— 上游采集去噪、近重复清洗与标题树保留直接决定下游分块与召回精度；
  - **阶段 2（网络协议与反代网关）**：[传输层深水区与 QUIC](../02-network-infra/01-tcp-udp-congestion-and-quic.md) (`net-01-tcp-udp-congestion-quic`)、[VPS 网络栈与反向代理](../02-network-infra/03-vps-netstack-and-reverse-proxy.md) (`net-03-vps-netstack-reverse-proxy`)；
  - **阶段 4（高并发 IO 底座）**：[操作系统内核、虚拟内存与高性能 IO](../04-systems-hardware/01-os-virtual-memory-and-high-perf-io.md) (`sys-01-os-vm-and-high-perf-io`) —— `epoll` 异步事件循环如何在单进程内支撑跨数百域名的礼貌高并发抓取。
