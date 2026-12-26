---
id: sys-02-containers-virtualization-and-ebpf
title: 容器不是虚拟机：Linux 隔离底层、虚拟化边界与 eBPF 革命
stage: 4
domain: systems-hardware
status: complete
difficulty: advanced
tags: [containers, linux-namespaces, cgroups-v2, cfs-throttling, oom-killer, psi, overlayfs, copy-up, capabilities, seccomp-bpf, gvisor, firecracker, microvm, kvm, virtualization, ebpf, verifier, jit, xdp, cilium]
prerequisites: [sys-00-index, sys-01-os-vm-and-high-perf-io, sec-01-trust-boundary-zero-trust]
related: [sys-03-gpu-architecture-and-memory-wall, net-03-vps-netstack-reverse-proxy, sec-02-applied-crypto-pki-tls, sec-04-system-vulns-and-defense]
summary: 彻底打破“Docker 容器就是轻量虚拟机”的普遍错觉，从 Linux 内核机制拆解 Namespaces 视图隔离、Cgroups v2 资源配额（CFS CPU 节流抖动、OOM Killer 与 PSI 压力指标）和 OverlayFS 整文件写时复制代价；深入分析 Capabilities 与 seccomp-bpf 权限收口为何依然存在共享内核天花板，对比 gVisor、Firecracker MicroVM 与 KVM 硬件虚拟化（VT-x/EPT）在多租户不可信沙箱中的选型边界，并揭示 eBPF（Verifier + JIT）在 XDP/Cilium 高速网络与零侵入内核可观测性中的范式革命。
---

# 容器不是虚拟机：Linux 隔离底层、虚拟化边界与 eBPF 革命

## 0. 知识边界：跳过的基础 vs 深挖的隐藏层

| 网上随手可查的基础（本文跳过） | 大多数人不知道但决定云原生稳定性与多租户安全生死的底层机制（本文深挖） |
| :--- | :--- |
| `docker run / build / compose` 命令、Dockerfile 语法与 K8s YAML 入门 | **容器本质**：容器里没有任何“独立操作系统”，它只是宿主机上戴了 **Namespaces 视图滤镜**与 **Cgroups v2 资源手铐**的普通进程，全部容器**共享同一个 Linux 内核** |
| “给 Pod 配上 CPU 和内存 limit 就安全稳定了” | **Cgroups v2 两大生产暗礁**：**CFS CPU 节流（Throttling）**为何让 64 核空闲宿主机里的容器每 100ms 卡死 87ms？**OOM Killer（Exit Code 137）**为何把容器 Page Cache 也计入账本？以及 **OverlayFS 整文件 Copy-Up** 写放大灾难 |
| “把代码放进 Docker 就实现了安全沙箱隔离” | **共享内核边界 vs 强隔离光谱**：为何 **Capabilities + seccomp-bpf** 依然挡不住多租户不可信代码/AI Code Interpreter 的内核 CVE 逃逸？**gVisor（用户态内核）** vs **Firecracker MicroVM / KVM（VT-x + EPT 硬件虚拟化）**如何做工程取舍 |
| “写内核扩展必须写 C 内核模块，或者只能用 `iptables`” | **eBPF（Verifier 静态形式化证明 + JIT 原生机器码）**：如何在绝不宕机的前提下把可编程逻辑安全注入 Linux 内核，借 **XDP / Cilium** 彻底绕过 `iptables` 与 `nf_conntrack` 线性墙并实现零侵入全栈可观测性 |

## 1. 知识导图与因果逻辑链

```mermaid
flowchart TB
    HOST["物理宿主机：单一共享 Linux 内核"] --> NS["Linux Namespaces 视图隔离<br/>PID / NET / MNT / UTS / IPC / USER / CGROUP<br/>制造独占系统假象 + veth pair 网络栈"]
    HOST --> CG["Cgroups v2 统一层级资源配额<br/>CFS cpu.max 节流抖动 / memory.max OOM Killer<br/>PSI 压力失速监控与脏页统一记账"]
    HOST --> OV["OverlayFS 联合文件系统<br/>Lower 只读镜像层 + Upper 可写层 -> Merged<br/>暗礁：改 1 字节触发整文件 Copy-Up + inode 耗尽"]

    NS --> CAP["内核权限收口（仍共享单一内核）<br/>Linux Capabilities 切碎 root<br/>+ seccomp-bpf 默认拒绝高危系统调用白名单"]
    CG --> CAP
    OV --> CAP
    CAP --> ISO["多租户不可信代码与 AI 沙箱硬边界<br/>单内核 CVE 一破全崩 -> 必须升级强隔离层"]
    ISO --> GV["用户态内核：gVisor Sentry<br/>Go 重写约 250 个 syscall，大幅收窄宿主机内核暴露面"]
    ISO --> VM["硬件虚拟化：KVM + VT-x/EPT -> Firecracker MicroVM<br/>每租户独立 Guest 内核 + Rust 极简 VirtIO 125ms 冷启动"]

    HOST --> EBPF["内核可编程革命：eBPF 虚拟机<br/>Verifier 静态防死循环/越界 + JIT 编译为原生机器码 + CO-RE"]
    EBPF --> NET["网络降维打击：XDP 网卡驱动早丢包<br/>Cilium 用 O(1) eBPF Map 淘汰 O(N) iptables/conntrack"]
    EBPF --> OBS["零侵入可观测与运行时安全<br/>kprobe/uprobe/tracepoint/LSM 纳秒追踪与阻断"]
```

---

## 2. 容器的真相：Linux Namespaces、Cgroups v2 与 OverlayFS 三位一体

### 2.1 Namespaces（命名空间）：制造“独占操作系统”错觉的内核视图滤镜

如果有人在宿主机上执行 `ps aux`，你会直接看到所有 Docker 容器里运行的 `nginx`、`python`、`postgres` 进程以普通进程形态排排坐——因为**容器根本没有独立的操作系统内核，它只是 Linux 内核在 `clone()` / `unshare()` 系统调用上附加的一组 Namespaces 视图过滤标签**：
- **PID Namespace**：让容器里的主进程误以为自己是 `PID 1`（因此容器主进程必须承担回收僵尸进程与正确响应 `SIGTERM` 的职责，不能直接用不转发信号的 Shell 包装，否则 `docker stop` 每次都要卡死 10 秒后被 `SIGKILL` 强杀）；
- **NET Namespace**：为容器分配独立的网卡接口、路由表与 Netfilter 规则，再通过一对成对连接的虚拟以太网设备 **`veth pair`（Virtual Ethernet Pair，一端 `eth0` 在容器 NET Namespace 内、另一端 `veth*` 插在宿主机 `docker0` 网桥上）**完成跨命名空间报文转发（这正是阶段 2 `net-03` 中 Docker 在宿主机 `PREROUTING` 注入 DNAT 绕过 UFW 防火墙的底层拓扑！）；
- **MNT / UTS / IPC / CGROUP / TIME Namespace**：分别隔离挂载点视图（`pivot_root` 切根文件系统）、主机名、POSIX/System V **IPC 共享内存**与消息队列、Cgroup 树视图及单调时钟；
- **USER Namespace（UserNS，极易被忽略的安全分水岭）**：默认 Docker 容器里的 `UID 0 (root)` 映射到宿主机上**依然是真正的宿主机 `UID 0 (root)`**！一旦挂载目录配置不当（如误挂宿主机 `/var/run/docker.sock` 或 `/etc`）或内核发生逃逸，容器内进程瞬间拥有宿主机最高权限。启用 **USER Namespace（UserNS / Rootless 容器 / K8s UserNS）** 后，内核通过 `/proc/<pid>/uid_map` 把容器内的 `UID 0` 映射为宿主机上毫无特权的普通非特权用户（如 `UID 100000`），大幅压低容器逃逸后的破坏半径。

### 2.2 Cgroups v2：统一层级、CFS CPU 节流抖动、OOM Killer 与 PSI

Namespaces 负责“**看不见别人**”，**Cgroups（Control Groups）** 负责“**用不超配额**”。老旧的 Cgroups v1 将 `cpu`、`memory`、`blkio` 拆成互不关联的多棵独立树，导致一个经典死结：容器写文件先落入全局 Page Cache，后续异步脏页回写（关联 `sys-01`）竟然绕过了该容器的 `blkio` 磁盘限速！**Cgroups v2（Unified Hierarchy，统一单树层级，现代 Linux/K8s 默认标准）** 把内存控制器与 IO 控制器真正打通，使异步脏页写回也能精准归属到发起写入的容器账本上。

然而即便上了 Cgroups v2，生产环境依然高频踩中三大隐藏机制：
1. **CFS CPU 节流（CPU Throttling，`cpu.max`）制造的百毫秒幽灵延迟**：
   - 当你在 Kubernetes 给一个 8 线程运行的 Go/Java/Node 微服务设置了 `limits.cpu: 1`（对应 Cgroups v2 的 `cpu.max = 100000 100000`，即每 **100 ms** 周期最多消耗 **100 ms** 累计 CPU 时间）。
   - 如果突发请求同时唤醒 8 个线程并行跑在 8 个物理核上，**仅仅过了 12.5 ms 真实墙钟时间**，累计 CPU 耗时就达到了 $8 \times 12.5 = 100\text{ ms}$ 配额上限！
   - 此时哪怕这台 64 核物理宿主机还有 **90% 的核彻底闲着**，Linux CFS 调度器也会把整个容器强制冻结 **87.5 ms** 直到下一个 100 ms 周期刷新！结果就是业务监控 CPU 平均使用率只有 40%，但接口 P99 延迟每隔 100 ms 就莫名飙升出 80–200 ms 的锯齿状尖刺！
   - **破局**：查 `/sys/fs/cgroup/cpu.stat` 中的 `nr_throttled` 与 `throttled_usec`；让运行时并发线程数感知容器配额（如 Go 的 `automaxprocs` / JVM `-XX:ActiveProcessorCount`）；在可控内部集群中对延迟敏感服务采用仅设 `requests.cpu` 权重（`cpu.weight`）而不设过紧的硬 `limits.cpu`。

2. **Memory Cgroup 与 OOM Killer（Exit Code 137）**：
   - Cgroups v2 区分软墙 **`memory.high`**（超过后强制触发内核同步内存回收并节流进程，给监控留出缓冲期）与硬墙 **`memory.max`**（对应 K8s `limits.memory`）。
   - **关键误区**：容器的 `memory.current` 同时包含匿名内存（堆/栈 RSS）、`tmpfs` 以及**容器读文件产生的 Page Cache**！尽管干净的文件缓存会在撞墙前优先被内核逐出回收，但尚未及时刷盘的脏页、无法在无 Swap 下释放的 `tmpfs` / `/dev/shm` 与匿名堆内存一旦冲破 `memory.max`，内核立刻触发 **Cgroup OOM Killer**，根据内存占比与 `oom_score_adj` 挑选目标直接发出不可捕获的 `SIGKILL`（容器退出码 $128 + 9 = \mathbf{137}$）。

3. **PSI（Pressure Stall Information，压力失速指标）**：
   - Cgroups v2 原生暴露 `cpu.pressure`、`memory.pressure`、`io.pressure`，以 `some`（至少一个任务在等资源）和 `full`（所有任务全部卡死等资源）百分比精确量化系统“快要窒息的程度”，让现代弹性伸缩器与 `systemd-oomd` 能够在服务彻底雪崩前提前介入。

### 2.3 OverlayFS 联合文件系统与 Copy-Up 写时复制隐性代价

Docker 镜像为什么能实现秒级拉取与多容器共享基础层？底层依赖 **OverlayFS（联合挂载文件系统）**：
- 它将若干只读镜像层叠成 **`lowerdir`**，把容器运行时的可写目录作为 **`upperdir`**（辅以同文件系统的 `workdir` 保证原子重命名），最终向上呈现为一个无缝融合的 **`merged`** 目录视图；删除底层文件时并不会真删镜像，而是在 `upperdir` 创建一个主次设备号为 `0/0` 的特殊字符设备 **Whiteout 文件**把下层文件遮住。
- **隐藏性能炸弹 —— 整文件写时复制（File-Level Copy-Up）**：与 `sys-01` 虚拟内存按 4 KB 页拷贝不同，OverlayFS 的写时复制是**文件粒度**的！假设镜像基础层里打包了一个 2 GB 的 SQLite 文件或静态索引库，容器启动后哪怕只修改了该文件里的 **1 个字节**（甚至只是 `chmod`/`chown` 改了文件元数据！），内核都必须先把**整整 2 GB 文件从 `lowerdir` 完整拷贝到 `upperdir`**，再执行那 1 字节的修改——瞬间制造秒级 IO 卡顿与双倍磁盘占用！此外大量小文件镜像层极易打爆宿主机文件系统的 **inode 上限**（表现为 `df -h` 还有 50% 空间却报错 `No space left on device`，`df -i` 已 100% 满）。因此**任何数据库、日志与高频读写目录绝不可落在 OverlayFS 容器层，必须挂载宿主机独立 Volume（`ext4`/`xfs`）**。

---

## 3. 内核权限收口与强隔离边界：为何多租户场景容器不够安全？

### 3.1 Linux Capabilities 与 seccomp-bpf：切割超级权限与缩小系统调用攻击面

为了在共享内核的前提下尽可能压缩阶段 3（`sec-01`）强调的**爆炸半径**，现代容器运行时默认叠加两道内核权限收口机制：
1. **Linux Capabilities（细粒度特权切割）**：内核把传统全能 `root` 拆解为 40 余项独立权限位（如仅允许绑定 1024 以下端口的 `CAP_NET_BIND_SERVICE`、抓包所需的 `CAP_NET_RAW`、调试跟踪所需的 `CAP_SYS_PTRACE`）。Docker 默认会剥离绝大多数高危能力，仅保留十余项基础能力。生产加固黄金法则是 **`--cap-drop=ALL` 再按需 `--cap-add` 最小项**，并**严禁使用 `--privileged` 或授予 `CAP_SYS_ADMIN`**——因为 `CAP_SYS_ADMIN` 允许挂载设备、操作 cgroup 与命名空间，安全界公认 **`CAP_SYS_ADMIN` 基本等同于宿主机完整 `root`（可直接触发多种容器逃逸路径）**！
2. **`seccomp-bpf`（Secure Computing Mode 系统调用过滤）**：在内核系统调用入口处挂入一段经典 BPF 过滤规则，按白名单审查当前进程发起的每一次系统调用编号与参数（结合 `PR_SET_NO_NEW_PRIVS` 防止子进程通过 `setuid` 二进制提权）。Docker 默认 seccomp 策略直接禁用超过 **44 个高危系统调用**（如 `kexec_load`、`mount`、`reboot`、`bpf`、`perf_event_open`、`ptrace`、以及前文提到的绕过单调用审计的 `io_uring_setup`），即便容器内业务被 RCE 攻破，攻击者也无法直接触碰大量冷门内核子系统漏洞！

### 3.2 共享内核的根本局限：容器 vs gVisor vs Firecracker MicroVM / KVM 硬件虚拟化

即便你拉满了非 root 用户 + 只读根文件系统 + `cap-drop=ALL` + `seccomp-bpf`，**标准 Linux / Docker 容器依然绝不能用来直接运行来自外部用户的不可信代码**（例如公有云 FaaS Serverless 函数、在线评测系统 OJ、或 **大模型 AI Agent 代码执行器 / Code Interpreter 直接执行模型生成的任意 Python/Bash 脚本**）。原因极其硬核：
- **单一故障域（Shared Kernel Attack Surface）**：宿主机上所有容器共享同一个超过 **3000 万行 C 代码**的 Linux 内核、超过 300 个活跃系统调用、`Netfilter`/`OverlayFS`/`futex`/`dirty pipe` 等复杂状态机。只要任意一个内核提权 CVE 被触发（或像 `sys-01` 与阶段 3 `sec-02` 讨论的 **Spectre / L1TF / MDS 硬件缓存推测执行侧信道**跨越共享物理核 SMT 线程读取邻居内存），**整台宿主机上所有租户的数据与密钥瞬间全军覆没**！

为了在“极致密度/毫秒冷启动”与“不可信多租户硬隔离”之间取得平衡，现代云原生演化出清晰的三级隔离光谱：

| 隔离范式 | 代表技术 | 核心隔离边界与机理 | 冷启动 / 内存开销 | 典型短板与最佳适用场景 |
| :--- | :--- | :--- | :--- | :--- |
| **OS 级共享内核容器** | Docker / containerd (`runc`) | Namespaces + Cgroups v2 + Capabilities + `seccomp-bpf`；**共享宿主机唯一 Linux 内核** | ~50 ms / < 2 MB | 共享内核面过大；**仅适合同一信任域内的可信微服务与内部业务** |
| **用户态内核沙箱** | **gVisor** (`runsc`) | 在用户态用内存安全的 **Go** 编写独立内核（`Sentry`），通过 `systrap`/`KVM` 拦截容器全部系统调用并在用户态模拟执行，仅向宿主机内核暴露约 50 个极简 syscall，文件 IO 经独立 `Gofer` 进程代理 | ~150 ms / ~15 MB | 高频系统调用与重磁盘 IO 场景有明显延迟损耗；**适合 Cloud Run、GKE Sandbox 与不可信插件/轻量 AI 沙箱** |
| **硬件虚拟化微虚拟机（MicroVM）** | **AWS Firecracker** / Kata Containers | 依托 CPU 硬件虚拟化指令集（**Intel VT-x / AMD-V 非根特权环** + **EPT/NPT 二维硬件页表** + **IOMMU/VT-d**）与 Linux **KVM**，为每个租户运行**完全独立的 Guest Linux 内核**；Firecracker 用 **Rust** 重写极简 VMM，砍掉 BIOS/软驱/遗留 PCI 仿真，仅保留精简 **VirtIO** 设备（`virtio-net`/`block`/`vsock`） | **~125 ms / ~5 MB** | 需宿主机支持裸金属或嵌套虚拟化（`/dev/kvm`）；**公有云多租户不可信代码与 AI Code Interpreter 黄金标准（AWS Lambda / Fargate / Fly.io / E2B）** |

> **硬件侧信道补强（回连阶段 3 `sec-02`）**：即便上了 KVM / Firecracker，若两个不同租户的 vCPU 调度到同一颗物理 CPU 核心的两个 **超线程（SMT / Hyper-Threading）** 上，仍共享 L1 缓存与执行端口，面临跨核/同核微架构缓存侧信道风险。因此高安全级别云平台（如 AWS Nitro / Firecracker 生产部署）还会叠加**禁用 SMT 或强制物理核级租户亲和隔离**、开启 **KPTI / Retpoline** 缓解机制。

---

## 4. eBPF 革命：安全可编程内核、XDP 极速网络与零侵入可观测性

### 4.1 eBPF 底层机理：Verifier 静态形式化验证 + JIT 原生机器码

过去四十年，想扩展或观测 Linux 内核只有两条痛苦的路：要么等社区花 3–5 年合入上游主线并升级全网内核，要么自己写 **C 内核模块（LKM）**——但内核模块跑在 Ring 0 无保护区，**一行空指针解引用或死循环就能让整台生产服务器当场 Kernel Panic 宕机**！

**eBPF（Extended Berkeley Packet Filter）** 彻底改写了操作系统演进规则：它在 Linux 内核里内置了一套轻量、事件驱动的**沙箱虚拟机**，允许用户态动态加载小程序挂载到几乎任何内核钩子（网卡驱动 `XDP`、流量控制 `tc`、`socket`、内核函数 `kprobe`/`fentry`、静态跟踪点 `tracepoint`、用户态函数 `uprobe` 及安全钩子 `BPF LSM`），同时靠三驾马车做到**既绝对安全又接近原生 C 性能**：
1. **eBPF Verifier（内核静态验证器）**：程序通过 `bpf()` 系统调用加载前，内核 Verifier 会对控制流图执行符号抽象解释与路径状态探索（早期内核要求严格无环 DAG，**Linux 5.3+ 已支持可证明终止的有界循环 Bounded Loops，以及后续引入的 `bpf_loop` 辅助函数与迭代器**，并在百万级验证指令上限内穷尽收敛），强行证明四条铁律——**① 必然在有限指令步内终止（杜绝死循环卡死内核）；② 每一次指针与数组解引用都在边界之内；③ 绝不读取未初始化寄存器或将内核真实地址泄露给用户态；④ 栈空间严控在 512 字节以内**。只要有一条分支无法被证明安全，加载当场拒绝！
2. **JIT Compiler（即时编译器）**：通过 Verifier 审查的字节码，立刻由内核 JIT 编译成宿主机原生的 **x86-64 / ARM64 机器码**，执行速度与原生编译进内核的 C 代码几乎零差距，并通过无锁共享的 **eBPF Maps（Hash Map、Per-CPU Array、RingBuf）** 与用户态高效双向交换数据；
3. **CO-RE（Compile Once – Run Everywhere）+ BTF（BPF Type Format）**：过去不同 Linux 发行版内核结构体字段偏移略有不同，导致每次运行都要在生产机装 Clang/LLVM 和内核头文件现场编译；借助内核自带的 **BTF 类型元数据**，`libbpf` 在加载瞬间自动重定位结构体字段偏移，实现“编译一次，全版本内核直接运行”。

### 4.2 网络与安全降维打击：XDP、Cilium 如何绕过 iptables / conntrack 瓶颈

在阶段 2 [VPS 生产网络栈](../02-network-infra/03-vps-netstack-and-reverse-proxy.md) 中，我们看到传统 Linux 防火墙与 Kubernetes `kube-proxy` 依赖 **`iptables` 顺序链与 `nf_conntrack` 状态表**：当集群扩张到 5,000–10,000 个 Service 时，`iptables` 规则膨胀至数万条，每个新包都要做 **$O(N)$ 线性遍历**，更新一条规则甚至要全量锁定重建整张表；同时面对千万级 PPS 的 SYN Flood / DDoS，内核光是为每个垃圾包分配并释放 **`sk_buff`** 套接字结构体就能瞬间把 CPU 打满。

eBPF 在两个关键节点直接掀翻了这张旧桌子：
- **XDP（eXpress Data Path，极速数据路径）**：把 eBPF 程序直接挂载到**网卡驱动收包中断的最前沿——甚至早于 Linux 内核分配 `sk_buff` 之前！** 网卡 DMA 刚把原始以太网帧放进内存环，XDP 程序在纳秒级就能解析包头并做出三种极速裁决：`XDP_DROP`（直接原地丢弃，单核即可轻松抗住 **2,000 万+ PPS** DDoS 攻击，这是 Cloudflare L4Drop 的核心基石）、`XDP_TX`（改写 MAC/IP 后原路弹回，实现超高速 L4 负载均衡如 Meta Katran）、或 `XDP_REDIRECT`（零拷贝直送另一网卡或用户态 `AF_XDP` 队列）。
- **Cilium（eBPF 原生 CNI 与无 Sidecar 服务网格）**：彻底抛弃 `kube-proxy` 的 `iptables` 线性链，改在 **`socket` 连接建立钩子（`cgroup/connect`）** 与 **`tc` 钩子**通过 **$O(1)$ 复杂度的 eBPF Hash Map** 直接完成 Service 负载均衡地址转换；同节点 Pod 互访更能借助 **`sockmap` / `sockops`** 直接把发送端 Socket 数据短接塞进接收端 Socket，**整段跳过 TCP/IP 协议栈与 Netfilter/conntrack**！同时 Cilium 把阶段 3 的**零信任身份标签**编入 eBPF Map，不再依赖脆弱的动态 IP 白名单。

### 4.3 eBPF 内核可观测性与零侵入运行时安全（Hubble / Pixie / Tetragon）

传统分布式链路追踪和 APM（应用性能监控）要求在每个业务代码库里侵入式接入 SDK、改代码、重发版，且语言割裂（Go/Java/Python/Rust 各一套）。基于 eBPF 的新一代可观测性与运行时安全工具（如 **Cilium Hubble、Pixie、Falco、Tetragon**）直接在内核层降维观测：
- 挂接 `tracepoint`/`kprobe` 精准统计每条连接的真实 RTT、TCP 重传、DNS 解析延迟与磁盘 IO 分布，CPU 开销通常 **< 1%–3%**；
- 挂接用户态动态库钩子 **`uprobe`** 到 `libssl.so` 的 `SSL_write`/`SSL_read` 入口，甚至能在**不改一行业务代码、不配置中间人伪造证书**的前提下，直接观测本机进程加密前/解密后的 HTTP/gRPC/SQL 请求语义！
- 挂接 **BPF LSM（Linux Security Modules）**（如 **Tetragon**）：突破传统事后异步告警的滞后（等告警发出时数据早被偷完了），一旦检测到 Web 容器试图执行 `/bin/sh`、读取 `/etc/shadow` 或修改受保护敏感路径，直接在内核系统调用返回前**同步 `SIGKILL` 熔断阻断**，把阶段 3 的纵深防御与最小权限彻底焊死在操作系统内核最底层！

---

## 5. 真实工程卡壳现场诊断矩阵

| 线上诡异症状 | 大众常见误判 | 真正的容器/虚拟化/eBPF 隐藏根因 | 排查与破局手段 |
| :--- | :--- | :--- | :--- |
| K8s 宿主机 64 核 CPU 使用率仅 15%，但内部 Go/Java 服务每隔 100ms 出现一次 80–150ms 的 P99 延迟尖刺 | “GC 停顿或下游网络抖动” | **Cgroups v2 CFS CPU 节流（Throttling）**：多线程短时间耗尽 100ms 周期配额后被内核强制挂起等待下周期刷新 | 查容器 `cpu.stat` 的 `nr_throttled` 与 `throttled_usec`；对齐运行时线程数（`automaxprocs`）与配额，放宽或取消非必需的紧 `limits.cpu` |
| 容器日志里无任何业务异常与 OOM 堆栈，Pod 突然重启并显示 `OOMKilled (Exit Code 137)` | “代码内存泄漏但没打印日志” | 进程冲破 Cgroup **`memory.max`**（含匿名堆、`/dev/shm` 与大量未回收缓存）被宿主机内核 **OOM Killer** 直接发 `SIGKILL` 强杀，应用根本来不及写日志 | 查 `dmesg -T \| grep -i oom` 与 `memory.events`（`oom_kill`）；区分 `memory.stat` 中的 `anon` vs `file`；配置 `memory.high` 预警与 JVM/Go `GOMEMLIMIT` 软上限 |
| 在 Docker 容器里直接跑小型 SQLite/数据文件更新，首次修改大文件卡死好几秒，或磁盘空间剩一半却报 `No space left on device` | “宿主机 SSD 坏了” | **OverlayFS 整文件 Copy-Up** 将镜像层大文件整份拷贝至 `upperdir` 才写 1 字节；或大量镜像小文件打满宿主机 **inode** | 查 `df -i` 确认 inode；所有数据库与高频可写状态一律挂载独立 **Volume** 绕开 OverlayFS |
| 上线 AI Agent 代码解释器（执行大模型生成的 Python 脚本），直接用普通 Docker + `seccomp` 运行，安全评审直接一票否决 | “已经非 root 运行并加了只读挂载，容器很安全” | **共享单一 Linux 内核风险**：任意内核提权 CVE 或资源/侧信道逃逸即可打穿宿主机全部租户与云凭证 | 不可信多租户代码执行必须升级隔离边界，采用 **Firecracker MicroVM（KVM 硬件虚拟化）** 或 **gVisor** 用户态内核沙箱 + 严格出站网络隔离 |
| 大型 K8s 集群 Service 破 5000 个后，节点网络延迟飙升、`kube-proxy` CPU 爆表且 `nf_conntrack` 频繁丢包 | “网卡带宽不够，升级万兆网卡” | `kube-proxy` 维护数万条 **`iptables` 线性规则链**，每个连接都要 $O(N)$ 遍历匹配并争抢 `nf_conntrack` 全局状态表 | 切换至 **Cilium（eBPF CNI + `kube-proxy` replacement）**，用 $O(1)$ eBPF Hash Map 替代 `iptables` 并在边缘启用 **XDP** 抗泛洪 |

---

## 6. 上下游逻辑链

- **所属专题总图**：[专题四总导图：现代计算机系统与算力硬件栈完整因果链](./00-systems-hardware-index.md) (`sys-00-index`)
- **前置基础**：[01-os-virtual-memory-and-high-perf-io.md](./01-os-virtual-memory-and-high-perf-io.md) (`sys-01-os-vm-and-high-perf-io`)（理解虚拟内存页表、Page Cache 记账、Syscall 边界与 `io_uring` 审计特征）、[信任边界与零信任纵深防御](../03-security-trust/01-trust-boundary-and-zero-trust.md) (`sec-01-trust-boundary-zero-trust`)（明确为何必须用硬边界隔离收缩爆炸半径）。
- **同专题下游延伸**：[03-gpu-architecture-and-memory-wall.md](./03-gpu-architecture-and-memory-wall.md) (`sys-03-gpu-architecture-and-memory-wall`) —— 当容器与集群调度遇上异构 GPU 算力卡（NVLink 拓扑、GPU 设备隔离与 RDMA 零拷贝通信），看懂底层硬件微架构如何决定 AI 集群利用率。
- **跨阶段深度闭环**：
  - **阶段 2（VPS 网络栈与 Netfilter/Conntrack）**：[VPS 生产网络栈、Netfilter/Conntrack 与反向代理流量治理](../02-network-infra/03-vps-netstack-and-reverse-proxy.md) (`net-03-vps-netstack-reverse-proxy`) —— 从本文的 `veth pair`、`NET Namespace` 与 **eBPF XDP/Cilium** 彻底看透 Docker 绕过 UFW 根因与突破 `iptables`/`conntrack` 天花板的现代解法；
  - **阶段 3（安全边界、侧信道与纵深防护）**：[现代应用密码学工程与 PKI/TLS 信任链深解](../03-security-trust/02-applied-crypto-and-pki-tls.md) (`sec-02-applied-crypto-pki-tls`)（SMT 硬件缓存侧信道与多租户物理核隔离）、[系统级漏洞机理与纵深防护](../03-security-trust/04-system-vulns-and-defense-mechanisms.md) (`sec-04-system-vulns-and-defense`)（用 Capabilities、`seccomp-bpf`、BPF LSM 与 MicroVM 把应用层防线延伸至操作系统内核与硬件层）。
