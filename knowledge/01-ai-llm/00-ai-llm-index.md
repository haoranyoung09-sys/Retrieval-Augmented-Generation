---
id: ai-00-index
title: 专题一总导图：AI / 大模型深层原理完整因果链
stage: 1
domain: ai-llm
status: complete
difficulty: advanced
tags: [ai, llm, transformer, deep-learning, index, logic-chain, architecture]
prerequisites: [atlas-00-radar, atlas-01-roadmap]
related: [ai-01-higher-matrices, ai-02-multilayer-geometry, ai-03-attention-long-context, ai-04-training-inference, ai-05-modern-rag, net-00-index, sec-00-index, sys-00-index, soc-00-index, web-00-index, found-00-index, cw3-00-index]
summary: 串联大模型从高阶矩阵与张量分解、多层残差流表示几何、注意力与长上下文机制、训练对齐与推理物理瓶颈，到现代生产级 RAG 与幻觉控制的五层完整因果链。
---

# 专题一总导图：AI / 大模型深层原理完整因果链

> **本专题阅读定位**：网上随手可查的“什么是矩阵乘法 / 梯度下降 / Transformer 有编码器解码器”这里一概跳过。我们直接潜入真正决定大模型**为什么能涌现推理、为什么长上下文会失效、为什么推理卡在显存带宽而非算力、以及为什么朴素 RAG 上线就翻车**的五层深水机制。

## 1. 大模型底层原理的五层因果总图

```mermaid
flowchart TB
    L1["01 高阶矩阵、张量与低秩分解<br/>Einsum 步长 / SVD 本征维度 / LoRA<br/>SwiGLU 门控双线性 / 谱范数与鞍点"]
    L2["02 多层矩阵与表示几何<br/>残差流共享总线 / Logit Lens<br/>叠加假说 Superposition / 归纳头 / RMSNorm"]
    L3["03 注意力动力学与长上下文<br/>QKV 双线性寻址 / Attention Sink<br/>FlashAttention IO 墙 / RoPE-YaRN / GQA-MLA"]
    L4["04 训练对齐与推理系统物理<br/>Scaling Laws / Grokking / BF16-AdamW<br/>分布式并行 / DPO-GRPO / Roofline-PagedAttention"]
    L5["05 现代 RAG 与幻觉控制<br/>BM25+稠密+RRF / HNSW / ColBERT-Rerank<br/>父子上下文分块 / 溯源拒答 / RAG Triad"]

    L1 -->|"低秩子空间投影<br/>决定每层如何读写共享向量"| L2
    L2 -->|"两层 QK/OV 回路组合<br/>解释注意力如何实现上下文学习"| L3
    L3 -->|"KV Cache 膨胀与显存带宽<br/>迫使推理系统重构内存与并行"| L4
    L4 -->|"参数记忆有容量与时效上限<br/>催生外部非参数记忆系统"| L5
```

## 2. 为什么这五层缺一不可（直击常见认知断层）

大多数人学大模型时容易在以下四个接缝处断开，导致看论文如看天书、做工程频频踩坑：

1. **只知“矩阵乘法”，不知“高维子空间读写与低秩压缩”**：
   - 不懂 SVD 有效秩与本征维度，就永远不明白为什么 **LoRA** 改不到 1% 的参数就能撬动千亿模型，也看不懂 **MLA（Multi-Head Latent Attention）** 如何把 KV Cache 压缩一个数量级。→ 见 [01-higher-order-matrices-and-tensors.md](./01-higher-order-matrices-and-tensors.md)
2. **把多层 Transformer 当“串行黑盒”，不知“残差流共享总线 + 叠加表示”**：
   - 只有切换到**残差流（Residual Stream）**视角，才会豁然开朗：为什么中间层向量居然能直接解码出候选词（Logit Lens）？为什么 4096 维隐藏空间能装下几十万个概念（Superposition）？为什么两层 Attention 配合就能凭空涌现“照猫画虎”的上下文学习（Induction Heads）？→ 见 [02-multilayer-matrices-and-representation-geometry.md](./02-multilayer-matrices-and-representation-geometry.md)
3. **以为优化注意力是省乘法次数，不知真正瓶颈在 GPU 显存搬运与位置频段**：
   - **FlashAttention** 没有少算一次乘加，甚至重算了部分梯度，却快了好几倍——因为瓶颈在 HBM 带宽而非 Tensor Core 算力；**RoPE** 也不是随便加个三角函数，而是用复平面旋转让内积只依赖相对距离。→ 见 [03-attention-geometry-and-long-context.md](./03-attention-geometry-and-long-context.md)
4. **以为模型变慢是“算力不够”、RAG 变蠢是“向量模型不够大”**：
   - 一旦掌握 **Roofline 算术强度模型**（Prefill 算力受限 vs Decode 显存带宽受限）和 **混合检索 + RRF + 重排 + 幻觉溯源链**，你就能在 10 分钟内看穿 90% 的 AI 工程性能瓶颈和检索翻车事故。→ 见 [04-training-alignment-and-inference-systems.md](./04-training-alignment-and-inference-systems.md) 与 [05-modern-rag-retrieval-and-hallucination-control.md](./05-modern-rag-retrieval-and-hallucination-control.md)

## 3. 本专题阅读与检索导航

| 序号 | 文档 ID | 核心议题 | 解决的关键工程/认知盲区 |
| :---: | :--- | :--- | :--- |
| 01 | `ai-01-higher-matrices` | [高阶矩阵、张量变换与低秩分解机制](./01-higher-order-matrices-and-tensors.md) | 高维线性代数到底在干什么？LoRA、SwiGLU、训练不稳定的数学根源 |
| 02 | `ai-02-multilayer-geometry` | [多层矩阵堆叠、残差流与表示几何](./02-multilayer-matrices-and-representation-geometry.md) | 几十层矩阵叠在一起发生了什么？残差流总线、特征叠加、多义神经元与归纳头 |
| 03 | `ai-03-attention-long-context` | [注意力动力学、位置几何与长上下文突破](./03-attention-geometry-and-long-context.md) | QKV 寻址本质、FlashAttention 为何更快、RoPE 外推、MLA 压缩与长文本衰减 |
| 04 | `ai-04-training-inference` | [训练动力学、对齐链条与推理系统物理瓶颈](./04-training-alignment-and-inference-systems.md) | Scaling Laws、Grokking、显存账本、DPO/GRPO、Prefill/Decode 物理差异、PagedAttention、量化 |
| 05 | `ai-05-modern-rag` | [现代 RAG 深层架构、检索底层与幻觉控制](./05-modern-rag-retrieval-and-hallucination-control.md) | 为何朴素 RAG 必翻车、BM25+稠密+RRF、HNSW、父子分块、幻觉分类与 RAG Triad 评估 |

## 4. 跨阶段知识连接

- **返回全局地图**：[全局“未知的未知”知识总地图](../00-atlas/00-unknown-unknowns-radar.md) (`atlas-00-radar`)、[五阶段个人知识库演进清单](../00-atlas/01-five-stage-roadmap.md) (`atlas-01-roadmap`)
- **跨阶段网络与安全联动（阶段 2 & 3）**：[专题二总导图：现代网络、基础设施与后端底层](../02-network-infra/00-network-infra-index.md) (`net-00-index`)（流式反代与 PostgreSQL `pgvector`+RLS 多租户 RAG 落地）与 [专题三总导图：网络安全与攻防底层认知](../03-security-trust/00-security-trust-index.md) (`sec-00-index`)（AI 间接提示词注入与零信任权限隔离）。
- **跨阶段硬件物理闭环（阶段 4）**：[专题四总导图：现代计算机系统与算力硬件栈](../04-systems-hardware/00-systems-hardware-index.md) (`sys-00-index`) —— 从 OS 虚拟内存页表、GPU SM/Warp、SRAM Bank Conflict、HBM 内存合并到 NVLink/RDMA 互连墙，彻底补齐本专题的底层物理闭环。
- **跨阶段产业与算力格局闭环（阶段 5）**：[专题五总导图：现代社会与金融/科技运转的隐性机制](../05-society-finance/00-society-finance-index.md) (`soc-00-index`) —— 向上连接软件生态锁定、社区商业博弈与全球半导体制造及先进封装算力供应链格局。
