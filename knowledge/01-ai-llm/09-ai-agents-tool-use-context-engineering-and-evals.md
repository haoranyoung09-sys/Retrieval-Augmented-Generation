---
id: ai-09-agents-context-evals
title: AI Agent 架构、工具调用、上下文工程与评测闭环
stage: 1
domain: ai-llm
status: complete
difficulty: advanced
tags: [ai-agent, tool-calling, function-calling, constrained-decoding, mcp, context-engineering, prompt-caching, agent-memory, llm-evals, llm-as-a-judge]
prerequisites: [ai-00-index, ai-04-training-inference, ai-05-modern-rag, ai-08-refusal-geometry-steering]
related: [sec-04-system-vulns-and-defense, swe-03-app-archetypes-boundaries, sys-02-containers-virtualization-and-ebpf, swe-02-backend-api-reliability]
summary: 系统拆解生产级 AI Agent 的底层工程闭环：Workflow 与自主 Agent 的架构光谱、Function Calling 与语法约束解码（Constrained Decoding/FSM）、MCP 协议解耦、上下文工程（KV 前缀缓存纪律、记忆分层与上下文腐烂压缩）、复合错误率放大与防死循环护栏，以及面向真实轨迹的 Evals 评测体系（Pass@k vs Pass^k 与 LLM-as-a-Judge 偏置治理）。
---

# AI Agent 架构、工具调用、上下文工程与评测闭环

## 0. 范围与核心内容

| 前置基础（参见基础篇与进阶篇） | 本篇核心内容 |
| :--- | :--- |
| 自回归推理、KV Cache、长上下文衰减（`ai-03`, `ai-04`）与混合 RAG 检索链路（`ai-05`） | **从静态问答走向闭环行动**：确定性编排工作流（Workflow）与动态循环智能体（Autonomous Agent）的边界划分与复合成功率 $p^k$ 约束 |
| “调个 Function Calling API 就是做 Agent” | **结构化输出底层机理**：基于有限状态机（FSM）与上下文无关文法（CFG）的 **Constrained Decoding（语法约束解码）**、工具 Schema 设计与 **MCP（Model Context Protocol）**标准化解耦 |
| “把所有历史消息和工具结果全塞进长上下文” | **上下文工程（Context Engineering）**：KV Prefix Caching 缓存命中纪律、上下文腐烂（Context Rot）与压缩策略（Compaction）、工作/情景/语义三层记忆架构 |
| “人眼看几个 Demo 觉得不错就能上线” | **Agent 评测闭环（Evals）与生产护栏**：`pass@k` 与 `pass^k` 一致性指标、LLM-as-a-Judge 位置/长度偏置消除、轨迹追踪与死循环/预算熔断机制 |

## 1. 思维导图与因果逻辑链

```mermaid
flowchart TB
    subgraph LOOP["第一层：执行范式与确定性控制"]
        WF["编排光谱权衡<br/>Workflow 确定性流水线 vs ReAct 动态推理行动循环"]
        ERR["多步复合错误定律<br/>单步准确率 p 经 k 步放大为 p^k -> 逼迫收窄步数与动作空间"]
        CD["结构化工具调用<br/>FSM-CFG 语法约束解码保证 JSON Schema 零格式错误"]
        MCP["协议解耦层<br/>MCP 统一工具-资源-提示词发现与跨宿主复用"]
        WF -->|"自由度升高触发风险"| ERR
        ERR -->|"消除参数解析失败"| CD
        CD -->|"避免 N*M 胶水适配"| MCP
    end

    subgraph CTX["第二层：上下文工程与记忆分层"]
        ROT["上下文腐烂 Context Rot<br/>工具冗余输出撑爆窗口 -> 注意力稀释与指令漂移"]
        PC["KV 前缀缓存纪律<br/>固定系统提示与工具定义前缀 -> 首字延迟与成本降 5-10 倍"]
        MEM["三层记忆与压缩<br/>工作上下文 Compaction + 情景轨迹 + 语义知识图谱"]
        ROT -->|"用静态前缀稳住推理成本"| PC
        ROT -->|"裁剪与外置状态防漂移"| MEM
    end

    subgraph EVAL["第三层：评测闭环与运行时护栏"]
        GUARD["执行护栏与隔离<br/>最大步数 / Token 预算熔断 / 工具白名单 / MicroVM 沙箱"]
        JUDGE["自动化评测 Evals<br/>代码确定性断言 + LLM-as-a-Judge 校准 + 轨迹回放"]
        PASS["稳定性指标分层<br/>pass@k 测能力上限 vs pass^k 测生产可靠性"]
        GUARD -->|"收集真实失败轨迹"| JUDGE
        JUDGE -->|"驱动提示词与工具迭代"| PASS
    end

    MCP -->|"工具返回结果回灌窗口"| ROT
    MEM -->|"进入生产真实环境执行"| GUARD
```

---

## 2. 执行架构光谱：Workflow、ReAct 与多智能体边界

### 2.1 为什么“全自动多智能体”常常不如确定性工作流？

生产系统中最常见的架构误判，是把确定性流程硬塞进开放式 Agent 循环。核心数学约束来自**复合错误率放大（Compounding Error）**：假设单次工具决策与执行的准确率为 $p = 0.90$，连续串联 $k = 10$ 步无纠错执行后，端到端成功率骤降至 $0.90^{10} \approx 34.9\%$；即便单步高达 $95\%$，执行 $20$ 步后也仅剩 $35.8\%$。因此架构设计应严格遵循**最小自主性原则（Minimum Autonomy）**：
1. **确定性编排工作流（Workflow / Prompt Chaining / Routing）**：当业务步骤、分支条件与校验规则明确时（如工单分类 → 查订单 → 生成回复草稿），用普通代码控制状态机跳转，只在需要语义理解的节点调用 LLM。延迟、成本与错误边界完全可预测。
2. **单智能体循环（ReAct：Reason → Act → Observe）**：当完成目标所需的子步骤无法提前穷举（例如排查代码库未知 Bug、跨多源文档做研究综合），才将控制权交给模型在「思考 → 调用工具 → 观察结果」闭环中动态收敛。
3. **Plan-and-Execute 与 Multi-Agent（多智能体协同）的适用阈值**：只有当单一上下文窗口装不下异构任务上下文（例如同时阅读 50 个文件并跨模块修改），或者需要显式**上下文隔离（Context Isolation）**（如只读调研子代理不污染主代理上下文、独立审校代理避免“自审盲区”）时，才拆分子代理。无边界的自由群聊式多智能体通信成本呈平方级增长，且极易互相放大幻觉。

### 2.2 Function Calling 底层与语法约束解码（Constrained Decoding）

传统通过 Prompt 反复叮嘱“请严格输出合法 JSON、不要加 Markdown 代码块”在生产环境始终存在 1%–5% 的格式破损率。现代推理引擎（vLLM、SGLang、Outlines、llama.cpp）通过**约束解码（Constrained Decoding / Structured Outputs）**在采样前从数学上彻底消灭语法错误：
- **有限状态机（FSM）与文法掩码**：将 JSON Schema、正则表达式或上下文无关文法（CFG）离线编译为状态转移图；在每一步自回归解码计算完词表 Logits 向量后，直接查询当前状态允许的合法 Token 集合，将所有非法 Token 的 Logit 强制置为 $-\infty$（Softmax 后概率精确为 $0$），再执行采样。
- **工程副作用与防坑**：约束解码虽保证了 100% 语法合规，但**强制屏蔽非法 Token 会在无形中扭曲模型的语义推理空间**！研究与实测表明，若在严苛 JSON Schema 中不给模型留出自然语言思考槽位，复杂逻辑任务的准确率反而会显著下降。最佳实践是在 Schema 开头显式设计 `reasoning` 字段（或采用原生推理模型的思维链通道），让模型先完成自由推理再填充结构化字段。
- **MCP（Model Context Protocol）的工程价值**：过去 $N$ 个 AI 应用对接 $M$ 个外部数据源（GitHub、数据库、Slack、本地文件）需要写 $N \times M$ 套私有胶水插件。**MCP** 借鉴 LSP（Language Server Protocol）思想，定义标准化的 Host / Client / Server 双向 JSON-RPC 协议，统一暴露 **Tools（可执行动作）**、**Resources（只读上下文数据）** 与 **Prompts（可复用模板）**，将集成复杂度从 $O(N \times M)$ 降至 $O(N + M)$；但仍需注意 MCP Server 本身属于高危权限边界，必须施加最小权限、人工确认（HITL）与沙箱约束（参见 `swe-03`、`sys-02`）。

---

## 3. 上下文工程（Context Engineering）与记忆系统

### 3.1 从 Prompt Engineering 升级到 Context Engineering

当 Agent 运行几十轮工具调用后，决定成败的早已不是系统提示词里几句措辞技巧，而是**每一步究竟把哪几万个 Token 放进注意力窗口**——即 **上下文工程（Context Engineering）**：
1. **上下文腐烂（Context Rot）**：尽管模型宣称支持 128K–1M 上下文窗口，但一旦历史轨迹塞满未经裁剪的 HTML、冗长日志报错与废弃的中间尝试，注意力权重会被大量噪声稀释（参见 `ai-03`），导致模型忘掉早期约束、反复调用同一个失败工具或产生“上下文中毒（Context Poisoning）”。
2. **KV Prefix Caching（前缀缓存）的成本与延迟纪律**：现代推理服务（Anthropic/OpenAI/vLLM Automatic Prefix Caching）对**从第 1 个 Token 开始完全字节一致的前缀**复用已计算的 KV Cache，可将 Prefill 算力成本与首字延迟（TTFT）直接压低 5–10 倍。
   - **致命反模式**：在系统提示词开头插入动态时间戳（精确到秒）、随机 UUID，或在每轮对话中动态增删/重排中间的工具定义列表——哪怕只改了最前面 1 个字节，整段数万 Token 的 KV 缓存也会瞬间全部失效！
   - **正确布局**：严格按「静态不变 → 缓慢变化 → 动态追加」排序：**系统指令 → 固定顺序的工具 Schema → 稳定的背景文档 → 历史对话与工具轨迹 → 当前用户输入**；所有动态时间或状态尽量追加在消息尾部。
3. **工具返回的渐进式披露（Progressive Disclosure）与压缩（Compaction）**：切忌把整个 500KB 数据库查询结果或完整日志文件原样吐回上下文。工具层应默认做分页、字段裁剪与截断提示（只返回摘要与行号/偏移量，让模型按需二次拉取）；当对话逼近窗口安全阈值（如 60%–70%）时，触发**结构化上下文压缩（Compaction）**——保留已确认决策、修改过的文件清单与未决问题，清退过期的原始工具输出。

### 3.2 Agent 记忆分层：工作、情景与语义记忆

将状态持久化跨越单次会话时，不能混为一谈，通常拆分为三层异构存储：
- **工作记忆（Working Memory）**：当前推理上下文窗口内的活跃消息、计划板（Scratchpad / Todo Checklist）与临时变量，容量受注意力有效范围限制，强调极高信噪比。
- **情景记忆（Episodic Memory）**：记录 Agent 过去执行过的具体任务轨迹（“上次在 Windows 下执行命令 X 报了 Y 错，通过 Z 解决”），适合通过混合检索引入少样本经验以规避重复踩坑。
- **语义记忆（Semantic Memory）**：从历史交互与文档中提炼出的稳定事实、用户偏好与实体关系（存入关系库、向量库或轻量图谱），必须附带**时间戳、来源证据与冲突覆写机制**，避免过时记忆长期污染未来判断。

---

## 4. Agent 评测闭环（Evals）、故障模式与生产护栏

### 4.1 评测指标：`pass@k` vs `pass^k` 与 LLM-as-a-Judge 校准

软件工程的单元测试验证确定性逻辑，而 Agent 输出具有概率随机性与多条合法路径，因此必须建立**分层评测流水线（Eval Harness）**：
1. **三层评估器（Graders）优先序**：
   - **代码确定性评估器（最高优先）**：能用程序验证的一律不用 LLM 打分——例如单元测试是否通过、SQL 返回结果集是否与标准答案等价、是否调用了预期工具与合法参数、JSON 字段与数值是否精确匹配；
   - **LLM-as-a-Judge（针对开放质量维度）**：用于评估摘要完整性、语气合规性或推理链严密性。原生裁判模型存在显著**位置偏置（偏爱第一条回复）**、**长度偏置（偏爱冗长废话）**与**自我偏爱（偏爱同家族模型）**——必须采用**双向交换对比（Pairwise Swap）**、**精细化评分量表（Rubric 0/1 二元拆解而非模糊 1–10 分）**，并定期与人工标注金标集计算一致率（Cohen's Kappa）校准裁判本身。
   - **全轨迹评估（Trajectory Evaluation）**：不仅看最终结果对不对，还要审计中间步骤是否走了死弯路、是否发生冗余工具调用或越权试探。
2. **`pass@k` vs `pass^k` 的生产分水岭**：
   - **`pass@k`**：独立跑 $k$ 次，只要至少成功 1 次即算通过——适合衡量代码生成或离线探索类 Agent 的**能力上限**（可以由编译器/测试挑出成功样本）；
   - **`pass^k`**：独立跑 $k$ 次，**必须 $k$ 次全部成功**才算通过——例如单次成功率 $85\%$ 时，$\text{pass}^5 = 0.85^5 \approx 44\%$！对于面向真实用户的客服、财务与自动化运维 Agent，真正决定线上口碑与信任底线的是 **`pass^k` 稳定性**而非偶尔惊艳的 `pass@k`。

### 4.2 高频线上故障排查与护栏决策链

| 线上故障现象 | 常见误判 | 底层根因 | 工程根治方案 |
| :--- | :--- | :--- | :--- |
| Agent 陷入反复调同一报错工具，烧干几十美元 Token | 认为模型太笨、直接换更贵旗舰模型 | 缺少**最大步数（Max Steps）、重复调用检测与 Token 预算硬熔断**，且工具报错信息未给出可修正指引 | 对工具错误返回结构化可恢复提示；限制单任务最大轮次、Token 上限与连续同参调用熔断（Circuit Breaker） |
| 每次增加工具数量到 40+ 后，模型选错工具或参数胡编 | 认为模型能力退化 | **工具描述歧义 + 大量 Schema 占用前缀注意力**引发工具路由混淆 | 将相似工具合并、精简参数并写清反例边界；按阶段/意图动态路由工具子集（注意保留前缀缓存分组） |
| 长会话运行到第 15 轮后突然无视系统安全规则 | 认为系统提示词权重太低 | **Context Rot 与间接提示词注入**淹没了远端系统指令 | 触发定期结构化 Compaction；高危写操作/外部通信强制代码层权限校验与人工确认（参见 `sec-04`, `swe-03`） |
| 上线后推理账单暴涨 8 倍、TTFT 飙到 10 秒 | 认为流量翻倍 | 动态时间戳/随机变量破坏了 **KV Prefix Caching**，每轮全量重算 Prefill | 将动态变量移至消息末尾，严格冻结系统提示词与工具 Schema 顺序并监控缓存命中率指标 |

---

## 5. 上下游逻辑链

- **所属领域索引**：[领域一索引：AI 与大模型](00-ai-llm-index.md) (`ai-00-index`)
- **前置依赖**：
  - [04｜训练动力学、对齐链条与推理系统物理瓶颈](04-training-alignment-and-inference-systems.md) (`ai-04-training-inference`)（理解 Prefill/Decode、KV Cache 与 Prefix Caching 物理成本）
  - [05｜现代 RAG 深层架构、检索底层与幻觉控制链](05-modern-rag-retrieval-and-hallucination-control.md) (`ai-05-modern-rag`)（理解混合检索、幻觉防线与 Agent 记忆检索底座）
  - [08｜开源大模型对齐机制、拒答几何、表征干预与安全边界](08-alignment-refusal-geometry-and-representation-steering.md) (`ai-08-refusal-geometry-steering`)（理解模型内在拒答护栏与外部审计护栏的分工）
- **跨领域关联**：
  - [领域四：攻防视角下的系统级漏洞机理与纵深防护](../04-security-trust/04-system-vulns-and-defense-mechanisms.md) (`sec-04-system-vulns-and-defense`)（Agent 面对间接提示词注入的架构隔离防线）
  - [领域八：各类型软件的边界、权限与安全防护](../08-software-engineering/03-app-archetypes-permissions-and-boundaries.md) (`swe-03-app-archetypes-boundaries`)（AI 应用与本地 Agent 的工具权限分级与 HITL 边界）
  - [领域二：容器不是虚拟机：Linux 隔离底层、虚拟化边界与 eBPF](../02-systems-compilers/02-containers-virtualization-and-ebpf.md) (`sys-02-containers-virtualization-and-ebpf`)（Agent 代码执行器依赖 Firecracker MicroVM / gVisor 强隔离）
  - [领域八：后端架构、API 边界与生产可靠性工程](../08-software-engineering/02-backend-api-data-flow-and-reliability.md) (`swe-02-backend-api-reliability`)（工具调用幂等键、超时重试与熔断降级）
