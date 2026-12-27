---
id: net-03-vps-netstack-reverse-proxy
title: VPS 生产网络栈、Netfilter/Conntrack 与反向代理流量治理
stage: 3
domain: network-data
status: complete
difficulty: advanced
tags: [vps, linux-network, netfilter, iptables, nftables, conntrack, syn-queue, accept-queue, time-wait, reverse-proxy, nginx, caddy, envoy, tls, sni, alpn, ech, sse]
prerequisites: [net-01-tcp-udp-congestion-quic, net-02-bgp-dns-nat-traversal]
related: [net-00-index, net-04-postgres-supabase-internals, atlas-00-radar, sec-01-trust-boundary-zero-trust, sec-02-applied-crypto-pki-tls, sys-01-os-vm-and-high-perf-io, sys-02-containers-virtualization-and-ebpf]
summary: 解剖数据包抵达生产 VPS 后的完整 Linux 内核处理路径，讲透 Netfilter 五钩子、Docker 绕过 UFW 的真实根因、nf_conntrack 连接追踪表溢出灾难、SYN/Accept 双队列与 TIME_WAIT 端口耗尽，以及 Nginx/Caddy/Envoy 反向代理的 TLS 终止、SNI/ALPN/ECH 分流、AI SSE 流式缓冲大坑与零停机热重载机制。
---

# VPS 生产网络栈、Netfilter/Conntrack 与反向代理流量治理

## 0. 知识边界：跳过的基础 vs 深挖的隐藏层

| 网上随手可查的基础（本文跳过） | 大多数人不知道但决定 VPS 稳定性与安全边界的底层机制（本文深挖） |
| :--- | :--- |
| 买一台 VPS、SSH 登录、`ufw allow 80/443` | **Netfilter 五个内核 Hook 路径**：为什么开启了 UFW 拒绝所有入站，**Docker `-p 5432:5432` 却依然把数据库直接裸奔在公网**？ |
| 复制网上玄学 `sysctl.conf` 调优参数 | **`nf_conntrack` 连接追踪表溢出**为何让低 CPU 服务器静默丢包，以及 **SYN Queue / Accept Queue（`somaxconn`）**与 **`TIME_WAIT` 源端口耗尽**的精确物理机制 |
| 抄一段 Nginx `proxy_pass` 和 Certbot 教程 | **反向代理的边缘治理本质**：单 443 端口靠 **SNI / ALPN / ECH** 复用多域名多协议、ACME **HTTP-01 vs DNS-01**、**L4 透传 vs L7 终止**、上游 Keep-Alive 连接池 |
| “接口返回慢，加大超时时间” | 做 AI/大模型 SSE 打字机流式输出时 Nginx **`proxy_buffering`** 把流攒死的大坑，以及 Master/Worker **零停机热重载（Graceful Reload）**与背压限流 |

## 1. 知识导图与因果逻辑链

```mermaid
flowchart TB
    NIC["数据包抵达 VPS 网卡<br/>Ring Buffer -> NAPI 软中断"] --> PRE["Netfilter Hook 1: PREROUTING<br/>conntrack 状态登记 + DNAT 目的地址改写<br/>Docker 端口映射在此生效!"]
    PRE --> ROUTE{"内核路由判决"}

    ROUTE -->|"目的为本机 VPS"| IN["Hook 2: INPUT<br/>UFW 规则所在链 -> 进入本机 Socket 队列"]
    ROUTE -->|"目的为容器/转发"| FWD["Hook 3: FORWARD<br/>DOCKER-USER 链 -> POSTROUTING 出站<br/>绕过了 INPUT 链的 UFW!"]

    IN --> Q["TCP 内核连接双队列<br/>SYN Queue 半连接 -> Accept Queue 全连接<br/>受 min(somaxconn, listen backlog) 约束"]
    Q --> RP["反向代理层：Nginx / Caddy / Envoy<br/>TLS 终止 / SNI+ALPN 分流 / 限流熔断<br/>上游 Keep-Alive 连接池 / 关闭 SSE 缓冲"]
    RP --> UP["上游后端服务与数据库连接层<br/>API / LLM 推理服务 / PostgREST / Supavisor"]
```

---

## 2. Linux 数据包进出 VPS 的真实生命周期：Netfilter 与 `conntrack`

### 2.1 Netfilter 五钩子与“Docker 绕过 UFW 防火墙”的真相

很多人把生产数据库或内部服务跑在 Docker 里写了 `-p 5432:5432`，以为自己已经用 `ufw default deny incoming` 锁死了除 80/443 外的所有端口，结果数据库一夜之间被全球扫描器洗劫一空！这不是 UFW 的 Bug，而是因为你没看过 **Linux Netfilter 五个钩子（Hook）的真实走向**：

1. 数据包一进网卡，首先经过 **`PREROUTING`**（还未做本机/转发判决）；
2. **Docker 守护进程在 `PREROUTING` 的 `nat` 表里写入了一条 `DNAT` 规则**：把发往公网 `VPS_IP:5432` 的包，目的 IP 直接改写成容器内网 IP `172.17.0.2:5432`；
3. 接下来内核做路由判决：目的地址 `172.17.0.2` 不是宿主机本身，而是容器网桥！于是数据包拐进了 **`FORWARD` 链**，**压根没有经过 UFW 主规则所在的 `INPUT` 链**，直接被 Docker 写入的 `ACCEPT` 规则放行进了容器！
4. **两条工程级根治法则**：
   - 仅限宿主机反代访问的容器，端口绑定必须显式写回环地址：**`-p 127.0.0.1:5432:5432`**（永远不要裸写 `-p 5432:5432`！）；
   - 需要跨机访问但要严格控制来源 IP 的容器规则，必须插在 Docker 官方预留的最高优先级链 **`DOCKER-USER`**（位于 `FORWARD` 链最前方）里，或配合云厂商宿主机外部安全组双重锁定。

### 2.2 `iptables` → `nftables` 与隐形炸弹 `nf_conntrack`

- **为何现代 Linux 用 `nftables` 取代 `iptables`？** 传统 `iptables` 在高规则数（例如上万条黑名单 IP 或大型 Kubernetes Service 规则）时呈 **$O(N)$ 线性逐条匹配**，且每次更新一条规则都得把整张表拷贝到用户态改完再全量灌回内核；**`nftables`** 内置字节码虚拟机、原生哈希集合（Set/Map 实现 $O(1)$ 查找）与原子事务更新，彻底消除大规模规则抖动。
- **隐形杀手 `nf_conntrack`（内核连接追踪表）**：
  - 只要你开启了状态防火墙（如 `ct state established,related accept`）或任意 NAT（包括 Docker 桥接网络、WireGuard NAT 转发），Linux 内核就必须在内存中维护一张全局哈希表 `nf_conntrack`，为**每一条活跃 TCP/UDP/ICMP 流**记录五元组与状态超时（TCP `ESTABLISHED` 默认长达 5 天，`TIME_WAIT` 为 120s）。
  - **灾难现场**：默认 `nf_conntrack_max` 在小内存 VPS 上可能只有 `65536` 甚至 `32768`。一旦遭遇短连接突发流量或轻度 SYN/UDP 扫描，表瞬间被塞满——内核日志刷屏 **`nf_conntrack: table full, dropping packet`**，此时 `top` 里 CPU 利用率只有 10%，内存空余 80%，网站却大面积随机超时！
  - **根治手段**：用 `sysctl net.netfilter.nf_conntrack_count` 监控水位，按内存合理调大 `nf_conntrack_max` 与 `hashsize`（约 `max / 4`），调短 `nf_conntrack_tcp_timeout_established`（如从 432000s 降到 3600s）；对于极高吞吐的纯无状态边缘端口（如公网 DNS/静态反代），甚至可在 `raw` 表用 `NOTRACK` 显式跳过连接追踪。

---

## 3. VPS 高并发连接队列与 `TIME_WAIT` 端口耗尽的物理因果

### 3.1 SYN Queue 与 Accept Queue：高并发间歇性 1s / 3s 建连卡顿的真凶

TCP 三次握手在 Linux 内核服务端并不是一步到位，而是跨过**两道独立队列**：

1. **半连接队列（SYN Queue）**：收到客户端 `SYN` 后放入此队列并回复 `SYN-ACK`。如果遭遇 SYN Flood 攻击塞满半连接队列，开启 **`net.ipv4.tcp_syncookies = 1`** 后内核不再分配队列内存，而是把连接参数加密编码进初始序列号 `ISN` 发回去，等合法客户端回传 `ACK` 时再验证还原，低成本抗住海量半连接洪水。
2. **全连接队列（Accept Queue）**：收到三次握手最后一个 `ACK` 后，内核把连接移入全连接队列，等待 Nginx/Go/Node.js 进程调用 `accept()` 取走。
   - **头号隐蔽大坑**：全连接队列真实容量是 **`min(net.core.somaxconn, 应用层 listen(backlog))`**！哪怕你把内核 `somaxconn` 改到了 `65535`，只要 Nginx 配置里 `listen 443 ssl;` 没写 `backlog=8192`（Nginx 默认仅 511！），全连接队列依然死锁在 511！
   - **溢出后的诡异症状**：当应用短时阻塞来不及 `accept()` 导致全连接队列溢出时，在默认 `tcp_abort_on_overflow = 0` 下，内核会**静默丢弃客户端的最终 `ACK`**（客户端以为自己已经 `ESTABLISHED` 开始发请求，服务端却根本没建好连接，直到 1 秒/3 秒后重发 `SYN-ACK` 才勉强接上——这正是高并发接口莫名出现 1.0s 或 3.0s 尾延迟的经典根因！用 `netstat -s | grep -i listen` 或 `ss -lnt` 的 `Recv-Q / Send-Q` 可一秒确诊）。

### 3.2 反向代理的 `TIME_WAIT` 端口耗尽与上游 Keep-Alive 铁律

- **为什么客户端主动关闭连接后必须停留在 `TIME_WAIT` 状态 `2×MSL`（Linux 固定 60 秒）？**
  1. 防止最后一个 `ACK` 丢失，确保对端重传 `FIN` 时还能补发确认；
  2. 让网络中迷途的旧数据包彻底消亡，避免立刻复用的同一四元组误收上一条连接的残留脏数据。
- **反代服务器上的经典翻车**：假设你的 Nginx 反向代理以每秒 1000 QPS 转发给本机 `127.0.0.1:8000` 的后端，且**没有开启上游 HTTP Keep-Alive 长连接**。Nginx 对后端相当于客户端，每次请求完主动关连接产生一个 `TIME_WAIT`！60 秒内累积 $1000 \times 60 = 60,000$ 个 `TIME_WAIT`，而默认临时端口范围 `ip_local_port_range`（`32768–60999`）总共只有 **28,232 个端口**——不到 30 秒，同一目标 IP:Port 的本地源端口池彻底枯竭，Nginx 疯狂报错 **`Cannot assign requested address (99)`**！
- **正确解法（拒绝盲目开危险的 `tcp_tw_recycle`——已在 Linux 4.12 彻底删除，因其在 NAT 环境下会大面积误丢合法用户的包！）**：
  1. **最根本解法**：在 Nginx `upstream` 中开启 **`keepalive 64;`** 并设置 `proxy_http_version 1.1;` 与 `proxy_set_header Connection "";`，把每秒上千次短连接复用成几十条长连接；
  2. 合理扩大 `net.ipv4.ip_local_port_range = 10240 65535` 并按需对出站连接开启 `net.ipv4.tcp_tw_reuse = 1`（依赖 TCP Timestamps 安全复用）。

---

## 4. 现代反向代理（Nginx / Caddy / Envoy）的核心解耦与边缘治理

把后端应用直接裸露在公网是业余做法。现代架构中，反向代理承担着**协议终结、安全边界、流量整形与零停机演进**四大核心职责：

### 4.1 单 443 端口托管百站与多协议复用：TLS 终止、SNI、ALPN 与 ECH

一台 VPS 只有一个公网 IP 和一个 443 端口，为何能同时为 `blog.a.com`、`api.b.com`、gRPC（HTTP/2）、WebSocket 甚至基于 TLS 的隧道服务提供不同证书和不同路由（同时 HTTP/3 QUIC 还可并行复用 UDP 443）？
1. **SNI（Server Name Indication）**：由于 TLS 握手发生在 HTTP 请求（含 `Host` 头）之前，若没有 SNI，服务器压根不知道该掏出哪张域名证书！SNI 把目标域名明文放进 TLS 第一包 **`ClientHello`** 的扩展里，反代据此精准选证书或直接按域名做 **L4 TLS Passthrough（四层透传，不解密直接转发密文流给下游）**。
2. **ALPN（Application-Layer Protocol Negotiation）**：同样在 `ClientHello` 里一次性协商上层协议（`h2`、`http/1.1`、`acme-tls/1` 等），免去额外 RTT，也让单端口分流 HTTP 与 gRPC 成为可能。
3. **ECH（Encrypted Client Hello）**：传统 SNI 是明文，哪怕全站 HTTPS，运营商与中间审查设备依然能从 `ClientHello` 一眼看穿你访问了哪个域名。**ECH** 通过 DNS `HTTPS` 记录提前获取边缘代理公钥，把真实的 `ClientHello`（含真实 SNI）加密封包，外层只露一个公共域名（如 Cloudflare 统一外层名），彻底封堵明文元数据泄露的最后一块拼图。
4. **ACME 自动化证书与 HTTP-01 vs DNS-01**：现代 Caddy / Traefik / Certbot 靠 ACME 协议自动签发并续期 Let's Encrypt 证书（有效期 90 天，通常在第 60 天左右静默续期）。**HTTP-01** 需要公网可访问 80 端口验证文件，简单但**不支持泛域名（`*.example.com`）与纯内网服务**；**DNS-01** 通过调用 DNS 服务商 API 写入临时 `TXT` 记录验证所有权，彻底解耦 80 端口，是内网 WireGuard 服务配正规 HTTPS 证书的唯一正道！

### 4.2 L4 代理 vs L7 代理，以及 `X-Forwarded-For` 伪造陷阱

- **L4（传输层流代理，Nginx `stream` / HAProxy TCP / Envoy TCP）**：不解包 HTTP/TLS，延迟极低、支持任意二进制协议与端到端 mTLS 零信任；缺点是看不到 URL/Header，无法做路径路由、WAF 或请求级限流。若下游需要知道真实客户端 IP，需启用 **PROXY Protocol** 在 TCP 字节流最前端注入真实源 IP 头部。
- **L7（应用层代理）的经典安全坑 —— 盲信 `X-Forwarded-For`**：如果外部攻击者直接带着伪造请求头 `X-Forwarded-For: 127.0.0.1` 发给你的反代，而反代只是“追加”真实 IP 变成 `127.0.0.1, 8.8.8.8`，此时若后端粗心取逗号分隔的**第一个 IP** 做 IP 限流或白名单鉴权，攻击者就能瞬间绕过限流甚至伪装成内网管理员！正确做法是在最外层边缘代理显式覆写或仅从右向左剥离**受信任代理网段（`set_real_ip_from`）**。

### 4.3 AI / LLM 应用与 WebSocket 必踩坑：`proxy_buffering` 锁死流式输出

开发大模型对话界面（ChatGPT 风格逐字打字机效果，基于 **SSE `text/event-stream`**）时，本地调试如丝般顺滑，一挂上 Nginx 反代却**卡死 15 秒然后整段回答瞬间弹出来**！
- **根因**：Nginx 为保护慢客户端不长期占着昂贵的后端应用进程，默认开启 **`proxy_buffering on`**——它会把后端吐出来的 Token 攒在内存缓冲区（默认 4KB–8KB）直到攒满或后端关闭连接才发给浏览器，同时还会被 `gzip on` 压缩缓冲二次截留！
- **流式接口反代黄金四件套**：
  1. 反代路径显式关闭缓冲：`proxy_buffering off;` 且 `proxy_cache off;`（或后端直接返回响应头 `X-Accel-Buffering: no` 指示 Nginx 立刻逐帧透传）；
  2. 强制上游走 HTTP/1.1 清除 Connection 头：`proxy_http_version 1.1; proxy_set_header Connection "";`（WebSocket 则需透传 `Upgrade` 与 `Connection "upgrade"`）；
  3. 关闭流式路径的压缩或确保逐块刷出，避免 `gzip` 缓冲区积压；
  4. 按模型最长推理耗时合理上调 `proxy_read_timeout`（如 `300s`），防止慢思考模型思考 61 秒时被默认的 60 秒读超时粗暴掐断！

### 4.4 零停机热重载（Graceful Reload）与背压限流

- **为什么改完 Nginx/Caddy 配置执行 `reload` 不会掐断正在下载的大文件或 AI 对话？**
  - Master 进程先校验新配置语法，随后以新配置 `fork` 一批全新的 Worker 进程并共享继承同一批监听套接字（若配置启用了 **`SO_REUSEPORT`**，则由内核按流哈希为独立套接字分发连接并避免惊群效应）；接着向旧 Worker 发送 `SIGQUIT` 优雅退出信号——旧 Worker 立刻停止 `accept()` 新连接，但**继续服务完手里已建立的存量连接直至自然结束（Connection Draining）再退出**。
- **反代层的过载保护（背压 Backpressure）**：
  - 永远在反向代理层部署**令牌桶/漏桶限流（Rate Limiting）**、**单 IP 并发连接上限**与**熔断健康检查（Passive/Active Health Checks）**——把恶意爬虫或流量洪峰拦在极轻量的 C/Rust/Go 边缘进程里，避免请求穿透到昂贵的后端应用与 PostgreSQL 数据库连接池引发级联雪崩！

---

## 5. 真实工程卡壳现场诊断矩阵

| 线上诡异症状 | 大众常见误判 | 真正的 VPS 网络栈/反代隐藏根因 | 排查与破局手段 |
| :--- | :--- | :--- | :--- |
| UFW 已禁用除 80/443 外的所有端口，但公网能直接连上 Docker 里的 Redis/PostgreSQL | “UFW 没生效或有漏洞” | Docker 在 `PREROUTING` 做 DNAT 后流量走 **`FORWARD` 链**，直接绕过 UFW 所在的 `INPUT` 链 | 绑定 `-p 127.0.0.1:5432:5432`，或在 `DOCKER-USER` 链写显式放行/拒绝策略并配合云安全组 |
| VPS CPU 仅 15%、内存充足，但高并发时大量请求随机超时丢包 | “机房线路波动” | **`nf_conntrack` 连接追踪表满** 丢包，或 **Accept Queue 全连接队列溢出**静默丢弃最终 ACK | 查 `dmesg \| grep conntrack` 与 `netstat -s \| grep -iE "overflow\|drop"`；调大 `nf_conntrack_max`、`somaxconn` 与 Nginx `listen backlog` |
| 反向代理高并发转发本机服务几十秒后报错 `Cannot assign requested address` | “后端崩了或端口被占用” | Nginx 到上游未开 HTTP/1.1 Keep-Alive，大量短连接把本地临时端口全部耗尽在 **`TIME_WAIT`** 状态 | 在 `upstream` 配置 `keepalive 64;` + `proxy_http_version 1.1` + `proxy_set_header Connection ""`，并扩宽 `ip_local_port_range` |
| 大模型 SSE 流式打字机接口本地正常，上 VPS 后卡住十几秒一次性蹦出全文 | “大模型网关或前端 React 渲染有 Bug” | Nginx 默认 **`proxy_buffering on`** 攒满缓冲区才刷给客户端，或响应被 Gzip 压缩缓冲截留 | 后端返回 `X-Accel-Buffering: no` 并在 Nginx SSE 路由设 `proxy_buffering off;` 与充足 `proxy_read_timeout` |

---

## 6. 上下游逻辑链

- **前置基础**：[01-tcp-udp-congestion-and-quic.md](01-tcp-udp-congestion-and-quic.md) (`net-01-tcp-udp-congestion-quic`)（BBR+`fq` 与 HTTP/2/3 传输物理）、[02-bgp-dns-and-nat-traversal.md](02-bgp-dns-and-nat-traversal.md) (`net-02-bgp-dns-nat-traversal`)（公网流量如何路由并穿透到 VPS 边缘）。
- **所属专题总图**：[专题二总导图](00-network-data-index.md) (`net-00-index`)
- **下游延伸（请求穿过反代后进入现代后端与数据库内核）**：[04-postgres-and-supabase-internals.md](../02-systems-compilers/05-postgres-and-supabase-internals.md) (`net-04-postgres-supabase-internals`) —— 解剖 Supabase 网关（Kong/PostgREST/Supavisor）与 PostgreSQL MVCC/WAL/RLS 的深层协作机制。
- **跨阶段安全延伸（阶段 3）**：[现代应用密码学工程与 PKI/TLS 信任链深解](../04-security-trust/02-applied-crypto-and-pki-tls.md) (`sec-02-applied-crypto-pki-tls`)（深入 TLS 1.3 握手、PFS、PKI/CT/OCSP 与 mTLS）及 [信任边界与零信任纵深防御](../04-security-trust/01-trust-boundary-and-zero-trust.md) (`sec-01-trust-boundary-zero-trust`)（反思“内网防火墙兜底”隐式信任谬误）。
- **跨阶段内核与 eBPF 下潜（阶段 4）**：[操作系统内核、虚拟内存与高性能 IO](../02-systems-compilers/01-os-virtual-memory-and-high-perf-io.md) (`sys-01-os-vm-and-high-perf-io`)（Nginx 高并发 `epoll` ET/`io_uring` 与 `sendfile`/kTLS 零拷贝底层）及 [容器不是虚拟机：Linux 隔离底层、虚拟化边界与 eBPF 革命](../02-systems-compilers/02-containers-virtualization-and-ebpf.md) (`sys-02-containers-virtualization-and-ebpf`)（Docker 容器虚拟网卡对拓扑及 eBPF XDP/Cilium 绕过 `iptables`/`nf_conntrack` 线性墙）。
