---
id: ai-00-index
title: 领域一索引：AI 与大模型
stage: 1
domain: ai-llm
status: complete
difficulty: intermediate
tags: [ai, llm, index, roadmap, mindmap, transformer, rag, quantization, distillation, moe, ai-agent, multimodal, diffusion, distributed-training, classical-ml, recsys]
prerequisites: [atlas-00-radar]
related: [ai-00a-ml-math-optimization-foundations, ai-00b-neural-transformer-foundations, ai-01-higher-matrices, ai-02-multilayer-geometry, ai-03-attention-long-context, ai-04-training-inference, ai-05-modern-rag, cw3-01-llm-quantization, cw3-02-distillation-moe-frontiers, ai-08-refusal-geometry-steering, ai-09-agents-context-evals, ai-10-multimodal-diffusion-flow, ai-11-distributed-training-disaggregated-serving, ai-12-classical-ml-recsys-ab-testing, sys-00-index, net-00-index, sec-00-index, cw3-00-index, soc-00-index, found-00-index, swe-00-index, math-00-index]
summary: 领域一（AI 与大模型）文档索引与思维导图：涵盖数学与 Transformer 基础（00a–00b），以及表示几何、长上下文、训练推理系统、RAG、量化/蒸馏/MoE、对齐拒答几何、Agent 上下文工程与评测、多模态与流匹配生成、大规模分布式训练与分离推理，及经典机器学习/推荐排序/在线 A/B 实验（01–12）的完整知识树与推理链。
---

# 领域一索引：AI 与大模型

本目录覆盖从机器学习数学、神经网络与标准 Transformer 基础，到表示几何、长上下文、训练推理系统、RAG、模型压缩、对齐安全、AI Agent 系统工程及多模态生成底层的完整知识体系。

## 1. 领域思维导图

```mermaid
mindmap
  root((01 AI 与大模型))
    数学与架构基石
      00a 数学与优化 — 线代 · 交叉熵与 KL · 自动微分 · AdamW
      00b 深度网络与 Transformer — BPE 词元化 · 自注意力 · 三大范式
    几何机理与长上下文
      01 高阶矩阵与低秩 — Einsum 步长 · SVD 与 LoRA · SwiGLU
      02 残差流与可解释性 — Logit Lens · 叠加假说 · SAE · 归纳头
      03 注意力与长上下文 — FlashAttention · RoPE 与 YaRN · GQA 与 MLA · Mamba
    训练推理与效率压缩
      04 训练对齐与推理系统 — Scaling Laws · BF16 与显存账本 · DPO 与 GRPO · Roofline 与 vLLM
      06 低比特量化物理 — 离群通道 · AWQ 与 GPTQ · QuaRot 旋转 · BitNet 1.58-bit
      07 蒸馏与 MoE 压缩 — 暗知识与 R1 蒸馏 · 细粒度共享专家 MoE · 模型合并
      11 分布式训练与分离推理 — 5D 并行 FSDP-TP-PP-CP-EP · 通信掩盖 · PD 分离 RDMA · 静默错算 SDC
    应用闭环、经典 ML 与模态扩展
      05 现代 RAG 与幻觉防线 — BM25 与 RRF · HNSW · Rerank · RAG Triad
      08 对齐拒答几何 — 过度拒答 · 残差流拒答方向 · Abliteration · 外部护栏
      09 Agent 上下文工程与评测 — Workflow vs ReAct · 约束解码 · MCP · KV 前缀缓存 · pass^k 评测
      10 多模态与生成底层 — ViT 与 NaViT · CLIP 与 SigLIP · RVQ 语音 · VAE 与 DiT · Flow Matching
      12 经典 ML、推荐与 A/B — GBDT 表格优势 · 特征穿越 · 双塔召回精排 · 老虎机与 SRM 门禁
```

## 2. 因果思维演进链（为什么每一篇引出下一篇）

```mermaid
flowchart LR
    F1["00a 数学与优化基础<br/>线代 / 交叉熵-KL / 反向传播"] -->|"如何用可微模块组装序列模型"| F2["00b 神经网络与 Transformer<br/>BPE / 自注意力 / 残差"]
    F1 -->|"参数矩阵结构与低秩适配边界"| M1["01 高阶矩阵与张量<br/>SVD / LoRA / SwiGLU"]
    F2 -->|"多层堆叠后内部特征如何编码"| M2["02 残差流与表示几何<br/>叠加假说 / SAE / 归纳头"]
    M1 -->|"线性代数工具支撑几何剖析"| M2
    M2 -->|"O(N^2) 显存墙与位置外推衰减"| M3["03 注意力几何与长上下文<br/>FlashAttention / RoPE / MLA"]
    M3 -->|"大规模训练稳定性与 Decode 带宽墙"| M4["04 训练对齐与推理系统<br/>Scaling / DPO-GRPO / Roofline"]
    M4 -->|"单模型静态记忆局限与幻觉治理"| M5["05 现代 RAG 与幻觉控制<br/>BM25+RRF / HNSW / Rerank"]
    M4 -->|"突破显存带宽墙的低比特路径"| M6["06 低比特量化底层物理<br/>AWQ / QuaRot / 1.58-bit"]
    M4 -->|"大能力下放与稀疏条件计算"| M7["07 蒸馏 / MoE / 压缩前沿<br/>R1 蒸馏 / 无辅助损失路由"]
    M2 -->|"安全对齐在残差流中的线性几何"| M8["08 对齐拒答几何与护栏<br/>过度拒答 / 正交消融 / 审计"]
    M4 -->|"后训练对齐塑形来源"| M8
    M5 -->|"从被动检索演进到工具行动闭环"| M9["09 Agent、上下文工程与评测<br/>约束解码 / MCP / KV 缓存 / Evals"]
    M8 -->|"智能体行动边界与护栏约束"| M9
    M3 -->|"将序列注意力推广到视觉时空与连续流形"| M10["10 多模态、扩散与流匹配<br/>NaViT / SigLIP / DiT / Flow Matching"]
    M4 -->|"Scaling Laws 与并行系统复用"| M10
    M4 -->|"从单机优化走向万卡并行与 PD 分离编排"| M11["11 分布式训练与分离推理<br/>FSDP-TP-PP-CP-EP / PD 分离 / SDC"]
    F1 -->|"结构化表格与推荐排序的务实基线"| M12["12 经典 ML、推荐排序与 A/B<br/>GBDT / 双塔漏斗 / Bandit / SRM"]
    M5 -->|"共享召回-精排漏斗与评测思路"| M12
```

## 3. 文档清单与场景推理路径

| 编号 | 层级 | 文档 | 核心机制与解决的工程问题 |
| :---: | :---: | :--- | :--- |
| 00a | 基础 | [机器学习数学基础：线性代数、概率信息论与梯度优化体系](00a-ml-math-and-optimization-foundations.md) | 范数/内积/特征值、贝叶斯/熵/交叉熵/KL/MLE、自动微分反向传播、SGD/Adam 与泛化正则化 |
| 00b | 基础 | [深度学习与 Transformer 架构基础](00b-neural-networks-and-transformer-foundations.md) | 激活函数/初始化/残差/LayerNorm、BPE 词元化/困惑度/解码采样、标准缩放点积自注意力与三大架构 |
| 01 | 进阶 | [高阶矩阵、张量变换与低秩分解机制](01-higher-order-matrices-and-tensors.md) | Einsum 内存步长、SVD/LoRA 本征维度、SwiGLU 门控双线性、高维鞍点与谱范数 |
| 02 | 进阶 | [多层矩阵堆叠、残差流与表示几何](02-multilayer-matrices-and-representation-geometry.md) | 残差流总线、Logit Lens、叠加假说 Superposition 与 SAE、归纳头、RMSNorm 几何 |
| 03 | 进阶 | [注意力动力学、位置几何与长上下文突破链](03-attention-geometry-and-long-context.md) | Attention Sink、FlashAttention 显存搬运、RoPE/YaRN、MHA→GQA→MLA、SSM/Mamba |
| 04 | 进阶 | [训练动力学、对齐链条与推理系统物理瓶颈](04-training-alignment-and-inference-systems.md) | Scaling Laws、Grokking、BF16/AdamW 显存账本、DPO/GRPO、Roofline、PagedAttention、投机采样 |
| 05 | 进阶 | [现代 RAG 深层架构、检索底层与幻觉控制链](05-modern-rag-retrieval-and-hallucination-control.md) | BM25+RRF 混合检索、HNSW/IVF-PQ、ColBERT/Rerank、父子分块、RAG Triad 与幻觉防线 |
| 06 | 进阶 | [大模型低比特量化底层物理](06-llm-quantization-and-extreme-bit-compression.md) | NF4 双重量化、激活离群通道、SmoothQuant/GPTQ/AWQ、QuaRot Hadamard 旋转、BitNet 1.58-bit |
| 07 | 进阶 | [模型蒸馏深层机理、MoE 稀疏专家架构与前沿模型压缩全景](07-model-distillation-moe-and-compression-frontiers.md) | 暗知识与正反向 KL、On-Policy/R1 蒸馏、细粒度共享专家 MoE、2:4 稀疏、TIES/DARE 合并 |
| 08 | 进阶 | [开源大模型对齐机制、拒答几何、表征干预与安全边界](08-alignment-refusal-geometry-and-representation-steering.md) | 过度拒答、残差流拒答方向提取、激活干预与权重正交消融（Abliteration）、微调重校准与外部安全护栏 |
| 09 | 进阶 | [AI Agent 架构、工具调用、上下文工程与评测闭环](09-ai-agents-tool-use-context-engineering-and-evals.md) | Workflow vs ReAct、复合错误率 $p^k$、约束解码 FSM、MCP、KV 前缀缓存、Context Rot 压缩与 `pass^k` Evals |
| 10 | 进阶 | [多模态大模型、视觉编码、扩散模型与流匹配生成底层](10-multimodal-llms-vision-diffusion-and-flow-matching.md) | CLIP/SigLIP 对齐、ViT 与 NaViT/2D RoPE、VLM 三类融合、RVQ 原生语音、VAE+DiT、Flow Matching 与 CFG |
| 11 | 进阶 | [大规模分布式训练并行架构、通信掩盖与 Prefill-Decode 分离推理](11-distributed-training-parallelism-and-disaggregated-serving.md) | 5D 并行（FSDP/TP/PP Zero-Bubble/CP Ring Attention/EP）、计算通信重叠、PD 分离与 RDMA KV 搬运、万卡容错与 SDC 防御 |
| 12 | 进阶 | [经典机器学习、表格树模型、推荐排序漏斗与在线 A/B 实验体系](12-classical-ml-tabular-recsys-and-ab-experimentation.md) | GBDT（XGBoost/LightGBM）表格优势、特征穿越排查、四段式搜索推荐漏斗、多臂老虎机探索与 A/B SRM/Peeking 防坑 |

### 典型实战思维链（按问题直达）

- **推理太慢 / 显存爆掉排查链**：`04`（Roofline 区分 Prefill/Decode 与 16B/param 训练账本）→ `03`（FlashAttention / GQA-MLA 降 KV Cache）→ `06`（W4A16 / FP8 量化压缩带宽）→ 跨领域 `sys-03`（GPU HBM/SRAM 与 NVLink 物理上限）。
- **知识库问答不准 / 幻觉治理链**：`05`（BM25+稠密+RRF+Rerank 与父子分块）→ `03`（Lost in the Middle 与长上下文衰减）→ `09`（Context Engineering 压缩与 `pass^k` Evals 闭环）。
- **落地生产 AI Agent 架构设计链**：`09`（最小自主性 Workflow→ReAct、约束解码、MCP、KV 缓存与预算熔断）→ `08`（区分模型内建拒答与外部审计护栏）→ 跨领域 `sec-04`（防间接提示词注入）→ `swe-03` & `sys-02`（工具权限分层与 MicroVM 沙箱）。
- **图文音多模态与生成式系统选型链**：`10`（NaViT 原生分辨率、VLM 融合与 Flow Matching/DiT）→ `04`（上下文并行与推理批处理）→ `swe-06`（多媒体容器与安全解析）。

## 4. 关联领域

- **全局入口**：[跨领域知识总览](../00-atlas/00-unknown-unknowns-radar.md) · [全量文档索引](../00-atlas/01-five-stage-roadmap.md)
- **其他领域**：
  - [领域二：计算机系统、编译与数据库](../02-systems-compilers/00-systems-compilers-index.md)
  - [领域三：网络协议与 Web 数据工程](../03-network-data/00-network-data-index.md)
  - [领域四：信息安全与密码学](../04-security-trust/00-security-trust-index.md)
  - [领域五：分布式系统与 Web3](../05-distributed-web3/00-distributed-web3-index.md)
  - [领域六：金融清算与市场微观结构](../06-finance-markets/00-finance-markets-index.md)
  - [领域七：能源电力与半导体产业](../07-energy-industry/00-energy-industry-index.md)
  - [领域八：软件架构、前后端工程与上线边界](../08-software-engineering/00-software-engineering-index.md)
  - [领域九：应用统计、排队论、控制论与决策科学](../09-math-stats-decisions/00-math-stats-decisions-index.md)
