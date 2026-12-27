---
id: sec-03-auth-oauth-jwt-passkeys
title: 现代身份认证与授权信任链：OAuth/OIDC、JWT 陷阱、Passkeys 与权限模型
stage: 4
domain: security-trust
status: complete
difficulty: advanced
tags: [authentication, authorization, oauth, oauth2, oidc, pkce, jwt, key-confusion, refresh-token-rotation, webauthn, fido2, passkeys, rbac, abac, rebac, zanzibar]
prerequisites: [sec-01-trust-boundary-zero-trust, sec-02-applied-crypto-pki-tls]
related: [sec-00-index, sec-04-system-vulns-and-defense, net-04-postgres-supabase-internals]
summary: 拆解现代 Web 与云原生身份认证及授权信任链的深层机制：OAuth 2.0 授权委托 vs OIDC 身份认证与 PKCE 防拦截、JWT 签名校验陷阱（alg:none、RS256/HS256 密钥混淆）与无状态不可撤回悖论（Refresh Token Rotation + 复用检测 + BFF）、WebAuthn/Passkeys 域名绑定免疫实时钓鱼，以及从 RBAC 到 ABAC 与 ReBAC（Google Zanzibar）的权限模型演进。
---

# 现代身份认证与授权信任链：OAuth/OIDC、JWT 陷阱、Passkeys 与权限模型

## 0. 知识边界：跳过的基础 vs 深挖的隐藏层

| 网上随手可查的基础（本文跳过） | 大多数人不知道但决定鉴权体系是否被绕过的底层机制（本文深挖） |
| :--- | :--- |
| 登录表单写法、Session/Cookie 基础区别、JWT 有三段 Base64 | **认证（AuthN）与授权（AuthZ）混淆灾难**：为什么纯 OAuth 2.0 Access Token 不能拿来做登录认证（**混淆代理人漏洞**），以及 **OIDC + PKCE** 如何彻底取代危险的隐式流 |
| “调个 `jwt.verify()` 就安全了” | **JWT 工程三大致命陷阱与无状态悖论**：`alg: none`、**RS256→HS256 密钥混淆**、`kid/jku` 注入，以及如何用 **短期 Access Token + Refresh Token Rotation（含复用检测）+ BFF** 化解不可撤回死结 |
| “开启短信验证码或谷歌验证器（TOTP）就能防盗号” | **实时中间人反向代理钓鱼（AiTM）**为何能轻松秒破短信与 TOTP，以及 **WebAuthn / FIDO2 / Passkeys** 如何靠 **Origin 密码学绑定**从机理上终结钓鱼 |
| “给用户建一张 `role` 表，分 admin/user 两种角色” | **现代权限模型光谱**：纯 **RBAC** 为何必撞上“角色爆炸”，**ABAC**（含 PostgreSQL RLS）与 **ReBAC（Google Zanzibar 关系图谱）**如何攻克多租户协作与多租户 RAG 实时权限同步难题 |

## 1. 知识导图与因果逻辑链

```mermaid
flowchart TB
    CRED["强身份验证入口<br/>WebAuthn / FIDO2 / Passkeys<br/>非对称私钥留驻硬件 + 浏览器 Origin 强绑定<br/>从机理上免疫 AiTM 实时钓鱼与撞库"] --> IDP["身份提供商 IdP：OAuth 2.0 + OIDC + PKCE<br/>Auth Code + SHA-256 code_challenge 防拦截<br/>ID Token 证明身份 + state 防登录 CSRF + 精确 redirect_uri"]

    IDP --> TOK["令牌与会话生命周期架构<br/>短命 Access Token（5-15m）+ 严格锁算法验签<br/>Refresh Token Rotation + 复用检测吊销整族<br/>HttpOnly Cookie / BFF 隔离 XSS 窃取"]

    TOK --> VER["网关与资源服务验签层<br/>固定允许算法白名单 / 校验 iss, aud, exp, nbf<br/>防 alg:none 与 RS256-HS256 密钥混淆"]

    VER --> AUTHZ["细粒度授权决策层<br/>RBAC 粗粒度角色 -> ABAC 属性/RLS 策略<br/>-> ReBAC（Zanzibar 关系图谱 + Zookie 一致性）"]

    AUTHZ --> DB["跨阶段落盘与执行面<br/>PostgreSQL RLS（可信 app_metadata Claims）<br/>多租户 API 与 RAG 文档级权限实时隔离"]
```

---

## 2. OAuth 2.0 + OIDC + PKCE：为什么“第三方登录”藏着如此多隐蔽暗礁？

### 2.1 认证（AuthN）≠ 授权（AuthZ）：纯 OAuth 2.0 做登录为何酿成混淆代理人漏洞？

- **认证（Authentication，AuthN）**回答的是**“你是谁？”**；**授权（Authorization，AuthZ）**回答的是**“你被允许对哪个资源执行什么操作？”**。
- **OAuth 2.0 本质上是委托授权协议，而非身份认证协议**！一个经典比喻是酒店房卡：房卡（Access Token）只证明“持卡人有权打开 802 房门”，并不证明持卡人身份证上叫什么名字。
- **混淆代理人（Confused Deputy）漏洞机理**：如果站点 A 偷懒直接用“能用 Access Token 调通第三方 `/userinfo` 接口”作为登录依据，而没有验证该 Token 原本是签发给哪一个客户端应用（`aud` / `client_id`）的，攻击者就可以诱骗受害者在自己搭建的恶意小应用 B 里点击 OAuth 授权拿到合法 Access Token，再把这枚 Token 直接提交给站点 A——站点 A 查完资料以为受害者亲自来登录了，当场把受害者在站点 A 的账号交给了攻击者！
- **OIDC（OpenID Connect）补齐最后一环**：OIDC 构建在 OAuth 2.0 之上，要求授权服务器额外签发一枚带密码学签名的 **`ID Token`（JWT）**，强制写明签发者 **`iss`**、用户唯一不可变标识 **`sub`**、目标受众 **`aud`（必须严格等于本站 `client_id`！）**、签发/过期时间与防重放 **`nonce`**——至此才构成了真正安全的现代联合身份认证协议。

### 2.2 为什么 Implicit Flow（隐式流）被彻底淘汰，PKCE 成为绝对标准？

早年单页应用（SPA）与原生移动端无法安全保存 `client_secret`（打包在前端 JS 或 App 安装包里谁都能反编译拿走），曾流行把 Access Token 直接塞进重定向 URL `#fragment` 的 **Implicit Flow（隐式流）**。但这导致 Token 暴露在浏览器历史记录、日志、恶意扩展与跨页 `Referer` 中，且无法校验换取者身份——最新的 **OAuth 2.1 草案已正式彻底废除 Implicit Flow 与密码模式（ROPC）**。

**现代全端唯一标准：Authorization Code Flow + PKCE（Proof Key for Code Exchange，RFC 7636）**：
1. 登录前，客户端本地用 CSPRNG 生成一段高熵随机秘密 **`code_verifier`**（43–128 字符），计算其单向哈希 **`code_challenge = BASE64URL(SHA256(code_verifier))`**；
2. 跳转授权页时，只把公开哈希 `code_challenge` 和方法 `S256` 附在 URL 上发给授权服务器，授权服务器记下该绑定关系；
3. 用户同意授权后，授权服务器回调返回一次性短命授权码 `code`；
4. 客户端拿 `code` 去后台换取 Token 时，**必须出示原始的 `code_verifier`**，授权服务器重算 `SHA256(code_verifier)` 与之前存的 `code_challenge` 逐位比对——即使手机上的恶意软件注册了同款 Custom URL Scheme 截获了回调里的 `code`，因为拿不到内存里的 `code_verifier`，截走的授权码也只是一张废纸！

### 2.3 OAuth/OIDC 回调必须守住的三道防线（`redirect_uri`、`state`/Login CSRF 与 `nonce`）

1. **`redirect_uri` 严格逐字符精确匹配**：绝不能做前缀匹配（如允许 `https://app.example.com/*`）或正则松散匹配！一旦站点某个角落存在开放重定向（Open Redirect），攻击者就能把合法的授权 `code` 顺着回调链路导流到外部域名；
2. **`state` 参数强绑定当前浏览器会话**：授权发起前将随机高熵 `state` 存入 `HttpOnly` Cookie，回调时恒定时间校验一致——防止 **Login CSRF**（攻击者强迫受害者浏览器静默登录进攻击者的账号，从而悄悄收集受害者后续绑卡或搜索记录）；
3. **`nonce` 绑定 `ID Token`**：防止旧的或跨会话截获的 `ID Token` 被重放注入。

---

## 3. JWT（JSON Web Token）的工程陷阱与生命周期架构

### 3.1 第一条认知纠偏：JWS 只是签名编码，不是加密！

日常所说的 JWT 99% 是 **JWS（JSON Web Signature）**，由 `Header.Payload.Signature` 三段 Base64URL 拼接而成。**Base64URL 只是编码格式，任何人零门槛就能明文解码出完整的 Header 和 Payload！** 绝不能在 JWT Payload 中放入用户密码、私钥、身份证号或内部敏感商业字段（真正需要保密负载时须用 JWE 加密，或在 JWT 里只存无害不透明 `sub` ID）。

### 3.2 验签层的四大历史级高危陷阱

许多安全事故并非密码算法失效，而是服务端调用 JWT 库时把**不可信的 JWT Header 字段直接当成了验签指令**：

| 陷阱类型 | 底层失效机理（防御视角） | 工程级铁律防线 |
| :--- | :--- | :--- |
| **`alg: none` 签名绕过** | 早期验签库若直接读取 Token Header 里的 `alg`，攻击者可篡改 Payload 并把 `"alg": "none"`、置空第三段签名，诱使弱配置库跳过验签直接放行 | **验签端永远硬编码显式算法白名单**（例如只接受 `["EdDSA"]` 或 `["RS256"]`），完全忽略并拒绝 Token 自报的 `none` 算法 |
| **RS256 → HS256 密钥混淆（Key Confusion）** | 服务端原本用非对称 **RS256**（私钥签、公开公钥验），却未锁定算法白名单，直接把公钥变量传进支持多算法的通用 `verify(token, pubKey)`；恶意请求把 Header 改成对称 **`HS256`** 并拿**公开可得的 RSA 公钥文本作为 HMAC 密钥**签出假 Token——服务端竟误用这把公钥去跑 HMAC 验签并判定通过！ | 锁定唯一允许的非对称算法（如仅允许 `RS256` / `ES256` / `EdDSA`），绝不混用对称与非对称验签路径；优先使用类型安全的现代库与独立公钥对象 |
| **`kid` / `jku` / `x5u` Header 注入** | JWT Header 的 `kid`（Key ID）若被直接拼接进 SQL 或磁盘路径查密钥文件，或服务端盲目按 `jku`（JWK Set URL）下载外部地址的公钥验签，验签信任锚被彻底劫持 | `kid` 仅作为内存预加载可信 JWKS 字典的严格键值查表（拒绝拼接路径/SQL）；彻底禁用不受信任的动态 `jku` / `x5u` 远程拉取 |
| **标准声明（Claims）漏检** | 只验签名合法性，却没验证 `aud`（导致给通知服务的 Token 被跨服务重放给支付服务）、`iss`、`exp` 或 `nbf` | 统一在认证中间件强制校验 `iss`、`aud`、`exp`、`nbf`（配小幅时钟偏移容差如 30 秒）与最小业务 `scope` |

### 3.3 无状态 JWT 的结构性悖论与现代双令牌架构

**核心悖论**：很多教程鼓吹“JWT 无状态、不用查数据库/Redis 扩展性极好”。但请思考一个现实问题——**如果员工刚刚离职、用户刚修改了密码、或者手机丢了点击“踢出所有设备”，一张有效期 7 天的纯无状态 JWT 在未来 7 天里依然全部合法通行！** 而如果你为每条请求都去查一次 Redis 撤销黑名单，它就失去了“纯无状态”的初衷。

**现代生产级折中最佳实践**：

1. **短命 Access Token（5–15 分钟）+ 有状态 Refresh Token**：
   - API 携带极短有效期的 Access Token 享受高性能无状态验签，把极端情况下的残留窗口压到几分钟内（极高敏操作如改密/大额转账则实时查库或要求二次认证）；
   - 长期会话维持交由服务端持久化记录的 **Refresh Token** 承担，登出/封禁时服务端直接删除其记录即可阻断续期！

2. **Refresh Token Rotation（令牌轮换）+ Reuse Detection（复用检测）**：
   - 每次用 Refresh Token 换取新 Access Token 时，服务端**同时签发一枚全新的 Refresh Token 并将旧 Refresh Token 标记为“已使用”**（保留其所属 `Token Family` 谱系记录）；
   - **精妙的自动警报机制**：万一攻击者窃取了某枚 Refresh Token，无论合法用户还是攻击者谁先拿去刷新，后提交的那一方必然会触发**“已消费旧 Refresh Token 被再次提交”**——服务端一旦检测到旧令牌复用，立即**吊销整个 Token Family 的全部有效令牌**，强迫受害者重新认证并把攻击者瞬间踢出局！

3. **前端存储与 BFF（Backend for Frontend）架构权衡**：
   - 把长期 Refresh Token 存进浏览器 `localStorage` 是高危做法——站点上哪怕混入一个第三方统计脚本漏洞（XSS），一行 JS 就能把长期令牌偷走！
   - 更稳妥的方案是将 Refresh Token 写入 **`HttpOnly; Secure; SameSite=Lax/Strict`** Cookie（JS 完全读不到），或者对金融/企业级 SPA 采用 **BFF 模式**：由同源轻量后端替浏览器保管 OAuth Token，浏览器与 BFF 之间只传递标准 `HttpOnly` 加密会话 Cookie。
   - **跨阶段联动（阶段 2 Supabase GoTrue + RLS）**：回看 [PostgreSQL 与 Supabase 架构拆解](../02-systems-compilers/05-postgres-and-supabase-internals.md)，Supabase 把 GoTrue 签发的 JWT Claims 注入 `request.jwt.claims` 供 PostgreSQL RLS 过滤——这里有一个极易踩中的权限边界大坑：**Supabase JWT 里的 `user_metadata` 是允许已登录用户自行调用 SDK 修改的，绝对不能用来写 RLS 角色/租户权限策略！** 只有受服务端管理员私钥保护的 **`app_metadata`** 或数据库独立权限表才能作为授权依据。

---

## 4. 终结密码与实时钓鱼：WebAuthn / FIDO2 / Passkeys 底层机制

### 4.1 为什么短信验证码与 TOTP 动态口令挡不住现代钓鱼（AiTM）？

大众常以为“密码 + 6 位谷歌验证器（TOTP）或短信验证码”已经固若金汤。然而过去几年企业账号失陷的头号元凶，正是能轻松穿透传统 2FA 的 **AiTM（Adversary-in-the-Middle，实时反向代理钓鱼）**：
- 钓鱼站点的域名看起来极其逼真（例如 `login-examp1e.com`），背后架着一台实时透明反向代理；
- 受害者在假页面输入账号密码，代理毫秒级转发给真站；真站要求输入 6 位 TOTP 验证码，假页面同步弹窗让受害者输入，代理再毫秒级转给真站——**真站校验全部通过并吐出已登录的高权限会话 Cookie，钓鱼反代顺手把这枚真 Cookie 收入囊中！**
- **底层病灶**：传统密码、短信 OTP 与 TOTP 动态码的校验逻辑里，**完全不包含目标网站的密码学域名（Origin）验证**，全靠人类肉眼去辨别地址栏！

### 4.2 WebAuthn / FIDO2 / Passkeys 如何靠密码学免疫钓鱼？

**WebAuthn（W3C 浏览器 API）+ CTAP2（硬件通信协议）**合称 **FIDO2**，其面向大众的跨设备形态即是 **Passkeys（通行密钥）**。它的底层设计从数学上消灭了撞库、服务器脱库和实时钓鱼三大绝症：

1. **非对称站点专属密钥对**：注册时，设备内置安全芯片（Windows TPM / Apple Secure Enclave / Android StrongBox / 外接硬件安全密钥）为当前域名（**RP ID，Relying Party ID**）生成一把**独一无二的非对称密钥对（常用 ES256 / Ed25519）**。私钥永不离开安全硬件或受端到端加密保护的平台钥匙串，网站数据库里只存公钥——网站就算被脱库，黑客拿走公钥也毫无用处！
2. **浏览器亲自执行 Origin 密码学绑定（钓鱼克星）**：
   - 登录时，网站发来一次性随机 `challenge`；
   - **由浏览器内核（而不是网页 JS！）亲自打包当前真实地址栏的 `origin` 与 `rpId`** 组成 `clientDataJSON`，交由本地认证器经生物识别/PIN 解锁后做数字签名；
   - 当受害者误点钓鱼域名 `login-examp1e.com` 时，就算页面长得 100% 一模一样，浏览器看到真实域名不是 `example.com`，**不仅找不到 `example.com` 的对应私钥，即便签出断言其中的 `origin` 字段也是钓鱼域名**，转发给真站时签名验证必然 100% 失败！
3. **Synced Passkeys vs Device-Bound Passkeys 安全权衡**：
   - **云同步通行密钥（Synced Passkeys，如 iCloud Keychain / Google Password Manager / 1Password 同步）**：彻底解决“丢手机就丢号”的可用性痛点，适合绝大多数消费级与常规办公账号，但信任边界扩展到了平台账号的端到端加密恢复机制；
   - **硬件绑定安全密钥（Device-Bound，如物理 FIDO2 USB/NFC 密钥）**：私钥物理熔断不可导出，且支持企业通过 **AAGUID / Attestation（设备证明）**强制验证必须来自经认证的硬件芯片——云根账号、代码签名、生产运维跳板机等极高特权身份应坚持双物理硬件密钥（一主一备）方案。

---

## 5. 现代授权模型光谱：从 RBAC 到 ABAC 与 ReBAC（Google Zanzibar）

验明“你是谁（AuthN）”之后，紧接着要回答更难的问题：**“你到底有没有权限对这个具体对象做这个操作（AuthZ）？”** 现代后端授权演进经历了三个截然不同的范式层级：

| 授权模型 | 核心抽象 | 擅长场景 | 结构性天花板 / 隐藏短板 |
| :--- | :--- | :--- | :--- |
| **RBAC（基于角色）** | `User → Role → Permission` | 组织结构简单、静态粗粒度后台（如管理员 / 运营 / 访客） | **角色爆炸（Role Explosion）**：一旦出现“仅可编辑自己创建的文档 / 跨部门临时协作 / 按项目与文件夹继承权限”，角色数量呈组合爆炸，迅速失控 |
| **ABAC（基于属性）** | `Policy(Subject属性, Resource属性, Action, Env上下文)` | 合规规则、多租户隔离（如 AWS IAM Condition、OPA/Rego、**PostgreSQL RLS**） | 规则分散难全局审计；面对复杂多跳图关系（“部门子组里的外部协作者共享的父文件夹”）难以高效做**反向权限列表查询**（快速列出用户能看的所有文档） |
| **ReBAC（基于关系图谱）** | 有向图关系元组 **`(Object, Relation, Subject)`** | 文档协作（Google Docs/Notion）、多租户 SaaS 组织树、**企业级多租户 RAG 文档 ACL** | 需独立维护一致的关系图谱引擎（如 Google **Zanzibar**、开源 **OpenFGA / SpiceDB**）并处理分布式缓存一致性 |

### 5.1 看懂 ReBAC 与 Google Zanzibar 的核心精妙设计

Google 在 2019 年公开的全球统一授权系统 **Zanzibar**（支撑 Drive、Docs、YouTube、Cloud 等百亿级对象每秒千万次鉴权），揭示了现代细粒度授权的终极抽象：
- 一切权限皆是**关系元组（Relation Tuples）**：
  - `doc:design-v2#parent@folder:q4-roadmap`（文档属于某文件夹）
  - `folder:q4-roadmap#viewer@group:ai-team#member`（AI 团队成员可查看该文件夹）
  - `group:ai-team#member@user:alice`（Alice 属于 AI 团队）
- 校验“Alice 能否查看 `doc:design-v2`”转化为在关系图上的可达性判定（支持继承、用户组嵌套与集合差集），同时支持高效**反向展开**——完美回答企业 RAG 检索时的刚需问题：“在检索前/检索中，Alice 此刻到底有权看哪批文档 ID？”
- **极易被忽视的分布式安全暗雷 —— New Enemy Problem（新敌人问题）**：
  - 假设 Bob 原本有文档访问权，管理员在 $T_1$ 时刻**撤销**了 Bob 的权限，随后在 $T_2$ 时刻往文档里写入了**最新商业机密**。如果授权缓存系统因为副本延迟拿了 $T_0$ 的旧快照判定 Bob “依然有权限”，而业务存储库返回了 $T_2$ 的新内容，**已失权的旧用户竟然看到了撤权之后才写入的新机密！**
  - Zanzibar 的神来之笔是 **Zookie（不透明外部一致性时间戳令牌）**：每次修改文档内容时附带生成一个 Zookie，读取鉴权时要求权限引擎使用的关系图快照**至少不早于该 Zookie 对应的版本时间**——在保证微秒级高缓存命中率的同时，严格封死了“撤权延迟泄漏新机密”的竞态窗口！

### 5.2 JWT Claims 权限缓存 vs 实时授权的工程边界

把用户角色/租户直接塞进 JWT Claims（如阶段 2 Supabase 的 `app_metadata`）能大幅减少查库开销，但必须清楚它的**时效一致性边界**：
- **适合放进短期 JWT Claims**：极少变动且粗粒度的身份属性（如 `sub`、`tenant_id`、基础账号状态），配合 5–15 分钟短过期时间；
- **必须查实时授权引擎 / 数据库 RLS**：高频变动、细粒度对象级共享关系（文档撤权、成员移出组织、付费席位降级、敏感资产访问）——切忌把几百个细粒度权限点硬塞进 JWT 既撑爆 HTTP Header（超过 8KB 遭反代拒收）又造成撤权滞后失控！

---

## 6. 真实工程卡壳现场诊断矩阵

| 线上/安全评审典型现象 | 大众常见误判 | 真正的身份认证与授权信任链根因 | 排查与破局手段 |
| :--- | :--- | :--- | :--- |
| 员工离职并已在后台点击“禁用账号”，但对方电脑上的页面 2 天后还能继续调接口导出数据 | “禁用接口缓存没刷新” | 系统签发了长达 7 天的**纯无状态 JWT Access Token**，后端仅验签名而不查吊销状态 | 将 Access Token 缩短至 5–15 分钟，切换有状态 **Refresh Token Rotation**，离职/改密时同步吊销 Token Family 并在高敏接口核验撤销时间戳 |
| 做了 OAuth 第三方登录后，前端把 Access Token 存进 `localStorage` 且用 Implicit Flow 接回调，安全测试直接报高危 | “前端拿不到 Token 怎么调后端接口？” | Implicit Flow 在 URL 中暴露令牌且无发送方约束；`localStorage` 对同源任意 JS（含一次 XSS 或恶意第三方脚本）完全透明 | 升级为 **Authorization Code + PKCE (`S256`)**，Refresh Token 放入 **`HttpOnly; Secure; SameSite`** Cookie，高敏业务改用同源 **BFF** 模式 |
| 在 Supabase / 自建系统里把用户角色存进 `user_metadata` 供 RLS 校验，结果普通用户自己把自己改成了 `admin` | “Supabase RLS 存在提权漏洞” | 混淆了可信度边界：`user_metadata` 是设计给用户自助更新昵称/头像的可写字段，不能当授权依据 | 仅把经服务端私钥签发的 **`app_metadata`** 或受严密保护的独立数据库权限表作为 RLS/授权判断源 |
| 公司全员启用了密码 + 6 位 TOTP 动态口令，仍有多名财务/研发员工中招钓鱼邮件导致后台被接管 | “TOTP 算法被破解了” | 攻击者使用 **AiTM 实时反向代理钓鱼**同步转发了密码与 6 位动态码，直接劫持真站颁发的会话 Cookie | 核心系统全面迁移至 **WebAuthn / FIDO2 / Passkeys**（高特权岗位配物理硬件安全密钥），依赖浏览器强制 Origin 绑定终结钓鱼 |
| 多租户文档/知识库系统上线半年，RBAC 角色表膨胀到 300 多个角色，改一个文件夹分享权限需要写复杂连表还频繁串权 | “再多加几个组合角色就能撑住” | 用静态粗粒度 **RBAC** 硬扛动态层级对象图权限，必然撞上**角色爆炸**与跨租户越权 | 租户底座用 **ABAC / PostgreSQL RLS** 兜底，对象继承与共享关系引入 **ReBAC（OpenFGA / SpiceDB）** 建模并维护一致性令牌 |

---

## 7. 上下游逻辑链

- **前置基础**：[01-trust-boundary-and-zero-trust.md](01-trust-boundary-and-zero-trust.md) (`sec-01-trust-boundary-zero-trust`)（零信任身份化边界）、[02-applied-crypto-and-pki-tls.md](02-applied-crypto-and-pki-tls.md) (`sec-02-applied-crypto-pki-tls`)（底层签名、TLS 信道、CSPRNG 与恒定时间验签）。
- **所属专题总图**：[专题三总导图](00-security-trust-index.md) (`sec-00-index`)
- **跨阶段联动（数据库内核执行面）**：[PostgreSQL 存储引擎、MVCC/WAL 与 Supabase 架构拆解](../02-systems-compilers/05-postgres-and-supabase-internals.md) (`net-04-postgres-supabase-internals`) —— 查看 JWT Claims 如何进入 PostgreSQL 规划器与 RLS Policy，并在 `pgvector` 多租户 RAG 中实现内核级权限裁剪。
- **下游深潜（攻防视角下的系统级漏洞与纵深防护）**：[04-system-vulns-and-defense-mechanisms.md](04-system-vulns-and-defense-mechanisms.md) (`sec-04-system-vulns-and-defense`) —— 当认证层看似完备时，系统如何仍会在控制/数据混淆（注入与 AI 间接提示词注入）、云原生 SSRF、IDOR/BOLA、浏览器跨源模型与软件供应链处被击穿。
