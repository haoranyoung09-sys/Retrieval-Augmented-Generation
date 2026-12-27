---
id: net-00a-networking-tcpip-http-foundations
title: 计算机网络与 Web 协议基础：分层封装、IP 子网路由、TCP/UDP 与 HTTP 全景
stage: 3
domain: network-data
status: complete
difficulty: foundational
tags: [osi-model, tcp-ip, ethernet, arp, cidr, subnetting, ipv6, tcp-handshake, sliding-window, udp, dns-records, http, rest, websocket, sse, dom]
prerequisites: [net-00-index]
related: [net-01-tcp-udp-congestion-quic, net-02-bgp-dns-nat-traversal, net-03-vps-netstack-reverse-proxy, web-01-compliant-crawling-rag-ingestion, sec-00a-security-crypto-web-foundations]
summary: 构建从物理链路到现代 Web 应用的完整网络基础知识骨架：OSI 与 TCP/IP 分层封装、以太网 MAC/ARP 与交换机路由器分工、IPv4 CIDR 子网划分与最长前缀匹配、TCP 三次握手/四次挥手/滑动窗口与 UDP 对比、DNS 基础记录类型、HTTP 请求响应语义/状态码/缓存头，以及 REST/WebSocket/SSE 与 HTML DOM 数据模型。
---

# 计算机网络与 Web 协议基础：分层封装、IP 子网路由、TCP/UDP 与 HTTP 全景

## 0. 知识定位：打牢协议栈主干 → 看透拥塞控制、BGP 与生产网络深坑

| 本篇系统沉淀的核心底座（基础主干） | 直接衔接的下游高阶专题（进阶深挖） |
| :--- | :--- |
| 分层封装、MAC/ARP/MTU、IPv4 CIDR 子网与最长前缀匹配、TCP 三次握手/可靠传输/滑动窗口与 UDP 对比 | [01｜TCP/UDP 拥塞控制与 QUIC](01-tcp-udp-congestion-and-quic.md)（BDP、Bufferbloat、BBR、HOL、HTTP/3）、[02｜BGP/DNS/NAT 穿透](02-bgp-dns-and-nat-traversal.md) |
| Socket 五元组、DNS 基础记录（A/AAAA/CNAME/MX/TXT）、HTTP/1.1 请求响应、状态码、Keep-Alive 与头字段 | [03｜VPS 网络栈与反向代理](03-vps-netstack-and-reverse-proxy.md)（Netfilter、conntrack、SNI/ALPN、SSE 缓冲） |
| HTTP 语义与幂等性、缓存控制、REST/JSON、HTML DOM 树、WebSocket 与 SSE 流式通信基础 | [04｜合规 Web 采集与 RAG 语料入库](04-compliant-web-crawling-and-rag-ingestion.md)（Sitemap、ETag 304、DOM 去噪） |

## 1. 知识导图与协议栈封装流

```mermaid
flowchart TB
    subgraph STACK["TCP/IP 四层封装与解封装"]
        APP["应用层 Application<br/>HTTP / DNS / WebSocket / SSE / JSON-HTML"]
        TRANS["传输层 Transport<br/>TCP 端口+序列号可靠字节流 vs UDP 无连接报文"]
        NET["网络层 Internet<br/>IPv4 CIDR / IPv6 / 路由表最长前缀匹配 / MTU"]
        LINK["链路层 Link<br/>以太网帧 Ethernet / MAC 地址 / ARP / 交换机"]
        APP --> TRANS --> NET --> LINK
    end

    subgraph WEB["Web 应用与数据交互范式"]
        REQ["请求-响应模型<br/>HTTP 方法 / 幂等性 / 状态码 2xx-5xx"]
        CACHE["无状态与缓存<br/>Cookie / Cache-Control / 条件请求"]
        PUSH["实时与结构化数据<br/>WebSocket 双向全双工 / SSE 单向推送 / HTML DOM"]
        REQ --> CACHE --> PUSH
    end

    APP --> REQ
```

---

## 2. 分层抽象、链路寻址与 IP 子网路由基础

### 2.1 分层封装思想：MAC 地址、ARP 与交换机 vs 路由器

互联网能够同时兼容光纤、Wi-Fi、5G 蜂窝网与成千上万种上层软件，全靠**严格的分层封装（Encapsulation）**：应用数据每向下一层就包裹一层协议头（Header），到达对端再自底向上逐层剥离，各层只依赖相邻接口。工程实践以 **TCP/IP 四层模型**（链路层、网络层、传输层、应用层）为核心，对应教学上的 OSI 七层模型（将应用层细分为会话、表示、应用三层，链路层拆为物理与数据链路层）。

- **为什么有了 IP 地址还需要 MAC 地址？** 两者解决不同范围的寻址问题：**IP 地址**是逻辑上的全局目的地（类似“寄件人到收件人的省市街道地址”，跨网络全程不变），而 **MAC 地址**是网卡出厂烧录的 48 位局域网物理地址（类似“下一站快递员是谁”，每经过一台路由器都会更换为下一跳网卡的 MAC）。
- **ARP（地址解析协议）与设备分工**：同一局域网内主机知道目标（或默认网关）的 IP，但不知道其 MAC 时，广播发送 ARP 请求“谁拥有这个 IP？请告诉我你的 MAC”，获得回复后写入本地 ARP 缓存表。**二层交换机（Switch）**学习端口与 MAC 映射表在局域网内精确转发以太网帧；**三层路由器（Router）**则剥离链路帧头，检查 IP 包目的地址并查路由表决定转发到哪一个下一跳接口。以太网帧载荷上限通常为 **1500 字节（MTU，最大传输单元）**，超过该长度的 IP 分组要么在发送端按 MSS 切分，要么在链路中被迫分片或触发路径 MTU 发现（PMTUD）。

### 2.2 IPv4 CIDR 子网划分、私网地址与最长前缀匹配

IPv4 地址是 32 位无符号整数（约 42.9 亿个，点分十进制如 `192.168.1.10`）。现代网络淘汰了老旧的 A/B/C 类固定划分，统一采用 **CIDR（无类别域间路由，如 `10.20.0.0/16`）**：斜杠后的前缀长度 `/n` 表示高 $n$ 位是**网络号（Network Prefix）**，低 $32-n$ 位是**主机号（Host ID）**，该子网共有 $2^{32-n}$ 个地址（通常扣除全 0 网络地址与全 1 广播地址）。

- **公网与私有地址（RFC 1918）**：由于 IPv4 地址早已耗尽，IANA 划出三段无需公网路由的私有地址供局域网与企业内网自由复用——`10.0.0.0/8`、`172.16.0.0/12` 与 `192.168.0.0/16`（另有 `127.0.0.0/8` 本机回环地址），内网主机访问公网需经网关做地址转换（NAT）。下一代 **IPv6** 将地址扩展至 **128 位**（十六进制冒号表示，如 `2001:db8::1`），从根本上消除了地址枯竭问题。
- **路由表与最长前缀匹配（Longest Prefix Match, LPM）**：路由器收到 IP 数据包时，将目的 IP 与路由表中所有条目的子网掩码逐一按位与比对；若同时命中多条规则（例如同时命中默认路由 `0.0.0.0/0`、`10.0.0.0/8` 和 `10.20.3.0/24`），路由器永远选择**前缀位数最长、最具体**的那一条（`/24`）作为转发出口。

---

## 3. 传输层核心基础：Socket、TCP 可靠字节流与 UDP 报文

### 3.1 端口、Socket 五元组与 TCP vs UDP 本质对比

IP 协议只负责把数据包从一台主机尽力而为（Best-Effort）送到另一台主机，既不保证顺序、也不保证不丢包，更不知道该交给主机上的哪一个进程。传输层引入 **16 位端口号（0–65535，其中 0–1023 为 HTTP 80 / HTTPS 443 / SSH 22 等知名端口）** 实现进程级复用。操作系统通过**五元组（协议、源 IP、源端口、目的 IP、目的端口）**唯一标识一条网络连接（Socket）。

| 维度 | TCP（传输控制协议） | UDP（用户数据报协议） |
| :--- | :--- | :--- |
| 连接与语义 | 面向连接、全双工、**无消息边界的可靠字节流** | 无连接、**保留消息边界的独立数据报** |
| 头部与开销 | 至少 20 字节头部；需握手建立状态机 | 仅 8 字节极简头部（源/目的端口、长度、校验和） |
| 可靠与顺序 | 序列号排序、ACK 确认、超时重传、流量与拥塞控制 | 不重传、不排序、丢包与乱序交由应用层自行决定 |
| 典型场景 | Web/HTTP、数据库、SSH、文件传输、可靠 API | DNS 查询、实时音视频/游戏、广播、以及承载新一代加密传输协议 |

### 3.2 TCP 三次握手、四次挥手与滑动窗口机制

1. **为什么建连必须“三次握手（Three-Way Handshake）”而非两次？**
   - `SYN`（客户端发送初始序列号 `ISN_c`）→ `SYN-ACK`（服务端确认 `ISN_c + 1` 并发送自己的 `ISN_s`）→ `ACK`（客户端确认 `ISN_s + 1`）。
   - 三次握手是**双向确认双方发送与接收能力正常、同步双向初始序列号、并防止网络中滞留的过期历史 `SYN` 报文导致服务端误开空连接**的理论最小交互次数。
2. **为什么断连需要“四次挥手（Four-Way Teardown）”？**
   - TCP 是全双工信道，两个方向的发送通道可以独立关闭：主动关闭方发 `FIN`（表示“我发完了，但还能收”），被动方先回 `ACK` 确认，等自己剩余数据发完后再发 `FIN`，主动方回最后一个 `ACK` 并短暂等待以确保对端收到（避免最后一个 `ACK` 丢失导致对端卡死重传）。
3. **可靠传输与滑动窗口（Sliding Window）**：如果每发一个包都要停下来等 `ACK`（停等协议），跨洲际链路利用率将不足 1%。TCP 通过**累计确认 + 滑动窗口**允许发送方在未收到确认前连续发射多个在途字节段，并用接收方通告的**接收窗口（rwnd）**实时告知剩余缓冲区空间，实现端到端**流量控制（Flow Control）**，避免高速发送端压垮慢速接收端。至于全网链路的拥塞博弈与队头阻塞难题，将在下一篇深挖。

---

## 4. 应用层与现代 Web 数据基础：DNS、HTTP 与流式交互

### 4.1 DNS 域名系统基础记录与解析概览

人类记忆 `example.com`，路由器只认 IP 地址。**DNS（域名系统）**是全球层级分布式键值数据库（根域 `.` → 顶级域 `.com/.org` → 权威域名服务器），客户端通常向本地递归解析器发起查询并利用 **TTL（Time To Live）** 缓存在本地。开发与运维最常用的五种基础 DNS 记录如下：
- **`A` / `AAAA` 记录**：将域名直接映射到 IPv4（`A`）或 IPv6（`AAAA`）地址；
- **`CNAME` 记录**：别名记录，把一个域名指向另一个规范域名（常用于接入 CDN 或云托管服务，注意根域名通常不能直接设裸 CNAME）；
- **`MX` 记录**：指定负责接收该域名电子邮件的邮件服务器及优先级；
- **`TXT` 记录**：存放任意文本元数据，广泛用于域名所有权验证与邮件防伪策略（SPF / DKIM / DMARC）；
- **`NS` 记录**：声明该子域由哪几台权威域名服务器负责管辖。

### 4.2 HTTP 协议解剖：方法语义、状态码与缓存机制

**HTTP（超文本传输协议）**是现代 Web 与 API 通信的通用语言，遵循清晰的客户端**请求（方法 + URL + 协议版本 + Headers + 可选 Body）**与服务端**响应（状态码 + Headers + Body）**结构：

1. **核心方法与安全/幂等性（Safety & Idempotency）**：
   - `GET`（读取资源，安全且幂等，可被缓存）、`HEAD`（仅取响应头不取正文）；
   - `POST`（提交处理或创建新资源，**非幂等**，重复发送可能产生两笔订单）；
   - `PUT`（完整替换目标资源，**幂等**）、`PATCH`（局部修改）、`DELETE`（删除目标资源，**幂等**）。理解幂等性是设计高可靠重试机制与防重复扣款 API 的基石。
2. **状态码五大分类**：`1xx` 信息提示（如 `101 Switching Protocols`）；`2xx` 成功（`200 OK`、`201 Created`、`204 No Content`）；`3xx` 重定向与缓存命中（`301` 永久重定向、`302/307` 临时重定向、`304 Not Modified`）；`4xx` 客户端错误（`400` 语法错、`401` 未认证、`403` 无权限、`404` 不存在、`429` 触发限流）；`5xx` 服务端故障（`500` 内部错误、`502` 网关错误、`503` 服务不可用、`504` 网关超时）。
3. **HTTP 版本演进与缓存控制**：HTTP/1.1 引入持久连接（`Keep-Alive`）复用 TCP 连接，并靠 `Cache-Control: max-age=...`（强缓存）与条件请求（协商缓存）大幅削减冗余流量；HTTP/2 引入二进制分帧与单连接多路复用，HTTP/3 则在全新传输层上彻底消除底层串行阻塞。

### 4.3 REST/JSON、HTML DOM 与实时通信（WebSocket / SSE）

在应用数据格式与通信形态层面，现代互联网围绕三种常见模式运作：
- **RESTful JSON API**：以资源 URL（如 `/api/v1/books/42`）配合标准 HTTP 动词与无状态 JSON 载荷传输结构化数据，是前后端分离与微服务接口的默认范式；
- **HTML 文档对象模型（DOM）**：浏览器将服务端返回的 HTML 文本解析为层级化的内存节点树（`<html> -> <body> -> <article>/<nav>/<script>`），再由 CSS 渲染样式、JavaScript 动态操作节点（SPA 单页应用甚至在客户端拉取 JSON 后动态拼装 DOM）——这决定了高质量 Web 文本提取必须区分主内容节点与导航/页脚样板；
- **WebSocket 与 SSE（Server-Sent Events）**：标准 HTTP 是客户端驱动的“一问一答”。若需要服务端主动持续推送数据：**SSE** 基于普通 HTTP 长连接（`Content-Type: text/event-stream`），协议极简、自带断线重连，专精**服务端向客户端单向流式推送**（成为大模型打字机逐词输出的绝对标准）；**WebSocket** 则通过 HTTP Upgrade 握手升级为独立的**全双工双向帧通道**，适合在线协作、聊天室与实时行情推送。

---

## 5. 上下游逻辑链与衔接路径

- **所属总导图**：[领域三总导图：现代网络协议与 Web 数据工程](00-network-data-index.md) (`net-00-index`)
- **进阶深潜入口**：
  - [01｜传输层深水区：TCP/UDP 拥塞控制、队头阻塞与 QUIC 演进链](01-tcp-udp-congestion-and-quic.md) (`net-01-tcp-udp-congestion-quic`)（从基础三次握手与滑动窗口迈向 BDP、Bufferbloat、BBR 与 HTTP/3）
  - [02｜公网路由、DNS 权威链与 NAT 穿透组网底层机制](02-bgp-dns-and-nat-traversal.md) (`net-02-bgp-dns-nat-traversal`)（从基础子网与 DNS 记录迈向 BGP、Anycast、DNSSEC 与 NAT 打洞）
  - [03｜VPS 生产网络栈、Netfilter/Conntrack 与反向代理流量治理](03-vps-netstack-and-reverse-proxy.md) (`net-03-vps-netstack-reverse-proxy`)（深入内核队列、防火墙与反向代理流式坑点）
  - [04｜合规网络采集工程、增量调度与 RAG 语料清洗入库链](04-compliant-web-crawling-and-rag-ingestion.md) (`web-01-compliant-crawling-rag-ingestion`)（从 HTTP 缓存与 DOM 基础迈向工程化合规采集）
- **跨领域衔接**：[领域四基础：安全模型、密码学原语与 Web 信任基础](../04-security-trust/00a-security-crypto-and-web-trust-foundations.md) (`sec-00a-security-crypto-web-foundations`)
