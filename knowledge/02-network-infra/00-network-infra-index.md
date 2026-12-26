---
id: net-00-index
title: 专题二总导图：现代网络、基础设施与后端底层完整因果链
stage: 2
domain: network-infra
status: complete
difficulty: advanced
tags: [network, infrastructure, tcp, udp, quic, bgp, dns, nat, wireguard, vps, nginx, postgresql, supabase, index, logic-chain]
prerequisites: [atlas-00-radar, atlas-01-roadmap]
related: [net-01-tcp-udp-congestion-quic, net-02-bgp-dns-nat-traversal, net-03-vps-netstack-reverse-proxy, net-04-postgres-supabase-internals, ai-00-index, ai-05-modern-rag, sec-00-index, sys-00-index, soc-00-index, web-00-index, found-00-index, cw3-00-index]
summary: 串联现代互联网与后端系统从传输层拥塞控制与 QUIC、公网 BGP 路由与 DNS/NAT 穿透组网、VPS Linux 网络栈与反向代理治理，到 PostgreSQL 存储引擎与 Supabase 架构内核的四层完整因果链。
---

# 专题二总导图：现代网络、基础设施与后端底层完整因果链

> **本专题阅读定位**：网上随手可查的“TCP 三次握手背诵、子网掩码换算、Nginx 入门配置、SQL 增删改查”这里全部跳过。本专题直接潜入真实开发和运维中最容易遭遇“抽象泄漏”的四层深水机制——当你遇到**跨洋链路跑不满带宽、两台联网设备死活无法 P2P 直连、VPS CPU 很低却随机丢包、AI 流式输出卡死成整块、Supabase 前端查表静默返回空数组或高并发打爆连接数**时，答案几乎都藏在这四层接缝里。

## 1. 现代网络与后端底层的四层因果总图

```mermaid
flowchart TB
    L1["01 传输层深水区：TCP/UDP 拥塞控制与 QUIC<br/>BDP 带宽时延积 / Bufferbloat / CUBIC vs BBR<br/>传输层队头阻塞 / QUIC 连接迁移与 0-RTT"]
    L2["02 公网路由、DNS 权威链与 NAT 穿透组网<br/>AS 与 BGP 策略路由 / Anycast / RPKI<br/>DNS 递归链与 DoH-DoT-ECS / CGNAT / STUN-TURN-ICE / WireGuard-DERP"]
    L3["03 VPS 生产网络栈与反向代理流量治理<br/>Netfilter 五钩子 / nftables / conntrack 连接追踪表<br/>SYN 与 Accept 队列 / TLS 终止与 SNI-ALPN / SSE 缓冲坑与热重载"]
    L4["04 现代后端与数据库内核：PostgreSQL 与 Supabase<br/>B+Tree vs LSM-Tree / 堆表与 HOT / MVCC 与 Vacuum 膨胀<br/>WAL 崩溃恢复与 CDC 复制槽 / PostgREST / JWT+RLS / Supavisor 连接池"]
    AI5["跨阶段联动：专题一 05 现代生产级 RAG<br/>pgvector + tsvector + RLS 实现多租户权限隔离检索<br/>SSE 与 HTTP/2-QUIC 支撑低延迟流式生成"]

    L1 -->|"拥塞控制与多路复用边界<br/>决定跨公网高延迟链路吞吐上限"| L2
    L2 -->|"BGP 绕路、DNS 调度与 NAT/隧道<br/>决定流量能否以最低跳数抵达 VPS 边缘"| L3
    L3 -->|"conntrack、全连接队列与反代连接池<br/>决定高并发请求能否稳定进入后端与数据库"| L4
    L4 -.->|"原生数据库内核权限与混合索引<br/>支撑生产级多租户 RAG 落地"| AI5
```

## 2. 为什么这四层必须打通（直击真实工程认知断层）

大多数工程师在自建 VPS、做音视频/P2P 组网或使用 Supabase 类现代 BaaS 平台时，往往卡死在以下四个“跨层断层”上：

1. **把网速慢归咎于“带宽不够”，不知物理上限由 BDP 与拥塞控制算法决定**：
   - 千兆宽带连跨洋服务器只有 2MB/s，根因往往不是线路限速，而是深缓冲队列引发 **Bufferbloat（缓冲膨胀）**、丢包驱动的 **CUBIC** 在 1% 随机丢包下把窗口腰斩，以及 **HTTP/2 下层 TCP 队头阻塞**把所有并发流一同冻住。理解 **BBR** 与 **QUIC / HTTP/3** 才能从根源破局。→ 见 [01-tcp-udp-congestion-and-quic.md](./01-tcp-udp-congestion-and-quic.md)
2. **以为互联网靠“最短路径”连通、靠“公网 IP”直连，不知现代公网由商业策略与多层 NAT 统治**：
   - **BGP** 追求商业结算最优（省钱优先于物理距离），导致跨网绕路；**DNS** 若缺少 **EDNS Client Subnet** 会把用户指到千里之外的节点；IPv4 枯竭催生 **CGNAT 与对称型 NAT**，逼出 **STUN/TURN/ICE 打洞**与 **WireGuard + DERP** 覆盖网架构。→ 见 [02-bgp-dns-and-nat-traversal.md](./02-bgp-dns-and-nat-traversal.md)
3. **以为部署 VPS 就是“装个 Nginx 配上证书”，不知 Linux 内核连接追踪与反代缓冲暗礁**：
   - Docker 为什么会无视 UFW 防火墙直接暴露端口？CPU 才 15% 为何大量新请求随机超时？接了大模型的 SSE 流式接口为何卡 10 秒才整段吐字？背后全是 **Netfilter 钩子顺序、`nf_conntrack` 表满、全连接队列溢出、`TIME_WAIT` 端口耗尽与 `proxy_buffering` 缓冲机制**。→ 见 [03-vps-netstack-and-reverse-proxy.md](./03-vps-netstack-and-reverse-proxy.md)
4. **把 Supabase 当成“前端直连的玩具黑盒”，不知其底层是工业级 PostgreSQL 内核组合**：
   - Supabase 的真正威力不是“少写接口”，而是用 **PostgREST + GoTrue JWT Claims + PostgreSQL RLS** 把鉴权下沉到数据库规划器，用 **WAL 逻辑复制槽**驱动实时订阅，用 **Supavisor 事务级连接池**扛住 Serverless 并发。不懂 **MVCC、Vacuum 膨胀、HOT 更新、RLS 性能陷阱与 Transaction Pooling 限制**，一旦上量立刻翻车。→ 见 [04-postgres-and-supabase-internals.md](./04-postgres-and-supabase-internals.md)

## 3. 本专题阅读与检索导航

| 序号 | 文档 ID | 核心议题 | 解决的关键工程/认知盲区 |
| :---: | :--- | :--- | :--- |
| 01 | `net-01-tcp-udp-congestion-quic` | [传输层深水区：TCP/UDP 拥塞控制与 QUIC](./01-tcp-udp-congestion-and-quic.md) | BDP 带宽时延积、Bufferbloat、CUBIC vs BBR、两层 HOL 阻塞、QUIC 连接迁移与 0-RTT 边界 |
| 02 | `net-02-bgp-dns-nat-traversal` | [公网路由、DNS 权威链与 NAT 穿透组网](./02-bgp-dns-and-nat-traversal.md) | AS/BGP 策略路由与 Anycast/RPKI、DNS 权威链与 DoH/DoT/ECS、CGNAT/对称型 NAT 打洞、WireGuard 与 DERP |
| 03 | `net-03-vps-netstack-reverse-proxy` | [VPS 生产网络栈与反向代理流量治理](./03-vps-netstack-and-reverse-proxy.md) | Netfilter 五钩子与 Docker 绕过 UFW、`nf_conntrack`、SYN/Accept 队列、TLS 终止与 SNI/ALPN/ECH、SSE 流式缓冲与优雅重载 |
| 04 | `net-04-postgres-supabase-internals` | [现代后端与数据库内核：PostgreSQL 与 Supabase](./04-postgres-and-supabase-internals.md) | B+Tree vs LSM-Tree、堆表与 HOT、MVCC/快照隔离/Vacuum 膨胀、WAL 崩溃恢复与 CDC 复制槽、PostgREST/RLS/Supavisor 与多租户 RAG |

## 4. 跨阶段知识连接

- **返回全局雷达与演进蓝图**：[全局“未知的未知”知识总地图](../00-atlas/00-unknown-unknowns-radar.md) (`atlas-00-radar`)、[五阶段个人知识库演进清单](../00-atlas/01-five-stage-roadmap.md) (`atlas-01-roadmap`)
- **回连阶段 1（AI / RAG）**：[专题一总导图：AI / 大模型深层原理完整因果链](../01-ai-llm/00-ai-llm-index.md) (`ai-00-index`) 与 [现代 RAG 深层架构、检索底层与幻觉控制](../01-ai-llm/05-modern-rag-retrieval-and-hallucination-control.md) (`ai-05-modern-rag`) —— 理解生产级 RAG 如何落地到 PostgreSQL (`pgvector` + RLS) 与流式反向代理层。
- **延伸阶段 3（安全与密码学）**：[专题三总导图：网络安全与攻防底层认知](../03-security-trust/00-security-trust-index.md) (`sec-00-index`) —— 本专题的 TLS 终止、JWT Claims、RLS 权限边界与 DNSSEC/RPKI 信任根，已在阶段 3 进一步上升为完整的密码学工程链与零信任威胁建模。
- **延伸阶段 4（系统内核与容器/eBPF 底座）**：[专题四总导图：现代计算机系统与算力硬件栈](../04-systems-hardware/00-systems-hardware-index.md) (`sys-00-index`) —— 从本专题的 Nginx 事件循环、Docker/Netfilter/conntrack 与 PostgreSQL 落盘，进一步下探到 `epoll`/`io_uring`、Page Cache 脏页/`fsync`、Linux Namespaces/Cgroups v2 与 eBPF XDP/Cilium。
- **延伸阶段 5（分布式共识、清算账本与互联网标准权）**：[专题五总导图：现代社会与金融/科技运转的隐性机制](../05-society-finance/00-society-finance-index.md) (`soc-00-index`) —— 将本专题的广域网延迟分区、PostgreSQL 事务隔离与 IETF 协议演进，进一步延伸至 CAP/PACELC、Raft/BFT 共识、金融复式总账与云厂商出网费锁定博弈。
