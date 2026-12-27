---
id: sec-00-index
title: 领域四总导图：安全、应用密码学、信任边界与反滥用防护完整体系
stage: 4
domain: security-trust
status: complete
difficulty: intermediate
tags: [security, zero-trust, crypto, pki, tls, oauth, jwt, passkeys, defense, ir, bot-defense, index]
prerequisites: [atlas-00-radar]
related: [sec-00a-security-crypto-web-foundations, sec-01-trust-boundary-zero-trust, sec-02-applied-crypto-pki-tls, sec-03-auth-oauth-jwt-passkeys, sec-04-system-vulns-and-defense, sec-05-adversary-models-detection-ir, web-02-bot-defense-attestation, ai-00-index, sys-00-index, net-00-index, cw3-00-index, soc-00-index, found-00-index]
summary: 领域四（安全与信任）总导图：以防御与第一性原理视角贯通 CIA/密码学原语/Web 会话基础（00a），以及零信任、应用密码学与 TLS、身份认证授权、系统漏洞纵深防护、检测响应与 Web Bot 证明（01–06）共 7 篇专题。
---

# 领域四总导图：安全、应用密码学、信任边界与反滥用防护完整体系

> 本目录严格保持防御与底层原理视角（不收录攻击武器），从 **CIA/AAA、密码学原语与浏览器源模型**起步，向上构建完整的现代纵深安全体系。

## 1. 领域因果逻辑图

```mermaid
flowchart LR
    F0["00a 信息安全与密码学基础<br/>CIA-AAA / 哈希-对称-非对称-签名 / Cookie-Origin"] --> S1["01 信任边界与零信任<br/>STRIDE / PDP-PEP / 爆炸半径"]
    F0 --> S2["02 应用密码学与 PKI/TLS<br/>AEAD / X25519 / TLS 1.3 / mTLS"]
    S1 --> S2
    S2 --> S3["03 身份认证与授权链<br/>OAuth / OIDC / JWT / Passkeys / ReBAC"]
    S3 --> S4["04 系统漏洞机理与纵深防护<br/>提示词注入 / SSRF / CSP / SBOM"]
    S4 --> S5["05 检测工程与应急响应<br/>ATT&CK / EPSS / Sigma / 易失取证"]
    S2 --> S6["06 Web Bot 防护与证明<br/>JA3-JA4 / PoW / Privacy Pass"]
```

## 2. 专题导航

| 编号 | 层级 | 文档 | 核心机制与知识主干 |
| :---: | :---: | :--- | :--- |
| 00a | 基础底座 | [信息安全与密码学基础](00a-security-crypto-and-web-trust-foundations.md) | CIA/AAA/最小权限、SHA-256/HMAC、AES/RSA/ECC/DH 与混合加密、数字签名与 X.509、Unix 权限与 Cookie/Origin 基础 |
| 01 | 进阶深潜 | [信任边界、威胁建模与零信任纵深防御体系](01-trust-boundary-and-zero-trust.md) | 隐式信任谬误、STRIDE 威胁建模、PDP/PEP 与 SPIFFE/BeyondCorp、Fail-Closed 与爆炸半径隔离 |
| 02 | 进阶深潜 | [现代应用密码学工程与 PKI/TLS 信任链深解](02-applied-crypto-and-pki-tls.md) | AEAD 与 Nonce 复用灾难、ECDH/X25519 与 PFS、TLS 1.3、PKI/CT/OCSP、Argon2id 与时序侧信道 |
| 03 | 进阶深潜 | [现代身份认证与授权信任链：OAuth/OIDC、JWT 陷阱、Passkeys 与权限模型](03-identity-oauth-jwt-and-access-control.md) | OAuth 2.0/OIDC/PKCE、JWT 密钥混淆、Refresh Rotation/BFF、WebAuthn/Passkeys、RBAC/ABAC/ReBAC 与 Zookie |
| 04 | 进阶深潜 | [攻防视角下的系统级漏洞机理与纵深防护](04-system-vulns-and-defense-mechanisms.md) | AI Indirect Prompt Injection、云 SSRF/IMDSv2、IDOR/BOLA、CORS/CSRF/SameSite/CSP、供应链 SBOM/SLSA/Sigstore |
| 05 | 进阶深潜 | [安全评估框架、检测工程与应急响应底层体系](05-adversary-models-detection-and-ir.md) | Cyber Kill Chain/MITRE ATT&CK、CVSS vs EPSS/KEV、痛点金字塔与 Sigma/金丝雀诱饵、易失取证 |
| 06 | 进阶深潜 | [现代 Web Bot 防护、验证挑战与密码学身份证明架构](06-web-bot-defense-and-attestation-architecture.md) | IP/ASN、TLS JA3/JA4 与 HTTP/2 指纹、应用层 PoW 阻尼、Privacy Pass 盲签名与 FCrDNS/Web Bot Auth |

## 3. 跨领域联动

- **全局入口**：[全局“未知的未知”知识总地图](../00-atlas/00-unknown-unknowns-radar.md) · [知识库演进清单](../00-atlas/01-five-stage-roadmap.md)
- **相邻领域**：
  - [领域一：AI / 大模型与极致压缩](../01-ai-llm/00-ai-llm-index.md)（Indirect Prompt Injection 与 Agent 防护）
  - [领域二：计算机系统、编译与数据库内核](../02-systems-compilers/00-systems-compilers-index.md)（seccomp/Firecracker、RLS 隔离）
  - [领域三：现代网络与 Web 数据工程](../03-network-data/00-network-data-index.md)（合规爬虫与 Bot 边界）
  - [领域五：分布式共识与 Web3 全栈](../05-distributed-web3/00-distributed-web3-index.md)（ZK 与签名机制）
  - [领域六：现代金融与市场微观结构](../06-finance-markets/00-finance-markets-index.md)
  - [领域七：能源电网与半导体产业](../07-energy-industry/00-energy-industry-index.md)
