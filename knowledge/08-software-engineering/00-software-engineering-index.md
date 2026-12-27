---
id: swe-00-index
title: 领域八索引：软件架构、前后端工程与上线边界
stage: 8
domain: software-engineering
status: complete
difficulty: intermediate
tags: [software-engineering, frontend, backend, api, architecture, boundaries, permissions, privacy, compliance, production, index]
prerequisites: [atlas-00-radar]
related: [swe-00a-software-stack-foundations, swe-01-frontend-client-boundaries, swe-02-backend-api-reliability, swe-03-app-archetypes-boundaries, swe-04-privacy-compliance-production, swe-05-docker-deployment-engineering, swe-06-file-formats-and-serialization, ai-00-index, sys-00-index, net-00-index, sec-00-index, cw3-00-index, soc-00-index, found-00-index]
summary: 领域八（软件架构、前后端工程与上线边界）文档索引：涵盖全栈开发基础（00a）、前端边界（01）、后端可靠性（02）、六类软件形态权限安全（03）、隐私合规与上线核查（04）、Docker 容器部署工程（05）及常见文件格式与序列化全景（06）。
---

# 领域八索引：软件架构、前后端工程与上线边界

本目录面向真实生产软件的设计、开发与上线交付，覆盖前后端基础架构、客户端与服务端边界划分、各类软件形态（Web SaaS、移动端、桌面端、浏览器插件、CLI/本地 Agent、AI 应用）的权限与安全约束，以及隐私合规与运维防线。

## 1. 知识结构图

```mermaid
flowchart LR
    F0["00a 软件工程与全栈交付基础<br/>前后端契约 / 环境隔离 / 密钥管理 / 测试与 CI-CD"]
    FE["01 前端工程与客户端边界<br/>渲染管线 / CSR-SSR-RSC / 状态管理 / 客户端不可信原则"]
    BE["02 后端架构与生产可靠性<br/>契约校验 / 幂等与并发锁 / Webhook / 队列 / 文件上传 / 迁移"]
    ARCH["03 各类型软件边界与权限安全<br/>Web SaaS / 移动端 / 桌面端 / 插件 / CLI-Agent / AI 应用"]
    PRIV["04 数据隐私、合规与上线核查<br/>PII 分级 / 日志脱敏 / 删除与导出 / 费用熔断 / 灾备清单"]
    DOCK["05 Docker 容器与部署工程<br/>OCI 分层 / 多阶段构建 / PID 1 / Compose / 安全加固"]
    FMT["06 文件格式、编码与序列化<br/>魔数 / UTF-8 / JSON-YAML-CSV / Parquet-Safetensors / ZIP-PDF"]

    F0 --> FE
    F0 --> BE
    F0 --> DOCK
    F0 --> FMT
    FE --> ARCH
    BE --> ARCH
    ARCH --> PRIV
    BE --> DOCK
    BE --> FMT
```

## 2. 文档清单

| 编号 | 层级 | 文档 | 覆盖内容 |
| :---: | :---: | :--- | :--- |
| 00a | 基础 | [软件工程与全栈开发基础：前后端分工、环境隔离、密钥管理与交付流水线](00a-software-engineering-and-web-stack-foundations.md) | 客户端-服务端职责边界、API 契约、Git/依赖锁文件、Dev/Staging/Prod 环境隔离、密钥管理、测试金字塔与部署基础 |
| 01 | 进阶 | [前端工程与客户端边界：渲染模式、状态管理、性能与不可信执行环境](01-frontend-architecture-and-client-boundaries.md) | 浏览器渲染管线、CSR/SSR/SSG/RSC 与水合陷阱、本地与服务端状态分离、前端代码公开性、XSS/富文本净化、资源缓存与性能指标 |
| 02 | 进阶 | [后端架构、API 边界与生产可靠性工程](02-backend-api-data-flow-and-reliability.md) | 入口 Schema 校验、幂等键与防超卖并发控制、支付与第三方 Webhook 验签对账、异步队列与死信、对象存储预签名上传、限流/观测与零停机数据库迁移 |
| 03 | 进阶 | [各类型软件的边界、权限与安全防护：Web、移动端、桌面端、插件、CLI 与 AI 应用](03-app-archetypes-permissions-and-boundaries.md) | 多租户 SaaS、iOS/Android App、Electron/Tauri 桌面端、浏览器扩展、CLI/本地脚本与 AI Agent 应用的专属权限边界、常见隐患与工程方案 |
| 04 | 进阶 | [数据隐私保护、合规工程与上线前检查体系](04-privacy-compliance-and-production-readiness.md) | PII 数据分级与最小化采集、日志脱敏、加密与密钥轮换、数据导出与彻底删除实现、第三方 SDK/API 隐私边界、云费用失控防护与上线核查清单 |
| 05 | 进阶 | [Docker 容器工程与部署实战](05-docker-containers-and-deployment-engineering.md) | OCI 分层缓存与 BuildKit 密钥挂载、多阶段构建、Alpine `musl` vs `glibc`、PID 1 `SIGTERM` 优雅停机、数据卷与 Compose、容器安全加固与 K8s 选型 |
| 06 | 进阶 | [常见文件格式全景：字符编码、数据序列化、列式存储、压缩归档与多媒体容器](06-file-formats-encoding-and-serialization.md) | 文件魔数、UTF-8/BOM/CRLF、JSON/YAML/TOML/CSV 陷阱、Protobuf/Parquet/Safetensors/GGUF、tar/ZIP/zstd 压缩、JPEG EXIF/SVG/MP4/PDF |

## 3. 关联领域

- **全局入口**：[跨领域知识总览](../00-atlas/00-unknown-unknowns-radar.md) · [全量文档索引](../00-atlas/01-five-stage-roadmap.md)
- **其他领域**：
  - [领域一：AI 与大模型](../01-ai-llm/00-ai-llm-index.md)
  - [领域二：计算机系统、编译与数据库](../02-systems-compilers/00-systems-compilers-index.md)
  - [领域三：网络协议与 Web 数据工程](../03-network-data/00-network-data-index.md)
  - [领域四：信息安全与密码学](../04-security-trust/00-security-trust-index.md)
  - [领域五：分布式系统与 Web3](../05-distributed-web3/00-distributed-web3-index.md)
  - [领域六：金融清算与市场微观结构](../06-finance-markets/00-finance-markets-index.md)
  - [领域七：能源电力与半导体产业](../07-energy-industry/00-energy-industry-index.md)
