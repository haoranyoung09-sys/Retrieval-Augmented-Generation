---
id: sec-00-index
title: 领域四索引：信息安全、密码学与信任边界
stage: 4
domain: security-trust
status: complete
difficulty: intermediate
tags: [security, zero-trust, crypto, pki, tls, oauth, jwt, passkeys, defense, ir, bot-defense, kms, hsm, tee, privacy, memory-safety, pqc, index, mindmap]
prerequisites: [atlas-00-radar]
related: [sec-00a-security-crypto-web-foundations, sec-01-trust-boundary-zero-trust, sec-02-applied-crypto-pki-tls, sec-03-auth-oauth-jwt-passkeys, sec-04-system-vulns-and-defense, sec-05-adversary-models-detection-ir, web-02-bot-defense-attestation, sec-07-secrets-kms-tee-pets, sec-08-memory-safety-pqc-migration, ai-00-index, sys-00-index, net-00-index, cw3-00-index, soc-00-index, found-00-index, swe-00-index, math-00-index]
summary: 领域四（信息安全与密码学）文档索引与思维导图：从防御与机理视角涵盖 CIA/密码学原语基础（00a），以及零信任、AEAD 与 TLS、身份认证授权、系统漏洞纵深防护、检测应急响应、Web Bot 防护、密钥管理/KMS-HSM/TEE 与内存安全缓解/后量子密码 PQC 迁移（01–08）。
---

# 领域四索引：信息安全、密码学与信任边界

本目录从防御与协议机理视角出发（不收录攻击工具），覆盖 CIA/AAA、密码学原语、零信任架构、PKI/TLS、密钥生命周期与硬件机密计算、现代身份授权、系统漏洞防护、应急响应与 Web Bot 证明。

## 1. 领域思维导图

```mermaid
mindmap
  root((04 信息安全与密码学))
    安全与密码基石
      00a 安全与密码学基础 — CIA 与 AAA · 哈希与 HMAC · 对称与非对称加密 · X.509 · Cookie 与 Origin
    架构信任边界与密钥底座
      01 信任边界与零信任 — 隐式信任谬误 · STRIDE 建模 · PDP 与 PEP · SPIFFE · Fail-Closed 爆炸半径
      02 应用密码学与 PKI-TLS — AEAD 与 Nonce 复用 · X25519 前向保密 · TLS 1.3 · CT 与 OCSP · Argon2id
      07 密钥管理、TEE 与隐私计算 — 信封加密 KEK-DEK · KMS 与 HSM · OIDC 动态凭证 · TDX-SEV 机密计算 · DP 与 MPC 与 FHE
    身份、应用防护与反自动化
      03 身份认证与授权链 — OAuth 与 OIDC · PKCE · JWT 密钥混淆 · WebAuthn Passkeys · ReBAC 与 Zookie
      04 系统漏洞机理与纵深防护 — 间接提示词注入 · 云 SSRF 与 IMDSv2 · IDOR · CORS-CSRF-CSP · 供应链 SBOM-Sigstore
      06 Web Bot 防护与身份证明 — JA3-JA4 指纹 · 应用层 PoW 阻尼 · Privacy Pass 盲签名 · Web Bot Auth
      08 内存安全、二进制缓解与 PQC — UAF 与越界 · ASLR 与 CFI 与 PAC-MTE · 模糊测试 · ML-KEM 与 ML-DSA 混合迁移
    检测工程与应急闭环
      05 安全评估、检测与应急响应 — MITRE ATT&CK · EPSS 与 KEV 优先级 · 痛点金字塔与 Sigma · 易失取证
```

## 2. 因果思维演进链（从基本原语到纵深防线与闭环）

```mermaid
flowchart LR
    F0["00a 安全与密码学基础<br/>CIA / 哈希-加密-签名 / Origin"] -->|"边界消失后如何重新划定攻击面"| S1["01 信任边界与零信任<br/>STRIDE / PDP-PEP / 爆炸半径"]
    F0 -->|"算法原语在真实协议中的工程暗礁"| S2["02 应用密码学与 PKI/TLS<br/>AEAD / X25519 / TLS 1.3 / mTLS"]
    S1 -->|"零信任依赖强密码学链路认证"| S2
    S2 -->|"静态密钥泄露与内存明文暴露风险"| S7["07 密钥治理、TEE 与隐私计算<br/>信封加密 / KMS-HSM / TDX-SEV / PETs"]
    S2 -->|"传输加密之上建立人与服务身份授权"| S3["03 身份认证与授权链<br/>OAuth / OIDC / JWT / Passkeys / ReBAC"]
    S7 -->|"无静态凭证 OIDC 联邦支撑工作负载"| S3
    S3 -->|"数据与指令边界混淆引发应用级越权"| S4["04 系统漏洞与纵深防护<br/>提示词注入 / SSRF / CSP / SBOM"]
    S4 -->|"假设防线被突破后的检测与止损"| S5["05 检测工程与应急响应<br/>ATT&CK / EPSS / Sigma / 易失取证"]
    S2 -->|"传输层握手指纹与密码学盲签名证明"| S6["06 Web Bot 防护与证明<br/>JA3-JA4 / PoW / Privacy Pass"]
    S2 -->|"面向 HNDL 威胁的后量子混合密钥迁移"| S8["08 内存安全缓解与 PQC 迁移<br/>UAF / ASLR-CFI-PAC / Fuzzing / ML-KEM"]
    S4 -->|"下潜至二进制内存底层与自动化模糊测试"| S8
```

## 3. 文档清单与排障推理路径

| 编号 | 层级 | 文档 | 覆盖内容 |
| :---: | :---: | :--- | :--- |
| 00a | 基础 | [信息安全与密码学基础](00a-security-crypto-and-web-trust-foundations.md) | CIA/AAA/最小权限、SHA-256/HMAC、AES/RSA/ECC/DH 与混合加密、数字签名与 X.509、Unix 权限与 Cookie/Origin 基础 |
| 01 | 进阶 | [信任边界、威胁建模与零信任纵深防御体系](01-trust-boundary-and-zero-trust.md) | 隐式信任谬误、STRIDE 威胁建模、PDP/PEP 与 SPIFFE/BeyondCorp、Fail-Closed 与爆炸半径隔离 |
| 02 | 进阶 | [现代应用密码学工程与 PKI/TLS 信任链深解](02-applied-crypto-and-pki-tls.md) | AEAD 与 Nonce 复用灾难、ECDH/X25519 与 PFS、TLS 1.3、PKI/CT/OCSP、Argon2id 与时序侧信道 |
| 03 | 进阶 | [现代身份认证与授权信任链：OAuth/OIDC、JWT 陷阱、Passkeys 与权限模型](03-identity-oauth-jwt-and-access-control.md) | OAuth 2.0/OIDC/PKCE、JWT 密钥混淆、Refresh Rotation/BFF、WebAuthn/Passkeys、RBAC/ABAC/ReBAC 与 Zookie |
| 04 | 进阶 | [攻防视角下的系统级漏洞机理与纵深防护](04-system-vulns-and-defense-mechanisms.md) | AI Indirect Prompt Injection、云 SSRF/IMDSv2、IDOR/BOLA、CORS/CSRF/SameSite/CSP、供应链 SBOM/SLSA/Sigstore |
| 05 | 进阶 | [安全评估框架、检测工程与应急响应底层体系](05-adversary-models-detection-and-ir.md) | Cyber Kill Chain/MITRE ATT&CK、CVSS vs EPSS/KEV、痛点金字塔与 Sigma/金丝雀诱饵、易失取证 |
| 06 | 进阶 | [现代 Web Bot 防护、验证挑战与密码学身份证明架构](06-web-bot-defense-and-attestation-architecture.md) | IP/ASN、TLS JA3/JA4 与 HTTP/2 指纹、应用层 PoW 阻尼、Privacy Pass 盲签名与 FCrDNS/Web Bot Auth |
| 07 | 进阶 | [密钥全生命周期管理、KMS/HSM、机密计算（TEE）与隐私增强密码学](07-secrets-kms-hardware-trust-and-privacy-engineering.md) | 信封加密 KEK/DEK、KMS 与 FIPS 140-3 HSM、OIDC 动态短期凭证与无停机轮换、TPM/TDX/SEV 远程证明、差分隐私/MPC/FHE |
| 08 | 进阶 | [内存安全漏洞机理、现代二进制缓解、模糊测试与后量子密码（PQC）迁移工程](08-memory-safety-binary-mitigations-and-post-quantum-crypto.md) | 空间/时间内存安全（UAF/越界）、DEP/ASLR/CFI/ARM PAC-MTE 硬件缓解、覆盖引导 Fuzzing 与 Sanitizers、ML-KEM/ML-DSA 混合迁移与密码敏捷性 |

### 典型实战思维链（按问题直达）

- **新系统安全架构评审链**：`01`（画信任边界与 STRIDE 威胁模型）→ `03`（选定 OIDC/PKCE/Passkeys 与对象级鉴权 ReBAC/RLS）→ `07`（KMS 信封加密 + OIDC 无静态凭证）→ `04`（补齐 SSRF/IDOR/CSP/供应链防线）。
- **发现疑似入侵或凭证外泄应急链**：`05`（绝不盲目重启，先保留内存/连接易失取证并隔离爆炸半径）→ `03`（吊销异常会话家族并阻断令牌复用）→ `07`（废除失窃凭据并通过 `kid` 双窗口平滑轮换 + 切动态短期凭证）。
- **AI / 云端高敏数据防外泄链**：`04`（防间接提示词注入数据窃取）→ `07`（KMS 租户独立密钥 + TEE 机密计算远程证明 / 差分隐私）→ 跨领域 `swe-04`（PII 日志脱敏与合规删除）。

## 4. 关联领域

- **全局入口**：[跨领域知识总览](../00-atlas/00-unknown-unknowns-radar.md) · [全量文档索引](../00-atlas/01-five-stage-roadmap.md)
- **其他领域**：
  - [领域一：AI 与大模型](../01-ai-llm/00-ai-llm-index.md)
  - [领域二：计算机系统、编译与数据库](../02-systems-compilers/00-systems-compilers-index.md)
  - [领域三：网络协议与 Web 数据工程](../03-network-data/00-network-data-index.md)
  - [领域五：分布式系统与 Web3](../05-distributed-web3/00-distributed-web3-index.md)
  - [领域六：金融清算与市场微观结构](../06-finance-markets/00-finance-markets-index.md)
  - [领域七：能源电力与半导体产业](../07-energy-industry/00-energy-industry-index.md)
  - [领域八：软件架构、前后端工程与上线边界](../08-software-engineering/00-software-engineering-index.md)
  - [领域九：应用统计、排队论、控制论与决策科学](../09-math-stats-decisions/00-math-stats-decisions-index.md)
