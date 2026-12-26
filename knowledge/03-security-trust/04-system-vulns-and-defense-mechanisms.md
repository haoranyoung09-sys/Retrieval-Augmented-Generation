---
id: sec-04-system-vulns-and-defense
title: 攻防视角下的系统级漏洞机理与纵深防护（注入、云 SSRF、浏览器边界与供应链）
stage: 3
domain: security-trust
status: complete
difficulty: advanced
tags: [injection, prompt-injection, indirect-prompt-injection, ssrf, imds, imdsv2, idor, bola, sop, cors, csrf, samesite, xss, csp, supply-chain, sbom, slsa, sigstore, audit-logging]
prerequisites: [sec-01-trust-boundary-zero-trust, sec-03-auth-oauth-jwt-passkeys]
related: [sec-00-index, ai-02-multilayer-geometry, ai-05-modern-rag, net-03-vps-netstack-reverse-proxy, net-04-postgres-supabase-internals, sys-02-containers-virtualization-and-ebpf, soc-03-tech-standards-and-chip-supply-chain]
summary: 从系统防御与第一性原理统一剖析现代软件与 AI 应用的五大高危机理：代码与数据通道混淆本质（涵盖 SQL/OS 命令/SSTI 模板注入及 AI 时代的 Indirect Prompt Injection 间接提示词注入）、云原生 SSRF 与 IMDSv2/解析后连接层防线、IDOR/BOLA 对象级越权根治、浏览器 SOP/CORS/CSRF/SameSite/XSS-CSP 真实边界，以及软件供应链安全（依赖混淆、SBOM、SLSA/Sigstore 签名校验）与防篡改审计日志体系。
---

# 攻防视角下的系统级漏洞机理与纵深防护（注入、云 SSRF、浏览器边界与供应链）

## 0. 知识边界：跳过的基础 vs 深挖的隐藏层

> **防御原则声明**：本文从架构原理与纵深防御视角拆解高危漏洞的结构性根因及工程级根治方案，不提供任何可武器化利用载荷或入侵脚本。

| 网上随手可查的基础（本文跳过） | 大多数人不知道但决定系统是否被一键打穿的底层机理（本文深挖） |
| :--- | :--- |
| 零散背诵 OWASP Top 10 名词与黑名单正则过滤 | **统一第一性原理**：为什么 SQL 注入、OS 命令注入、模板注入（SSTI）与 AI 时代的 **Indirect Prompt Injection（间接提示词注入）**全都是同一个结构性缺陷——**控制通道与数据通道未隔离**？ |
| “在后端校验一下 URL 是不是 http 开头” | **云原生 SSRF 与 IMDSv2**：为何 URL 黑名单必被 **DNS 重绑定（TOCTOU）**与重定向绕过？为何 **IMDSv2（PUT 令牌 + IP TTL=1）** + 解析后 Socket 连接层校验才是根治方案？ |
| “接口加了登录校验、主键换成了 UUID 就安全了” | **IDOR / BOLA（对象级授权失效）**为何常年霸榜 API 漏洞头名？为何 UUID 不是授权防线，必须把归属校验下沉至数据查询层/数据库 **RLS**？ |
| “CORS 是用来防跨域攻击的、SameSite 彻底消灭了 CSRF” | **浏览器安全模型真实边界**：**SOP** 拦的是跨源读取而非跨源发送；**CORS 错配**如何敞开登录态数据；**SameSite=Lax** 在顶层 GET 与同站子域的盲区；**Strict CSP（`nonce` + `strict-dynamic`）**为何淘汰白名单 |
| “自己写的业务代码零漏洞就稳了” | **软件供应链与取证防线**：**依赖混淆、传递依赖与 CI 构建投毒**如何绕过代码审查；**SBOM + SLSA + Sigstore 签名校验**与 **WORM 防篡改哈希链审计日志**如何兜底 |

## 1. 知识导图与因果逻辑链

```mermaid
flowchart TB
    ROOT["系统级高危漏洞的五大结构性根因"] --> R1["根因 1：控制通道与数据通道混淆<br/>SQL 注入 / 命令注入 / SSTI 模板注入<br/>AI 时代：RAG 残差流混流引发 Indirect Prompt Injection"]
    ROOT --> R2["根因 2：服务端内网视角被借用<br/>SSRF 突破公网边界 -> 触达 169.254.169.254 云元数据<br/>DNS 重绑定 TOCTOU 与 302 跳转绕过黑名单"]
    ROOT --> R3["根因 3：登录认证代替对象归属授权<br/>IDOR / BOLA 对象级越权<br/>仅换 UUID 不等于鉴权"]
    ROOT --> R4["根因 4：误解浏览器跨源与执行边界<br/>SOP 控读不控发 / CORS 错配放权 / SameSite 盲区<br/>XSS 击穿同源边界 -> 需 Strict CSP 与 HttpOnly"]
    ROOT --> R5["根因 5：构建供应链与审计信任漂移<br/>依赖混淆 / 传递依赖与 CI 投毒 / 本地日志被抹除"]

    R1 --> D1["防线 1：通道硬隔离与确定性约束<br/>参数化查询 / execve 数组 / 静态模板绑定<br/>AI：最小权限工具 + 控制/数据流分离 + HITL 人工审批"]
    R2 --> D2["防线 2：IMDSv2（PUT 令牌 + Hop Limit 1）<br/>+ 解析后目标 IP 拦截 + 禁用盲目重定向 + 出口隔离"]
    R3 --> D3["防线 3：数据层强制主体与租户谓词<br/>PostgreSQL RLS / ReBAC + 双账号越权回归测试"]
    R4 --> D4["防线 4：精确 Origin 白名单 + CSRF Token + Fetch Metadata<br/>+ 上下文转义 + HttpOnly Cookie + Nonce Strict CSP"]
    R5 --> D5["防线 5：锁文件哈希与 SHA 钉死 + SBOM + SLSA/Sigstore 验签<br/>+ 单向外发 WORM 哈希链防篡改审计（前置脱敏）"]
```

---

## 2. 第一性原理统一视角：一切注入的本质都是“控制平面与数据平面未隔离”

很多人把 SQL 注入、命令注入、模板注入和 AI 提示词注入当成四类毫无关系的新旧漏洞，逐个背诵过滤关键词清单——结果永远防不胜防。掀开表象，它们共享同一个极其简洁的底层结构：**下游解释器把“来自外部不可信通道的数据”，误当成了“具有控制权的可执行指令”**。

| 注入家族 | 解释器类型 | 通道混淆根因 | 为什么黑名单过滤必然失败 | 架构级硬隔离根治方案 |
| :--- | :--- | :--- | :--- | :--- |
| **SQL 注入** | 数据库 SQL 解析器 | 把用户输入直接字符串拼接到 SQL 文本里，改写了语法树（AST） | 编码变形、注释符、函数别名与方言差异无穷无尽 | **参数化查询（Parameterized Queries）**：协议层先编译固定 AST，再以纯字面量槽位绑定参数；动态表名/排序列仅走严格静态白名单映射 |
| **OS 命令注入** | `/bin/sh` 等 Shell 解释器 | 通过 `shell=True` 或拼接命令串调用系统工具，Shell 解析了分隔/替换元字符 | Shell 转义规则因平台与环境变量极度复杂脆弱 | **彻底消灭 Shell 解释层**：优先调用语言原生 API；确需外部进程时用 **`execve` 参数数组直调**（如 Python `subprocess.run(["tool", "--", arg], shell=False)`），用 `--` 终结标志位防选项注入 |
| **服务端模板注入（SSTI）** | 模板引擎（Jinja2 / Freemarker 等） | 把用户输入的字符串直接拼进模板源码本身而非上下文变量 | 模板沙箱逃逸与语言反射链层出不穷 | **静态受控模板 + 纯数据上下文绑定**；绝不把不可信输入送入动态模板编译器，低风险场景采用 Logic-less 模板 |
| **AI 间接提示词注入（Indirect Prompt Injection）** | 大语言模型（Transformer） | **System Prompt 指令与 RAG 检索的外部不可信文档拼入同一 Token 序列与残差流** | 软提示“请忽略文档里的指令”只是概率偏好，无数学隔离保障 | **把安全边界拉回确定性代码层**：最小权限工具隔离 + 敏感操作人类审批（HITL）+ 控制/数据流分离（Dual-LLM/能力约束）+ 出口 DLP/域名白名单 |

### 2.1 AI / LLM 时代的全新结构性难题：Indirect Prompt Injection（间接提示词注入）

这是本仓库连接阶段 1（[残差流表示几何](../01-ai-llm/02-multilayer-matrices-and-representation-geometry.md) 与 [现代 RAG 架构](../01-ai-llm/05-modern-rag-retrieval-and-hallucination-control.md)）与阶段 3 的核心跨层议题：

- **为什么经典软件可以靠参数化彻底消灭 SQL 注入，而大模型至今无法靠“换一句更好的 System Prompt”彻底消灭提示词注入？**
  - 在数据库协议里，SQL 指令 AST 与绑定参数分属两个正交物理字段；而在现代 Transformer 里，**系统指令（System Prompt）、用户提问、以及 RAG 检索回来的外部网页/邮件/PDF 文本，最终全部被编码进同一条一维 Token 序列，混合进入同一条残差流（Residual Stream），受完全相同的自注意力矩阵全局读写**！
  - 架构底层天生缺少类似 CPU 内存保护位（NX Bit）的**硬件级控制/数据分离边界**。虽然学术界在推进指令层级对齐（Instruction Hierarchy），但它本质仍是统计概率约束而非确定性硬边界。

- **为什么 RAG + Tool-Use Agent 构成最高危的“混淆代理人（Agentic Confused Deputy）”？**
  - 当一个企业 AI 助手既能读取外部不可信内容（收件箱、外部网页爬虫、第三方工单或共享文档库），又被授予了高权限工具（查内部机密库、发外部邮件、写数据库、调用内部 Webhook，或者前端会自动渲染模型输出的 Markdown 外部图片链接），一旦外部文档中潜藏了伪装成系统要求的恶意文本指令，模型就可能被劫持去调用工具读取机密并静默外泄。

- **生产级 RAG / Agent 防护四道确定性铁律**：
  1. **工具最小权限与读写解耦**：负责摘要和外部检索的 Agent 严禁挂载高危写操作或外发通信工具；任何涉及资金、发信、改权限、删数据的工具调用，必须在代码层强制触发 **Human-in-the-Loop（人类确认弹窗，清晰展示最终结构化参数）**；
  2. **控制流与数据流显式分离（Dual-LLM / 能力安全架构，如 CaMeL 思路）**：由只看用户受信任指令的**特权规划模型**预先生成受限执行计划骨架，由**无工具权限的隔离数据处理模型**从不可信外部文本中提取纯结构化字段（严格校验 Schema 类型），绝不允许不可信检索文本动态决定接下来调用哪个工具或拼出任意目标 URL；
  3. **渲染层与网络出口拦截**：对话前端默认禁止自动加载来自任意外部域名的 Markdown 图片/外链（防止把敏感数据编进图片 URL 查询串自动发起外泄请求），并对 Agent 工具出站实施域名白名单与内容 DLP 敏感信息扫描；
  4. **检索源前置硬隔离**：依托阶段 2 的 **PostgreSQL `pgvector` + RLS** 与本专题 `sec-03` 的 **ReBAC**，在进入大模型上下文之前就按当前用户身份过滤掉所有无权访问的文档块，杜绝跨租户数据进入上下文。

---

## 3. 云原生两大头号 API / 内网隐患：SSRF（与 IMDSv2）及 IDOR / BOLA

### 3.1 SSRF（服务端请求伪造）与云元数据 IMDSv2 防线

凡是服务端需要替用户向外部发起 HTTP/TCP 请求的功能——如 **Webhook 回调、链接卡片预览、头像/图片抓取、HTML 转 PDF 渲染、或 RAG 网页采集器**——都在公网与内网之间撕开了一道极其敏感的信任边界。

- **攻击面本质**：公网用户无法直接访问你的 VPC 私网管理面板、内网 Redis/Elasticsearch 或云厂商每台云服务器都暴露的链路本地元数据服务 **IMDS（`169.254.169.254`）**；但如果后端直接把用户传来的 URL 交给 HTTP 客户端去请求，**请求就以云服务器的内网身份发出**！在老旧的云元数据 **IMDSv1** 下，一次无额外鉴权的普通 `GET` 请求即可直接读出该主机绑定的临时云 IAM 角色凭证，瞬间演变为整座云账号失陷。

- **为什么应用层简单黑名单（如校验 URL 不含 `127.0.0.1` 或先查一次 DNS 再发请求）必然被绕过？**
  1. **DNS 重绑定（DNS Rebinding，典型 TOCTOU 竞态）**：应用层校验阶段做第一次 DNS 查询，恶意权威 DNS 返回一个 TTL=0 的合法公网 IP 骗过检查；几毫秒后 HTTP 客户端真正建立连接时再次解析同一域名，恶意 DNS 改返回一个内网 IP（如 `169.254.169.254` 或 `127.0.0.1`），防线瞬间失效！
  2. **HTTP 重定向跳转**：首次请求的 URL 是合法公网地址，目标服务器返回 `302 Found` 并把 `Location` 指向内网或元数据地址，若 HTTP 客户端默认自动跟随重定向就会直冲内网；
  3. **多态 IP 与协议解析差异**：IPv6 映射地址（如 `::ffff:127.0.0.1`）、非标准进制表示以及 URL 解析库之间的语义偏差。

- **云原生 SSRF 纵深根治三件套**：
  1. **云端强制启用 IMDSv2 并禁用 IMDSv1**：IMDSv2 强制要求先通过 **`PUT`** 请求并附带特定自定义请求头（`X-aws-ec2-metadata-token-ttl-seconds`）换取短期会话 Token，再携带该 Token 读取元数据（直接废掉所有仅支持 GET 或无法注入自定义头的 SSRF/反代转发）；更精妙的是，云平台默认将 IMDSv2 响应包的 **IP Hop Limit（TTL 跳数）设为 1**——数据包只要试图经过宿主机内的 Docker 容器网桥或反向代理转发，TTL 减至 0 立刻被内核丢弃！
  2. **解析后连接层统一拦截（Resolved-IP Enforcement）**：不要在业务代码里自己用正则校验 URL 字符串！应当在自定义网络传输层（Custom Dialer / 专用出站安全代理）里**自行完成 DNS 解析 → 严格检查解析出的真实 IPv4/IPv6 是否属于回环/未指定/私网/链路本地/IPv4 映射/多播保留 CIDR**（`0.0.0.0/8`、`127.0.0.0/8`、`10.0.0.0/8`、`172.16.0.0/12`、`192.168.0.0/16`、`169.254.0.0/16`、`100.64.0.0/10`、`::`、`::1`、`::ffff:0:0/96`、`fc00::/7`、`fe80::/10`）→ **直接拨号连接该已验证 IP（彻底消灭 DNS 重绑定 TOCTOU！）**，同时禁用自动重定向（或对每一跳重定向重新执行同等校验）并严格限定仅允许 `http/https` 协议及 80/443 端口；
  3. **网络层出口隔离（Egress Isolation）**：将网页抓取、Webhook 发送与 PDF 渲染拆到完全无内网路由权限的独立隔离 VPC/子网中运行。

### 3.2 IDOR / BOLA（对象级授权失效）：常年霸榜 OWASP API Top 1 的结构性漏洞

**IDOR（不安全直接对象引用）** 在现代 API 安全语境中更精准地称为 **BOLA（Broken Object Level Authorization，对象级授权失效）**。

- **为什么明明挂了登录校验中间件依然高频中招？**
  - 登录中间件只完成了 **AuthN（确认请求者是合法用户 Alice）**，最多做了粗粒度角色校验（确认是普通会员）；但当业务接口收到 `GET /api/v1/orders/{order_id}` 时，如果 SQL 直接写成 `SELECT * FROM orders WHERE id = $1`，而没有同时校验“该 `order_id` 的归属权是否属于当前会话的 `Alice` / `tenant_id`”，任何登录用户都能横向读写其他用户或租户的全部对象！
- **致命误区：“把自增主键 `1001` 换成随机 `UUIDv4` 就修好了 IDOR”**
  - **大错特错！** UUID 仅仅提高了盲猜枚举的难度（Security through Obscurity），却根本不是授权控制！在真实系统里，对象 UUID 会不可避免地出现在分享链接、活动日志、团队列表、邮件通知、Webhook 或浏览器历史中——只要攻击者通过任意途径获知一个 UUID，缺乏对象级授权校验的接口依然会拱手交出全部敏感数据。
- **结构性根治方案**：
  - **数据访问层强制上下文绑定**：严禁裸写按单主键查询的业务方法；所有 Repository 查询签名强制要求传入经认证的 `principal / tenant_id` 上下文，或在数据库内核直接落位阶段 2 的 **PostgreSQL RLS（行级安全）** 与 `sec-03` 的 **ReBAC** 关系校验，让漏写 `WHERE owner_id = ...` 在架构上成为不可能；
  - **自动化双账号回归测试**：在 CI 集成测试中为每个核心 CRUD 接口固化用例——用账号 B 的合法 Token 读写账号 A 的资源 ID，断言必须返回 `403 / 404`（避免信息泄露是否存在时统一返 `404`）。

---

## 4. 浏览器安全模型真实边界：SOP、CORS、CSRF、SameSite Cookie 与 XSS / CSP

90% 的全栈工程师对浏览器安全机制存在根深蒂固的混淆（例如以为“配 CORS 是为了拦住非法跨域请求”或“开了 `SameSite` 就绝对没有 CSRF”）。下面一张表彻底划清五者的真实分工与边界：

| 浏览器机制 | 到底保护什么？ | 大众最致命的认知误区 | 真实边界与工程正确姿势 |
| :--- | :--- | :--- | :--- |
| **SOP（同源策略）** | 防止恶意网站 A 通过浏览器脚本**读取**你在网站 B 的敏感响应与 DOM（同源 = `Scheme + Host + Port` 全同） | “浏览器会阻止跨源发出请求” | **SOP 拦的是跨源读取（Read），绝不拦跨源表单/图片/简单请求发送（Write）！** 这正是 CSRF 得以存在的根源 |
| **CORS（跨源资源共享）** | 允许网站 B 通过 HTTP 响应头**有条件放松 SOP**，向受信任的指定前端 Origin 开放跨源读取权限 | “CORS 是一种防止恶意调用 API 的服务端防火墙” | CORS 仅由浏览器强制执行（对 `curl`/脚本无效），且配置错误会**直接摧毁 SOP**！严禁 `Access-Control-Allow-Credentials: true` 搭配反射任意 `Origin` 或松散正则 |
| **CSRF（跨站请求伪造）与 `SameSite`** | 防止恶意站点诱导已登录用户的浏览器**自动携带 Cookie** 向目标站点发出非预期状态变更请求 | “现代浏览器默认 `SameSite=Lax` 已经彻底消灭了 CSRF” | **`SameSite=Lax` 仍放行顶层导航 `GET`**（绝不可用 GET 做写操作！）且**同站（eTLD+1 相同，含不安全子域 `sub.example.com`）之间仍视为同站**！需叠加 **CSRF Token + `Origin`/`Sec-Fetch-Site` 校验** |
| **XSS（跨站脚本）** | 防止不可信数据在受害者浏览器中被当成同源 JS 执行 | “后端有 CSRF Token 和 HttpOnly 就不用怕 XSS” | 一旦出现 XSS，脚本直接运行在**同源上下文内**，可直接替用户发任意带凭证请求、读取页面敏感数据并改写界面；必须靠**上下文自动转义 + 净化**根治 |
| **CSP（内容安全策略）** | XSS 的纵深防线：限制页面允许执行哪些脚本与连接哪些外部域名 | “写上 `script-src 'self' 'unsafe-inline' https://cdn.xxx.com` 就很安全” | `'unsafe-inline'` 等同于自废武功，过宽的 CDN/JSONP 白名单极易被绕过；现代标准是 **Strict CSP（每请求随机 `nonce` + `'strict-dynamic'` + `object-src 'none'` + `base-uri 'none'`）** + **Trusted Types** |

### 4.1 深度拆解最易踩雷的三处真实边界

1. **CORS 凭证泄露反模式**：如果后端为了让本地和多个预览域名都能跨域带 Cookie 调接口，偷懒写成了“把请求头里的 `Origin` 原样回填进 `Access-Control-Allow-Origin` 并同时设置 `Access-Control-Allow-Credentials: true`”，这等价于向互联网上**任意恶意网页**敞开了受害者登录后的全部私密数据读取权！另外，浏览器只在遇到非简单请求（如 `Content-Type: application/json` 或自定义头）时才发 `OPTIONS` 预检请求，切忌把 `OPTIONS` 预检当成万能防线。
2. **Same-Site（同站）≠ Same-Origin（同源）的隐蔽缝隙**：`https://a.example.com` 与 `https://b.example.com` 属于**不同源（Cross-Origin，受 SOP 隔离）**，但在 Cookie `SameSite` 规则下却属于**同站（Same-Site，即便现代浏览器已推行 Schemeful Same-Site 将 `http` 与 `https` 视为跨站，但同协议下注册域 eTLD+1 都是 `example.com` 的子域依然同站）**！如果公司把用户上传的静态站点、旧营销活动页或被接管的遗弃 DNS 子域放在同一主域下，它会照常向主站 API 携带 `SameSite=Strict/Lax` Cookie！因此高敏应用除 `SameSite=Lax/Strict` 外，仍应把用户不受控内容隔离到完全独立的公共后缀域名（如 `googleusercontent.com` / `githubusercontent.com` 模式），并在服务端结合 **`Sec-Fetch-Site` Fetch Metadata 请求头**（直接识别 `same-origin` vs `same-site` vs `cross-site`）与不可预测 CSRF Token 做双重校验。
3. **XSS 现代纵深三层防线**：第一层靠现代框架默认文本绑定与上下文感知编码（并严格校验用户提供的 `<a href>` 链接协议仅允许 `http:`/`https:`/`mailto:`，拦截 `javascript:` 伪协议）；第二层把核心会话放进 **`HttpOnly; Secure; SameSite`** Cookie 阻断 JS 直接窃取长期凭证；第三层部署基于随机 **`nonce`** 的 **Strict CSP** 与浏览器原生 **Trusted Types** 策略，把潜在 DOM 注入点关进铁笼。

---

## 5. 软件供应链安全与不可篡改审计（Supply Chain & Tamper-Evident Logging）

### 5.1 供应链三大隐蔽突破口

哪怕你的团队严格践行了上述全部安全编码规范，自身业务代码一行漏洞都没有，现代软件依然有超过 **80% 的代码来自第三方开源依赖、基础镜像与 CI/CD 插件**——这催生了近年来破坏力最恐怖的攻击维度：**软件供应链安全（Software Supply Chain Security）**，其隐蔽突破口主要集中在三处：

1. **依赖混淆（Dependency Confusion）**：企业内部开发了私有包（如 `acme-auth-core`），但未在公有 npm / PyPI 仓库占位注册；如果包管理器配置不当同时检索公有源与私有源，公有源上突然出现的同名高版本号（如 `99.0.0`）恶意包就会被构建机自动拉取执行；
2. **仿冒拼写（Typosquatting）与传递依赖接管**：开发者手误少敲一个字母，或某个深藏在依赖树第 6 层的维护者账号因未开启 FIDO2 强认证遭接管，恶意版本借由安装期生命周期钩子（如 npm `postinstall`）或运行时后门直接窃取开发者本机与 CI 环境变量中的云密钥；
3. **CI/CD 管道与可变标签投毒**：工作流里写着 `uses: some-org/action@v2` 或 `FROM base:latest`——Git Tag 与 Docker Tag 都是**可随时被静默覆写指向新提交的可变指针**！只要上游仓库被攻破，攻击者无需改动你的任何一行源码，就能在构建打包阶段静默注入后门（如经典的构建期编译植入与开源基础压缩库维护者长期潜伏植入事件）。

### 5.2 供应链纵深防线：Pinning、SBOM、SLSA 与 Sigstore

| 防护环节 | 核心工程措施 | 解决的安全断层 |
| :--- | :--- | :--- |
| **依赖与构建输入锁定** | 强制提交并校验包含精确加密哈希的锁文件（`package-lock.json` / `uv.lock` / `go.sum`）；CI 安装命令用不可变锁定模式并按需关闭非必要安装脚本；私有包走**专属 Scope 命名空间 + 内部受控制品代理源**；GitHub Actions 锁定 **40 位完整 Commit SHA**，容器基础镜像锁定 **`@sha256:...` 摘要** | 阻断依赖混淆、静默版本篡改与可变 Tag 投毒 |
| **SBOM（软件物料清单）** | 每次构建自动产出标准格式 **SBOM（SPDX / CycloneDX）** 随制品归档，接入持续 CVE 漏洞订阅监控 | 当深层传递依赖突发高危漏洞（如 Log4Shell 级事件）时，分钟级精准定位全公司受影响服务清单，不再盲查 |
| **SLSA 与制品签名（Sigstore / Cosign）** | 遵循 **SLSA（Supply-chain Levels for Software Artifacts）** 在隔离、临时、可复现的受管 CI 环境中构建产物并产出不可伪造溯源证明（Provenance）；采用 **Sigstore / Cosign** 基于 CI 的短期 **OIDC 身份**无密钥签发制品签名，并写入公开只追加透明日志 **Rekor**；生产集群准入控制器（Admission Controller）对未通过签名校验的镜像一律拒绝调度 | 确保生产环境跑的每一个字节，都可密码学溯源到经代码评审的合法 Git Commit 与受控 CI 流水线 |

### 5.3 防篡改审计日志（Tamper-Evident Audit Logging）与防泄密脱敏

安全防御的最后一块拼图是**可信的事后取证与实时异常检测**：
- **为什么本地磁盘 `/var/log` 根本不可信？** 一旦主机或容器失陷，拥有高权限的入侵者第一件事就是清空或改写本地审计日志以抹除行踪；
- **单向实时外发 + WORM 不可变存储**：将所有安全关键事件（认证成败、权限/角色变更、密钥轮换、RLS/鉴权拒绝、管理后台操作、CI 发布）通过独立低权限通道**实时单向流式传输到物理/账号隔离的日志存储**，并开启 **WORM（Write-Once-Read-Many，如 S3 Object Lock 合规模式）**——在合规保留期内，连云账号根管理员都无法提前删除或覆写历史日志！
- **密码学防篡改链（Hash Chaining / Merkle Root）**：每条审计记录计算包含前一条记录摘要的哈希 $H_i = \text{SHA256}(H_{i-1} \parallel \text{Event}_i)$，并定期将批次摘要签名锚定到外部独立存储；事后一旦有任何一条历史记录被删改，整条链条校验即刻断裂报警；
- **日志管道前置脱敏铁律**：永远在日志序列化边界自动剥离或掩码 `Authorization` 头、`Cookie`、`Set-Cookie`、API Key、密码与敏感 PII 字段——真实生产事故中，**“把 JWT/数据库密码打进集中日志系统导致全员研发可见”**本身就是最高发的二次凭证泄露源！

---

## 6. 真实工程卡壳现场诊断矩阵

| 线上/安全评审典型现场 | 大众常见误判 | 真正的系统级漏洞与防护隐藏根因 | 排查与破局手段 |
| :--- | :--- | :--- | :--- |
| 给企业 RAG Agent 接了外部网页摘要 + 自动发邮件工具，测试时发现某外部网页里的隐藏指令居然指挥 Agent 把内部会话总结发到了外部邮箱 | “换更聪明的大模型并在 System Prompt 里多加几句‘绝对不要听网页的话’” | **Indirect Prompt Injection（间接提示词注入）**：Transformer 在残差流里没有指令与数据的硬件隔离，纯靠自然语言提示永远是概率性软约束 | 工具执行最小权限解耦；所有外发/写操作在代码层强制 **Human-in-the-Loop 确认**；采用控制/数据流分离架构并禁止前端自动加载模型输出的不可信外链图片 |
| 后端做了个“输入链接生成网页预览图”接口，已经用正则禁止了 `localhost` 和 `127.0.0.1`，安全评估依然报高危 SSRF | “把正则黑名单再补上 `10.` 和 `169.254.` 就万事大吉了” | 正则和提前一次 DNS 校验防不住 **DNS Rebinding（TOCTOU）**、**HTTP 302 跳转内网**及 IPv6 映射地址，且云主机仍开着无令牌校验的 IMDSv1 | 云端强制切换 **IMDSv2（Hop Limit=1）**；在 HTTP 传输 Dialer 层**解析后校验目标 IP 阻断全部私网/保留 CIDR 并直连已验 IP**，禁止盲目跟随重定向 |
| 前端 React 报跨域错，后端顺手把 CORS 配成了反射任意 `Origin` + `Allow-Credentials: true`；另有一个“注销账号”接口用了 GET 请求 | “跨域报错消失了，而且浏览器有 `SameSite=Lax` 保底很安全” | 反射 `Origin` + `Credentials: true` 彻底洞穿 **SOP**；而 **`SameSite=Lax` 会放行顶层导航 GET 请求**，导致该注销接口直接暴露于 CSRF | CORS 改为**精确静态 Origin 白名单**；所有状态变更严禁走 GET，并叠加 **CSRF Token + `Origin`/`Sec-Fetch-Site`** 校验 |
| 业务代码经严格人工审查无任何漏洞，但生产构建后突然出现异常外联外泄环境变量中的云密钥 | “服务器肯定被人爆破了 SSH 密码” | **软件供应链投毒**：未锁哈希的传递依赖、依赖混淆或使用了可变标签（如 `@v2`）的第三方 CI Action 在构建期植入恶意代码 | 锁定锁文件哈希、Actions 40 位 Commit SHA 与镜像 `@sha256` 摘要；生成 **SBOM** 并推进 **SLSA / Sigstore Cosign** 签名准入校验，同时将日志单向写入隔离 **WORM** 存储取证 |

---

## 7. 上下游逻辑链

- **前置基础**：[01-trust-boundary-and-zero-trust.md](./01-trust-boundary-and-zero-trust.md) (`sec-01-trust-boundary-zero-trust`)（信任边界与 STRIDE 威胁建模框架）、[03-identity-oauth-jwt-and-access-control.md](./03-identity-oauth-jwt-and-access-control.md) (`sec-03-auth-oauth-jwt-passkeys`)（认证/授权信任链与 RBAC/ABAC/ReBAC 权限模型）。
- **所属专题总图**：[专题三总导图](./00-security-trust-index.md) (`sec-00-index`)
- **跨阶段深度联动**：
  - **阶段 1（AI / 现代 RAG）**：[现代 RAG 深层架构、检索底层与幻觉控制](../01-ai-llm/05-modern-rag-retrieval-and-hallucination-control.md) (`ai-05-modern-rag`) —— 将本篇的 Indirect Prompt Injection 防线与多租户权限过滤接入生产级 RAG 全链路；
  - **阶段 2（VPS 反代与数据库内核）**：[VPS 生产网络栈与反向代理](../02-network-infra/03-vps-netstack-and-reverse-proxy.md) (`net-03-vps-netstack-reverse-proxy`)（边缘头清洗与隔离）、[PostgreSQL 与 Supabase 架构拆解](../02-network-infra/04-postgres-and-supabase-internals.md) (`net-04-postgres-supabase-internals`)（用内核级 RLS 与 `pgvector` 从根源消灭 IDOR/BOLA 与跨租户 RAG 串漏）。
- **下游延伸（阶段 4 操作系统与容器硬隔离）**：[容器不是虚拟机：Linux 隔离底层、虚拟化边界与 eBPF 革命](../04-systems-hardware/02-containers-virtualization-and-ebpf.md) (`sys-02-containers-virtualization-and-ebpf`) —— 当应用层防线之外仍需要 OS 内核与硬件级强沙箱时，深入 Linux Namespaces、Cgroups v2、OverlayFS、Capabilities、`seccomp-bpf`、gVisor/Firecracker MicroVM 及 eBPF BPF LSM 运行时强制隔离机制。
- **跨阶段延伸（阶段 5 开源法律与硬件供应链）**：[现代科技生态隐性权力结构与全球半导体算力供应链](../05-society-finance/03-tech-standards-and-chip-supply-chain.md) (`soc-03-tech-standards-and-chip-supply-chain`) —— 将软件供应链 SBOM 治理进一步延伸至开源许可证法律合规边界（AGPL/BSL/SSPL）与芯片制造供应链单点韧性。
