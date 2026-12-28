---
id: swe-00-index
title: 领域八索引：软件架构、前后端工程与上线边界
stage: 8
domain: software-engineering
status: complete
difficulty: intermediate
tags: [software-engineering, frontend, backend, api, architecture, boundaries, permissions, privacy, compliance, production, docker, file-formats, observability, sre, git, cicd, formal-verification, tla-plus, index, mindmap]
prerequisites: [atlas-00-radar]
related: [swe-00a-software-stack-foundations, swe-01-frontend-client-boundaries, swe-02-backend-api-reliability, swe-03-app-archetypes-boundaries, swe-04-privacy-compliance-production, swe-05-docker-deployment-engineering, swe-06-file-formats-and-serialization, swe-07-observability-sre-debugging, swe-08-git-architecture-cicd, swe-09-time-money-unicode-verification, ai-00-index, sys-00-index, net-00-index, sec-00-index, cw3-00-index, soc-00-index, found-00-index, math-00-index]
summary: 领域八（软件架构、前后端工程与上线边界）文档索引与思维导图：涵盖全栈基础（00a）、前端边界（01）、后端可靠性（02）、六类软件权限安全（03）、隐私合规与上线核查（04）、Docker 容器部署（05）、文件格式与序列化（06）、可观测性与 SRE 排障（07）、Git 内核/模块化架构/CI-CD 治理（08），及时间/货币/Unicode 陷阱与 PBT/混沌/TLA+ 高阶验证（09）。
---

# 领域八索引：软件架构、前后端工程与上线边界

本目录面向真实生产软件的架构设计、代码协作、交付部署与线上稳定性全生命周期，覆盖前后端分工与客户端不可信边界、后端并发可靠性、六类软件形态权限约束、隐私合规、Docker 工程、文件格式、可观测性 SRE 排障及 Git/CI-CD 工程治理。

## 1. 领域思维导图

```mermaid
mindmap
  root((08 软件架构、全栈工程与上线边界))
    全栈契约与代码工程基石
      00a 全栈交付基础 — 前后端契约 · 环境隔离 · 密钥防泄露 · 测试金字塔
      08 Git 内核、架构与 CI-CD — Blob-Tree-Commit DAG · 原子提交与 bisect · 模块化单体与康威定律 · 不可变制品与 Feature Flags
      06 文件格式与序列化全景 — 魔数 · UTF-8 与 BOM · JSON-YAML-CSV 陷阱 · Protobuf 与 Parquet 与 Safetensors · ZIP 与 PDF
      09 隐形数据陷阱与高阶验证 — 单调时钟与夏令时 · 货币定点与银行家舍入 · Unicode 字素簇 · PBT 与混沌工程与 TLA+
    前后端与全形态软件边界
      01 前端工程与客户端边界 — 渲染管线 · CSR-SSR-RSC 水合 · 状态隔离 · 客户端不可信与 XSS 净化
      02 后端 API 与生产可靠性 — Schema 校验 · 幂等与并发锁 · Webhook 验签 · 队列 DLQ · Presigned URL · 零停机迁移
      03 六类软件权限与安全 — 多租户 SaaS · 移动端 IAP · Electron 沙箱 · 浏览器插件 · CLI 路径穿越 · AI 工具确认
    交付部署、可观测与合规底线
      05 Docker 容器与部署工程 — OCI 分层与 BuildKit 密钥 · 多阶段与 musl vs glibc · PID 1 优雅停机 · Compose 与加固
      07 可观测性、SRE 与排障 — Logs-Metrics-Traces 与 OTel · 高基数防爆 · SLI-SLO 错误预算 · 熔断退避 · 火焰图与无责复盘
      04 隐私合规与上线核查 — PII 分级与日志脱敏 · 彻底删除加密粉碎 · 外部 API 隐私 · 云费用硬上限 · RPO-RTO 清单
```

## 2. 因果思维演进链（从代码提交到生产交付、排障与合规闭环）

```mermaid
flowchart LR
    F0["00a 全栈交付基础<br/>前后端契约 / 环境隔离 / 密钥"]
    GIT["08 Git 内核、架构与 CI/CD<br/>Merkle DAG / 模块化单体 / 不可变晋级"]
    FMT["06 文件格式与序列化<br/>UTF-8 / JSON-YAML / Parquet / ZIP"]
    FE["01 前端工程与客户端边界<br/>CSR-SSR-RSC / 水合 / 不可信环境"]
    BE["02 后端架构与生产可靠性<br/>幂等锁 / Webhook / DLQ / 零停机迁移"]
    ARCH["03 六类软件边界与权限<br/>SaaS / 移动 / Electron / 插件 / CLI-AI"]
    DOCK["05 Docker 容器与部署工程<br/>多阶段 / BuildKit / PID 1 / Compose"]
    SRE["07 可观测性、SRE 与排障<br/>OTel / 错误预算 / 熔断 / 火焰图"]
    VER["09 隐形陷阱与高阶验证<br/>时钟-货币-Unicode / PBT / 混沌 / TLA+"]
    PRIV["04 数据隐私与上线核查<br/>PII 脱敏 / 加密粉碎 / 费用熔断 / 清单"]

    F0 -->|"规范版本历史、模块边界与自动化门禁"| GIT
    F0 -->|"打通浏览器渲染与客户端不可信边界"| FE
    F0 -->|"夯实服务端并发幂等与异步可靠性"| BE
    F0 -->|"统一跨端数据编码与文件解析安全"| FMT
    FE -->|"扩展到多端与多形态权限模型"| ARCH
    BE -->|"服务端权限校验与数据流支撑"| ARCH
    BE -->|"文件编解码与上传解析协同"| FMT
    GIT -->|"构建不可变 OCI 制品交付运行环境"| DOCK
    BE -->|"优雅停机、健康探针与容器部署"| DOCK
    DOCK -->|"上线后接入遥测、SLO 与灰度回滚"| SRE
    BE -->|"限流、重试抖动与链路排障闭环"| SRE
    ARCH -->|"权限隔离之上叠加隐私合规与灾备"| PRIV
    SRE -->|"日志脱敏与恢复演练落地最终核查"| PRIV
    FMT -->|"补齐时区、货币精度与字素簇边界陷阱"| VER
    BE -->|"用契约测试、PBT、混沌工程与 TLA+ 提前拦截隐蔽并发缺陷"| VER
    VER -->|"把反例回归与故障注入纳入稳定性体系"| SRE
```

## 3. 文档清单与实战推理路径

| 编号 | 层级 | 文档 | 覆盖内容 |
| :---: | :---: | :--- | :--- |
| 00a | 基础 | [软件工程与全栈开发基础：前后端分工、环境隔离、密钥管理与交付流水线](00a-software-engineering-and-web-stack-foundations.md) | 客户端-服务端职责边界、API 契约、Git/依赖锁文件、Dev/Staging/Prod 环境隔离、密钥管理、测试金字塔与部署基础 |
| 01 | 进阶 | [前端工程与客户端边界：渲染模式、状态管理、性能与不可信执行环境](01-frontend-architecture-and-client-boundaries.md) | 浏览器渲染管线、CSR/SSR/SSG/RSC 与水合陷阱、本地与服务端状态分离、前端代码公开性、XSS/富文本净化、资源缓存与性能指标 |
| 02 | 进阶 | [后端架构、API 边界与生产可靠性工程](02-backend-api-data-flow-and-reliability.md) | 入口 Schema 校验、幂等键与防超卖并发控制、支付与第三方 Webhook 验签对账、异步队列与死信、对象存储预签名上传、限流/观测与零停机数据库迁移 |
| 03 | 进阶 | [各类型软件的边界、权限与安全防护：Web、移动端、桌面端、插件、CLI 与 AI 应用](03-app-archetypes-permissions-and-boundaries.md) | 多租户 SaaS、iOS/Android App、Electron/Tauri 桌面端、浏览器扩展、CLI/本地脚本与 AI Agent 应用的专属权限边界、常见隐患与工程方案 |
| 04 | 进阶 | [数据隐私保护、合规工程与上线前检查体系](04-privacy-compliance-and-production-readiness.md) | PII 数据分级与最小化采集、日志脱敏、加密与密钥轮换、数据导出与彻底删除实现、第三方 SDK/API 隐私边界、云费用失控防护与上线核查清单 |
| 05 | 进阶 | [Docker 容器工程与部署实战](05-docker-containers-and-deployment-engineering.md) | OCI 分层缓存与 BuildKit 密钥挂载、多阶段构建、Alpine `musl` vs `glibc`、PID 1 `SIGTERM` 优雅停机、数据卷与 Compose、容器安全加固与 K8s 选型 |
| 06 | 进阶 | [常见文件格式全景：字符编码、数据序列化、列式存储、压缩归档与多媒体容器](06-file-formats-encoding-and-serialization.md) | 文件魔数、UTF-8/BOM/CRLF、JSON/YAML/TOML/CSV 陷阱、Protobuf/Parquet/Safetensors/GGUF、tar/ZIP/zstd 压缩、JPEG EXIF/SVG/MP4/PDF |
| 07 | 进阶 | [可观测性、SRE 稳定性工程、系统排障思维链与性能剖析实战](07-observability-sre-incident-debugging-and-performance.md) | OpenTelemetry 三大支柱关联、高基数标签防爆、SLI/SLO/错误预算、尾延迟放大、Full Jitter/熔断/舱壁、USE 排障、火焰图与无责复盘 |
| 08 | 进阶 | [Git 对象模型内核、模块化软件架构与现代 CI/CD 工程治理](08-git-internals-code-architecture-and-ci-cd-engineering.md) | Git Blob/Tree/Commit DAG、原子化提交与 `reflog`/`bisect`、模块化单体 vs 微服务与康威定律、一次构建多环境晋级与 Feature Flags |
| 09 | 进阶 | [软件工程高频隐形陷阱（时间、货币、Unicode）与高阶验证体系（PBT、混沌工程、TLA+）](09-time-money-unicode-pitfalls-and-formal-verification.md) | 单调时钟/IANA 时区/夏令时/闰秒、定点货币与银行家舍入分摊守恒、Unicode 字素簇与 NFC/NFD、契约测试/PBT/混沌工程与 TLA+ 模型检测 |

### 典型实战思维链（按问题直达）

- **从零做一款面向公网的新产品上线核查链**：`08`（模块化单体 + 原子提交 + 不可变 CI/CD）→ `01` & `02`（客户端不可信校验 + 后端幂等锁与零停机迁移）→ `03`（按 App 形态对齐权限沙箱）→ `05`（Docker 安全加固部署）→ `07` & `04`（OTel 可观测 + 脱敏 + 费用熔断 + 上线清单）。
- **线上突发 5xx / 延迟暴涨 5 分钟应急排障链**：`07`（先回滚/切 Feature Flag 止血 → RED 定范围 → USE 查资源 → On-CPU/Off-CPU 火焰图定位代码）→ `05`（查容器 PID 1 信号或健康探针崩溃重启）→ `08`（若属代码回归，用 `git bisect` 二分锁定问题提交并 `git revert`）。
- **处理文件上传、解析与数据交换防踩坑链**：`06`（魔数校验防伪装后缀、防 Zip Slip/YAML 执行/CSV 注入/EXIF 位置泄露）→ `02`（走对象存储 Presigned URL 直传不堵应用内存）→ `04`（敏感文件加密与留存策略）。

## 4. 关联领域

- **全局入口**：[跨领域知识总览](../00-atlas/00-unknown-unknowns-radar.md) · [全量文档索引](../00-atlas/01-five-stage-roadmap.md)
- **其他领域**：
  - [领域一：AI 与大模型](../01-ai-llm/00-ai-llm-index.md)
  - [领域二：计算机系统、编译与数据库](../02-systems-compilers/00-systems-compilers-index.md)
  - [领域三：网络协议与 Web 数据工程](../03-network-data/00-network-data-index.md)
  - [领域四：信息安全与密码学](../04-security-trust/00-security-trust-index.md)
  - [领域五：分布式系统与 Web3](../05-distributed-web3/00-distributed-web3-index.md)
  - [领域六：金融清算与市场微观结构](../06-finance-markets/00-finance-markets-index.md)
  - [领域七：能源电力与半导体产业](../07-energy-industry/00-energy-industry-index.md)
  - [领域九：应用统计、排队论、控制论与决策科学](../09-math-stats-decisions/00-math-stats-decisions-index.md)
