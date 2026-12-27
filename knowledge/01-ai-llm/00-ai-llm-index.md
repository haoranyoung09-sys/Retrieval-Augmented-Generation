---
id: ai-00-index
title: 领域一总导图：AI / 大模型完整体系（数学与神经网络基础 → 深层原理与极致压缩）
stage: 1
domain: ai-llm
status: complete
difficulty: intermediate
tags: [ai, llm, index, roadmap, transformer, rag, quantization, distillation, moe]
prerequisites: [atlas-00-radar]
related: [ai-00a-ml-math-optimization-foundations, ai-00b-neural-transformer-foundations, ai-01-higher-matrices, ai-02-multilayer-geometry, ai-03-attention-long-context, ai-04-training-inference, ai-05-modern-rag, cw3-01-llm-quantization, cw3-02-distillation-moe-frontiers, sys-00-index, net-00-index, sec-00-index, cw3-00-index, soc-00-index, found-00-index]
summary: 领域一（AI / 大模型）总导图：系统串联数学优化与标准 Transformer 基础（00a–00b），以及高阶矩阵、残差流几何、注意力长上下文、训练推理物理、现代 RAG 与极致压缩工程（01–07）共 9 篇专题。
---

# 领域一总导图：AI / 大模型完整体系（数学与神经网络基础 → 深层原理与极致压缩）

> 本目录现已形成从**线性代数/概率信息论/反向传播与标准 Transformer 底座**，逐层贯通至**表示几何、长上下文、推理物理墙、现代 RAG 与低比特压缩工程**的完整垂直体系。

## 1. 领域因果逻辑图

```mermaid
flowchart LR
    F1["00a 机器学习数学基础<br/>线代 / 贝叶斯与交叉熵 / 反向传播与 Adam"] --> F2["00b 深度学习与 Transformer 基础<br/>MLP / 残差 / BPE / 标准自注意力"]
    F1 --> M1["01 高阶矩阵与张量<br/>SVD / LoRA / SwiGLU"]
    F2 --> M2["02 多层矩阵与表示几何<br/>残差流 / 叠加假说 / SAE"]
    M1 --> M2
    M2 --> M3["03 注意力几何与长上下文<br/>FlashAttention / RoPE / MLA"]
    M3 --> M4["04 训练对齐与推理系统<br/>Scaling / DPO-GRPO / Roofline"]
    M4 --> M5["05 现代 RAG 与幻觉控制<br/>BM25+RRF / HNSW / Rerank"]
    M4 --> M6["06 低比特量化与旋转消除<br/>AWQ / GPTQ / QuaRot / 1.58-bit"]
    M4 --> M7["07 蒸馏 / MoE / 压缩前沿<br/>R1 蒸馏 / 无辅助损失路由 / TIES"]
```

## 2. 专题导航

| 编号 | 层级 | 文档 | 核心机制与知识主干 |
| :---: | :---: | :--- | :--- |
| 00a | 基础底座 | [机器学习数学基础：线性代数、概率信息论与梯度优化体系](00a-ml-math-and-optimization-foundations.md) | 范数/内积/特征值、贝叶斯/熵/交叉熵/KL/MLE、自动微分反向传播、SGD/Adam 与泛化正则化 |
| 00b | 基础底座 | [深度学习与 Transformer 架构基础](00b-neural-networks-and-transformer-foundations.md) | 激活函数/初始化/残差/LayerNorm、BPE 词元化/困惑度/解码采样、标准缩放点积自注意力与三大架构 |
| 01 | 进阶深潜 | [高阶矩阵、张量变换与低秩分解机制](01-higher-order-matrices-and-tensors.md) | Einsum 内存步长、SVD/LoRA 本征维度、SwiGLU 门控双线性、高维鞍点与谱范数 |
| 02 | 进阶深潜 | [多层矩阵堆叠、残差流与表示几何](02-multilayer-matrices-and-representation-geometry.md) | 残差流总线、Logit Lens、叠加假说 Superposition 与 SAE、归纳头、RMSNorm 几何 |
| 03 | 进阶深潜 | [注意力动力学、位置几何与长上下文突破链](03-attention-geometry-and-long-context.md) | Attention Sink、FlashAttention 显存搬运墙、RoPE/YaRN、MHA→GQA→MLA、SSM/Mamba |
| 04 | 进阶深潜 | [训练动力学、对齐链条与推理系统物理瓶颈](04-training-alignment-and-inference-systems.md) | Scaling Laws、Grokking、BF16/AdamW 显存账本、DPO/GRPO、Roofline、PagedAttention、投机采样 |
| 05 | 进阶深潜 | [现代 RAG 深层架构、检索底层与幻觉控制链](05-modern-rag-retrieval-and-hallucination-control.md) | BM25+RRF 混合检索、HNSW/IVF-PQ、ColBERT/Rerank、父子分块、RAG Triad 与幻觉防线 |
| 06 | 进阶深潜 | [大模型低比特量化底层物理](06-llm-quantization-and-extreme-bit-compression.md) | NF4 双重量化、激活离群通道、SmoothQuant/GPTQ/AWQ、QuaRot Hadamard 旋转、BitNet 1.58-bit |
| 07 | 进阶深潜 | [模型蒸馏深层机理、MoE 稀疏专家架构与前沿模型压缩全景](07-model-distillation-moe-and-compression-frontiers.md) | 暗知识与正反向 KL、On-Policy/R1 蒸馏、细粒度共享专家 MoE、2:4 稀疏、TIES/DARE 合并 |

## 3. 跨领域联动

- **全局入口**：[全局“未知的未知”知识总地图](../00-atlas/00-unknown-unknowns-radar.md) · [知识库演进清单](../00-atlas/01-five-stage-roadmap.md)
- **相邻领域**：
  - [领域二：计算机系统、编译与数据库内核](../02-systems-compilers/00-systems-compilers-index.md)（GPU/HBM/SRAM、Triton/MLIR 编译优化、`pgvector` 多租户 RAG）
  - [领域三：现代网络与 Web 数据工程](../03-network-data/00-network-data-index.md)（合规 Web 采集与 RAG 语料清洗、SSE 流式反代）
  - [领域四：安全、密码学与信任边界](../04-security-trust/00-security-trust-index.md)（间接提示词注入、Agent 沙箱边界）
  - [领域五：分布式共识与 Web3 全栈](../05-distributed-web3/00-distributed-web3-index.md)
  - [领域六：现代金融与市场微观结构](../06-finance-markets/00-finance-markets-index.md)
  - [领域七：能源电网与半导体产业](../07-energy-industry/00-energy-industry-index.md)（CoWoS/HBM 供应墙与 AI 电力墙）
