---
id: ai-03-attention-long-context
title: 注意力动力学、位置几何与长上下文突破链
stage: 1
domain: ai-llm
status: complete
difficulty: advanced
tags: [attention, flashattention, rope, long-context, yarn, kv-cache, gqa, mla, attention-sink, ssm, mamba]
prerequisites: [ai-01-higher-matrices, ai-02-multilayer-geometry]
related: [ai-00-index, ai-04-training-inference, ai-05-modern-rag, sys-03-gpu-architecture-and-memory-wall]
summary: 跳过 QKV 入门公式背诵，深度拆解注意力的双线性核寻址本质、Attention Sink 现象、FlashAttention 如何用 Online Softmax 绕过 HBM 显存墙、RoPE 复平面旋转与长文本外推、MHA→GQA→MLA（矩阵吸收压缩）以及 SSM/Mamba 与注意力的本质记忆权衡。
---

# 注意力动力学、位置几何与长上下文突破链

## 0. 知识边界：跳过的基础 vs 深挖的隐藏层

| 网上随手可查的基础（本文跳过） | 大多数人不知道但决定长上下文成败的隐藏机制（本文深挖） |
| :--- | :--- |
| `softmax(QK^T / sqrt(d)) V` 表面公式 | 注意力作为**可微内容寻址内存**与 **Attention Sink（注意力沉没）**的结构性起因 |
| “注意力复杂度是 $O(N^2)$ 所以慢” | **FlashAttention** 没省一次乘加，真正攻克的是 GPU **SRAM 与 HBM 之间的显存搬运墙** |
| “位置编码就是给词加个坐标” | **RoPE 复平面多频旋转几何**：为何内积只依赖相对距离 $m-n$，以及 **NTK / YaRN** 如何拯救长文本外推 |
| “多头注意力就是多算几次” | KV Cache 演化链 **MHA → MQA → GQA → MLA（DeepSeek 潜在压缩 + 矩阵吸收）** 与 **SSM/Mamba** 固定状态记忆极限 |

## 1. 知识导图与因果逻辑链

```mermaid
flowchart TB
    QKV["QKV 双线性寻址与 Softmax 归一化"] --> SINK["强制概率和为 1<br/>引发 Attention Sink 注意力沉没"]
    QKV --> MAT["显式写出 N x N 注意力矩阵<br/>导致 HBM IO 墙 O(N^2) 显存爆炸"]
    MAT --> FLASH["FlashAttention 革命<br/>SRAM 分块 Tiling + Online Softmax<br/>零近似、显存降至 O(N) 且大幅削减 HBM IO"]
    QKV --> POS["注意力本身置换不变<br/>必须注入相对位置几何"]
    POS --> ROPE["RoPE 旋转位置编码<br/>复平面多频时钟旋转 -> 内积仅依赖 (m-n)"]
    ROPE --> EXTRAP["超出训练长度低频角度 OOD<br/>-> NTK-Aware / YaRN 分频缩放"]
    QKV --> KV["推理阶段必须缓存历史 K/V<br/>长上下文下 KV Cache 撑爆显存与带宽"]
    KV --> COMP["KV 压缩演化链<br/>MHA -> MQA -> GQA -> MLA 矩阵吸收"]
    KV --> SSM["替代路线：线性注意力 / Mamba SSM<br/>固定状态 O(1) 内存 vs 精确回忆上限"]
```

---

## 2. QKV 的数学本质与反直觉现象：Attention Sink（注意力沉没）

### 2.1 双线性核平滑与 $\frac{1}{\sqrt{d_k}}$ 的真正作用

从非参数统计看，自注意力就是**可学习的 Nadaraya-Watson 核回归**：以当前查询 $q_i$ 对所有历史键 $k_j$ 计算相似度核 $\exp(q_i^T k_j / \sqrt{d_k})$，再对值 $v_j$ 做加权平均。
- 为什么必须除以 $\sqrt{d_k}$？假设 $q, k$ 各分量均值 0、方差 1，那么内积 $q^T k = \sum_{r=1}^{d_k} q_r k_r$ 的方差是 $d_k$、标准差是 $\sqrt{d_k}$。如果不除 $\sqrt{d_k}$，大维度下内积绝对值极大，Softmax 立刻饱和成接近 one-hot 尖峰，反向传播梯度趋近于 0（**Softmax 梯度消失**）。

### 2.2 隐秘现象：为什么开头那几个无关紧要的 Token 会吸走一半注意力？

当研究者可视化 LLM 的注意力权重图时，发现了一个离奇现象：**无论后面文章多长，大量注意力头把 30%–80% 的权重死死钉在句子最开头的 `<BOS>` 或前 1–4 个词上**，哪怕那几个词毫无语义！这就是 **Attention Sink（注意力沉没，Xiao et al., 2023）**。

- **根本原因就在 Softmax 的数学约束**：$\sum_{j \le i} \alpha_{ij} = 1$！很多时候，当前这个注意力头在当前词上**其实什么都不想搬运**（需要执行“空操作 NO-OP”）。但 Softmax 不允许把所有权重都变成 0！于是模型被迫选一个**所有后续位置都永远看得见的垃圾桶位置**（因果掩码下，只有第 0 个 `<BOS>` token 对后面所有位置都可见！），把多余概率质量倾倒进去，同时把该位置的 Value 向量 $v_0$ 学成接近零向量！
- **工程杀手（滑动窗口直接崩盘）**：早期流式推理做滑动窗口（Sliding Window）时，一旦把最开头的 `<BOS>` 踢出缓存，模型困惑度瞬间原地爆炸输出乱码！理解 Attention Sink 后解法极其优雅：**StreamingLLM** 只需永久钉住开头 4 个 Sink Token 的 KV + 近期滑动窗口 KV，就能把原本只训了 4K 的模型无限流式跑上百万 token 而不崩！

---

## 3. FlashAttention 的真实秘密：它没少算 FLOPs，它在绕过“显存搬运墙”

大众听到“FlashAttention 把注意力加速 3–5 倍、显存省 10 倍”，常误以为它用了某种稀疏近似算法把 $O(N^2)$ 算力降成了 $O(N)$。**完全错误！FlashAttention 在数学上与标准注意力严格等价（零近似），总浮点乘加次数（FLOPs）甚至略微增加（因为反向传播要重算部分矩阵）！**

### 3.1 看穿 GPU 物理瓶颈：SRAM vs HBM

GPU 芯片上有两层速度天差地别的内存（详细硬件原理将在阶段 4 展开）：
- **HBM（高带宽主显存，如 H100 的 80GB）**：容量大，但带宽约 3.35 TB/s；
- **片上 SRAM（Shared Memory / 寄存器，仅 ~20MB）**：容量极小，但带宽高达 **~19–33 TB/s**（快一个数量级），而 Tensor Core 矩阵算力高达 ~989 TFLOPS（FP16/BF16）！

标准 PyTorch 注意力写法为什么慢？看它干了多少趟笨重的 HBM 往返搬运：
1. 从 HBM 读 $Q, K$ → 算出巨大的 $S = QK^T \in \mathbb{R}^{N \times N}$ → **写回 HBM**；
2. 从 HBM 读 $S$ → 算 Softmax 得 $P \in \mathbb{R}^{N \times N}$ → **写回 HBM**；
3. 从 HBM 读 $P, V$ → 算 $O = PV$ → **写回 HBM**。

当序列长 $N = 32768$、32 个头、BF16 精度时，单层单个 $N \times N$ 矩阵就占 $32 \times 32768^2 \times 2 \approx 68\text{ GB}$！GPU 强大的 Tensor Core 95% 的时间都在发呆等数据从 HBM 搬来搬去。

### 3.2 FlashAttention 的两板斧：分块（Tiling）+ 在线 Softmax（Online Softmax）

难点在于：**Softmax 的分母 $\sum_{j=1}^{N} e^{s_j}$ 需要看完全部 $N$ 个元素才能算，怎么能一小块一小块地算完就扔？**

FlashAttention 利用 **Online Softmax（Milakov & Gimelshein 递推恒等式）**：
- 把 $Q, K, V$ 切成能塞进片上 **SRAM** 的小块（Block）；
- 每次只维护当前已扫过分块的**局部最大值 $m_{\text{new}}$** 和**局部归一化分母 $l_{\text{new}}$**；每读入新一块 $K_j, V_j$，就在 SRAM 里用缩放因子 $e^{m_{\text{old}} - m_{\text{new}}}$ 动态修正之前累计的输出 $O$，全程**绝不把 $N \times N$ 中间矩阵落地写入 HBM**！
- **反向传播用算力换显存（Recomputation）**：因为前向没存巨大的 $P$ 矩阵，反向传播时只需保存每行两个标量统计量 $(m_i, l_i)$，在 SRAM 里快速重算对应块的 $P_{ij}$。虽然多了一点点 FLOPs，但 HBM 读写复杂度从 $O(N^2)$ 断崖式跌落到 $O(N^2 d^2 / M_{\text{SRAM}})$，整体速度狂飙数倍，显存降为 $O(N)$！

---

## 4. RoPE 旋转位置编码的复平面几何与长上下文外推链

自注意力本身是**集合运算（置换不变）**——打乱词序输出完全一样。早期绝对位置编码把位置向量直接加到词向量上，外推能力极差；现代 Llama / Qwen / DeepSeek / Mistral 几乎清一色采用 **RoPE（Rotary Positional Embedding，苏剑林提出）**。

### 4.1 为什么“两两配对旋转”就能让内积天然只依赖相对距离？

把 $d$ 维的 Query 向量 $q_m$（位于位置 $m$）和 Key 向量 $k_n$（位于位置 $n$）按相邻两维拆成 $d/2$ 对复数（二维平面向量）。对于第 $i$ 对二维子空间，赋予一个固有角频率：

$$\theta_i = b^{-2i/d} \quad (\text{经典基频 } b = 10000\text{，长上下文模型常扩到 } 500000 \sim 10^7)$$

RoPE 对位置 $m$ 的向量执行**角度为 $m\theta_i$ 的二维旋转矩阵 $R(m\theta_i)$**。因为旋转矩阵满足正交性与群叠加性质 $R(\alpha)^T R(\beta) = R(\beta - \alpha)$，计算内积时奇迹发生了：

$$\big(R(m\theta_i) q_m^{(i)}\big)^T \big(R(n\theta_i) k_n^{(i)}\big) = (q_m^{(i)})^T \, R\!\big((n - m)\theta_i\big) \, k_n^{(i)}$$

- **核心威力**：我们只是在**绝对位置** $m$ 和 $n$ 上分别把 $q_m, k_n$ 转了一下（完全不破坏线性算子，能无缝兼容 FlashAttention 和 KV Cache），但它们做点积后，绝对位置 $m, n$ 神奇抵消，结果**严格只取决于相对距离 $(n - m)$**！
- **多频时钟直觉**：把 $d/2$ 对维度想象成一块拥有 64 根指针的超级机械表：
  - **高频维度（$i$ 小，$\theta_i$ 大）**：像秒针，每移动几个 token 就转完一圈，极其敏锐地捕捉**局部相邻词序和句法**；
  - **低频维度（$i$ 大，$\theta_i$ 极小）**：像时针/年针，跨过上万个 token 才转过一点角度，专门负责衡量**远距离篇章相对位置**。

### 4.2 为什么训练 4K 的模型直接喂 32K 会胡言乱语？外推演化链

当推理长度 $L_{\text{test}}$ 超过预训练长度 $L_{\text{train}}$ 时，低频指针（时针）转到了训练时从未见过的角度（分布外 OOD），导致内积失真。解决方案经历了三代认知升级：

1. **第一代：位置线性插值（Position Interpolation, PI）**：把所有位置索引统一除以缩放比 $s = L_{\text{test}} / L_{\text{train}}$（把 32K 硬挤进 4K 的旋转角度里）。缺点：连负责局部句法的“秒针”高频维度也被压缩慢了 8 倍，导致近距离分辨力变糊！
2. **第二代：NTK-Aware 缩放（扩大基频 $b$）**：受到神经正切核高频学习特性启发，直接把 RoPE 基频 $b$（如从 $10000$ 拉高到 $500000$ 或 $1000000$，即 ABF，Adjusted Base Frequency）拉大。数学效果是：**低频时针变慢以覆盖更长跨度，而高频秒针几乎不受影响**！
3. **第三代：YaRN（Yet another RoPE extensioN）**：精细到每个维度波长的分频段治疗——高频维度（波长远小于训练长度）完全不缩放，低频维度做插值，中频平滑过渡，并额外引入一个**注意力温度缩放因子 $\sqrt{1/t}$** 补偿长序列下 Softmax 熵膨胀导致的注意力分散！

> **警惕“标称 128K”的工程幻觉（Effective Context Length）**：即便 RoPE 数学上能外推到 128K/1M，如果后训练缺乏长程多跳推理数据，模型依然会出现 **Lost in the Middle（中间迷失）**——只能记得开头和结尾，漏掉中段关键约束。因此超长文本任务依然需要与 [05-modern-rag-retrieval-and-hallucination-control.md](./05-modern-rag-retrieval-and-hallucination-control.md) 里的精准检索结合，而不是盲目“全塞进 Prompt”。

---

## 5. KV Cache 压缩演化链：MHA → MQA → GQA → MLA（DeepSeek 矩阵吸收术）

自回归生成每吐一个新 token，都要拿它的 $q_t$ 去和历史上全部 $t-1$ 个 token 的 $K, V$ 做注意力。为了不每步重算历史，推理引擎把所有层历史 $K, V$ 存在显存里——这就是 **KV Cache**。但在长上下文、高并发服务下，KV Cache 会变成吞噬显存和带宽的头号怪兽（见下一章显存公式）。

为驯服 KV Cache，注意力结构完成了四级跃迁：

| 架构 | KV 共享方式 | KV Cache 大小（相对 MHA） | 效果与机制权衡 |
| :--- | :--- | :---: | :--- |
| **MHA**（多头注意力） | $H$ 个 Q 头配 $H$ 套独立 K/V 头 | $100\%$ | 表达最自由，但长文本推理显存与带宽成本不可承受 |
| **MQA**（多查询注意力） | 全部 $H$ 个 Q 头共享 **1 套** K/V | $1/H$（如 $1/32$） | 推理极快，但表达容量掉点明显、训练不稳定 |
| **GQA**（分组查询注意力，Llama-3 / Qwen2.5） | $H$ 个 Q 头分成 $G$ 组共享 K/V（如 32 Q 共享 8 KV） | $G/H$（如 $1/4$） | 现代开源模型主流甜点：质量几乎无损，KV 显存与带宽减至 1/4–1/8 |
| **MLA**（多头潜在注意力，DeepSeek-V2/V3/R1） | 把 K 和 V 联合低秩投影到一个极窄的**共享潜在向量 $c_t^{KV}$**（如 512 维） | **约 $5\% \sim 10\%$** | **效果甚至反超 MHA，同时 KV Cache 比 GQA 还小得多！** |

### 5.1 揭秘 DeepSeek MLA 的高阶矩阵神来之笔：矩阵吸收（Weight Absorption）

初看 MLA 你会疑惑：如果推理时每步只缓存低秩潜在向量 $c_t^{KV} \in \mathbb{R}^{d_c}$（例如 $d_c = 512$），那算注意力时岂不是还要乘升维矩阵 $W^{UK}$ 把完整的 $K$ 恢复出来？那样计算量不就暴涨了吗？

这里正是第一章高阶矩阵结合律的封神实战！观察注意力打分公式（忽略解耦 RoPE 分支）：

$$q_t^T k_j = (W^Q h_t)^T \big(W^{UK} c_j^{KV}\big) = h_t^T \underbrace{\Big( (W^Q)^T W^{UK} \Big)}_{\text{提前离线乘成一个矩阵 } W_{\text{absorbed}}!} c_j^{KV}$$

- **关键洞见**：利用矩阵乘法结合律，直接把 Key 的升维矩阵 $W^{UK}$ **吸收进 Query 投影矩阵**，把 Value 的升维矩阵 $W^{UV}$ **吸收进输出投影矩阵 $W^O$**！
- **结果**：推理时全程根本不需要把历史 $c_j^{KV}$ 解压还原成高维 K/V，直接拿吸收后的 Query 去和窄窄的 $c_j^{KV}$ 做点积即可！
- **RoPE 冲突怎么破？** 因为 RoPE 旋转矩阵夹在 $W^Q$ 和 $W^{UK}$ 中间会阻止二者合并，MLA 巧妙地把维度拆成两路——主路 `NoPE`（无位置编码，走低秩矩阵吸收压缩）+ 极窄的**解耦 RoPE 分支**（Decoupled RoPE，仅几十维负责位置感），兼得极致压缩与相对位置精度！

---

## 6. 跳出二次复杂度：线性注意力、SSM（Mamba）与混合架构的物理边界

既然标准注意力每加一个 token 都要把 KV Cache 越滚越大（内存 $O(N)$），为什么不全部换成固定隐状态大小、内存 $O(1)$、速度 $O(N)$ 的 **状态空间模型（SSM / Mamba）** 或 **线性注意力（Linear Attention / RWKV / DeltaNet）**？

- **Mamba（选择性状态空间模型）的突破**：传统 RNN/SSM 状态转移矩阵固定，无法根据内容决定“记住什么、忘掉什么”；Mamba 把转移参数 $(\Delta, B, C)$ 变成**输入依赖的动态函数**（类似门控），配合硬件感知的并行扫描算法（Parallel Scan），在长序列吞吐上横扫标准 Transformer。
- **信息论硬边界（为什么不能完全取代 Attention？）**：
  - Mamba / 线性注意力必须把前面 100 万字的完整历史**有损压缩进一个固定大小的有限状态矩阵**里；
  - 一旦任务要求**精确跨远距离回忆任意细节**（如“把第 13 页的那个随机 UUID 原封不动抄出来”、精确多跳代码引用、复杂上下文检索），固定尺寸状态的压缩信息论极限就会撞墙（Jelassi et al. 已从理论和实验证明纯 SSM 在 Copying / Recall 任务上劣于 Attention）。
- **行业收敛共识：Hybrid 混合架构（如 3–7 层线性/SSM/滑动窗口注意力 + 1 层全注意力）**：用大量廉价的线性/局部层处理语言流畅度与局部语境，每隔几层插入一层全注意力充当“全局无损随机存取内存”，在吞吐与精确回忆之间取得最优帕累托前沿。

---

## 7. 上下游逻辑链

- **前置基础**：[01-higher-order-matrices-and-tensors.md](./01-higher-order-matrices-and-tensors.md)（低秩分解与矩阵结合律）与 [02-multilayer-matrices-and-representation-geometry.md](./02-multilayer-matrices-and-representation-geometry.md)（QK/OV 回路与残差流）
- **下一章（训练缩放、对齐机制与推理硬件 Roofline 瓶颈）**：[04-training-alignment-and-inference-systems.md](./04-training-alignment-and-inference-systems.md) (`ai-04-training-inference`)
- **延伸关联**：为什么长上下文依然替代不了检索增强？见 [05-modern-rag-retrieval-and-hallucination-control.md](./05-modern-rag-retrieval-and-hallucination-control.md) (`ai-05-modern-rag`)；FlashAttention 背后的 GPU SRAM/HBM 硬件存储金字塔、Bank Conflict 与 Kernel Fusion 物理机理见阶段 4 [GPU 硬件物理、SIMT 并行计算与算力互连墙](../04-systems-hardware/03-gpu-architecture-and-memory-wall.md) (`sys-03-gpu-architecture-and-memory-wall`)。
