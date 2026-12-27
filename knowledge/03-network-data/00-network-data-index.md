---
id: net-00-index
title: 领域三总导图：现代网络协议、基础设施与 Web 数据工程完整体系
stage: 3
domain: network-data
status: complete
difficulty: intermediate
tags: [network, tcp, quic, bgp, dns, nat, wireguard, vps, reverse-proxy, crawling, rag-ingestion, index]
prerequisites: [atlas-00-radar]
related: [net-00a-networking-tcpip-http-foundations, net-01-tcp-udp-congestion-quic, net-02-bgp-dns-nat-traversal, net-03-vps-netstack-reverse-proxy, web-01-compliant-crawling-rag-ingestion, ai-00-index, sys-00-index, sec-00-index, cw3-00-index, soc-00-index, found-00-index]
summary: 领域三（现代网络与 Web 数据工程）总导图：整合 TCP/IP 分层与 HTTP 基础底座（00a），以及传输层 BBR/QUIC、公网路由 BGP/DNS/NAT、VPS 反代治理与合规 Web 采集入库链（01–04）共 5 篇专题。
---

# 领域三总导图：现代网络协议、基础设施与 Web 数据工程完整体系

> 本目录从**以太网/IP 子网/TCP 握手/HTTP 语义**出发，一路深入**拥塞控制、BGP 与 NAT 打洞、生产 VPS 反向代理治理与合规 Web 语料采集工程**。

## 1. 领域因果逻辑图

```mermaid
flowchart LR
    F0["00a 计算机网络与 Web 协议基础<br/>OSI-TCP/IP / CIDR / 三次握手 / DNS-HTTP-SSE"] --> N1["01 传输层深水区<br/>BDP / BBR / HOL / QUIC"]
    N1 --> N2["02 公网路由与组网<br/>BGP / DNSSEC / NAT 打洞 / WireGuard"]
    N2 --> N3["03 VPS 网络栈与反向代理<br/>Netfilter / conntrack / SNI / SSE"]
    N3 --> N4["04 合规 Web 采集与 RAG 入库<br/>robots.txt / ETag 304 / SimHash 去噪"]
```

## 2. 专题导航

| 编号 | 层级 | 文档 | 核心机制与知识主干 |
| :---: | :---: | :--- | :--- |
| 00a | 基础底座 | [计算机网络与 Web 协议基础](00a-networking-tcpip-and-http-foundations.md) | 分层封装、MAC/ARP/MTU、IPv4 CIDR 与最长前缀匹配、TCP 握手/滑动窗口 vs UDP、DNS 记录、HTTP 语义/状态码/SSE/WebSocket |
| 01 | 进阶深潜 | [传输层深水区：TCP/UDP 拥塞控制、队头阻塞与 QUIC 演进链](01-tcp-udp-congestion-and-quic.md) | BDP 带宽时延积、Bufferbloat、CUBIC vs BBR、两层 HOL、QUIC/HTTP/3、0-RTT 与连接迁移 |
| 02 | 进阶深潜 | [公网路由、DNS 权威链与 NAT 穿透组网底层机制](02-bgp-dns-and-nat-traversal.md) | AS/BGP 策略选路、Anycast/RPKI、DNS/ECS/DoH/DNSSEC、CGNAT/STUN/TURN/ICE、WireGuard 与 DERP |
| 03 | 进阶深潜 | [VPS 生产网络栈、Netfilter/Conntrack 与反向代理流量治理](03-vps-netstack-and-reverse-proxy.md) | Netfilter 与 Docker 绕过 UFW、`nf_conntrack`、SYN/Accept 队列、`TIME_WAIT`、SNI/ALPN/ECH、SSE 流式缓冲 |
| 04 | 进阶深潜 | [合规网络采集工程、增量调度与 RAG 语料清洗入库链](04-compliant-web-crawling-and-rag-ingestion.md) | API/RSS/Sitemap 优先、RFC 9309 `robots.txt`、URL Frontier 限速、`ETag`/304、SimHash/MinHash 与 DOM 去噪 |

> **配套可运行模板**：[scripts/polite_crawler_template.py](../../scripts/polite_crawler_template.py)

## 3. 跨领域联动

- **全局入口**：[全局“未知的未知”知识总地图](../00-atlas/00-unknown-unknowns-radar.md) · [知识库演进清单](../00-atlas/01-five-stage-roadmap.md)
- **相邻领域**：
  - [领域一：AI / 大模型与极致压缩](../01-ai-llm/00-ai-llm-index.md)（RAG 语料源头与流式输出）
  - [领域二：计算机系统、编译与数据库内核](../02-systems-compilers/00-systems-compilers-index.md)（`epoll`/`io_uring`/eBPF/PostgreSQL）
  - [领域四：安全、密码学与信任边界](../04-security-trust/00-security-trust-index.md)（TLS/mTLS 与 Web Bot 防护架构）
  - [领域五：分布式共识与 Web3 全栈](../05-distributed-web3/00-distributed-web3-index.md)
  - [领域六：现代金融与市场微观结构](../06-finance-markets/00-finance-markets-index.md)
  - [领域七：能源电网与半导体产业](../07-energy-industry/00-energy-industry-index.md)
