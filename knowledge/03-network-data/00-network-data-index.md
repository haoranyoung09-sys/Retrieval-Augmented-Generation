---
id: net-00-index
title: 领域三索引：网络协议与 Web 数据工程
stage: 3
domain: network-data
status: complete
difficulty: intermediate
tags: [network, tcp, quic, bgp, dns, nat, wireguard, vps, reverse-proxy, crawling, rag-ingestion, index]
prerequisites: [atlas-00-radar]
related: [net-00a-networking-tcpip-http-foundations, net-01-tcp-udp-congestion-quic, net-02-bgp-dns-nat-traversal, net-03-vps-netstack-reverse-proxy, web-01-compliant-crawling-rag-ingestion, ai-00-index, sys-00-index, sec-00-index, cw3-00-index, soc-00-index, found-00-index, swe-00-index]
summary: 领域三（网络协议与 Web 数据工程）文档索引：涵盖 TCP/IP 与 HTTP 基础（00a），以及传输层拥塞与 QUIC、公网路由 BGP/DNS/NAT、VPS 网络栈与反向代理及合规 Web 采集入库（01–04）。
---

# 领域三索引：网络协议与 Web 数据工程

本目录覆盖从链路封装、IP 子网、TCP 握手与 HTTP 协议基础，到拥塞控制与 QUIC、BGP/DNS/NAT 穿透、VPS 网络栈治理及合规 Web 数据采集的技术链条。

## 1. 知识结构图

```mermaid
flowchart LR
    F0["00a 计算机网络与 Web 协议基础<br/>OSI-TCP/IP / CIDR / 三次握手 / DNS-HTTP-SSE"] --> N1["01 传输层拥塞与 QUIC<br/>BDP / BBR / HOL / HTTP/3"]
    N1 --> N2["02 公网路由与组网<br/>BGP / DNSSEC / NAT 打洞 / WireGuard"]
    N2 --> N3["03 VPS 网络栈与反向代理<br/>Netfilter / conntrack / SNI / SSE"]
    N3 --> N4["04 合规 Web 采集与 RAG 入库<br/>robots.txt / ETag 304 / SimHash 去噪"]
```

## 2. 文档清单

| 编号 | 层级 | 文档 | 覆盖内容 |
| :---: | :---: | :--- | :--- |
| 00a | 基础 | [计算机网络与 Web 协议基础](00a-networking-tcpip-and-http-foundations.md) | 分层封装、MAC/ARP/MTU、IPv4 CIDR 与最长前缀匹配、TCP 握手/滑动窗口 vs UDP、DNS 记录、HTTP 语义/状态码/SSE/WebSocket |
| 01 | 进阶 | [TCP/UDP 拥塞控制、队头阻塞与 QUIC 演进](01-tcp-udp-congestion-and-quic.md) | BDP 带宽时延积、Bufferbloat、CUBIC vs BBR、两层 HOL、QUIC/HTTP/3、0-RTT 与连接迁移 |
| 02 | 进阶 | [公网路由、DNS 权威链与 NAT 穿透组网底层机制](02-bgp-dns-and-nat-traversal.md) | AS/BGP 策略选路、Anycast/RPKI、DNS/ECS/DoH/DNSSEC、CGNAT/STUN/TURN/ICE、WireGuard 与 DERP |
| 03 | 进阶 | [VPS 生产网络栈、Netfilter/Conntrack 与反向代理流量治理](03-vps-netstack-and-reverse-proxy.md) | Netfilter 与 Docker 绕过 UFW、`nf_conntrack`、SYN/Accept 队列、`TIME_WAIT`、SNI/ALPN/ECH、SSE 流式缓冲 |
| 04 | 进阶 | [合规网络采集工程、增量调度与 RAG 语料清洗入库链](04-compliant-web-crawling-and-rag-ingestion.md) | API/RSS/Sitemap 优先、RFC 9309 `robots.txt`、URL Frontier 限速、`ETag`/304、SimHash/MinHash 与 DOM 去噪 |

- **配套脚本模板**：[scripts/polite_crawler_template.py](../../scripts/polite_crawler_template.py)

## 3. 关联领域

- **全局入口**：[跨领域知识总览](../00-atlas/00-unknown-unknowns-radar.md) · [全量文档索引](../00-atlas/01-five-stage-roadmap.md)
- **其他领域**：
  - [领域一：AI 与大模型](../01-ai-llm/00-ai-llm-index.md)
  - [领域二：计算机系统、编译与数据库](../02-systems-compilers/00-systems-compilers-index.md)
  - [领域四：信息安全与密码学](../04-security-trust/00-security-trust-index.md)
  - [领域五：分布式系统与 Web3](../05-distributed-web3/00-distributed-web3-index.md)
  - [领域六：金融清算与市场微观结构](../06-finance-markets/00-finance-markets-index.md)
  - [领域七：能源电力与半导体产业](../07-energy-industry/00-energy-industry-index.md)
  - [领域八：软件架构、前后端工程与上线边界](../08-software-engineering/00-software-engineering-index.md)
