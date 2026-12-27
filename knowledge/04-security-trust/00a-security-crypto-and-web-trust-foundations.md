---
id: sec-00a-security-crypto-web-foundations
title: 信息安全与密码学基础：CIA 原则、加密原语、数字签名与 Web 会话信任模型
stage: 4
domain: security-trust
status: complete
difficulty: foundational
tags: [cia-triad, aaa, least-privilege, hash-function, sha-256, hmac, symmetric-encryption, aes, asymmetric-encryption, rsa, ecc, diffie-hellman, digital-signature, x509, unix-permissions, session, cookie, same-origin]
prerequisites: [sec-00-index, net-00a-networking-tcpip-http-foundations]
related: [sec-01-trust-boundary-zero-trust, sec-02-applied-crypto-pki-tls, sec-03-auth-oauth-jwt-passkeys, sec-04-system-vulns-and-defense, sec-05-adversary-models-detection-ir, web-02-bot-defense-attestation]
summary: 建立系统化网络安全第一性原理底座：CIA 安全三元组与 AAA 认证授权审计、最小权限原则、单向散列函数与 HMAC、对称加密分组模式与非对称公钥密码体制（RSA/ECC/DH）、数字签名与 X.509 证书结构，以及 Unix 权限位、HTTP 无状态会话 Cookie 与浏览器源（Origin）基础边界。
---

# 信息安全与密码学基础：CIA 原则、加密原语、数字签名与 Web 会话信任模型

## 0. 知识定位：先分清安全目标与密码学零件 → 再驾驭零信任与纵深防御

| 本篇系统沉淀的核心底座（基础主干） | 直接衔接的下游高阶专题（进阶深挖） |
| :--- | :--- |
| CIA 三元组、AAA（认证/授权/审计）、最小权限、资产-威胁-脆弱性-风险关系 | [01｜信任边界、威胁建模与零信任](01-trust-boundary-and-zero-trust.md)、[05｜检测工程与应急响应](05-adversary-models-detection-and-ir.md) |
| 密码学哈希（SHA-256）、HMAC、对称加密（AES/分组模式）与非对称公钥体制（RSA/ECC/Diffie-Hellman）、数字签名与 X.509 证书 | [02｜现代应用密码学工程与 PKI/TLS 信任链](02-applied-crypto-and-pki-tls.md)（AEAD、Nonce、PFS、TLS 1.3、CT/mTLS） |
| Unix 文件权限与 UID/GID、HTTP 无状态会话/Cookie/Token 基础、URL 源（Origin）定义与常见 Web 漏洞分类直觉 | [03｜OAuth/JWT/Passkeys 与权限模型](03-identity-oauth-jwt-and-access-control.md)、[04｜系统级漏洞机理与防护](04-system-vulns-and-defense-mechanisms.md) |

## 1. 知识导图与安全能力构建链

```mermaid
flowchart TB
    subgraph PRIN["第一支柱：信息安全第一性原则"]
        CIA["CIA 三元组<br/>机密性 / 完整性 / 可用性"]
        AAA["AAA 身份闭环<br/>认证 AuthN / 授权 AuthZ / 审计 Accounting"]
        LP["最小权限与默认拒绝<br/>Least Privilege & Default Deny"]
        CIA --> AAA --> LP
    end

    subgraph CRYP["第二支柱：密码学基础零件箱"]
        HASH["单向散列与消息认证<br/>SHA-256 抗碰撞 / HMAC 验真"]
        SYM["对称加密（加解密同密钥）<br/>AES 分组密码 / 流密码 / 模式演进"]
        ASYM["非对称公钥密码与签名<br/>RSA / ECC / Diffie-Hellman / 数字签名 / X.509"]
        HASH --> ASYM
        SYM --> ASYM
    end

    subgraph WEB["第三支柱：OS 与 Web 基础信任边界"]
        UNIX["操作系统边界<br/>UID-GID / rwx 权限位 / 提权边界"]
        SESS["Web 会话状态保持<br/>服务端 Session Cookie vs 无状态 Token"]
        ORIG["浏览器源模型<br/>scheme + host + port 隔离基础"]
        UNIX --> SESS --> ORIG
    end

    AAA --> SESS
    ASYM --> ORIG
```

---

## 2. 信息安全核心原则：CIA、AAA 与风险语言

### 2.1 CIA 三元组与 AAA：给每项安全措施明确“到底防什么”

安全工程中最常见的失误是把工具当目标（例如以为“上了 HTTPS 或加密就万事大吉”）。任何安全机制都必须精准对齐 **CIA 三元组** 中的一项或多项属性：
1. **机密性（Confidentiality）**：确保敏感信息不被未授权方窃读（核心手段：加密、访问控制）；
2. **完整性（Integrity）**：确保数据在传输与存储过程中未被暗中篡改或伪造（核心手段：消息认证码 HMAC、数字签名、哈希校验；注意**纯加密不等于防篡改**！）；
3. **可用性（Availability）**：确保合法用户在需要时能够正常访问系统与数据（核心手段：冗余容灾、限流抗 DDoS、不可变备份）。

在身份治理层面，必须严格区分 **AAA** 三个容易混淆的环节：
- **认证（Authentication, AuthN）**：回答“你是谁？”——通常依赖三类因子：**你知道什么**（口令）、**你拥有什么**（硬件密钥/手机设备）、**你是什么**（生物特征），组合两类以上即多因素认证（MFA）。
- **授权（Authorization, AuthZ）**：回答“你能做什么？”——即使已确认身份，仍需依据策略判断该主体是否有权读写某个具体资源。
- **审计（Accounting / Auditing）**：回答“你做了什么？”——留下不可抵赖的时间戳操作日志，用于事后溯源与合规取证。

### 2.2 最小权限原则、编码 vs 哈希 vs 加密的区别

新手在设计系统时最容易犯两个基础概念错误：
- **把“编码（Encoding）”、“哈希（Hashing）”与“加密（Encryption）”混为一谈**：
  - **编码（如 Base64、URL Encoding）**无任何密钥、完全公开可逆，唯一目的是适配字符集传输，**提供零安全性**；
  - **加密（如 AES、RSA）**借助密钥将明文变为密文，持有对应密钥可**双向可逆解密**，用于保护机密性；
  - **密码学哈希（如 SHA-256）**是**单向不可逆**的定长摘要函数，用于校验文件完整性或衍生验证凭证，绝不可直接拿无盐快速哈希存用户口令。
- **最小权限（Principle of Least Privilege）与默认拒绝（Default Deny）**：任何进程、API 密钥、数据库账号或员工权限，默认只授予完成当前任务所需的最小范围；凡未显式允许的访问一律拒绝。将风险抽象为 $\text{Risk} = \text{Threat} \times \text{Vulnerability} \times \text{Impact}$，降低任一因子都能有效削减整体风险。

---

## 3. 密码学原语全景：哈希、对称加密、非对称加密与数字签名

### 3.1 密码学哈希函数与 HMAC 消息认证码

一个合格的**密码学哈希函数** $H(m)$（如 **SHA-256**、**SHA-3**、**BLAKE3**；**MD5 与 SHA-1 已被攻破碰撞，严禁用于安全场景**）将任意长度输入压缩为固定长度输出（如 256 比特），并必须同时满足三大数学安全性质：
1. **抗原像性（Preimage Resistance / 单向性）**：给定摘要 $h$，计算上不可行反推出任意明文 $m$ 使得 $H(m) = h$；
2. **抗第二原像性（Second Preimage Resistance）**：给定 $m_1$，找不到另一个 $m_2 \neq m_1$ 使得 $H(m_2) = H(m_1)$；
3. **抗碰撞性（Collision Resistance）**：找不到任意一对不同消息 $(m_1, m_2)$ 拥有相同摘要（受生日悖论影响，256 位哈希找碰撞的计算难度约为 $2^{128}$）。

然而普通哈希 $H(m)$ 无法防主动中间人篡改（攻击者改掉消息后顺手重算新哈希即可）。若通信双方共享密钥 $K$，需使用 **HMAC（基于哈希的消息认证码）**，以嵌套双层哈希结构 $\text{HMAC}(K, m) = H((K \oplus \text{opad}) \| H((K \oplus \text{ipad}) \| m))$ 抵御长度扩展攻击，从而严格保证消息的**完整性与来源真实性**。

### 3.2 对称加密 vs 非对称加密：混合加密为何统治互联网？

1. **对称加密（Symmetric Encryption）**：加密与解密使用**同一把共享密钥**（典型代表：**AES** 分组密码、**ChaCha20** 流密码）。优点是硬件加速后吞吐极高（可达数 GB/s）；弱点是**密钥分发难题**（如何在不安全公网上把共享密钥安全交给陌生服务器？）。使用分组密码（如每次处理 128 比特块的 AES）时绝不能使用 **ECB 模式**（相同明文块加密出相同密文块，会直接暴露图像轮廓与规律），必须使用引入随机初始化向量（IV / Nonce）的现代模式（如 CTR、GCM）。
2. **非对称公钥加密（Asymmetric / Public-Key Cryptography）**：每个人生成一对数学关联的**公钥（Public Key，可向全世界公开）**与**私钥（Private Key，绝对保密）**：
   - **RSA**：安全性基于极大整数质因数分解的计算困难性（需 2048–4096 位密钥）；
   - **椭圆曲线密码（ECC，如 P-256 / Curve25519）**：基于有限域椭圆曲线离散对数难题，仅需 **256 位密钥**即可达到 RSA 3072 位同等安全强度，运算快且带宽省；
   - **Diffie-Hellman（DH）密钥协商**：允许互不相识的双方在公开窃听信道上交换公开参数，各自在本地独立推导出完全相同的共享会话密钥，窃听者仅凭信道抓包无法算出该密钥。
3. **混合加密（Hybrid Encryption）**：非对称算法比对称算法慢数百到数千倍，因此现实协议（HTTPS/TLS、SSH、PGP）统一采用**“非对称协商/交换一次性对称会话密钥 + 对称加密传输全部业务数据”**的黄金组合，兼得双方优势。

### 3.3 数字签名与 X.509 证书：如何证明“公钥真的属于他”？

公钥加密解决了保密性，但还剩两个关键问题：**如何防抵赖验真？**以及**怎么防止中间人把自己的公钥冒充成银行公钥发给你？**
- **数字签名（Digital Signature，如 ECDSA / Ed25519 / RSA-PSS）**：发送方先对消息计算摘要 $h = H(m)$，再用自己的**私钥**对摘要生成签名 $\sigma$；全世界任何持有其**公钥**的人都能验证 $\sigma$ 确实由对应私钥签发且消息一字未改——同时提供**完整性、来源认证与不可抵赖性**。
- **数字证书（X.509 Certificate）**：将“实体身份（如域名 `example.com`）+ 公钥 + 有效期”打包成一份电子身份证，由受操作系统/浏览器预先内置信任的权威第三方**证书颁发机构（CA）**用 CA 私钥签名背书。客户端只需沿证书链逐级验签至本地根证书（Root CA），就能在不事先见面的情况下确认该公钥的真实归属。

---

## 4. 操作系统权限与 Web 会话信任基础模型

### 4.1 Unix 基础权限模型与最小暴露面

在 Linux/Unix 主机中，每个进程都以特定**用户 ID（UID）与组 ID（GID）**身份运行（`UID 0` 为拥有至高权限的 `root`）。每个文件与目录均记录属主、属组及三组 **`r`（读 4）/ `w`（写 2）/ `x`（执行 1）** 权限位（例如 `0600` 代表仅属主可读写，适合私钥文件；`0755` 代表属主可读写执行、其余人只读执行）。此外需警惕特殊权限位（如 **SUID** 会让普通用户以文件属主如 `root` 身份临时运行程序），生产服务应始终遵循以专用低权非 `root` 用户启动、配置文件严格收紧属主与权限位的基本守则。

### 4.2 HTTP 无状态与会话保持：Cookie、Session 与 Token 基础

HTTP 协议本身是**无状态（Stateless）**的——服务器默认无法判断两条连续请求是否来自同一个已登录用户。Web 应用通过以下两种经典机制维持登录状态：
1. **服务端 Session + Cookie**：用户登录成功后，服务端在内存/Redis 中创建一条随机高熵 `session_id -> user_info` 记录，通过响应头 `Set-Cookie` 下发给浏览器；浏览器后续访问同站点时自动在请求头携带该 Cookie。优点是服务端可随时删除 Session 立即踢人下线；缺点是跨多集群需共享 Session 存储。给敏感 Cookie 加上 **`HttpOnly`**（禁止 JS `document.cookie` 读取）与 **`Secure`**（仅限 HTTPS 传输）是必备底线。
2. **自包含签名令牌（Token）**：服务端将用户身份声明用密钥签名后交给客户端，后续请求放入 `Authorization: Bearer <token>` 头，服务端本地验签即可识别身份而无需查库，适合跨服务 API 调用，但也带来了令牌撤销与签名校验的复杂陷阱。

### 4.3 浏览器“源（Origin）”与常见 Web 风险全景直觉

浏览器是运行互不信任第三方代码（来自无数陌生网站的 HTML/JS）的超级沙箱，其隔离基石是**源（Origin）**——由精确的三元组 **`(协议 Scheme, 主机名 Host, 端口 Port)`** 唯一定义（例如 `https://app.example.com:443` 与 `http://app.example.com:80` 或 `https://api.example.com` 均属于**不同源**）。浏览器默认禁止一个源里的脚本任意读取另一个源的响应与 DOM，这就是一切跨站安全策略的出发点。

在此之上，绝大多数常见安全缺陷都归结为三大基础根源：**不信任的输入被当成指令执行**（如把用户输入直接拼进 SQL 字符串或 HTML 页面）、**服务端缺少对象归属权校验**（只验登录不验资源属主）、以及**凭证与密钥泄露或被跨站滥用**——接下来各篇高阶专题将按信任边界、密码学工程、现代身份链、系统漏洞与应急检测逐层展开深挖。

---

## 5. 上下游逻辑链与衔接路径

- **所属总导图**：[领域四总导图：安全、应用密码学与信任边界](00-security-trust-index.md) (`sec-00-index`)
- **跨领域前置**：[领域三基础：计算机网络与 Web 协议基础](../03-network-data/00a-networking-tcpip-and-http-foundations.md) (`net-00a-networking-tcpip-http-foundations`)
- **进阶深潜入口**：
  - [01｜信任边界、威胁建模与零信任纵深防御体系](01-trust-boundary-and-zero-trust.md) (`sec-01-trust-boundary-zero-trust`)
  - [02｜现代应用密码学工程与 PKI/TLS 信任链深解](02-applied-crypto-and-pki-tls.md) (`sec-02-applied-crypto-pki-tls`)（深入 AEAD Nonce 灾难、TLS 1.3、CT/OCSP 与 Argon2id）
  - [03｜现代身份认证与授权信任链：OAuth/OIDC、JWT 陷阱、Passkeys 与权限模型](03-identity-oauth-jwt-and-access-control.md) (`sec-03-auth-oauth-jwt-passkeys`)
  - [04｜攻防视角下的系统级漏洞机理与纵深防护](04-system-vulns-and-defense-mechanisms.md) (`sec-04-system-vulns-and-defense`)
  - [06｜现代 Web Bot 防护、验证挑战与密码学身份证明架构](06-web-bot-defense-and-attestation-architecture.md) (`web-02-bot-defense-attestation`)
