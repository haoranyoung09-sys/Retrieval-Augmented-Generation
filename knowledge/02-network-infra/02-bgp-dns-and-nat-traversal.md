---
id: net-02-bgp-dns-nat-traversal
title: 公网路由、DNS 权威链与 NAT 穿透组网底层机制
stage: 2
domain: network-infra
status: complete
difficulty: advanced
tags: [bgp, as, anycast, rpki, dns, doh, dnssec, ecs, cgnat, nat, stun, turn, ice, wireguard, tailscale, derp, overlay-network]
prerequisites: [net-01-tcp-udp-congestion-quic]
related: [net-00-index, net-03-vps-netstack-reverse-proxy, atlas-00-radar, sec-01-trust-boundary-zero-trust, sec-02-applied-crypto-pki-tls, soc-02-consensus-and-mechanism-design, soc-03-tech-standards-and-chip-supply-chain]
summary: 打破“互联网按最短路径连通、公网设备天然可直连”的表层幻想，深度拆解自治系统与 BGP 商业策略路由、Anycast 任播与 RPKI 防劫持、DNS 递归权威链与 EDNS Client Subnet/DoH/DNSSEC 分工、CGNAT 与对称型 NAT 下的 STUN/TURN/ICE 打洞原理，以及 WireGuard 加密路由与 Tailscale DERP 覆盖网架构。
---

# 公网路由、DNS 权威链与 NAT 穿透组网底层机制

## 0. 知识边界：跳过的基础 vs 深挖的隐藏层

| 网上随手可查的基础（本文跳过） | 大多数人不知道但决定公网连通性与延迟生死的底层机制（本文深挖） |
| :--- | :--- |
| 什么是域名、IP 地址、`A` / `CNAME` 记录语法 | **DNS 递归权威解析链**、**EDNS Client Subnet（ECS）**为何影响 CDN 就近调度、**DoH/DoT（防窃听篡改）与 DNSSEC（防伪造签名）**的本质分工 |
| “路由器找最短路径把包发出去” | **AS（自治系统）与 BGP 商业策略路由**（省钱优先于物理距离为何导致跨国绕路）、**BGP Anycast（任播）**与 **RPKI** 防路由劫持 |
| 家用路由器端口转发入门 | 运营商 **CGNAT（`100.64.0.0/10`）**与 **RFC 4787 映射/过滤分类（锥型 vs 对称型 NAT）**为何让两台联网设备死活无法 P2P 直连 |
| “搭个 VPN 连回内网” | **STUN / TURN / ICE 打洞状态机**，以及 **WireGuard（Cryptokey Routing + Noise 静默隐身）+ Tailscale DERP 中继**为何彻底重构了现代私有组网 |

## 1. 知识导图与因果逻辑链

```mermaid
flowchart TB
    DNS["阶段 A：DNS 递归与权威解析链<br/>Stub -> Recursive -> Root/TLD/Auth<br/>ECS 精准调度 / DoH-DoT 加密 / DNSSEC 验签"] --> BGP["阶段 B：公网 AS 互联与 BGP 策略路由<br/>Tier-1 Transit vs Peering IXP<br/>LocalPref 商业优先 / Anycast 任播 / RPKI 防劫持"]
    BGP --> NAT["阶段 C：IPv4 枯竭与多层 NAT 阻断<br/>运营商 CGNAT 100.64.0.0/10<br/>EIM 锥型 NAT vs EDM 对称型 NAT"]

    NAT --> P2P["解法 1：实时媒体与 P2P 穿透<br/>STUN 探测映射 -> 信令交换 -> UDP 打洞<br/>对称型双端失败 -> ICE 降级 TURN 中继"]
    NAT --> WG["解法 2：现代覆盖网 Overlay Network<br/>WireGuard 内核级加密路由表<br/>控制面与数据面分离 + DERP HTTPS 443 保底中继"]

    P2P --> EDGE["进入目标主机 / VPS 边缘网络栈<br/>同时注意隧道 MTU 1420 与 PMTU 黑洞"]
    WG --> EDGE
```

---

## 2. 公网路由的真相：BGP 不是“最短路算法”，而是商业契约图

互联网并不是一张由单一机构维护的扁平网络，而是全球约 7–10 万个独立运营网络——**自治系统（Autonomous System, AS，每个拥有唯一编号 ASN，如中国电信 AS4134、Cloudflare AS13335）**——通过 **BGP（Border Gateway Protocol，边界网关协议）** 彼此宣告“我能到达哪些 IP 前缀（CIDR）”拼成的巨大拓扑。

### 2.1 为什么上海连东京 VPS，数据包却绕道美国洛杉矶？

普通人直觉以为路由按地理距离最短走，这是典型的 101 误解。BGP 是**基于策略的路径矢量协议（Path-Vector）**，核心判决优先级是**商业结算关系（Gao-Rexford 模型）**：

1. **三类商业互联关系**：
   - **Customer → Provider（买 Transit 过境带宽）**：花钱向上游买全网可达性；
   - **Peer ↔ Peer（Settlement-Free Peering 对等互联）**：两大体量相近的网络在 **IXP（互联网交换中心）** 或私有专线免费互换彼此及各自客户的流量；
   - **Tier-1 顶级骨干网**（如 NTT、Arelion/Telia、Cogent、Lumen）：全球约十几家彼此全部免费 Peering、无需向任何人买 Transit 就能通达全网的骨干巨头。
2. **BGP 选路铁律：`LocalPref`（商业省钱优先） > `AS_PATH`（跳数更短） > `MED`（多出口鉴别器）**：
   - **高价直连 vs 绕路省钱**：即便上海到东京海底光缆直线仅 35ms，如果目标东京机房只买了廉价国际线路（未接入本地优质直连如 CN2 GIA / 9929 或东京直连 Peer），流量就必须先送往美国西海岸的免费 IXP 或廉价 Transit 供应商再折返日本，RTT 暴涨到 180–240ms！
   - **不对称路由（Asymmetric Routing）**：去程（上海 → 东京）与回程（东京 → 上海）往往经过完全不同的 AS 链路——这也是为什么买 VPS 时老手不仅测去程，更用 `mtr` / `nexttrace` 专门测**回程路由**。

### 2.2 BGP Anycast（任播）与 BGP 劫持 / RPKI

- **BGP Anycast（任播）如何做到全球只有一个 IP 却处处毫秒响应？**
  - 单播（Unicast）是全球唯一机房宣告某个 IP；**Anycast** 则是 Cloudflare（`1.1.1.1`）、Google（`8.8.8.8`）或根 DNS 服务器让全球 300 多个数据中心**同时通过 BGP 向外宣告同一个 `/24` IP 前缀**！
  - 每个本地运营商的 BGP 路由器会依据拓扑策略，自动把用户发往 `1.1.1.1` 的包牵引到**拓扑距离最近的那个机房**。它天然同时实现了**全球就近加速、无感容灾切换与分布式吸收 Tbps 级 DDoS 洪水**（攻击流量被就近分散到几十个清洗中心，单点不会被压垮）。
  - *隐蔽代价*：BGP 路由一旦在长连接中途抖动切换到了另一个机房，新机房内存里没有该 TCP 连接的状态，连接会直接收到 `RST` 断连（现代边缘网关如 Cloudflare Magic Transit / Unimog 会用一致性哈希 + 内部隧道把存量连接转回原机器缓解）。
- **BGP 劫持（Prefix Hijacking / Route Leak）与 RPKI**：
  - 早期 BGP 完全基于“同行口头信任”——任何一家小运营商如果配置失误（路由泄漏）或恶意宣告了一段**更精细的前缀（Longest Prefix Match 最长前缀匹配原则）**（例如原本合法宣告是 `/23`，劫持者宣告 `/24`），全网路由器都会乖乖把流量全灌向劫持者（历史上曾导致 YouTube、Cloudflare、加密货币钱包流量大面积被劫持）。
  - **RPKI（Resource Public Key Infrastructure）** 是现代路由安全的密码学底座：IP 地址持有者在区域注册机构（ARIN / RIPE / APNIC）签发一份加密声明 **ROA（Route Origin Authorization）**，写明“只有 `AS13335` 有权宣告 `1.1.1.0/24` 且最大掩码 `/24`”；核心路由器启用 **ROV（Route Origin Validation）** 后，一旦收到来源 ASN 与 ROA 冲突的无效路由，直接丢弃。

---

## 3. DNS 权威解析链与现代加密/调度暗战

### 3.1 完整解析链与多级缓存失效陷阱

当应用解析 `api.example.com` 时，真正发生的是四级接力（绝非“查一张全球总表”）：
1. **Stub Resolver（本机存根解析器）**：查 `/etc/hosts` 与本地缓存，未命中则把递归请求发给运营商或公共 **Recursive Resolver（递归解析器，如 `223.5.5.5` / `1.1.1.1`）**；
2. **迭代追查链**：若递归解析器缓存未命中，它依次向 **Root 根服务器（`.`）** 问 `.com` 在哪 → 向 **TLD 顶级域服务器（`.com`）** 问 `example.com` 的权威 NS 记录 → 向 **Authoritative 权威名称服务器** 拿到最终 `A / AAAA` 记录并按 **TTL（生存时间）** 缓存；
3. **隐藏坑点 —— 负缓存（Negative Caching / RFC 2308）**：如果你先把域名解析配错了查了一次得到 `NXDOMAIN`（不存在），哪怕 10 秒后立刻修好，很多递归服务器仍会按域名 SOA 记录自身 TTL 与 `MINIMUM` 字段的较小值缓存“不存在”结果长达数分钟到数小时！

### 3.2 为什么改了海外公共 DNS，访问国内网站和 CDN 反而变慢？—— EDNS Client Subnet（ECS）

现代 CDN（Cloudflare / Akamai / 阿里云 CDN）通过**智能权威 DNS** 实现“把北京联通用户指到北京联通机房，把广州电信用户指到广州电信机房”。
- **没有 ECS 时的盲区**：权威 DNS 看到的不是你的电脑 IP，而是替你来查的**递归 DNS 服务器出口 IP**！如果你身在上海却把 DNS 设成不支持 ECS 的海外解析器（例如 `1.1.1.1` 出于隐私考虑默认不发 ECS），权威 DNS 会误以为你人在新加坡或美国，直接把你调度到跨洋 CDN 节点，延迟瞬间翻 5 倍！
- **EDNS Client Subnet（ECS, RFC 7871）**：递归解析器在向上游查询时，附带用户真实 IP 的截断网段（如 IPv4 `/24`、IPv6 `/56`），让权威 DNS 既能精准判断用户所属城市和运营商，又不暴露精确单机 IP（隐私与调度精度的折中）。

### 3.3 DNS 污染机理 vs DoT / DoH / DoQ vs DNSSEC（彻底分清谁防什么）

| 机制 | 工作层与端口 | 防御的真实威胁 | **防不住**的威胁（常见误区） |
| :--- | :--- | :--- | :--- |
| **明文 UDP DNS** | UDP 53 | 无安全防护 | 任何路径上的设备均可窃听、篡改，或发起**抢答注入（旁路设备先于真实权威服务器回一个伪造 IP 包，Stub 收到第一个即采信并丢弃后到的真包）** |
| **DoT / DoH / DoQ** | TLS 853 / HTTPS 443 / QUIC 853 | 保护**“本机 ↔ 递归解析器”这一跳**不被中间窃听、劫持或明文抢答污染；其中 DoH 混在 443 HTTPS 流量里极难被特征封锁 | 防不住“递归解析器本身作恶”或“递归解析器 ↔ 权威服务器”后半段被缓存投毒 |
| **DNSSEC** | 在 DNS 记录上叠加公钥数字签名（`RRSIG` / `DNSKEY` / `DS` 信任链直达根区） | 端到端密码学验证**解析结果确实来自合法域名持有者、未经篡改** | **完全不加密查询内容！** 中间设备照样明文看到你访问了哪个域名。生产级完整防护需要 **DoH/DoT（保传输隐私） + DNSSEC（保记录真实性）** 互补 |

---

## 4. IPv4 枯竭、CGNAT 与 NAT 穿透（打洞）的底层博弈

### 4.1 为什么两台设备都有网，却死活不能 P2P 直连？

IPv4 总共只有约 43 亿个地址早已耗尽，绝大多数家庭宽带和全部移动 4G/5G 网络都不再分配独立公网 IPv4，而是处于运营商的 **CGNAT（Carrier-Grade NAT，运营商级共享地址转换，使用 RFC 6598 保留段 `100.64.0.0/10`）** 之后——你的手机/电脑在“家用路由器 NAT → 运营商 CGNAT”**双层 NAT** 后面。

有状态 NAT 设备维护一张映射表 `(内网 IP:内网端口) ↔ (外网 IP:外网端口)`，并且遵循**“只放行我先主动发出去过的回包”**防火墙原则：外部发来的陌生入站包在表里查不到记录，直接静默丢弃！

### 4.2 决定打洞生死的 RFC 4787 分类：锥型（EIM）vs 对称型（EDM）

早年教科书把 NAT 分成完全锥/受限锥/端口受限锥/对称型四类，现代网络工程（RFC 4787）将其拆解为两个更清晰的正交维度——**映射行为（Mapping）**与**过滤行为（Filtering）**：

1. **端点无关映射（EIM, Endpoint-Independent Mapping，即各类锥型 NAT）**：
   - 你本机的同一个 UDP 源端口 `192.168.1.5:50000`，无论先发包给 STUN 服务器 `A` 还是发包给好友 `B`，NAT 路由器都**始终把它映射到同一个固定外网端口 `1.2.3.4:61001`**！
   - 于是 STUN 服务器告诉你的外网端口 `61001`，发给远端好友后**依然有效**。
2. **端点相关映射（EDM, Endpoint-Dependent Mapping，即臭名昭著的对称型 NAT / Symmetric NAT）**：
   - 你本机同一个 `192.168.1.5:50000` 发给 STUN 服务器 `A` 被映射到 `1.2.3.4:61001`；下一毫秒发给好友 `B`，NAT 立刻换了一个全新随机外网端口 `1.2.3.4:64892`！
   - **致命后果（必须结合“过滤行为”维度看）**：STUN 测出来的 `61001` 对好友 `B` 毫无意义！
     - 若一端是 **EIM + EIF/ADF（完全锥 / 地址受限锥，允许对端 IP 任意源端口回包）**、另一端是 **EDM（对称型）**，依然可由对称端主动发往锥型端的已知固定端口完成直连；
     - 若一端是 **EIM + APDF（端口受限锥，只放行我发过包的精确 IP:端口）**、另一端是 **EDM（对称型）**，常规单端口打洞**也会失败**（锥型端只为 B 的 STUN 端口 `61001` 开了洞，B 实际从新端口 `64892` 打来会被直接丢弃！）——这正是 **“生日悖论（Birthday Paradox）”多端口并发探测**（在 65535 端口空间中，两端各开约 $\sqrt{65535} \approx 256$ 个随机端口/探测包即可高概率撞中同一个洞口）的精准用武之地；
     - 若**两端都是随机分配端口的对称型 NAT（EDM ↔ EDM）**（例如两部 5G 手机或严格企业内网），双方彼此连对方会落到哪个端口都一无所知（搜索空间退化为 $65535^2$），除非运营商 NAT 恰好顺序递增分配端口，否则打洞必然失败，只能老实降级走中继。

### 4.3 STUN / TURN / ICE 协同状态机（WebRTC 与 P2P 底层）

- **STUN（Session Traversal Utilities for NAT）**：极轻量的“照镜子服务器”。客户端发一个小 UDP 包给公网 STUN，STUN 把看到的 `(公网IP, 公网端口)` 原样回传（`Server Reflexive Candidate, srflx`）。STUN 不转发业务流量，成本极低。
- **UDP 打洞（Hole Punching）的核心戏法**：
  1. 设备 A 和 B 分别问 STUN 拿到各自公网映射地址，通过独立的**信令服务器（Signaling，如 WebSocket）**交换候选地址列表；
  2. **同时双向发包**：A 向 B 的外网地址发一个 UDP 包（此时 B 的 NAT 还没记录，大概率丢掉——但这不重要，**A 自己的 NAT/防火墙已经记下了“允许 B 回包”的状态洞口**！）；同一时刻 B 也向 A 的外网地址发包，恰好穿过 A 刚撕开的洞口直达 A，随后 A 的下一包也顺着 B 撕开的洞口直达 B——双向 P2P 直连就此建立！
- **TURN（Traversal Using Relays around NAT）**：当双方都在对称型 NAT 后或企业防火墙彻底封死非 443 UDP 时，退化为公网中继服务器双向转发媒体/数据流。**TURN 承担全部实际带宽，是音视频和联机应用最烧钱的隐性成本项**（大厂会拼命把 P2P 直连成功率从 75% 优化到 92%+ 就是为了省 TURN 带宽账单）。
- **ICE（Interactive Connectivity Establishment）**：总指挥框架，收集所有候选路径（局域网 `Host` → STUN 映射 `Srflx` → 中继 `Relay`），并发做连通性探测（Connectivity Checks），自动按优先级挑出延迟最低且连通的路径，并在网络切换时触发 ICE Restart 无缝重连。

---

## 5. 现代覆盖网革命：WireGuard 与 Tailscale DERP 架构

在过去，把家里 NAS、笔记本和几台海外 VPS 组成加密私网，要么被 OpenVPN 笨重的用户态加解密与频繁断流折磨，要么陷入 IPsec 令人抓狂的协商配置。过去五年，**WireGuard + 控制面编排（Tailscale / Headscale / NetBird）** 彻底改写了私有组网范式：

1. **WireGuard 为什么凭 ~4000 行内核代码横扫传统 VPN？**
   - **极简固化密码套件（Opinionated Crypto）**：砍掉所有繁杂算法协商，直接锁定 **Noise_IKpsk2** 握手框架 + Curve25519 + ChaCha20-Poly1305 + BLAKE2s（抗降级攻击、极易形式化审计，Linux 5.6 起原生合入内核）；
   - **加密路由表（Cryptokey Routing）**：把“对端公钥”直接绑定到“允许的虚拟内网 IP 网段（`AllowedIPs`）”——收包解密通过即自动校验源 IP 合法性，发包查路由表即自动锁定加密公钥，路由与认证合二为一；
   - **静默隐身（Stealth）**：收到任何未经合法公钥认证的探测包（包括端口扫描），WireGuard **连错误包都不回，直接静默丢弃**——对扫描器而言这个端口宛如关闭的黑洞；
   - **无状态漫游（Roaming）**：类似 QUIC CID，只要解密验签通过，对端哪怕切了 Wi-Fi/5G 换了公网 IP，WireGuard 立刻自动更新其 Endpoint 地址继续转发，几乎零感知断线。
2. **原生 WireGuard 的短板与 Tailscale / DERP 的神来之笔**：
   - 原生 WireGuard 需要手工维护 $N^2$ 节点公钥与静态公网 IP，碰到双端 CGNAT 对称 NAT 照样连不上。
   - **Tailscale（及开源自托管控制面 Headscale）** 引入了**控制面与数据面彻底分离**架构：
     - **控制面（Coordination Server）**：仅负责下发每个节点的公钥、虚拟内网 IP（`100.64.0.0/10`）、当前探测到的公网 Endpoint 与 ACL 策略，**绝不掌握节点私钥**；
     - **数据面直连优先 + DERP 兜底**：节点间先借助 STUN + 协调服务器做 UDP 打洞（面对“一端 EIM 端口受限锥 + 一端 EDM 对称 NAT”的硬骨头时，还会启动**生日悖论并行多端口探测**把直连率拉到极限）；一旦遇双端随机对称 NAT 或极端防火墙穿透失败，流量自动封装进 **DERP（Designated Encrypted Relay for Packets，指定加密数据包中继）** 节点——它跑在标准 **HTTPS TCP 443 端口**上，能穿透几乎一切企业防火墙，并且转发的依然是**端到端 WireGuard 密文（DERP 服务器完全看不到明文内容）**；更绝的是，连通期间节点仍在后台异步尝试打洞，一旦直连打通即**无感从 DERP 升级回 P2P 直连**！

---

## 6. 真实工程卡壳现场诊断矩阵

| 线上诡异症状 | 大众常见误判 | 真正的公网/NAT/隧道隐藏根因 | 排查与破局手段 |
| :--- | :--- | :--- | :--- |
| 自建 WireGuard / 隧道后 **`ping` 和 SSH 小包通畅，但打开大网页或拉 Git 仓库立刻卡死** | “VPS 带宽坏了或被防火墙拦了” | **MTU 分片黑洞（PMTU Blackhole）**：外层公网（尤其 PPPoE MTU 1492）加上 WireGuard 60–80B 封装头超过 1500B，大包设了 `DF`（不分片）标志，但中间路由器把本该返回的 `ICMP Fragmentation Needed` 错包给过滤了！ | 将 WireGuard 虚拟网卡 MTU 设为 **1280–1380**（或根据实际路径下调），并在转发网关配置 TCP **MSS Clamping**（`iptables/nftables` 自动修正 SYN 包 MSS） |
| WebRTC 视频/联机项目在公司局域网一切正常，换两部 5G 手机就黑屏连不上 | “STUN 服务器挂了” | 移动网络普遍位于运营商 **CGNAT 对称型 NAT（EDM）**后，STUN 无法打穿对称对对称，项目未部署或未正确鉴权 **TURN** 中继 | 部署 `coturn` 并开启 TCP 443 / TLS (`turns:`) 端口，前端检查 `chrome://webrtc-internals` 确认 `relay` 候选收集成功 |
| 把电脑或服务器 DNS 改成海外 `1.1.1.1` 后，国内 CDN 静态资源与镜像源慢了 5 倍 | “网站服务器变慢了” | `1.1.1.1` 默认禁用 **EDNS Client Subnet（ECS）**，导致国内智能权威 DNS 误判你在海外，返回了绕远路的边缘节点 IP | 境内解析使用支持 ECS 或本地运营商分流规则的 DoH/DoT 解析器，用 `dig @dns_ip domain +subnet=...` 对比返回 IP 归属地 |
| 买了高配亚洲 VPS，延迟却高达 200ms+ 且晚高峰疯狂丢包 | “服务器 CPU/网卡性能差” | **BGP 廉价 Transit 绕道美国** 或回程走拥堵普通 163 骨干网 | 用 `nexttrace` / `mtr -rwzbc 50` 双向检查**去程与回程 AS_PATH**，区分物理距离与真实 BGP 商业路由 |

---

## 7. 上下游逻辑链

- **前置基础**：[01-tcp-udp-congestion-and-quic.md](./01-tcp-udp-congestion-and-quic.md) (`net-01-tcp-udp-congestion-quic`) —— 理解高 RTT、丢包率与 UDP 承载为何直接决定链路吞吐与连接迁移。
- **所属专题总图**：[专题二总导图](./00-network-infra-index.md) (`net-00-index`)
- **下游延伸（数据包抵达 VPS 之后发生了什么）**：[03-vps-netstack-and-reverse-proxy.md](./03-vps-netstack-and-reverse-proxy.md) (`net-03-vps-netstack-reverse-proxy`) —— 深入 Linux Netfilter/`conntrack`、连接队列与 Nginx/Caddy/Envoy 反向代理治理。
- **跨阶段安全延伸（阶段 3）**：[现代应用密码学工程与 PKI/TLS 信任链深解](../03-security-trust/02-applied-crypto-and-pki-tls.md) (`sec-02-applied-crypto-pki-tls`)（DNSSEC/CAA 与公网信任链演进）及 [信任边界与零信任纵深防御](../03-security-trust/01-trust-boundary-and-zero-trust.md) (`sec-01-trust-boundary-zero-trust`)（基于公钥身份替代网段边界的零信任范式）。
- **跨阶段宏观延伸（阶段 5）**：[分布式系统共识、拜占庭博弈与机制设计](../05-society-finance/02-distributed-consensus-and-mechanism-design.md) (`soc-02-consensus-and-mechanism-design`)（广域网延迟分区如何划定 CAP/PACELC 边界）与 [现代科技生态隐性权力结构与全球半导体算力供应链](../05-society-finance/03-tech-standards-and-chip-supply-chain.md) (`soc-03-tech-standards-and-chip-supply-chain`)（对照 BGP 互联批发成本看穿云厂商出网费溢价）。
