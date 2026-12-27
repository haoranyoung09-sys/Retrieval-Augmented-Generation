---
id: ai-00b-neural-transformer-foundations
title: 深度学习与 Transformer 架构基础：从多层感知机、词元化到自注意力全流程
stage: 1
domain: ai-llm
status: complete
difficulty: foundational
tags: [neural-network, mlp, activation, relu, gelu, softmax, residual-connection, tokenization, bpe, word-embedding, transformer, self-attention, causal-mask, decoding, perplexity]
prerequisites: [ai-00-index, ai-00a-ml-math-optimization-foundations]
related: [ai-01-higher-matrices, ai-02-multilayer-geometry, ai-03-attention-long-context, ai-04-training-inference, ai-05-modern-rag]
summary: 系统打通从感知机、激活函数、残差连接与归一化，到自然语言 BPE 词元化、词嵌入、困惑度与解码采样策略，最终完整拆解标准 Transformer 自注意力、因果掩码、多头投影与编码器/解码器家族的基础骨架。
---

# 深度学习与 Transformer 架构基础：从多层感知机、词元化到自注意力全流程

## 0. 知识定位：搭好完整标准骨架 → 再看透前沿魔改

| 本篇系统沉淀的核心底座（基础主干） | 直接衔接的下游高阶专题（进阶深挖） |
| :--- | :--- |
| 感知机/MLP、非线性激活（ReLU/GELU）、Softmax 温度、权重初始化、残差连接与 BatchNorm/LayerNorm | [02｜多层矩阵堆叠、残差流与表示几何](02-multilayer-matrices-and-representation-geometry.md)（残差流总线、叠加假说与 SAE） |
| 词嵌入、BPE/WordPiece 子词切分、自回归语言建模、困惑度（Perplexity）与贪心/Top-k/Top-p 解码 | [04｜训练动力学与推理系统物理瓶颈](04-training-alignment-and-inference-systems.md)（Prefill/Decode 物理墙、投机采样） |
| 标准 Transformer 全图：Scaled Dot-Product Self-Attention、因果掩码、多头注意力、正弦位置编码与 Encoder/Decoder 分支 | [03｜注意力动力学、位置几何与长上下文突破链](03-attention-geometry-and-long-context.md)（FlashAttention、RoPE/YaRN、GQA/MLA） |

## 1. 知识导图与架构演进链

```mermaid
flowchart LR
    subgraph NN["第一层：深度神经网络基元"]
        MLP["感知机与 MLP<br/>仿射变换 + 非线性激活 ReLU/GELU"]
        STAB["深层训练稳定件<br/>Xavier-He 初始化 / 残差连接 / LayerNorm"]
        MLP --> STAB
    end

    subgraph NLP["第二层：文本数值化与语言建模"]
        TOK["子词切分 Tokenization<br/>BPE / WordPiece / SentencePiece"]
        EMB["词嵌入查表 Embedding<br/>离散 ID -> 稠密连续向量"]
        DEC["自回归预测与解码<br/>Softmax 温度 / Top-k / Top-p / 困惑度"]
        TOK --> EMB --> DEC
    end

    subgraph TF["第三层：标准 Transformer 模块"]
        POS["位置编码注入<br/>解决集合运算顺序无关性"]
        ATT["缩放点积自注意力<br/>QKV 映射 / 因果掩码 / 多头拼接"]
        BLK["Transformer Block 堆叠<br/>Attention + FFN + 残差 + 归一化"]
        POS --> ATT --> BLK
    end

    STAB --> BLK
    EMB --> POS
    BLK --> DEC
```

---

## 2. 深度神经网络基元：非线性激活、初始化、残差与归一化

### 2.1 为什么多层网络必须有非线性激活函数？

单层线性模型 $y = Wx + b$ 只能用超平面切分空间，甚至连二维异或（XOR）问题都无法线性可分。如果把多个线性层直接叠在一起（$W_2(W_1 x) = (W_2 W_1) x$），无论叠 100 层，在数学上仍严格等价于**单个线性矩阵乘法**，表达力毫无提升。

因此在每个线性层后必须插入逐元素**非线性激活函数（Activation Function）**：
- **Sigmoid 与 Tanh**：早期将实数压到 $(0, 1)$ 或 $(-1, 1)$，但当输入绝对值较大时导数趋近于 0（饱和区），反向传播连乘后引发严重的**梯度消失（Vanishing Gradient）**。
- **ReLU（$\max(0, x)$）**：正半轴导数恒为 1，大幅缓解梯度消失且计算极快；缺点是负半轴恒为 0，若某神经元权重更新后长期落入负区将彻底失活（Dead ReLU）。
- **GELU 与 SiLU**：平滑版本的门控激活（$\text{GELU}(x) \approx x \Phi(x)$，$\text{SiLU}(x) = x \cdot \sigma(x)$），在零点附近平滑可微且负半轴保留微弱梯度，成为现代 Transformer 与视觉骨干网的标准选择。
- **Softmax 与温度系数（Temperature $\tau$）**：将网络最后一层输出的未归一化实数分数（Logits $z \in \mathbb{R}^V$）转换为合法概率分布：
  $$P_i = \frac{\exp(z_i / \tau)}{\sum_{j=1}^V \exp(z_j / \tau)}$$
  当 $\tau \to 0$ 时分布向最大值尖锐集中（更确定）；当 $\tau > 1$ 时分布变平缓（更多样）。计算时需减去 $\max(z)$ 防止指数上溢（Log-Sum-Exp 数值稳定技巧）。

### 2.2 权重初始化、残差连接与归一化如何让深层网络训得动？

当网络超过 10 层时，单纯叠加线性层和激活函数会出现两个致命障碍：**前向信号方差逐层爆炸/坍缩**，以及**反向梯度在深层连乘中消失**。现代深度学习依靠三件套彻底打通深层训练：

1. **方差保持初始化（Xavier / He Initialization）**：如果权重随机初始化的方差过大或过小，信号每过一层方差就会乘以一个大于 1 或小于 1 的常数，指数级发散或归零。Xavier 初始化（适配对称激活）令 $\text{Var}(W) = \frac{1}{d_{\text{in}}}$，He（Kaiming）初始化（适配截断一半分布的 ReLU）令 $\text{Var}(W) = \frac{2}{d_{\text{in}}}$，确保信号与梯度在初始状态跨层平稳流动。
2. **残差连接（Residual Connection / Skip Connection）**：不再让每层直接拟合目标映射 $H(x)$，而是学习残差增量 $y = x + F(x)$。对 $y$ 求导得到 $\frac{\partial y}{\partial x} = I + \frac{\partial F}{\partial x}$——无论子网络 $F$ 的梯度多小，恒等分支 $I$ 始终提供一条直达底层的**梯度高速公路（Gradient Highway）**，使上百层 Transformer 和 ResNet 能够稳定收敛。
3. **BatchNorm 与 LayerNorm**：归一化把隐状态重新拉回零均值、单位方差并配可学习的缩放平移参数 $(\gamma, \beta)$。**Batch Normalization** 沿批次维度（跨不同样本）统计均值方差，适合固定尺寸视觉 CNN，但在变长序列和小批次（Micro-Batch）下统计量剧烈抖动；**Layer Normalization** 在单个样本的单个词元内部跨特征维度计算均值方差，完全独立于批次大小和序列长度，因此成为 NLP 与 Transformer 的标准组件。

---

## 3. 自然语言数字化：词元化（Tokenization）、词嵌入与解码基础

### 3.1 为什么现代 LLM 既不用“按字切分”也不用“按词切分”？

计算机只能处理整数与浮点向量，将原始 UTF-8 文本映射为整数序列的过程称为**词元化（Tokenization）**，其中存在经典的三难权衡：
- **按整词切分（Word-level）**：英文派生词、代码标识符与拼写错误会导致词表轻松突破百万级，出现大量未知词 `<UNK>`（Out-of-Vocabulary），且输出层投影矩阵过于庞大。
- **按字符/字节切分（Character/Byte-level）**：词表极小（256 个字节），零未知词，但一句话会膨胀为几百步极长序列，注意力计算成本平方暴涨，且单个字节缺乏语义。
- **子词切分（Subword Tokenization：BPE / WordPiece / SentencePiece）**：现代 LLM 的统一答案。以 **Byte-Level BPE（字节对编码）** 为例，初始化词表为 256 个基础字节（保证任何 Unicode 字符和代码绝不出现 `<UNK>`），随后在语料库中反复统计相邻出现频率最高的词元对并合并成新词元，直到达到目标词表大小（如 32K–150K）。高频词保持完整单 Token（如 `transformer`），生僻词或复合代码自动拆解为有意义的词根与子串。

### 3.2 词嵌入、困惑度（Perplexity）与基础解码采样

每个离散词元编号 $id \in \{0, \dots, V-1\}$ 通过查询可学习的**词嵌入矩阵（Embedding Table）** $E \in \mathbb{R}^{V \times d}$ 取出对应行向量，即完成了从离散符号到连续几何空间的映射——语义相近的词在训练中会被推向相近的向量方向。

在自回归生成阶段，模型每步输出词表上的概率分布 $P(x_t \mid x_{<t})$，衡量语言模型拟合好坏的基础指标是**困惑度（Perplexity, PPL）**：

$$\text{PPL} = \exp\left(-\frac{1}{T} \sum_{t=1}^{T} \log P(x_t \mid x_{<t})\right) = \exp(\text{Cross-Entropy Loss})$$

直观上，PPL 等于模型预测下一个词元时的**有效分支因子**（PPL = 10 意味着平均每次预测相当于在 10 个等概率候选中猜）。而在推理生成文本时，不同**解码策略（Decoding Strategies）**决定了生成质量与多样性：
- **贪心解码（Greedy Decoding）**：每步永远选概率最高的词元，确定性强但极易陷入无聊循环。
- **束搜索（Beam Search）**：并行保留累积概率最高的 $k$ 条候选路径，适合翻译、摘要等强确定性任务，但在开放对话中容易产生安全空洞的模板句。
- **随机采样（Temperature + Top-k + Top-p Nucleus Sampling）**：按 Softmax 温度缩放后，**Top-k** 截断只保留前 $k$ 高概率词元，**Top-p（核采样）** 动态选取累积概率刚超过阈值 $p$（如 0.9）的最小候选集合再重新归一化采样，既剔除荒谬长尾噪声，又能根据语境确定性自适应调节候选宽窄。

---

## 4. 标准 Transformer 架构全景：为什么它淘汰了 RNN？

### 4.1 RNN 的顺序瓶颈与缩放点积自注意力机制

在 2017 年 Transformer 诞生前，序列建模由循环神经网络（RNN / LSTM / GRU）主导：隐藏状态 $h_t = f(h_{t-1}, x_t)$ 必须严格按时间步串行推进，带来两大硬伤——**训练无法跨时间步并行吃满 GPU**，以及**长距离信息必须压缩进固定大小的隐向量，经过几十步传递后严重衰减**。

**自注意力（Self-Attention）** 用一步全连接矩阵运算彻底打破了顺序依赖：任意两个位置的词元之间距离恒为 $O(1)$！对输入序列矩阵 $X \in \mathbb{R}^{T \times d}$，先用三组可学习投影矩阵生成查询（Query）、键（Key）、值（Value）：

$$Q = X W_Q, \quad K = X W_K, \quad V = X W_V, \qquad \text{Attention}(Q, K, V) = \text{softmax}\left(\frac{Q K^T}{\sqrt{d_k}}\right) V$$

- **直觉类比（软字典查询）**：每个词元发出一个 Query（“我在找什么上下文信息？”），与序列中所有词元的 Key（“我包含什么类型的标签？”）做点积打分，经 Softmax 变成和为 1 的注意力权重，最后按权重加权汇总对应的 Value（“我实际携带的内容”）。
- **为什么必须除以 $\sqrt{d_k}$？** 若 $q, k$ 各分量独立服从均值 0、方差 1 的分布，则内积 $q \cdot k = \sum_{i=1}^{d_k} q_i k_i$ 的方差高达 $d_k$。当维度较大（如 $d_k = 128$）时，点积数值极大，会把 Softmax 推向极度尖锐的饱和区，导致梯度几乎为零。除以标准差 $\sqrt{d_k}$ 将打分方差拉回 1，保证梯度顺畅回传。

### 4.2 多头注意力、因果掩码、位置编码与三大架构家族

完整的标准 Transformer 层围绕自注意力补充了四个不可缺的机制：

1. **多头注意力（Multi-Head Attention, MHA）**：单组注意力在每一步只能把权重聚焦在单一语义关系上。多头机制将通道维度 $d$ 拆成 $h$ 个独立的低维子空间（每头维度 $d_k = d / h$），并行执行 $h$ 次独立注意力后再拼接并通过输出矩阵 $W_O$ 融合——不同头可同时追踪指代关系、语法修饰、局部搭配或长程实体呼应。
2. **因果掩码（Causal Mask）**：在自回归文本生成训练中，预测第 $t$ 个词时绝不能偷看第 $t+1$ 及之后的未来词元。工程上只需在 Softmax 之前，将打分矩阵 $QK^T$ 的上三角（未来位置）加上 $-\infty$，经指数运算后未来位置的注意力权重严格归零，从而在训练时实现全序列一次并行计算所有位置的损失！
3. **位置编码（Positional Encoding）**：单纯的矩阵乘与加权求和具有**置换等变性**（打乱词序输出仅跟着打乱，模型分不清“猫追狗”和“狗追猫”）。原始论文采用不同频率的正弦/余弦波叠加在词嵌入上注入绝对与相对位置信号，后续演进出旋转位置编码等现代方案。
4. **三大架构家族分工**：
   - **仅编码器（Encoder-Only，如 BERT）**：双向无掩码注意力，适合文本分类、命名实体识别与向量检索编码；
   - **编码器-解码器（Encoder-Decoder，如 T5 / 原始 Transformer）**：编码器双向理解源序列，解码器通过交叉注意力（Cross-Attention）自回归生成目标序列，擅长机器翻译与摘要；
   - **仅解码器（Decoder-Only，如 GPT / Llama / Qwen / DeepSeek）**：统一以因果自回归范式处理所有任务，架构极简、扩展律最清晰，成为现代通用大语言模型的绝对主流。

---

## 5. 上下游逻辑链与衔接路径

- **前置基础**：[00a｜机器学习数学基础](00a-ml-math-and-optimization-foundations.md) (`ai-00a-ml-math-optimization-foundations`) · [领域一总导图](00-ai-llm-index.md) (`ai-00-index`)
- **进阶深潜入口**：
  - [01｜高阶矩阵、张量变换与低秩分解机制](01-higher-order-matrices-and-tensors.md) (`ai-01-higher-matrices`)（深入 SwiGLU 为何取代标准 FFN 与低秩微调 LoRA）
  - [02｜多层矩阵堆叠、残差流与表示几何](02-multilayer-matrices-and-representation-geometry.md) (`ai-02-multilayer-geometry`)（深入残差流总线视角与机制可解释性）
  - [03｜注意力动力学、位置几何与长上下文突破链](03-attention-geometry-and-long-context.md) (`ai-03-attention-long-context`)（深入 FlashAttention、RoPE 与 GQA/MLA 工程突破）
  - [05｜现代 RAG 深层架构与幻觉控制](05-modern-rag-retrieval-and-hallucination-control.md) (`ai-05-modern-rag`)（从词嵌入与编码器迈向混合检索系统）
