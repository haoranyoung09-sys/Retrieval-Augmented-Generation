---
id: net-00-index
title: 领域三索引：网络协议与 Web 数据工程
stage: 3
domain: network-data
status: complete
difficulty: intermediate
tags: [network, tcp, quic, bgp, dns, nat, wireguard, vps, reverse-proxy, crawling, rag-ingestion, cdn, grpc, graphql, webrtc, vpc, load-balancing, service-mesh, wireless, index, mindmap]
prerequisites: [atlas-00-radar]
related: [net-00a-networking-tcpip-http-foundations, net-01-tcp-udp-congestion-quic, net-02-bgp-dns-nat-traversal, net-03-vps-netstack-reverse-proxy, web-01-compliant-crawling-rag-ingestion, net-05-cdn-api-protocols-webrtc, net-06-cloud-vpc-lb-mesh-wireless, ai-00-index, sys-00-index, sec-00-index, cw3-00-index, soc-00-index, found-00-index, swe-00-index, math-00-index]
summary: 领域三（网络协议与 Web 数据工程）文档索引与思维导图：涵盖 TCP/IP 与 HTTP 基础（00a），以及拥塞控制与 QUIC、BGP/DNS/NAT、VPS 网络栈与反代、合规 Web 采集、CDN 边缘/API 协议与 WebRTC、以及云 VPC/负载均衡/Service Mesh 与无线网络物理（01–06）。
---

# 领域三索引：网络协议与 Web 数据工程

本目录覆盖从链路封装、IP 子网、TCP 握手与 HTTP 协议基础，到拥塞控制与 QUIC、BGP/DNS/NAT 穿透、VPS 网络栈治理、合规 Web 数据采集，以及 CDN 边缘网络、REST/gRPC/GraphQL 协议与 WebRTC 实时通信的完整网络链条。

## 1. 领域思维导图

```mermaid
mindmap
  root((03 网络协议与 Web 数据工程))
    协议基石
      00a 计算机网络与 HTTP 基础 — 分层封装 · CIDR 与最长前缀 · ARP 与 MTU · 三次握手 · HTTP 与 SSE
    传输层与公网底层
      01 传输层拥塞与 QUIC — BDP 带宽时延积 · Bufferbloat · CUBIC vs BBR · 两层队头阻塞 · QUIC 与 0-RTT
      02 公网路由、DNS 与 NAT 穿透 — AS 与 BGP 策略选路 · Anycast 与 RPKI · DNSSEC 与 DoH · CGNAT 与 ICE · WireGuard 与 DERP
    服务端接入与边缘应用
      03 VPS 网络栈与反向代理 — Netfilter 与 Docker 绕过 UFW · nf_conntrack · SYN 与 Accept 队列 · SNI 与 ECH · SSE 缓冲
      05 CDN 边缘、API 协议与 WebRTC — Edge PoP 与回源盾 · 缓存投毒 · REST vs gRPC vs GraphQL · SFU 与 DTLS-SRTP
      06 云 VPC、负载均衡、Mesh 与无线 — VXLAN 与 MTU 黑洞 · Maglev 与 DSR · Ambient Mesh · Wi-Fi CSMA 与 5G RRC 耗电
    Web 数据采集工程
      04 合规 Web 采集与 RAG 入库 — RFC 9309 robots.txt · URL Frontier 限速 · ETag 304 · SimHash 去重 · DOM 去噪
```

## 2. 因果思维演进链（从单跳传输到全球边缘与应用流）

```mermaid
flowchart LR
    F0["00a 网络与 HTTP 基础<br/>CIDR / 三次握手 / DNS / HTTP"] -->|"高带宽高延迟下传统 TCP 吞吐崩塌"| N1["01 传输层拥塞与 QUIC<br/>BDP / BBR / HOL / HTTP/3"]
    N1 -->|"跨运营商路由绕路与公网地址耗尽"| N2["02 BGP、DNS 与 NAT 穿透<br/>Anycast / RPKI / ICE / WireGuard"]
    N2 -->|"流量抵达宿主机后的内核与代理瓶颈"| N3["03 VPS 网络栈与反向代理<br/>Netfilter / conntrack / SNI / SSE"]
    N2 -->|"全球就近接入与 UDP 打洞进入应用层"| N5["05 CDN 边缘、API 与 WebRTC<br/>Origin Shield / gRPC-GraphQL / SFU"]
    N3 -->|"边缘反代缓存与 L7 协议治理协同"| N5
    N3 -->|"从单机反代迈向云内 VPC 与东西向治理"| N6["06 云 VPC、LB、Mesh 与无线<br/>VXLAN-MTU / Maglev-DSR / Ambient / 5G RRC"]
    N1 -->|"无线空口损耗与切换催生 QUIC 迁移"| N6
    N3 -->|"规范化消费外部公网内容入库"| N4["04 合规 Web 采集与 RAG 入库<br/>robots.txt / ETag 304 / SimHash"]
```

## 3. 文档清单与排障推理路径

| 编号 | 层级 | 文档 | 覆盖内容 |
| :---: | :---: | :--- | :--- |
| 00a | 基础 | [计算机网络与 Web 协议基础](00a-networking-tcpip-and-http-foundations.md) | 分层封装、MAC/ARP/MTU、IPv4 CIDR 与最长前缀匹配、TCP 握手/滑动窗口 vs UDP、DNS 记录、HTTP 语义/状态码/SSE/WebSocket |
| 01 | 进阶 | [TCP/UDP 拥塞控制、队头阻塞与 QUIC 演进](01-tcp-udp-congestion-and-quic.md) | BDP 带宽时延积、Bufferbloat、CUBIC vs BBR、两层 HOL、QUIC/HTTP/3、0-RTT 与连接迁移 |
| 02 | 进阶 | [公网路由、DNS 权威链与 NAT 穿透组网底层机制](02-bgp-dns-and-nat-traversal.md) | AS/BGP 策略选路、Anycast/RPKI、DNS/ECS/DoH/DNSSEC、CGNAT/STUN/TURN/ICE、WireGuard 与 DERP |
| 03 | 进阶 | [VPS 生产网络栈、Netfilter/Conntrack 与反向代理流量治理](03-vps-netstack-and-reverse-proxy.md) | Netfilter 与 Docker 绕过 UFW、`nf_conntrack`、SYN/Accept 队列、`TIME_WAIT`、SNI/ALPN/ECH、SSE 流式缓冲 |
| 04 | 进阶 | [合规网络采集工程、增量调度与 RAG 语料清洗入库链](04-compliant-web-crawling-and-rag-ingestion.md) | API/RSS/Sitemap 优先、RFC 9309 `robots.txt`、URL Frontier 限速、`ETag`/304、SimHash/MinHash 与 DOM 去噪 |
| 05 | 进阶 | [现代应用传输与边缘网络：CDN 边缘加速、API 协议选型与 WebRTC 实时通信](05-cdn-edge-networking-api-protocols-and-realtime-media.md) | Edge PoP 与 Origin Shield、回源合并与缓存投毒、REST/gRPC/GraphQL 权衡与 L4 粘连陷阱、WebRTC SDP/ICE/SFU/GCC |
| 06 | 进阶 | [云上东西向网络、L4/L7 负载均衡、Service Mesh 与移动无线网络物理](06-cloud-vpc-load-balancing-service-mesh-and-wireless.md) | VPC VXLAN/Geneve 与 MTU 黑洞、ECMP/Maglev/DSR 与 Envoy LB、Sidecar vs Ambient Mesh、Wi-Fi CSMA/CA 与 4G/5G RRC 状态机耗电 |

- **配套脚本模板**：[scripts/polite_crawler_template.py](../../scripts/polite_crawler_template.py)

### 典型实战思维链（按问题直达）

- **跨洋访问慢 / 随机断流 / 流式卡顿排查链**：`02`（查 BGP 绕路与 DNS ECS 调度偏移）→ `01`（查 BDP 窗口不足与 CUBIC Bufferbloat，切 BBR+fq / QUIC）→ `03`（查 `nf_conntrack` 满、Accept 队列溢出、`proxy_buffering on` 截留 SSE）。
- **全球静态/API 加速与防回源雪崩链**：`05`（Anycast PoP + Origin Shield + Request Coalescing + SWR + 防缓存投毒/欺骗）→ `03`（源站反向代理 Keep-Alive 与头部隔离）→ `sec-02`（TLS 1.3 证书链）。
- **实时音视频/P2P 组网设计链**：`02`（对称型 NAT 与 STUN/TURN/ICE 打洞原理）→ `05`（WebRTC DTLS-SRTP + SFU Simulcast + GCC/Jitter Buffer）→ `01`（UDP 避免 TCP 队头阻塞）。

## 4. 关联领域

- **全局入口**：[跨领域知识总览](../00-atlas/00-unknown-unknowns-radar.md) · [全量文档索引](../00-atlas/01-five-stage-roadmap.md)
- **其他领域**：
  - [领域一：AI 与大模型](../01-ai-llm/00-ai-llm-index.md)
  - [领域二：计算机系统、编译与数据库](../02-systems-compilers/00-systems-compilers-index.md)
  - [领域四：信息安全与密码学](../04-security-trust/00-security-trust-index.md)
  - [领域五：分布式系统与 Web3](../05-distributed-web3/00-distributed-web3-index.md)
  - [领域六：金融清算与市场微观结构](../06-finance-markets/00-finance-markets-index.md)
  - [领域七：能源电力与半导体产业](../07-energy-industry/00-energy-industry-index.md)
  - [领域八：软件架构、前后端工程与上线边界](../08-software-engineering/00-software-engineering-index.md)
  - [领域九：应用统计、排队论、控制论与决策科学](../09-math-stats-decisions/00-math-stats-decisions-index.md)
