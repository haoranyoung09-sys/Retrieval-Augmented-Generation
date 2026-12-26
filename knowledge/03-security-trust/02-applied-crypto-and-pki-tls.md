---
id: sec-02-applied-crypto-pki-tls
title: 现代应用密码学工程与 PKI/TLS 信任链深解
stage: 3
domain: security-trust
status: complete
difficulty: advanced
tags: [cryptography, aead, aes-gcm, chacha20-poly1305, nonce-reuse, ecdh, x25519, pfs, tls, tls13, pki, certificate-transparency, ocsp, crl, mtls, argon2id, hkdf, timing-side-channel]
prerequisites: [sec-01-trust-boundary-zero-trust, net-03-vps-netstack-reverse-proxy]
related: [sec-00-index, sec-03-auth-oauth-jwt-passkeys, net-01-tcp-udp-congestion-quic, net-02-bgp-dns-nat-traversal, sys-01-os-vm-and-high-perf-io, sys-02-containers-virtualization-and-ebpf, soc-01-money-and-global-clearing, soc-02-consensus-and-mechanism-design]
summary: 跳过“对称快非对称慢”的 101 科普，直击现代密码学工程真正翻车的隐蔽机理：AEAD 认证加密与 Nonce 复用致命灾难、ECDH/X25519 前向保密与 TLS 1.3 抗降级握手重构、PKI/CA 信任根薄弱环与 CT/OCSP-CRL 吊销缺陷、mTLS 双向认证，以及 Argon2id 口令哈希、HKDF 密钥分离与恒定时间防时序侧信道防线。
---

# 现代应用密码学工程与 PKI/TLS 信任链深解

## 0. 知识边界：跳过的基础 vs 深挖的隐藏层

| 网上随手可查的基础（本文跳过） | 大多数人不知道但决定密码学系统生死的底层工程机制（本文深挖） |
| :--- | :--- |
| “对称加密快、非对称加密慢”、“HTTPS = HTTP + SSL” | **密码学工程 99% 死在误用而非算法被破**：为何“只加密不认证”的 CBC 模式会遭 Padding Oracle 逐字节破译，为何 **AES-GCM 复用一次 Nonce 就会让认证密钥彻底沦陷** |
| RSA 公私钥概念、TLS 1.2 握手步骤图背诵 | **前向保密（PFS）与 TLS 1.3 重构**：为什么 TLS 1.3 彻底砍掉静态 RSA 密钥交换？**ECDH/X25519** 如何阻断“先录后解（HNDL）”？**Downgrade Sentinel 降级魔数**如何识破协议降级？ |
| “去买一张或用 Let's Encrypt 申请 SSL 证书” | **PKI 公钥基础设施的结构性裂痕**：为何全球任意一家受信任 CA 错签就能冒充任意域名？**CAA + 证书透明度（CT）**如何兜底？**OCSP Soft-Fail 吊销缺陷**为何逼出短期证书与 **mTLS**？ |
| “密码不能存明文，要用哈希加密” | **口令 KDF 与侧信道防线**：为何 SHA-256 存密码形同明文？**Argon2id** 内存硬化、**HKDF** 密钥域分离、**CSPRNG** 熵源铁律与 **`hmac.compare_digest` 恒定时间比较**防时序侧信道 |

## 1. 知识导图与因果逻辑链

```mermaid
flowchart TB
    SYM["对称层：AEAD 认证加密<br/>AES-256-GCM / ChaCha20-Poly1305<br/>机密性 + 完整性 + 关联数据绑定<br/>铁律：同密钥 Nonce 严禁复用"]
    KEX["密钥交换层：ECDH / X25519<br/>一次性临时密钥对 -> 前向保密 PFS<br/>砍掉静态 RSA 抵御先录后解 HNDL"]
    PKI["身份锚定层：PKI / CA 证书链<br/>CAA 约束 + 证书透明度 CT 日志<br/>OCSP 软失败缺陷 -> Stapling 与短期证书"]

    SYM --> TLS["现代安全信道：TLS 1.3（1-RTT）<br/>握手全加密 + 抗降级魔数 Sentinel<br/>0-RTT 仅限幂等 + 混合后量子 ML-KEM"]
    KEX --> TLS
    PKI --> TLS

    TLS --> MTLS["零信任东西向深化：mTLS 双向认证<br/>客户端与服务端双向出示短期证书<br/>配合 SPIFFE/SPIRE 自动轮换"]

    KDF["基础熵源、静态存储与验签防线<br/>口令存储：Salt + Pepper + Argon2id<br/>密钥派生：HKDF 上下文域分离<br/>防侧信道：恒定时间比较 + CSPRNG"] -.->|"提供安全熵源、子密钥隔离<br/>与恒定时间防侧信道验签"| TLS
```

---

## 2. 认证加密（AEAD）与 Nonce 复用灾难：为什么“只加密不认证”等于没加密？

### 2.1 从 ECB / 无认证 CBC 翻车到现代唯一正解 AEAD

很多开发者调用加解密库时只关心“能不能把明文变成乱码”，却忽略了密码学工程第一铁律：**没有完整性认证的加密，在主动攻击者面前几乎等价于不安全**。

- **ECB 模式**对相同明文块输出完全相同的密文块，直接泄露明文轮廓与统计分布，生产环境永远禁用；
- **无认证 CBC 模式（或错误的 Mac-then-Encrypt 顺序）**：攻击者虽不知道密钥，却可以定向翻转密文比特以篡改解密后的明文（例如翻转用户角色位），更严重的是如果服务端对“PKCS#7 填充错误”和“业务逻辑错误”返回了哪怕极其微小的报错差异或响应时间差，攻击者即可利用 **Padding Oracle（填充预言机）** 侧信道，在不知道密钥的情况下逐字节反推出全部明文！
- **现代唯一推荐标准 —— AEAD（Authenticated Encryption with Associated Data，关联数据认证加密）**：
  - 核心代表：**AES-256-GCM**（具备硬件 AES-NI / ARMv8 Crypto 指令集时吞吐极高）与 **ChaCha20-Poly1305**（纯软件实现无查表依赖、极抗缓存时序侧信道，广泛用于移动设备与 WireGuard）；
  - AEAD 一次操作同时交付三件事：**密文机密性 + 密文防篡改认证标签（Auth Tag，解密验签失败立即丢弃不吐任何明文）+ 关联数据 AAD 绑定**——你可以把未加密的元数据（如 `tenant_id`、协议版本号、数据包头）塞进 AAD，一旦攻击者把租户 A 的密文粘到租户 B 的数据库行里（跨行替换攻击），验签瞬间报错拦截！

### 2.2 Nonce 复用为什么是毁灭级灾难（Forbidden Attack）？

AES-GCM 与 ChaCha20-Poly1305 都要求每次加密传入一个**唯一随机数 Nonce（Number used once，又称 IV）**，它不需要保密，但**在同一把密钥下绝对禁止重复使用哪怕一次**！

原因藏在它们的流密码 + 多项式认证结构里：
1. **明文异或泄露**：AES-GCM 底层是 AES-CTR 流密码，密文 $C = P \oplus \text{Keystream}(K, \text{Nonce})$。如果用同一对 $(K, \text{Nonce})$ 加密了两条明文 $P_1, P_2$，攻击者直接把两条密文按位异或即可消掉密钥流：
   $$C_1 \oplus C_2 = P_1 \oplus P_2$$
   一旦猜出其中一小段已知头部（如 JSON 的 `{"user":"`），另一条明文立刻像多米诺骨牌一样被剥开；
2. **认证密钥彻底失守（GCM Forbidden Attack）**：更致命的是，AES-GCM 的认证标签由秘密子密钥 $H = E_K(0^{128})$ 驱动的 Galois 域多项式 **GHASH** 生成。同一 $(K, \text{Nonce})$ 复用一次就会给出两个同源多项式方程，攻击者相减消去一次性掩码后，可在毫秒级直接解出内部认证子密钥 $H$——从此攻击者即使不知道主密钥 $K$，也能为**任意篡改伪造的密文算出完全合法的认证标签**！
3. **隐形陷阱 —— 96-bit 随机 Nonce 的生日悖论上限**：AES-GCM 标准 Nonce 长度只有 96 bit。根据生日悖论，如果采用纯随机生成 Nonce，同一把密钥下加密约 **$2^{32}$（约 42.9 亿）条消息**时，Nonce 碰撞概率就已经逼近 NIST SP 800-38D 划定的危险红线（$2^{-32}$）！
4. **三条工程破局法则**：
   - **长连接协议（如 TLS 1.3）**：采用严格单调递增的 64 位序列号计数器与隐式 IV 异或生成 Nonce，数学上保证单连接绝不碰撞，并限制单密钥最大加密记录数强制触发密钥更新（KeyUpdate）；
   - **无状态分布式落盘加密**：改用拥有 **192-bit 超长 Nonce 的 XChaCha20-Poly1305**（随机生成几乎永不撞车），或者采用**抗 Nonce 误用的 AES-GCM-SIV**（即使误复用 Nonce，也仅泄露两条明文是否完全相同，绝不泄密钥流与认证子密钥）；
   - **信封加密（Envelope Encryption）**：每条高敏记录或每批数据用独立随机生成的数据密钥（DEK）加密，再用云 KMS 主密钥（KEK）包裹 DEK，从根源消灭单密钥加密次数超限风险。

---

## 3. 密钥交换、前向保密（PFS）与 TLS 1.3 握手重构

### 3.1 为什么 TLS 1.3 彻底砍掉了静态 RSA 密钥交换？

在老旧的 TLS 1.2 静态 RSA 密钥交换模式里，客户端随机生成一个预主密钥（Pre-Master Secret），直接用服务器证书里的 **长期 RSA 公钥**加密发给服务器。这埋下了一颗跨越时间的定时炸弹：
- 攻击者今天只需要**被动录制并保存**你所有的加密 HTTPS 流量（不需要当下攻破任何东西，即 **Harvest Now, Decrypt Later，先窃听存储、日后解密**）；
- 哪怕过了 3 年，只要服务器那把长期 RSA 私钥因为运维备份泄露、内存越界漏洞（如历史上的 Heartbleed）或未来量子计算机失守，攻击者拿着这一把私钥就能把**过去三年录下的全量历史密文一口气全部解密**！

### 3.2 ECDH / X25519 与前向保密（PFS）

现代标准通过 **ECDHE（Ephemeral Elliptic Curve Diffie-Hellman，临时椭圆曲线密钥交换）** 实现**前向保密（PFS，Perfect Forward Secrecy）**：
- 每次新建立 TLS 连接时，客户端与服务器各自在内存中即时生成一对**用完即毁的临时椭圆曲线密钥对**（现代首选 **X25519** —— 基于 Curve25519，设计上规避了 NIST P-256 历史上常见的无效曲线点与实现侧信道陷阱，速度极快且天生恒定时间）；
- 双方交换临时公钥算出本次会话专属的共享密钥，**服务器长期私钥仅用来对握手摘要签名以证明身份，绝不直接加密会话密钥**；
- 握手一结束，双方立刻从内存抹除临时私钥。哪怕明天服务器长期私钥彻底泄露，也只能影响未来可能发生的冒充，**过去所有历史密文永远无法逆向解密**！

### 3.3 TLS 1.3（RFC 8446）握手进化、降级消除与后量子过渡

TLS 1.3 是一次大刀阔斧的减法革命，对比 TLS 1.2 解决了四大历史顽疾：

| 对比维度 | TLS 1.2（历史包袱重） | TLS 1.3（现代安全基线） |
| :--- | :--- | :--- |
| **完整握手延迟** | **2-RTT**（先协商算法再交换密钥） | **1-RTT**（`ClientHello` 直接预押 `key_share` 公钥，省掉一整个往返！） |
| **握手加密范围** | 服务器证书、握手扩展均以明文传输 | `ServerHello` 之后几乎所有握手帧（**含服务器证书**）全部加密 |
| **密码套件安全** | 含静态 RSA、CBC、RC4、3DES、SHA-1、TLS 压缩等大量高危旧套件 | **彻底删除全部非 PFS 与非 AEAD 套件**，仅保留极简强套件（如 `TLS_AES_256_GCM_SHA384`、`TLS_CHACHA20_POLY1305_SHA256`） |
| **抗降级保护** | 易受早期中间人降级干扰（POODLE / FREAK / Logjam） | 服务端在被降级到 TLS 1.2/1.1 时，于 `ServerHello.random` 末尾 8 字节写入**固定降级魔数（Downgrade Sentinel）**且整段握手 Transcript 受签名保护，支持 TLS 1.3 的客户端瞬间识破并断链 |

- **0-RTT Early Data 的重放边界**：TLS 1.3（及阶段 2 [QUIC/HTTP/3](../02-network-infra/01-tcp-udp-congestion-and-quic.md)）允许复用会话票据 PSK 在第一包携带 0-RTT 应用数据，但 **0-RTT 数据不具备完整前向保密且可被网络中间人重放**——因此服务端只允许极其严格幂等的安全只读请求走 0-RTT，绝不可承载扣款、下单或状态变更！
- **提前抵御量子威胁的混合密钥交换（Hybrid PQ KEM）**：由于大型量子计算机运行 Shor 算法理论上可攻破经典 ECDH/RSA，为防止“今天录音、十年后用量子机解密”的 HNDL 攻击，主流浏览器（Chrome/Firefox）与边缘网络（Cloudflare 等）已默认启用 **X25519 + ML-KEM-768（NIST FIPS 203 标准化格密码）混合密钥交换**——只要经典 X25519 或后量子 ML-KEM 二者之一未被攻破，会话密钥就依然安全！

---

## 4. PKI 公钥基础设施、CA 信任根缺陷与 mTLS 双向认证

### 4.1 根 CA 信任模型的“最弱一环（Weakest-Link）”缺陷

ECDH 保证了“没人能窃听”，却防不住**主动中间人（MitM）**把你的临时公钥偷梁换柱——证明“对面那台机器真的是 `api.example.com`”的重任，落在了 **PKI（Public Key Infrastructure，公钥基础设施）** 和 **X.509 证书链**身上。你的操作系统和浏览器出厂时内置了约 100–150 个受信任的**根证书颁发机构（Root CA）**。这套公网信任链隐藏着一个令人毛骨悚然的默认规则：
> **在没有额外约束的情况下，全球这上百个根 CA（以及它们授权的成百上千个中间 CA）中的任何一家，都拥有为地球上任意域名（包括银行、邮箱或你的核心 API）签发有效 HTTPS 证书的绝对权力！**

历史上已多次发生过某家边缘 CA 被攻破或内部违规错签大厂域名证书的严重事故。为了修补这颗先天暗雷，现代互联网叠加了三道关键机制：

1. **CAA（Certification Authority Authorization）DNS 记录**：域名持有者在权威 DNS 里发布一条 CAA 记录（例如 `0 issue "letsencrypt.org"`），明确声明只允许指定 CA 为自己签发证书；所有合规公网 CA 签发前强制查验 CAA（配合阶段 2 的 DNSSEC 进一步防篡改）；

2. **证书透明度（Certificate Transparency，CT）**：要求公网受信任的 TLS 证书必须在签发时提交到多个由不同机构运维的**公开、只追加、基于 Merkle Tree 的 CT 审计日志**中，换回加密签名的 **SCT（Signed Certificate Timestamp）** 并嵌入证书或 TLS 扩展。现代浏览器（Chrome / Safari 等）**直接拒绝缺乏有效 SCT 的公网证书**！CT 虽然不能事前阻止恶意 CA 偷偷签发，但它让“偷偷错签而不被发现”在数学上变为不可能——域名监控系统几分钟内就能从公开 CT 日志里抓到冒名证书并触发全球紧急吊销！

3. **证书吊销机制（CRL / OCSP）的结构性缺陷与工程演进**：
   - 一旦某台服务器私钥泄露，如何通知全球浏览器“这张尚未过期的证书已作废”？传统方案有 **CRL（证书吊销列表，体积越来越庞大）** 与 **OCSP（在线证书状态协议，浏览器握手时实时向 CA 查询）**。
   - **OCSP 的三重致命短板**：① 每次 TLS 握手额外增加一次跨网 RTT 拖慢建连；② 向 CA 实时暴露了“某 IP 正在访问某网站”的隐私；③ 最要命的是 **Soft-Fail（软失败）困境**——如果 CA 的 OCSP 服务器宕机，浏览器总不能让全网打不开，只好规定“连不上 OCSP 就假装证书没吊销”。结果主动中间人只要顺手把受害者发往 OCSP 服务器的包丢弃，吊销防线立刻归零！
   - **现代工程破局三件套**：
     - **OCSP Stapling（装订）**：由网站服务器定期向 CA 拉取带时间戳签名的 OCSP 响应，直接在 TLS 握手时“装订”发给客户端（兼顾速度、隐私与可用性）；
     - **浏览器推送压缩吊销集**：如 Firefox 的 **CRLite**（用多级布隆过滤器把全网所有已吊销公网证书压缩到仅几 MB 本地同步）与 Chrome 的 CRLSets；
     - **极短期证书（Short-Lived Certificates）**：既然“撤销已发出的长效凭据”在分布式系统里天然不可靠，最根本的解法是缩短证书寿命——从早年 3 年缩到 90 天（Let's Encrypt ACME 全自动续期），行业更在推进 47 天乃至 6 天级超短期证书，让吊销窗口自然萎缩消失（Let's Encrypt 也正据此逐步关停传统 OCSP 服务，全面转向 CRL + 短期证书架构）。

### 4.2 mTLS（Mutual TLS，双向认证）：零信任服务间通信基石

普通公网 HTTPS 是**单向 TLS**：客户端验证服务器证书，服务器并不知道客户端是谁（靠上层 Cookie/JWT 识别）。而在微服务东西向通信、支付通道或 B2B 内部网关里，升级为 **mTLS（双向 TLS）** 后：
- 服务器在 TLS 握手中发送 `CertificateRequest`，要求客户端也出示由内部私有 CA（如 SPIRE / Vault PKI / cert-manager）签发的 X.509 客户端证书，并用客户端私钥对握手摘要签名；
- 只有在**传输层握手阶段双向密码学验明正身**后，上层 HTTP/gRPC 数据才被允许进入业务进程！这就把 `sec-01` 的零信任原则落地成了不可伪造的加密身份通道，同时彻底淘汰了容易在日志或 Git 仓库里泄露的静态明文 API Secret。

---

## 5. 口令哈希、密钥派生（KDF）与时序侧信道防线

### 5.1 为什么绝不能用 SHA-256 / MD5 存用户密码？

SHA-256、SHA-3、BLAKE3 这类通用哈希函数的设计目标是**速度越快越好**（用于校验大文件完整性）。一块普通消费级 GPU 每秒可以计算**数十亿甚至上百亿次 SHA-256**！一旦用户表脱库，攻击者离线拿字典和规则暴力碰撞，90% 的人类口令会在几小时内全部还原。

**现代口令存储黄金标准**：
1. **每用户独立高熵随机 Salt（至少 16 字节）**：把相同密码变成完全不同的哈希，彻底废掉预计算彩虹表，并让攻击者无法同时批量碰撞多个账号；
2. **内存硬化慢哈希 KDF —— 首选 Argon2id**：

| 口令 KDF 算法 | 耗时调节（算力） | 内存硬化（抗 GPU/ASIC） | 工程选型评价 |
| :--- | :---: | :---: | :--- |
| **PBKDF2** | 支持迭代次数 | 极弱（几乎不占内存） | 仅因 FIPS 合规遗留使用，易被 GPU/ASIC 并行加速 |
| **bcrypt** | 支持 Cost 因子 | 弱（固定仅 4KB） | 存在 **72 字节密码截断大坑**，老系统可用但不建议新项目首选 |
| **scrypt** | 支持 | 强 | 抗 GPU 优秀，参数配置相对容易误设 |
| **Argon2id（推荐）** | 独立调节时间/并行度 | **极强（如 64MiB 内存成本）** | OWASP 与密码哈希竞赛冠军：同时结合 Argon2i（抗缓存侧信道）与 Argon2d（抗 GPU 权衡攻击），新系统唯一首选 |

3. **可选加味 Pepper（服务端独立胡椒密钥）**：在写入数据库前用存放在 KMS/环境变量里的服务端全局 Secret 对口令做一次 HMAC（`HMAC-SHA256(pepper, password)`）再送入 Argon2id。这样即便发生纯 SQL 注入脱库（但服务端环境未失陷），攻击者拿到哈希表也根本无法开展离线破解！

### 5.2 HKDF 密钥域分离与 CSPRNG 随机数铁律

- **绝不复用同一把主密钥做两件事（Key Separation）**：把同一把密钥同时拿去跑 AES-GCM 加密和 HMAC-SHA256 签名可能引发跨协议数学交互风险。正确做法是用 **HKDF（HMAC-based Key Derivation Function，RFC 5869）** 传入不同的上下文 `info` 字符串（如 `b"app-v1-session-enc"` 与 `b"app-v1-webhook-mac"`），从一把高熵主密钥安全派生出彼此独立的专用子密钥。
- **密码学随机数铁律（CSPRNG）**：所有密钥、Salt、Nonce、Session ID、密码重置 Token、PKCE `code_verifier` 必须且只能调用操作系统密码学安全随机源（Linux `getrandom()` / `/dev/urandom`、Python `secrets`、Node `crypto.randomBytes`、Web `crypto.getRandomValues`）。**绝对禁止使用 `Math.random()`、Python `random` 模块或时间戳/UUIDv1**——普通伪随机数生成器（PRNG，如梅森旋转算法）只需观测少量输出即可完全逆推出内部状态并精准预测未来所有 Token！

### 5.3 时序侧信道（Timing Side-Channel）与恒定时间比较

如果你在校验 Webhook 的 HMAC 签名、API Key 或密码重置令牌时写下了看似无害的一行代码：

```python
# 危险反模式：普通 == 在第一个不匹配的字节处立即短路返回！
if received_signature == expected_signature:
    ...
```

字符串/字节数组比较默认采用**早退短路优化（Early Exit）**：第 1 字节错耗时 2 纳秒，前 5 字节对、第 6 字节错耗时 10 纳秒。在局域网或高并发云内网环境下，攻击者通过发送大量探测请求并做统计降噪，竟然可以**逐字节测出合法的 HMAC 签名**！

**一行代码根治铁律**：一切秘密值（HMAC、MAC Tag、API Token、CSRF Token、哈希比对）必须使用语言标准库提供的**恒定时间比较函数（Constant-Time Comparison）**：
- Python：`hmac.compare_digest(a, b)`
- Node.js：`crypto.timingSafeEqual(bufA, bufB)`（注意先处理长度不等，避免先抛异常泄露长度信息或统一先对两边做同长度 HMAC 再比对）
- Go：`subtle.ConstantTimeCompare(a, b) == 1`

---

## 6. 真实工程卡壳现场诊断矩阵

| 线上/代码审计典型现场 | 大众常见误判 | 真正的应用密码学与 PKI 隐藏根因 | 排查与破局手段 |
| :--- | :--- | :--- | :--- |
| 自研加密封装类里把 AES-GCM 的 `iv/nonce` 写死为全 0 常量，或把固定密钥+随机 96 位 Nonce 用在日均百亿条消息管道 | “用的都是最高级 AES-256，肯定绝对安全” | **AES-GCM Nonce 复用灾难**：复用一次即泄露明文异或并可通过 GHASH 方程反解认证密钥 $H$；随机 96-bit Nonce 在 $2^{32}$ 次后撞上生日界限 | 单连接用严格单调计数器并按阈值轮换密钥；无状态大批量加密改用 **XChaCha20-Poly1305**、**AES-GCM-SIV** 或 KMS 信封加密 |
| 某微服务在 Nginx 配完证书，浏览器正常，但 Go/Java/Python 后端调它报 `x509: certificate signed by unknown authority` | “证书坏了，把客户端 `InsecureSkipVerify` 关掉校验算了” | Nginx 只配了叶子域名证书而漏配了**中间证书链（`fullchain.pem`）**，或私有内网 mTLS 未把内部根 CA 注入客户端信任库；跳过校验会彻底瘫痪 TLS 防中间人能力！ | **严禁在生产关闭证书校验！** 服务端配置完整 `fullchain` 证书链，内网 mTLS 通过专用 CA Bundle（如 SPIRE/cert-manager）注入信任根 |
| 密码校验接口采用 `bcrypt` 存用户长密码，结果用户改了密码末尾几位居然旧密码还能登进去 | “数据库写入没生效或缓存没清” | **`bcrypt` 存在 72 字节硬截断特性**，超出第 72 字节后的字符全部被静默丢弃 | 新系统统一迁移至 **Argon2id**；存量 bcrypt 系统须显式校验字节长度或采用经审计的预哈希过渡方案 |
| 验签第三方支付 Webhook 时直接用 `req.headers['x-sig'] === expectedSig` | “签名算法用的是 HMAC-SHA256，不会有问题” | 普通 `===` 存在**时序侧信道（Early Exit）**风险，高信噪比网络下可能逐步泄露签名信息 | 一律替换为 **`hmac.compare_digest` / `crypto.timingSafeEqual`**，同时校验时间戳防重放攻击 |

---

## 7. 上下游逻辑链

- **前置基础**：[01-trust-boundary-and-zero-trust.md](./01-trust-boundary-and-zero-trust.md) (`sec-01-trust-boundary-zero-trust`)（明确为何必须用密码学替代网络位置假设）、[VPS 生产网络栈与反向代理](../02-network-infra/03-vps-netstack-and-reverse-proxy.md) (`net-03-vps-netstack-reverse-proxy`)（边缘 TLS 终止、SNI/ALPN/ECH 与 ACME 自动化证书）。
- **所属专题总图**：[专题三总导图](./00-security-trust-index.md) (`sec-00-index`)
- **跨阶段对照**：[传输层深水区与 QUIC](../02-network-infra/01-tcp-udp-congestion-and-quic.md) (`net-01-tcp-udp-congestion-quic`)（QUIC 内嵌 TLS 1.3 与 0-RTT 重放边界）、[公网路由与 DNS 权威链](../02-network-infra/02-bgp-dns-and-nat-traversal.md) (`net-02-bgp-dns-nat-traversal`)（DNSSEC + CAA 与 WireGuard X25519/ChaCha20-Poly1305 现代密码套件实战）。
- **下游深潜（在安全信道之上构建用户认证与细粒度授权）**：[03-identity-oauth-jwt-and-access-control.md](./03-identity-oauth-jwt-and-access-control.md) (`sec-03-auth-oauth-jwt-passkeys`) —— 看清 OAuth 2.0/OIDC/PKCE、JWT 签名陷阱、WebAuthn/Passkeys 与 RBAC/ABAC/ReBAC 权限信任链。
- **跨阶段硬件侧信道与内核卸载（阶段 4）**：[操作系统内核、虚拟内存与高性能 IO](../04-systems-hardware/01-os-virtual-memory-and-high-perf-io.md) (`sys-01-os-vm-and-high-perf-io`)（KPTI 抵御硬件推测执行侧信道与 kTLS 零拷贝卸载）及 [容器不是虚拟机与虚拟化边界](../04-systems-hardware/02-containers-virtualization-and-ebpf.md) (`sys-02-containers-virtualization-and-ebpf`)（多租户物理核隔离应对 SMT 缓存侧信道）。
- **跨阶段宏观延伸（阶段 5 金融报文与拜占庭密码学）**：[现代货币创造与全球清算金融基础设施](../05-society-finance/01-modern-money-and-global-clearing.md) (`soc-01-money-and-global-clearing`)（SWIFT 报文 PKI 签名与跨行安全通道）及 [分布式系统共识、拜占庭博弈与机制设计](../05-society-finance/02-distributed-consensus-and-mechanism-design.md) (`soc-02-consensus-and-mechanism-design`)（BFT 门限聚合签名与双签罚没证据）。
