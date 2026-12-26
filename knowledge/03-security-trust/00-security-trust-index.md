---
id: sec-00-index
title: 专题三总导图：网络安全与攻防底层认知完整因果链
stage: 3
domain: security-trust
status: complete
difficulty: advanced
tags: [security, trust-boundary, zero-trust, cryptography, pki, tls, oauth, oidc, jwt, passkeys, ssrf, idor, prompt-injection, supply-chain, index, logic-chain]
prerequisites: [atlas-00-radar, atlas-01-roadmap]
related: [sec-01-trust-boundary-zero-trust, sec-02-applied-crypto-pki-tls, sec-03-auth-oauth-jwt-passkeys, sec-04-system-vulns-and-defense, sec-05-adversary-models-detection-ir, ai-00-index, ai-05-modern-rag, net-00-index, net-02-bgp-dns-nat-traversal, net-03-vps-netstack-reverse-proxy, net-04-postgres-supabase-internals, sys-00-index, soc-00-index, web-00-index, found-00-index, cw3-00-index]
summary: 串联现代网络安全与系统防御的完整四层因果链：从信任边界、STRIDE 威胁建模与零信任体系，到应用密码学工程与 PKI/TLS 信任链、OAuth/OIDC/JWT/Passkeys 与现代权限模型，直至系统级漏洞统一机理（注入与 AI 间接提示词注入、云 SSRF/IMDSv2、IDOR/BOLA、浏览器 SOP/CORS/CSRF/XSS-CSP、软件供应链与防篡改审计）。
---

# 专题三总导图：网络安全与攻防底层认知完整因果链

> **原则声明与阅读定位**：本专题严格坚持**系统防御、信任边界与底层机理视角**，旨在帮你看穿安全事故产生的结构性根因并设计纵深防御体系，**绝不收录任何可武器化的攻击脚本、漏洞利用载荷或非法渗透教程**。网上随手可查的“密码要设复杂、不要点陌生链接、什么是 SQL 注入的表面定义”全部跳过，直接潜入真正决定现代 Web、云原生与 AI 应用生死的四层信任基座。

## 1. 网络安全与防御底层的四层因果总图

```mermaid
flowchart TB
    L1["01 信任边界与零信任纵深防御<br/>隐式信任谬误 / STRIDE 威胁建模 / 攻击面拆解<br/>零信任 PDP-PEP 解耦 / 失败关闭与爆炸半径隔离"]
    L2["02 应用密码学工程与 PKI/TLS 信任链<br/>AEAD 与 Nonce 复用灾难 / ECDH-X25519 与 PFS<br/>TLS 1.3 降级消除 / CA-CT-OCSP 缺陷与 mTLS / Argon2id 与时序侧信道"]
    L3["03 身份认证与授权信任链<br/>OAuth 2.0 + OIDC + PKCE / JWT 签名陷阱与令牌轮换<br/>WebAuthn-Passkeys 域名绑定防钓鱼 / RBAC-ABAC-ReBAC 权限谱系"]
    L4["04 系统级漏洞统一机理与纵深防护<br/>控制与数据通道隔离（含 AI Indirect Prompt Injection）<br/>云原生 SSRF-IMDSv2 / IDOR-BOLA / 浏览器 SOP-CORS-CSRF-XSS-CSP / 供应链 SBOM-SLSA"]

    S2["跨阶段回连：阶段 2 网络与后端底层<br/>BGP-RPKI / DNSSEC / Nginx TLS 终止与 SNI-ECH<br/>PostgreSQL RLS + Supabase GoTrue JWT Claims"]
    S1["跨阶段回连：阶段 1 AI 与现代 RAG<br/>残差流指令数据混流 -> 间接提示词注入根因<br/>多租户 RAG 权限实时隔离与防数据外泄"]

    L1 -->|"界定哪里不可信、必须验证什么<br/>为密码学与认证层划定边界"| L2
    L2 -->|"提供机密性、完整性、抗降级信道<br/>与可验证的工作负载/服务身份"| L3
    L3 -->|"在安全信道上建立端到端主体身份<br/>与细粒度对象级授权决策"| L4
    S2 -.->|"边缘路由、反代 TLS 终止与数据库 RLS<br/>构成基础设施与存储层执行面"| L2
    S2 -.->|"GoTrue JWT 与内核级 RLS 落实对象授权"| L3
    L4 -.->|"阻断 RAG 间接提示词注入与 Agent 越权外泄"| S1
```

## 2. 为什么这四层必须打通（直击真实工程安全断层）

绝大多数开发者在项目上线后遭遇安全事故，往往不是因为“不懂某个高深零日漏洞”，而是掉进了以下四个**跨层信任断层**：

1. **以为“装了防火墙、服务跑在内网就安全”，不知“隐式信任边界”早已被云原生穿透**：
   - 城堡护城河（Castle-and-Moat）模型假设内网一切可信；可一旦出现阶段 2 见过的 Docker DNAT 绕过 UFW、反代盲信 `X-Forwarded-For` 或云端 SSRF 代理，攻击者就能直接横向移动。必须先用**信任边界 + STRIDE 威胁建模 + 零信任（Assume Breach）**重绘防御地图。→ 见 [01-trust-boundary-and-zero-trust.md](./01-trust-boundary-and-zero-trust.md)

2. **以为“用了 HTTPS 和 AES 就绝对安全”，不知密码学工程 99% 死于误用与信任链薄弱环节**：
   - 同一密钥下复用一次 AES-GCM Nonce 会直接暴露认证子密钥导致密文可任意伪造；静态 RSA 会让历史密文面临“先录后解”；PKI 任意一家受信任 CA 错签都会危及全网域名，而 OCSP 软失败让传统吊销形同虚设；用 `==` 比对 HMAC 更会被微秒级时序侧信道逐字节击穿。→ 见 [02-applied-crypto-and-pki-tls.md](./02-applied-crypto-and-pki-tls.md)

3. **以为“接了第三方登录、发了 JWT 就完成了鉴权”，不知身份链里布满混淆与撤回悖论**：
   - OAuth 2.0 本身不是认证协议（缺失 OIDC 易遭混淆代理人漏洞）；JWT 验签若不锁算法白名单可能遭遇 `alg: none` 与 RS256→HS256 密钥混淆，且纯无状态 Token 无法在被盗时主动吊销；传统密码与 TOTP 动态码挡不住实时反向代理钓鱼（AiTM），只有 **WebAuthn / Passkeys** 与 **ReBAC / RLS** 才能从结构上闭环。→ 见 [03-identity-oauth-jwt-and-access-control.md](./03-identity-oauth-jwt-and-access-control.md)

4. **把 SQL 注入、SSRF、CSRF、XSS、Prompt Injection 当成零散黑名单记忆，看不清统一机理**：
   - 经典注入（SQL / 命令 / SSTI）与 AI 时代的 **Indirect Prompt Injection（间接提示词注入）**同源同根——全是**控制通道与数据通道未隔离**；SSRF 利用服务端内网视角击穿云元数据（必须靠 **IMDSv2** + 解析后连接层校验阻断）；IDOR/BOLA 源于把“登录认证”误当“对象归属校验”；浏览器 **SOP / CORS / SameSite / CSP** 更是重灾区；即便自身代码零漏洞，未锁哈希与未签名的开源依赖仍能通过供应链直接投毒上线。→ 见 [04-system-vulns-and-defense-mechanisms.md](./04-system-vulns-and-defense-mechanisms.md)

## 3. 本专题阅读与检索导航

| 序号 | 文档 ID | 核心议题 | 解决的关键工程/认知盲区 |
| :---: | :--- | :--- | :--- |
| 01 | `sec-01-trust-boundary-zero-trust` | [信任边界、威胁建模与零信任纵深防御体系](./01-trust-boundary-and-zero-trust.md) | 隐式信任谬误、攻击面分解、STRIDE 威胁建模、NIST 零信任 PDP/PEP 架构、失败关闭与爆炸半径隔离 |
| 02 | `sec-02-applied-crypto-pki-tls` | [现代应用密码学工程与 PKI/TLS 信任链深解](./02-applied-crypto-and-pki-tls.md) | AEAD 与 Nonce 复用灾难、ECDH/X25519 与 PFS、TLS 1.3 握手与降级消除、PKI/CA/CT/OCSP 缺陷、mTLS、Argon2id/HKDF 与时序侧信道 |
| 03 | `sec-03-auth-oauth-jwt-passkeys` | [现代身份认证与授权信任链：OAuth/OIDC、JWT 陷阱、Passkeys 与权限模型](./03-identity-oauth-jwt-and-access-control.md) | OAuth 2.0 + OIDC + PKCE、JWT 签名陷阱与密钥混淆、Refresh Token Rotation 与 BFF、WebAuthn/Passkeys 防钓鱼、RBAC/ABAC/ReBAC 权限模型 |
| 04 | `sec-04-system-vulns-and-defense` | [攻防视角下的系统级漏洞机理与纵深防护](./04-system-vulns-and-defense-mechanisms.md) | 代码与数据通道混淆（SQL/命令/SSTI/AI 间接提示词注入）、云 SSRF 与 IMDSv2、IDOR/BOLA、SOP/CORS/CSRF/SameSite/XSS-CSP 真实边界、供应链 SBOM/SLSA 与防篡改审计 |
| 05 | `sec-05-adversary-models-detection-ir` | [安全评估框架、检测工程与应急响应底层体系](./05-adversary-models-detection-and-ir.md) | Cyber Kill Chain 与 MITRE ATT&CK 遥测覆盖热力图、身份权限图谱喉道剪枝、CVSS vs EPSS/KEV 漏洞优先级、痛点金字塔与 Sigma/金丝雀行为检测、NIST 应急响应与易失取证 |

## 4. 跨阶段知识连接

- **返回全局雷达与演进蓝图**：[全局“未知的未知”知识总地图](../00-atlas/00-unknown-unknowns-radar.md) (`atlas-00-radar`)、[五阶段个人知识库演进清单](../00-atlas/01-five-stage-roadmap.md) (`atlas-01-roadmap`)
- **回连阶段 1（AI / 现代 RAG 安全闭环）**：[专题一总导图](../01-ai-llm/00-ai-llm-index.md) (`ai-00-index`) 与 [现代 RAG 深层架构、检索底层与幻觉控制](../01-ai-llm/05-modern-rag-retrieval-and-hallucination-control.md) (`ai-05-modern-rag`) —— 理解为什么大模型在残差流层面缺乏指令-数据硬隔离，以及多租户 RAG 如何结合权限模型阻断越权与间接提示词注入。
- **回连阶段 2（网络与基础设施执行面）**：[专题二总导图](../02-network-infra/00-network-infra-index.md) (`net-00-index`) 以及：
  - [公网路由、DNS 权威链与 NAT 穿透组网](../02-network-infra/02-bgp-dns-and-nat-traversal.md) (`net-02-bgp-dns-nat-traversal`) —— RPKI 路由防劫持、DNSSEC 完整性链与 WireGuard 公钥身份路由；
  - [VPS 生产网络栈与反向代理流量治理](../02-network-infra/03-vps-netstack-and-reverse-proxy.md) (`net-03-vps-netstack-reverse-proxy`) —— Docker 绕过 UFW、`X-Forwarded-For` 伪造与边缘 TLS 终止/SNI/ECH；
  - [PostgreSQL 存储引擎、MVCC/WAL 与 Supabase 架构拆解](../02-network-infra/04-postgres-and-supabase-internals.md) (`net-04-postgres-supabase-internals`) —— GoTrue JWT Claims 与数据库内核级 RLS 行级安全落地。
- **延伸阶段 4（系统与硬件隔离底座）**：[专题四总导图：现代计算机系统与算力硬件栈](../04-systems-hardware/00-systems-hardware-index.md) (`sys-00-index`) —— 本专题的沙箱隔离、最小权限、爆炸半径控制与侧信道防线，在阶段 4 进一步下探到 Linux Namespaces、Cgroups v2、Capabilities、`seccomp-bpf`、gVisor/Firecracker MicroVM 硬件虚拟化、KPTI 以及 eBPF 内核级安全可观测与强制执行。
- **延伸阶段 5（金融报文鉴权、拜占庭博弈与供应链治理）**：[专题五总导图：现代社会与金融/科技运转的隐性机制](../05-society-finance/00-society-finance-index.md) (`soc-00-index`) —— 将本专题的 PKI 数字签名、零信任对抗假设与软件供应链防线，进一步延伸至 SWIFT 清算鉴权、BFT/PoS 抗女巫博弈与开源许可证/芯片硬件供应链治理。
- **延伸阶段 6（Web 边缘防滥用与合法机器人密码学身份）**：[专题六总导图：现代 Web 数据采集工程、Bot 防护架构与合规 RAG 入库链](../06-web-data-and-anti-abuse/00-web-data-index.md) (`web-00-index`) —— 将本专题的 TLS 握手与检测分层思维延伸至 Web 边缘防滥用、隐私盲签名通行证与合法机器人身份声明协议。
