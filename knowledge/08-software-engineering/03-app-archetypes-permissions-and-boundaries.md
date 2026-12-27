---
id: swe-03-app-archetypes-boundaries
title: 各类型软件的边界、权限与安全防护：Web、移动端、桌面端、插件、CLI 与 AI 应用
stage: 8
domain: software-engineering
status: complete
difficulty: intermediate
tags: [multi-tenant-saas, tenant-isolation, entitlement, mobile-security, iap-receipt, keychain, deep-link, desktop-security, electron-ipc, tauri, browser-extension, content-script, cli-security, path-traversal, ai-agent-safety, tool-calling]
prerequisites: [swe-00-index, swe-01-frontend-client-boundaries, swe-02-backend-api-reliability, sec-01-trust-boundary-zero-trust]
related: [swe-04-privacy-compliance-production, sec-03-auth-oauth-jwt-passkeys, sec-04-system-vulns-and-defense, sys-02-containers-virtualization-and-ebpf, ai-05-modern-rag]
summary: 按真实软件形态逐一拆解六大常见应用的专属信任边界、权限模型、高频安全缺陷与标准工程解法：多租户 Web SaaS、移动端 iOS/Android App、桌面客户端（Electron/Tauri）、浏览器扩展插件、CLI 与本地自动化工具，以及大模型集成与 Agent 应用。
---

# 各类型软件的边界、权限与安全防护：Web、移动端、桌面端、插件、CLI 与 AI 应用

## 0. 范围与核心内容

| 前置基础（参见基础篇） | 本篇核心内容 |
| :--- | :--- |
| 前端代码公开性、后端 Schema 校验、基础认证与最小权限原则 | 按六类不同运行环境（云端服务端、移动设备、个人桌面 OS、浏览器多隔离世界、本地终端 Shell、大模型代理）逐一界定特权边界与访问控制模型 |
| 单机 Web 原型或单一端开发经验 | 多租户 SaaS 租户隔离与计费权益防漂移、移动端反编译/Keychain/IAP 服务端验单与 Deep Link 防劫持、桌面端 Electron/Tauri IPC 沙箱与本地 `127.0.0.1` 服务加固 |
| 本地脚本调用命令行、浏览器插件开发与接入大模型 API | 浏览器扩展 Content Script 隔离与 `activeTab` 最小宿主权限、CLI 参数数组防命令注入与 `realpath` 防路径穿越，以及 AI 工具调用人工确认（HITL）、代码沙箱与消费硬熔断 |

## 1. 六类软件形态信任边界总览

```mermaid
flowchart TB
    subgraph S1["Web SaaS（多租户服务端）"]
        W1["边界：浏览器 ⇄ API ⇄ 租户数据行<br/>核心防线：租户上下文强制注入 / 对象归属校验 / 计费权限服务端对齐"]
    end

    subgraph S2["移动端 App（iOS / Android）"]
        M1["边界：可反编译客户端 ⇄ OS 硬件存储 ⇄ 后端<br/>核心防线：严禁内嵌密钥 / Keychain-Keystore / 服务端验内购收据 / 校验 Deep Link"]
    end

    subgraph S3["桌面应用（Electron / Tauri）"]
        D1["边界：Web 渲染层 ⇄ 主进程 IPC ⇄ 本地文件系统<br/>核心防线：禁用 nodeIntegration / Context Isolation / IPC 参数白名单 / 签名更新"]
    end

    subgraph S4["浏览器扩展（Extension）"]
        E1["边界：宿主网页 ⇄ Content Script ⇄ Background Worker<br/>核心防线：最小 Host 权限 / 校验消息来源 / 禁止 eval 远程代码"]
    end

    subgraph S5["CLI / 本地自动化工具"]
        C1["边界：外部输入文件与参数 ⇄ 本地 Shell 与 FS<br/>核心防线：路径规范化防穿越 / 参数数组调用进程 / 凭据 0600 隔离"]
    end

    subgraph S6["AI / Agent 集成应用"]
        A1["边界：不可信外部文本 ⇄ 模型决策 ⇄ 工具与资金<br/>核心防线：写操作人工确认 / 沙箱执行代码 / 输出结构校验 / 额度硬熔断"]
    end
```

---

## 2. 多租户 Web SaaS：租户隔离、对象权限与计费边界

Web SaaS 面向大量互不信任的个人用户或企业团队（Organization / Workspace），最危险的故障不是页面报错，而是**跨租户数据串读（Tenant Bleed）**与**权限模型漂移**：

1. **租户隔离不能只靠“记得在每个 SQL 加 `WHERE org_id = ...`”**：一旦某位开发者在新增导出接口、搜索接口或缓存 Key（如用 `cache:report:42` 而非 `cache:org_7:report:42`）时漏掉租户过滤条件，A 公司员工即可直接读到 B 公司的全部商业机密。
   - **工程方案**：优先在数据库层启用 **PostgreSQL RLS（行级安全策略）** 兜底，或在数据访问层（Repository / ORM Middleware）强制要求所有业务查询必须传入不可伪造的服务端租户上下文 `ctx.tenantId`；所有查询、更新、删除都按 `(tenant_id, resource_id)` 复合条件执行；缓存键、对象存储路径与向量库过滤条件一律以 `tenant_id` 为强制前缀。
2. **角色变更与成员移除后的权限滞留**：团队管理员把离职成员移出组织或降级为只读角色后，若该成员手中的旧 JWT 还有 7 天有效期，且接口只验 JWT 里的 `role` Claim 而不查实时成员关系，离职者依然能删除团队数据！
   - **工程方案**：Access Token 保持极短有效期（5–15 分钟），对敏感管理操作（删库、导出、改角色、管理账单）实时核对数据库/Redis 成员状态，并在成员被移除时立即吊销其 Refresh Token Family。
3. **计费与权益（Entitlement）漂移**：套餐配额（如免费版最多 3 个项目、Pro 版解锁 API 密钥）必须在后端创建资源的事务内强校验，且以订阅状态表为唯一事实源（由支付 Webhook 驱动更新，绝不信任前端传入的 `plan: "pro"` 字段）。

---

## 3. 移动端 App（iOS / Android / 跨平台）：逆向环境与系统权限

与网页不同，移动应用安装包（`.apk` / `.ipa`）会完整下载到用户手机里，任何人都可以在几分钟内用 `jadx`、`apktool` 或 `strings` 反编译还原出字符串常量与接口地址：

1. **绝不在客户端内嵌高权密钥**：无论如何做代码混淆，把第三方云存储私钥、AI API Key、数据库直连密码写进 App 安装包都等同于公开发布。移动端只允许携带用户登录后换取的短期用户态 Token，通过自有后端中转访问高权资源。
2. **应用内购（IAP）必须走服务端验单**：攻击者在越狱/Root 设备上可以轻松 Hook 客户端内存或伪造本地支付成功回调。App 拿到 Apple StoreKit / Google Play Billing 购买凭证后，必须发送到自有后端，由后端直接调用 **App Store Server API / Google Play Developer API** 核验交易真实性、防止同一收据重复兑换（记录 `original_transaction_id` 唯一约束），并监听服务端退款/续订通知同步收回权益。
3. **敏感本地存储与明文泄露**：绝不要把 Token、私钥或个人敏感信息存进明文 `SharedPreferences`、`UserDefaults`、`AsyncStorage` 或未加密本地 SQLite 文件中；一律使用系统硬件级加密存储——**iOS Keychain** 与 **Android Keystore / EncryptedSharedPreferences**；同时禁用不必要的应用自动云备份敏感文件（Android `allowBackup` 审查）与后台多任务截图泄露敏感余额页。
4. **Deep Link / Universal Links 与 OS 权限最小化**：自定义 URL Scheme（如 `myapp://pay?to=...`）极易被手机上其他恶意 App 抢注或构造诱导链接触发敏感操作。优先采用经域名校验的 **iOS Universal Links / Android App Links**，且外部链接唤起后绝不自动执行转账/修改设置等写操作，必须经过明确参数白名单校验与用户二次确认。申请相机、定位、相册、通讯录等系统权限时遵循**按需延迟申请（Just-in-Time）**，且使用系统安全选择器（如 Photo Picker）替代索取全量相册读写权限。

---

## 4. 桌面应用（Electron / Tauri / 原生）：IPC 特权墙与本地服务风险

桌面软件运行在用户个人电脑上，拥有直接读写用户本机文档、读取剪贴板、执行本地命令的极高权限——一旦渲染层存在漏洞，危害会从“网页弹窗”瞬间升级为**完全接管用户整台电脑（RCE）**！

1. **Electron / WebView 架构的生死隔离线**：
   - 渲染进程（负责显示 HTML/React 界面，尤其是可能加载外部网页、Markdown 或第三方插件时）必须被视为**不可信沙箱**：强制开启 `contextIsolation: true`、`sandbox: true`，**绝对禁止 `nodeIntegration: true`**，也禁止将完整的 `fs` 或 `child_process` 模块直接暴露给 `window`！
   - 渲染进程只能通过 `preload` 脚本暴露的极窄白名单 **IPC（进程间通信）** 通道向主进程（或 Tauri 的 Rust Core）发起请求；主进程收到 IPC 调用后，必须像后端 API 一样严格校验参数类型、校验目标路径是否位于允许的工作目录内，并校验调用来源窗口的合法性（Tauri 中通过细粒度 Capabilities/ACL 严格约束每个窗口能调用的命令集合）。
2. **内嵌本地 HTTP 服务（`127.0.0.1:PORT`）的隐藏陷阱**：很多桌面软件会在本机启动一个 `localhost` API 供界面或 CLI 通信。如果该本地服务不校验身份与来源，用户浏览器里打开的任意恶意网页都可以通过跨站请求或 DNS 重绑定攻击悄悄请求 `http://127.0.0.1:PORT/run`！
   - **工程方案**：仅绑定 `127.0.0.1`（绝不绑定 `0.0.0.0` 暴露到局域网），启动时生成随机高熵共享令牌（Per-Launch Token）要求每次请求放入自定义 Header，同时严格校验 `Host` 与 `Origin` 头（或优先改用 Unix Domain Socket / Windows Named Pipe）。
3. **代码签名、自动更新与本机凭据**：未签名的桌面安装包会被 macOS Gatekeeper 与 Windows SmartScreen 拦截；自动更新机制（Auto-Updater）必须强制 HTTPS + 发布者公钥数字签名验签，防止中间人投递恶意更新包；保存登录凭据应调用操作系统钥匙串（macOS Keychain / Windows DPAPI / Linux libsecret），而非明文 JSON 配置文件。

---

## 5. 浏览器扩展插件：跨世界隔离与宿主权限最小化

浏览器扩展可以同时触达用户的银行网页、企业后台与个人 Cookie，因此浏览器商店审核与安全边界极其严格：

1. **理解三个隔离运行环境**：
   - **宿主页面主世界（Page Main World）**：网站自身的 JS 环境，完全不可信；
   - **内容脚本（Content Script）**：与宿主页面共享 DOM 树但拥有独立 JS 变量空间（Isolated World），仍应将页面 DOM 内容与 `window.postMessage` 视为不可信外部输入；
   - **后台服务线程（Background Service Worker, Manifest V3）**：拥有高权扩展 API（跨域请求、读写扩展存储），在 MV3 中空闲即被销毁，不可依赖内存全局变量长期存状态（需持久化到 `chrome.storage`）。
2. **宿主权限与消息校验原则**：
   - 严禁随手在 `manifest.json` 申请 `<all_urls>` 全局读写权限（既难以通过应用商店审核，又无限扩大失陷爆炸半径）；改用 **`activeTab`**（仅在用户主动点击扩展图标时临时授予当前标签页权限）或精确域名列表 + 运行时按需申请 `optional_host_permissions`。
   - 后台监听 `runtime.onMessage` 时，必须核查 `sender.id` 与 `sender.tab.url` 来源，避免恶意网页伪造消息驱动后台发起特权代理请求（防止把扩展变成任意网站的免费 SSRF 跳板）。
   - Manifest V3 严禁加载远程托管脚本或 `eval` 动态执行字符串，所有执行逻辑必须打包在审核通过的本地扩展包内。

---

## 6. CLI 工具、本地脚本与自动化 Agent：系统级破坏防线

本地命令行工具、构建脚本或具备文件/终端执行能力的本地 Agent 直接握有当前登录用户的操作系统权限，几行有疏忽的拼接代码就可能删光主目录或泄露全部本机密钥：

1. **命令注入与参数拼接防线**：绝对不要把用户参数、文件名或网页抓取到的标题直接用字符串拼进 `os.system(f"convert {filename}")` 或 `subprocess.run(cmd, shell=True)`！文件名一旦包含 `; rm -rf ~` 就会被 Shell 直接执行。一律使用**参数列表形式（`shell=False`，如 `subprocess.run(["convert", "--", safe_path])`）**，并在可变参数前加 `--` 终止选项解析（防止恶意文件名 `-rf` 被当成命令行标志）。
2. **路径穿越（Path Traversal）与符号链接逃逸**：当工具解压归档包（Zip Slip）、下载文件或按用户输入读写工作区文件时，必须先将目标路径解析为规范绝对路径（`realpath` / `Path.resolve()`，解开 `../` 与软链接），并严格校验其位于允许的根目录之下（`resolved.is_relative_to(allowed_root)`），拒绝一切逃逸写操作。
3. **本地凭据与终端历史泄露**：避免通过命令行位置参数传递密码或 API Key（例如 `mycli --token sk-xxx` 会被写入 `.bash_history`/`.zsh_history` 且在同一主机 `ps aux` 进程列表对其他用户可见）；应通过环境变量、标准输入管道（`--token-stdin`）或权限为 `0600` 的独立凭据文件/系统钥匙串读取。对危险破坏性操作（批量删除、覆盖文件、远程推送）提供 `--dry-run` 演练模式与显式确认。

---

## 7. AI / LLM 集成应用：不可信生成、工具权限与失控护栏

将大模型接入真实软件（问答助手、自动工单、代码生成、MCP/Function Calling Agent）时，核心认知转变是：**大模型的自然语言输出本质上属于不可信外部输入（Untrusted Input），且外部文档可能携带间接提示词注入劫持模型决策！**

1. **模型输出必须经过确定性校验再落地**：模型生成的 JSON 参数、SQL 查询、HTML 片段或文件路径绝不能直接信任执行——入库前用 Schema 校验字段类型与权限边界，渲染前走 XSS 净化，严禁把模型拼接的原始 SQL 直接喂给高权数据库连接（若支持 Text-to-SQL，必须使用**只读受限数据库账号 + 强制租户视图/RLS + 语句超时与行数上限**）。
2. **工具调用（Tool Calling / MCP）最小权限与人机确认（HITL）**：
   - 将工具严格划分为**只读查询类**（搜索、查状态）与**有副作用/破坏性写操作类**（发邮件、删文件、改数据库、发起支付、调用外部写接口）；
   - 任何涉及外部通信、资金变动、权限变更或不可逆删除的工具调用，绝不能仅凭系统提示词约束，必须在代码层拦截并要求**用户显式二次确认**；
   - 若 AI 应用允许执行模型生成的代码（如数据分析画图、代码运行器），绝对不能直接在业务后端进程里 `eval`/`exec` 或跑在普通 Docker 容器中，必须放入**无公网访问、无内网元数据访问、严格 CPU/内存/时间配额的强隔离沙箱（如 Firecracker MicroVM / gVisor / 独立受限沙箱服务）**。
3. **成本与循环熔断**：为每个会话和每个 Agent 任务设置**最大步数上限（Max Steps，防工具报错死循环狂烧 Token）、单次 `max_tokens` 上限、按用户/租户的日/月消费硬配额**，并在向外部大模型 API 发送文本前脱敏不必要的敏感隐私字段（详见 `swe-04`）。

---

## 8. 上下游逻辑链

- **所属领域索引**：[领域八索引：软件架构、前后端工程与上线边界](00-software-engineering-index.md) (`swe-00-index`)
- **前置依赖**：
  - [01｜前端工程与客户端边界](01-frontend-architecture-and-client-boundaries.md) (`swe-01-frontend-client-boundaries`)
  - [02｜后端架构、API 边界与生产可靠性工程](02-backend-api-data-flow-and-reliability.md) (`swe-02-backend-api-reliability`)
  - [领域四：信任边界、威胁建模与零信任](../04-security-trust/01-trust-boundary-and-zero-trust.md) (`sec-01-trust-boundary-zero-trust`)
- **下游与跨领域延伸**：
  - [04｜数据隐私保护、合规工程与上线前检查体系](04-privacy-compliance-and-production-readiness.md) (`swe-04-privacy-compliance-production`)
  - [领域二：容器隔离、微虚拟机与 eBPF](../02-systems-compilers/02-containers-virtualization-and-ebpf.md) (`sys-02-containers-virtualization-and-ebpf`)（不可信代码沙箱底层隔离原理）
  - [领域四：系统级漏洞与间接提示词注入防护](../04-security-trust/04-system-vulns-and-defense-mechanisms.md) (`sec-04-system-vulns-and-defense`)
