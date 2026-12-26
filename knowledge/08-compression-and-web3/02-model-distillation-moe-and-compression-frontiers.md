---
id: cw3-02-distillation-moe-frontiers
title: 模型蒸馏深层机理、MoE 稀疏专家架构与前沿模型压缩全景
stage: 8
domain: compression-web3
status: complete
difficulty: advanced
tags: [knowledge-distillation, dark-knowledge, forward-kl, reverse-kl, on-policy-distillation, reasoning-distillation, model-collapse, moe, mixture-of-experts, sparse-gating, routing-collapse, auxiliary-loss-free, shared-experts, structured-pruning, model-merging, task-arithmetic, ties-merging, dare, upcycling, mixture-of-depths]
prerequisites: [cw3-00-index, ai-01-higher-matrices, ai-02-multilayer-geometry, ai-04-training-inference]
related: [cw3-01-llm-quantization, sys-03-gpu-architecture-and-memory-wall, found-01-compilers-llvm-memory-models]
summary: 彻底讲透模型蒸馏的信息论本质（暗知识软标签与温度缩放、Forward KL 均值覆盖 vs Reverse KL 单峰聚焦的数学分水岭、特征与 On-Policy 蒸馏、DeepSeek-R1 推理链蒸馏范式与模型坍塌警示），深度拆解 MoE 混合专家（细粒度与共享专家、路由坍塌与无辅助损失动态偏置均衡、All-to-All 通信与显存悖论），并系统揭示大众极少接触的前沿模型手术与压缩黑科技（2:4 硬件稀疏、ShortGPT 层冗余、Task Arithmetic/TIES/DARE 零训练模型合并、Sparse Upcycling、Minitron 剪枝蒸馏与 Mixture-of-Depths 动态深度）。
---

# 模型蒸馏深层机理、MoE 稀疏专家架构与前沿模型压缩全景

## 0. 知识边界：跳过的基础 vs 深挖的隐藏层

| 网上随手可查的基础（本文跳过） | 大多数人不知道但决定模型“小体积高智商”的核心原理与前沿黑科技（本文深挖） |
| :--- | :--- |
| “蒸馏就是让大模型生成问答对，再拿去微调小模型” | **知识蒸馏的真正内核是“暗知识（Dark Knowledge）”与散度几何**：为何升高 Softmax 温度 $T$ 暴露的**错误类别相对概率**携带几十倍信息熵？为何 **Forward KL** 会逼出小模型胡言乱语而 **Reverse KL / On-Policy 蒸馏** 彻底扭转乾坤？以及 **R1 推理链蒸馏**为何暴打小模型纯 RL 与 **Model Collapse（模型坍塌）** 红线 |
| “MoE 就是把几个小专家拼在一起，每次挑两个跑” | **现代 MoE 深水区（DeepSeekMoE / Mixtral）**：**细粒度专家 + 共享专家（Shared Experts）** 如何打破知识冗余？为何 **路由坍塌（Routing Collapse）** 会杀死 90% 专家？**无辅助损失动态偏置路由**如何零梯度污染实现负载均衡？以及 **MoE 推理显存悖论** |
| “缩小模型除了量化、蒸馏就没别的办法了” | **大众极少听说的前沿模型手术宝箱**：GPU 硬件原生 **2:4 结构化稀疏**、**ShortGPT 深层冗余剪枝**、**零训练模型合并（Task Arithmetic 向量减法去毒 / TIES / DARE 随机删 90% 增量不掉点！）**、**Sparse Upcycling 稠密升 MoE**、**Minitron 剪枝+蒸馏** 与 **Mixture-of-Depths 动态跳层** |

## 1. 知识导图与因果逻辑链

```mermaid
flowchart TB
    subgraph KD["第一篇：知识蒸馏（Knowledge Distillation）深层机理链"]
        DK["信息论核心：暗知识 Dark Knowledge<br/>温度 T 软化老师 Logits -> 暴露非目标类的相对几何相似度"]
        KL["散度数学分水岭（极易踩坑）<br/>Forward KL：均值覆盖 Mode-Covering -> 小模型力不从心胡言乱语<br/>Reverse KL / JSD：单峰聚焦 Mode-Seeking -> 舍弃长尾死保核心准确"]
        ONP["消除暴露偏差：On-Policy 蒸馏（GKD）<br/>学生自采样生成轨迹 -> 老师实时逐 Token 纠偏打分"]
        COT["推理时代范式跃迁：推理链 CoT 蒸馏（R1 范式）<br/>671B RLVR 强老师拒绝采样长思维链 -> SFT 7B/32B 学生<br/>红线警示：多代循环合成数据蒸馏触发 Model Collapse 模型坍塌"]
    end

    subgraph MOE["第二篇：MoE 混合专家（稀疏激活解耦容量与算力）"]
        ARCH["架构进化：粗粒度 Top-2 -> 细粒度专家 + 常驻共享专家<br/>671B 总参数存海量知识，单 Token 仅激活 37B 算力"]
        BAL["致命暗礁：路由坍塌（富者愈富）<br/>旧解：Auxiliary Loss 辅助均衡损失（污染主梯度）<br/>新解：DeepSeek 无辅助损失动态标量偏置路由"]
        SYS["系统物理瓶颈<br/>训练/推理跨卡 All-to-All 路由通信墙（EP 并行 + DualPipe 重叠）<br/>显存悖论：算力降 10x 但全量专家权重仍需常驻 HBM"]
    end

    subgraph FRONT["第三篇：你可能不知道的前沿压缩与模型手术黑科技"]
        PRUNE["硬件真加速剪枝：2:4 半结构化稀疏（Tensor Core 2x）<br/>+ Wanda / ShortGPT 深层余弦冗余裁剪 + Minitron 剪枝蒸馏"]
        MERGE["零训练模型合并（Model Merging）<br/>Task Arithmetic（任务向量加减法）/ TIES 消符号冲突 / DARE 随机删 90% 增量"]
        DYN["动态架构跃迁<br/>Sparse Upcycling（稠密模型无痛扩成 MoE）<br/>Mixture-of-Depths / Early Exit（按词难度动态决定走多少层）"]
    end

    DK --> KL --> ONP --> COT
    ARCH --> BAL --> SYS
    COT -.->|"蒸馏与剪枝、MoE、合并组合构成现代旗舰模型产线"| FRONT
    SYS -.->|"配合 cw3-01 FP8/INT4 量化破解 MoE 显存悖论"| FRONT
```

---

## 2. 深度拆解模型蒸馏（Knowledge Distillation）：从暗知识到 R1 推理链

### 2.1 第一性原理：为什么老师的概率分布比标准答案（Hard Label）珍贵几十倍？

传统监督训练（SFT）给模型的是冷冰冰的 **One-Hot 硬标签**：例如面对上文 `“埃菲尔铁塔坐落于”`，标准答案把 `“巴黎”` 设为 `1.0`，把其余 10 万个词全部粗暴设为 `0.0`。这丢掉了绝大多数关于世界结构的几何信息！

Hinton 等人（2015）揭示了蒸馏真正的魔法——**暗知识（Dark Knowledge）**：
- 一个千亿参数老师模型在输出层前的未归一化 logits $z_i$，经过**温度系数 $T > 1$** 软化后：
  $$p_i(T) = \frac{\exp(z_i / T)}{\sum_j \exp(z_j / T)}$$
- 在 $T = 1$ 时，`巴黎` 占 `0.99`，其他词全接近 0；可一旦拉高温度（如 $T = 2 \sim 5$），隐藏在长尾里的**语义流形拓扑瞬间浮现**：`法国 0.08 > 塞纳河 0.03 > 欧洲 0.015 >> 混凝土 0.0001 >> 番茄炒蛋 10^-9`！
- **几何意义**：硬标签只告诉学生“答案在哪里”，而软标签直接把老师在高维残差流（回连 `ai-02`）里历经数万亿 Token 才雕琢出的**“概念间相对距离矩阵与决策边界曲率”**直接拓印给了小模型！训练总损失通常组合软目标散度与标准硬目标交叉熵：
  $$\mathcal{L}_{\text{KD}} = (1 - \alpha)\,\mathcal{L}_{\text{CE}}(y, p_S) + \alpha \cdot T^2 \, D\!\left(p_T(T) \,\|\, p_S(T)\right)$$
  （注意前面的 **$T^2$ 缩放因子**——因为 Softmax 除以 $T$ 会让梯度幅值缩小 $1/T^2$，乘回 $T^2$ 才能保证软硬两项梯度量级不失衡！）

### 2.2 极其隐蔽的数学分水岭：Forward KL vs Reverse KL（为何小模型蒸馏常“胡言乱语”？）

绝大多数教程只写一句“用 KL 散度对齐老师和学生”，却不知道 **KL 散度是不对称的**，把 $p_T$ 和 $p_S$ 的左右顺序写反，在生成式大模型上会导致天壤之别！

1. **Forward KL（前向 KL：$D_{\text{KL}}(P_{\text{teacher}} \,\|\, P_{\text{student}}) = \mathbb{E}_{x \sim P_T}\!\left[\log \frac{P_T(x)}{P_S(x)}\right]$）—— 均值覆盖（Mode-Covering）**：
   - 惩罚机制：只要老师在某个词上给了非零概率 $P_T(x) > 0$，学生就**绝对不敢给 0**（否则 $\log(P_T / 0) \to +\infty$ 损失爆炸！）；
   - **小模型灾难**：千亿老师是多峰大师（懂 20 种写法、多国语言与复杂隐喻），但 3B 小学生容量有限、根本装不下全部峰！被 Forward KL 逼着“一个峰都不能漏”，小学生只好把概率摊成一团横跨所有峰之间的宽大平庸高斯包——结果在两个峰之间的**低概率荒漠地带**分配了大量概率，**生成出语法通顺但逻辑稀碎的“和稀泥胡话”与幻觉**！
2. **Reverse KL（反向 KL：$D_{\text{KL}}(P_{\text{student}} \,\|\, P_{\text{teacher}}) = \mathbb{E}_{x \sim P_S}\!\left[\log \frac{P_S(x)}{P_T(x)}\right]$）—— 单峰聚焦（Mode-Seeking）**：
   - 惩罚机制：只要老师认为某词绝不可能（$P_T(x) \approx 0$），学生胆敢输出就会遭无限大惩罚；但如果老师有 5 个好答案，学生只精通其中最稳妥的 1–2 个，**完全不受惩罚**！
   - **现代 LLM 蒸馏共识（MiniLLM / GKD / Skew KL）**：用 Reverse KL（或介于两者之间的 **Generalized Jensen-Shannon 散度**），主动引导容量有限的小模型**战略性放弃学不会的复杂长尾、把全部有限参数孤注一掷押在老师最核心的高质量推理模式上**，生成流畅度与事实准确度大幅飙升！

### 2.3 四大现代蒸馏实战范式（从白盒对齐到 DeepSeek-R1 推理链革命）

| 蒸馏范式 | 要求老师开放权限 | 核心机制 | 为什么极其有效与适用边界 |
| :--- | :---: | :--- | :--- |
| **1. 白盒 Logit / 特征蒸馏**（如 Gemma 2/3、Qwen2.5 小尺寸版） | 需访问老师完整 logits / 隐藏层 | 不仅对齐最后词表分布（常用 Top-$k$ 截断稀疏 logits 省下 99% 传输与内存），还可以用线性投影对齐中间层残差流或注意力图 | **压缩效率最高、信息密度最大**；但通常要求老师与学生**共享同一套 Tokenizer 词表**（跨词表需借助最优传输 OT 或动态词表对齐） |
| **2. On-Policy 在线蒸馏（GKD, Agarwal et al.）** | 需老师实时打分（白盒 logits） | 彻底消灭 **Exposure Bias（暴露偏差）**！离线蒸馏时学生永远只在“老师完美上文”里学下一步，上线后自己一旦写错半个词就坠入从未见过的分布崩溃；**On-Policy 蒸馏让学生自己先自回归生成整段草稿，再让老师对学生亲手生成的每一步轨迹打分纠偏** | 相当于“名师站在你身后看你自己做题并实时指错”，在代码、数学与长文本生成上稳定性远超离线蒸馏 |
| **3. 黑盒合成数据 / 推理链（CoT）蒸馏**（**DeepSeek-R1 范式**） | 仅需老师文本输出（黑盒即可） | 先用大规模可验证奖励强化学习（GRPO/RLVR，回连 `ai-04`）把 671B 老师推向具备自我验证、回溯反思的慢思考高原；再用老师批量生成海量解题长思维链，通过**答案校验器做拒绝采样（Rejection Sampling）**剔除错误轨迹，拿纯正推理轨迹去 SFT 7B/14B/32B 稠密学生 | **DeepSeek-R1 震惊学界的反直觉结论**：拿强老师蒸馏出来的 32B 学生模型，在 AIME/MATH 竞赛上**全面碾压让 32B 模型自己从头跑大规模 RL 的结果**！证明小模型自主“发现”复杂探索路径极难，但“模仿内化”强老师探索出的高维推理模式却惊人高效！ |
| **4. 自我蒸馏（Self-Distillation / Born-Again Networks）** | 同规模模型自己当老师 | 用完全相同架构的上一代模型（或集成多条推理采样路径的多数投票结果）作为软目标重新训练自己 | 无需更大模型即可持续提纯泛化能力（隐式正则化效应） |

> **致命红线警示 —— 模型坍塌（Model Collapse，Shumailov et al., Nature 2024）**：如果把大模型生成的合成数据不加筛选与真实世界验证、一代接一代循环喂给下一代模型做“近亲繁殖蒸馏”，统计分布的尾部长尾信息会在每一代采样中被不可逆地截断——几代之后模型方差坍塌、丧失多样性、变成重复输出陈词滥调的退化空壳！**破解唯一铁律：合成蒸馏数据必须绑定外部确定性验证器（代码编译器运行单测、数学形式化证明、真实世界反馈）并与高质量人类真实语料严格配比！**

---

## 3. 深度拓展：MoE（Mixture of Experts，混合专家）底层全解剖

### 3.1 为什么现代旗舰大模型（DeepSeek-V3/R1、Qwen-MoE、Mixtral）全面转向 MoE？

在稠密（Dense）Transformer 里，模型有一个死结：**知识记忆容量（总参数量）与推理计算成本（FLOPs）100% 绑定**！想让模型记住全人类百科知识需要数千亿参数，但每吐一个简单汉字（比如“的”）都要把全部几千亿参数乘一遍，算力与电费彻底失控。

**MoE（稀疏混合专家架构）** 动手改造了占 Transformer 约 2/3 参数量的 MLP（SwiGLU）层，用一个极轻量的线性矩阵 **门控路由器（Router $W_g \in \mathbb{R}^{d \times E}$）** 替代单一巨型 FFN，把总参数与激活计算彻底解耦：

$$y = \sum_{i \in \text{Top-}k(g(x))} g_i(x) \cdot \text{FFN}_i(x), \quad g(x) = \text{Gate}(x W_g)$$

- **架构两代跃迁 —— 从粗粒度（Mixtral 8×7B）到“细粒度 + 共享专家”（DeepSeekMoE 架构）**：
  - **初代粗粒度 MoE（如 8 选 2）** 有两个隐藏毛病：① 每个专家都不得不各自记住一份基础语法、标点与高频常识（严重的**参数知识冗余**）；② 专家粒度太粗，组合自由度只有 $\binom{8}{2} = 28$ 种；
  - **现代细粒度 + 共享专家（Fine-Grained + Shared Experts，如 DeepSeek-V3 的 256 个路由专家选 8 + 1 个常驻共享专家）**：
    1. 把原先 1 个大 FFN 切成 $m$ 倍更瘦小的细专家，组合空间瞬间暴涨到 $\binom{256}{8} > 10^{14}$ 种，每个专家能极度专注在特定垂直微技能（如“Rust 生命周期报错”、“有机化学命名”、“特定中文古诗词韵律”）；
    2. 抽离少量**常驻共享专家（Shared Experts，每个 Token 必经）**专门吸收通用语言骨架与基础常识，彻底解放路由专家去专攻差异化知识！

### 3.2 MoE 最凶险的训练与推理三大暗礁

1. **路由坍塌（Routing Collapse / 富者愈富马太效应）与无辅助损失革命**：
   - 训练初期，哪 2 个专家碰巧对随机输入损失略低，路由器就会把更多 Token 发给它们 → 它们收到更多梯度变得更强 → 路由器更偏爱它们 → 几千步内 **90% 的 Token 全挤死在 2 个专家上，剩下 254 个专家彻底荒废死亡**！
   - **旧解法（Auxiliary Load-Balancing Loss）**：在总 Loss 里强加一项惩罚“各专家负载不均”的辅助损失项。但它是个两难妥协——权重给小了照样坍塌，权重给大了就会干扰主语言建模梯度、把模型智商拉低！
   - **突破性解法（DeepSeek-V3 Auxiliary-Loss-Free 动态偏置均衡）**：彻底删除干扰梯度的均衡 Loss！只在路由器挑选 Top-$k$ 的打分上给每个专家叠加一个**不参与反向传播的动态标量偏置 $b_i$**（$s'_i = s_i + b_i$）——每一步统计各专家负载：过载的专家就把它的 $b_i$ 悄悄减去 $\gamma$（降温分流），空闲的专家把 $b_i$ 悄悄加上 $\gamma$（加温揽客），而最终加权聚合输出仍使用原始纯净得分 $s_i$！**零梯度干扰实现极致负载均衡！**
2. **Expert Capacity Factor 与跨卡 `All-to-All` 通信墙**：
   - 为防 GPU 矩阵运算形状剧烈抖动，早期 MoE（如 Switch Transformer）给每个专家设固定槽位容量（Capacity Factor），挤爆槽位的 Token 被直接 **Token Dropping（硬丢弃，跳过该层 FFN！）** 造成信息失真；
   - 现代超大 MoE 使用 **专家并行（EP，不同卡各存不同专家）**，每层都必须发两轮全局 **`All-to-All` Token 分发与回收通信**（直接撞上阶段 4 `sys-03` 的 NVLink / InfiniBand 互连墙！），必须依靠 **节点受限路由（Device-Limited Routing，强制每个 Token 最多发往少数几个节点）** 以及 **双微批次计算通信重叠（如 DeepSeek DualPipe）** 把通信延迟完全藏在计算背后！
3. **MoE 推理显存悖论（为什么 671B MoE 单人本地依然极难跑？）**：
   - 虽然每个 Token 只激活 37B 计算量（算力很省），但你**提前不知道下一个词会路由到 256 个专家里的哪 8 个**——因此 **全部 671B 参数依然必须完整常驻在 HBM 显存（或高速内存）里**！只有与上一篇的 **FP8 / INT4 量化（`cw3-01`）** 结合，把 671B 压到 ~330 GB 甚至 ~170 GB，才真正释放出 MoE 的部署威力！

---

## 4. 前沿压缩与模型手术黑科技宝箱（大多数人从未听说的高杠杆技术）

除了量化、蒸馏和 MoE，过去三年 AI 系统最前沿还涌现出五类极具威力的“模型手术与压缩范式”：

### 4.1 硬件真加速剪枝：2:4 半结构化稀疏与 ShortGPT 层冗余

- **为什么教科书里的“非结构化剪枝（删掉最小的 70% 权重）”在真实 GPU 上几乎不加速？** 因为删完后剩下的非零元素像芝麻一样随机散落在矩阵里，彻底摧毁了 GPU 的 **Memory Coalescing（合并访存）** 与 Tensor Core 规整矩阵乘法（回连 `sys-03`），压缩索引元数据开销甚至比直接算稠密矩阵还慢！
- **2:4 半结构化稀疏（NVIDIA Ampere / Hopper / Blackwell 硬件原生支持）**：强制规定矩阵里**每连续 4 个权重中恰好保留 2 个、归零 2 个（50% 稀疏度）**。硬件电路自带极简 2-bit 索引压缩，Tensor Core 吞吐直接获得 **硬件级 2× 理论加速**！配合 **Wanda（按“权重幅值 × 输入激活范数”一键选删，无需反传！）** 与 **SparseGPT**，几十分钟即可完成免训练稀疏化。
- **反直觉层剪枝（ShortGPT / Gromov et al.）**：研究者用余弦相似度测量大模型每一层输入与输出残差流的变化，惊讶发现**大模型最后 1/3 的中间深层贡献极其微弱（近乎恒等映射）**！直接整层切掉 20%–25% 冗余深层，再配合几百步极轻量微调/蒸馏就能迅速恢复 95%+ 能力——直接把推理延迟按比例线性砍掉！

### 4.2 零训练模型合并（Model Merging）：在参数空间直接做“加减法”！

不需要一张 GPU 做反向传播、不需要任何训练数据，直接在磁盘上把两个从同一基座 $\theta_0$ 微调出来的模型权重做算术运算，竟然能凭空创造出一个同时精通两项技能的全新模型！核心原理建立在阶段 1（`ai-01`）提到的**高维线性模式连通性与任务子空间近正交性**上：
1. **Task Arithmetic（任务算术，Ilharco et al.）**：把每个微调模型与基座的差值定义为一个**任务向量 $\tau_k = \theta_k - \theta_0$**：
   - **加法组合能力**：$\theta_{\text{new}} = \theta_0 + \lambda_1 \tau_{\text{code}} + \lambda_2 \tau_{\text{math}}$，一行加法瞬间合成“代码+数学全能模型”；
   - **减法精准遗忘（Negation）**：$\theta_{\text{safe}} = \theta_0 - \lambda \tau_{\text{toxic}}$，拿有害数据故意微调出一个“坏向量”，再从原模型里**直接减去它**，瞬间削弱有害生成倾向！
2. **TIES-Merging（解决合并干扰）**：直接相加会因为不同任务对同一参数改动方向相反（正负号冲突）而互相抵消；TIES 三步破局：**Trim（只保留变化幅值最大的前 20% 参数）→ Elect Sign（按总幅值投票决定每个坐标的唯一符号）→ Disjoint Merge（只对同号参数取平均）**！
3. **DARE（Drop And REscale —— 极度反直觉的惊人发现！）**：研究者把微调增量 $\Delta W$ 里 **随机 90%–99% 的参数直接暴力归零**，再把幸存的 10% 乘上 $1/(1-p)$ 重缩放保持期望不变，**模型性能竟然几乎毫发无损！** 这既证明了微调增量极其稀疏冗余，又因为随机丢弃彻底消灭了多模型合并时的坐标冲突！
4. **SLERP（球面线性插值）与 Frankenmerge（层切片拼接）**：沿高维超球面弧线平滑融合两个模型的权重（避免直线插值导致权重范数坍缩），甚至把模型 A 的前 20 层和模型 B 的后 20 层直接切片重排拼接。

### 4.3 架构级进化：Sparse Upcycling、Minitron 剪枝蒸馏与 Mixture-of-Depths

- **Sparse Upcycling（稀疏升级 —— 低成本造 MoE 捷径）**：从头训练一个 MoE 极其不稳定且耗费数万亿 Token；**Upcycling** 直接拿一个已经训好的强悍稠密模型，把它的 MLP 层**复制成 $E$ 份作为初始专家**、加上一个随机初始化的轻量路由器继续预训练，就能以远低于从零训练的算力成本平稳跃迁为更大容量的 MoE 模型！
- **剪枝 + 蒸馏黄金配方（NVIDIA Minitron 范式）**：行业最新实证彻底改写了小模型训练成本账——**不要从头用 15 万亿 Token 去重训一个 4B 或 8B 小模型！** 先把旗舰 15B/70B 老师按宽度（隐藏维/注意力头）和深度（层数）做结构化剪枝直接裁成目标 8B 骨架，再用老师对这个裁剪骨架做**仅需几百亿 Token 的短程 Logit 蒸馏**，最终智商不仅完胜从头重训的同尺寸模型，总算力成本更是狂省 **10×–40×**！
- **动态深度计算（Mixture-of-Depths, MoD / Early Exit）**：为什么预测句号和助词“的”要和推导微积分一样跑满全部 80 层？**MoD（Google DeepMind）** 在每一层前面放一个容量受限的轻量路由器，强行规定每层只挑出当前最难、最需要深度加工的 **Top-$C$ 个关键 Token** 送入 Attention+MLP，其余简单 Token 直接走残差连接快捷通道跳过整层计算——实现**按 Token 难度动态分配算力**的终极自适应推理！

---

## 5. 真实模型压缩工程卡壳现场诊断矩阵

| 工程实战诡异现象 | 大众常见误判 | 真正的蒸馏、MoE 与前沿压缩隐藏根因 | 排查与破局手段 |
| :--- | :--- | :--- | :--- |
| 用标准交叉熵 + Forward KL 把 70B 老师蒸馏给 3B 学生，离线评估困惑度很低，但上线实测生成总是重复车轱辘话或编造事实 | “3B 参数太小，天生学不会” | **Forward KL 均值覆盖**逼小模型在多峰间和稀泥，叠加离线蒸馏的 **Exposure Bias（暴露偏差）** | 将散度目标替换为 **Reverse KL / JSD**，并切换为学生自生成 + 老师在线打分的 **On-Policy 蒸馏（GKD）** |
| 直接拿开源 7B 小模型跑 GRPO 纯强化学习做数学推理，烧掉几千卡时几乎涨不动分 | “GRPO 强化学习算法不稳定或超参没调好” | 7B 基础探索空间太窄，很难靠随机采样撞出高阶反思链条 | 遵循 **DeepSeek-R1 蒸馏范式**：先由百亿/千亿强模型经 RLVR 产生并经验证器拒绝采样筛选的高质量 CoT 轨迹，对 7B 学生做 **推理链蒸馏 SFT**，再做轻量 RL 精调 |
| 自己微调/预训练一个 8 专家 MoE，训练 Loss 下降正常，但推理拆开日志一看 92% 的 Token 全流向了 Expert 0 和 Expert 2 | “数据分布不均匀，换一份训练集” | 触发经典 **Routing Collapse（路由坍塌）**，缺乏有效的负载均衡机制 | 接入 **无辅助损失动态偏置路由（Auxiliary-Loss-Free Balancing）** 或合理调节 Auxiliary Loss 权重与 Router Z-Loss，全程监控各专家负载熵与最大/最小负载比 |
| 用非结构化剪枝把模型 60% 权重置零后，实测 GPU 推理速度一毫秒都没变快甚至更慢 | “PyTorch 没开稀疏模式” | 随机零散稀疏破坏了 GPU **Memory Coalescing** 与规则矩阵乘，无法触发硬件加速 | 改用 NVIDIA Tensor Core 原生硬件支持的 **2:4 半结构化稀疏**，或直接按结构化维度做 **宽度/层数剪枝（Minitron / ShortGPT）+ 轻量蒸馏** |

---

## 6. 上下游逻辑链

- **所属专题总图**：[专题八总导图：大模型极致压缩工程与现代区块链底层全栈](./00-compression-and-web3-index.md) (`cw3-00-index`)
- **前置基础**：[高阶矩阵、张量变换与低秩分解机制](../01-ai-llm/01-higher-order-matrices-and-tensors.md) (`ai-01-higher-matrices`)、[多层矩阵堆叠与残差流表示几何](../01-ai-llm/02-multilayer-matrices-and-representation-geometry.md) (`ai-02-multilayer-geometry`)、[训练动力学与推理系统物理瓶颈](../01-ai-llm/04-training-alignment-and-inference-systems.md) (`ai-04-training-inference`)。
- **同专题与跨阶段联动**：
  - [01-llm-quantization-and-extreme-bit-compression.md](./01-llm-quantization-and-extreme-bit-compression.md) (`cw3-01-llm-quantization`) —— 量化（压缩每参数比特）× 蒸馏/剪枝（压缩参数量）× MoE（压缩单 Token 激活比例）共同构成现代 AI 部署的终极压缩铁三角；
  - [GPU 硬件物理与算力互连墙](../04-systems-hardware/03-gpu-architecture-and-memory-wall.md) (`sys-03-gpu-architecture-and-memory-wall`)（解释 2:4 稀疏 Tensor Core 加速与 MoE `All-to-All` 跨卡互连物理限制）。
