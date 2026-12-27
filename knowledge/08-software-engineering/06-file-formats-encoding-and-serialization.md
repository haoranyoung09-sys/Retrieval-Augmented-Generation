---
id: swe-06-file-formats-and-serialization
title: 常见文件格式全景：字符编码、数据序列化、列式存储、压缩归档与多媒体容器
stage: 8
domain: software-engineering
status: complete
difficulty: intermediate
tags: [file-formats, magic-bytes, utf-8, bom, crlf, json, jsonl, yaml, toml, csv, protobuf, msgpack, parquet, arrow, safetensors, gguf, pickle, zip, tar, zstd, webp, avif, svg, mp4, pdf]
prerequisites: [swe-00-index, sys-00a-computer-arch-os-foundations]
related: [swe-01-frontend-client-boundaries, swe-02-backend-api-reliability, swe-03-app-archetypes-boundaries, ai-05-modern-rag, cw3-01-llm-quantization]
summary: 系统梳理现代软件与 AI 开发高频接触的五大类文件与数据格式底层机理及常见隐患：文件魔数与容器/编解码分离、UTF-8/BOM/CRLF 文本编码乱码根因、JSON/JSONL/YAML/TOML/XML/CSV 语法陷阱、Protobuf/Parquet/Arrow 与 AI 权重格式（Pickle RCE vs Safetensors/GGUF）、tar/ZIP/zstd 压缩归档权衡，以及 PNG/JPEG/WebP/AVIF/SVG/MP4/PDF/DOCX 格式特性与安全隐私注意事项。
---

# 常见文件格式全景：字符编码、数据序列化、列式存储、压缩归档与多媒体容器

## 0. 范围与核心内容

| 前置基础（参见基础篇与系统篇） | 本篇核心内容 |
| :--- | :--- |
| 字节、补码、IEEE 754 浮点与大小端字节序（`sys-00a`）；对象存储上传与魔数检查概念（`swe-02`） | 文件魔数（Magic Bytes）真相、文本与二进制权衡、**容器格式（Container）与编解码（Codec）**分离原则 |
| 常规读写 JSON/CSV/图片文件 | UTF-8/UTF-16/GBK 乱码与 BOM/CRLF 坑点；JSON 64 位整数丢精度、YAML 隐式类型与反序列化安全、CSV 公式注入 |
| 数据分析、模型权重与多媒体业务处理 | Protobuf/MessagePack/Parquet/Arrow 与 AI 权重格式（Pickle 执行风险 vs Safetensors/GGUF）、tar/ZIP/gzip/zstd 选型、JPEG EXIF 隐私/SVG XSS/PDF RAG 抽取难题 |

## 1. 知识导图与五大格式家族

```mermaid
flowchart TB
    ROOT["所有文件本质都是一维字节流<br/>文件魔数 Magic Bytes 决定真实类型，后缀名仅作提示"]

    TEXT["一、文本与字符编码<br/>Unicode 码点 -> UTF-8 / UTF-16 / GBK / BOM / LF-CRLF"]
    CONF["二、配置与结构化文本<br/>JSON-JSONL / YAML / TOML / XML / CSV-TSV"]
    BIN["三、二进制、列式与 AI 权重<br/>Protobuf-MsgPack / Parquet-Arrow / Pickle vs Safetensors-GGUF"]
    ARC["四、归档与无损压缩<br/>归档 tar vs 压缩 gzip-Brotli-zstd-LZ4 / 随机访问 ZIP"]
    MEDIA["五、多媒体与办公文档<br/>PNG-JPEG-WebP-AVIF-SVG / MP4-MKV 容器与 H.264-AV1 / PDF-DOCX"]

    ROOT --> TEXT
    ROOT --> CONF
    ROOT --> BIN
    ROOT --> ARC
    ROOT --> MEDIA
```

---

## 2. 第一性原则与字符编码：魔数、UTF-8、BOM 与换行符

### 2.1 后缀名不可信：文件魔数（Magic Bytes）与容器/编码分离

操作系统和浏览器不应仅凭文件名后缀判断内容——把一段恶意 HTML 改成 `.jpg` 后缀，其内部字节依然是脚本。绝大多数二进制格式在文件最开头几个字节写入固定特征签名——**文件魔数（Magic Bytes）**：例如 PNG 恒以 `89 50 4E 47`（`\x89PNG`）开头、JPEG 为 `FF D8 FF`、PDF 为 `%PDF-`、ZIP（以及伪装成办公文档的 `.docx`/`.xlsx`/`.jar`/`.apk`）全部以 `50 4B 03 04`（`PK`）开头、SQLite 为 `SQLite format 3\0`。

另一个极其重要却常被混淆的概念是**容器格式（Container）vs 编码格式（Codec/Encoding）**：`.mp4` 或 `.mkv` 只是打包视频轨、音频轨、字幕与时间索引的“快递箱”（容器），箱子里装的画面到底用 H.264、H.265 还是 AV1 压缩（Codec）完全独立——这就是为什么同样叫 `.mp4` 的两个视频，一个浏览器秒播，另一个却黑屏有声（容器认识，但内置视频编码器不支持）。

### 2.2 字符编码（Unicode / UTF-8 / GBK）、BOM 与 LF/CRLF

- **Unicode 是字符表，UTF-8 是字节编码方案**：Unicode 给全球每个文字分配唯一编号（码点，如“中”是 `U+4E2D`）；**UTF-8** 用变长 **1–4 字节**对其进行编码（ASCII 字符保持单字节完全兼容、汉字占 3 字节、Emoji 占 4 字节，且字节前缀自同步、无大小端字节序问题），已成为全互联网与源代码的绝对统一标准。
- **乱码（Mojibake）的唯一根因**：写入文件用的是一种编码（如中文 Windows 遗留软件常用的 **GBK/GB18030**），读取程序却按另一种编码（如 **UTF-8**）强行解码，导致同一串字节被切错边界翻译成无意义符号。Python/Node/Go 读写文本文件务必显式指定 `encoding="utf-8"`。
- **BOM（字节顺序标记 `EF BB BF`）与换行符（LF `\n` vs CRLF `\r\n`）**：UTF-8 本身不需要字节序标记，某些 Windows 编辑器写出的 UTF-8 BOM 会导致 Linux Shebang（`#!/bin/bash`）失效、JSON 解析器首字符报错（例外：给中文 Windows Excel 打开的 CSV 往往需要 UTF-8-SIG 带 BOM 才能避免乱码）；而 Windows 的 `\r\n` 提交进 Linux 容器里的 Shell 脚本会触发经典报错 `env: bash\r: No such file or directory`，工程上应在仓库根目录配置 `.gitattributes` 强制脚本统一使用 `eol=lf`。

---

## 3. 结构化文本与配置格式：JSON、YAML、TOML、XML 与 CSV 陷阱

| 格式 | 定位与特点 | 生产常见陷阱与安全注意 |
| :--- | :--- | :--- |
| **JSON** | Web API 与数据交换事实标准，语法极简、无注释与尾逗号 | JS 与 JSON 解析器默认用 IEEE 754 双精度浮点表示 `Number`，**超过 $2^{53}-1$ 的 64 位整数（如雪花 ID）会静默丢失末尾精度**！大整数 ID 一律用字符串传输 |
| **JSONL / NDJSON** | 每行一条独立 JSON，无需外层数组括号 | 专为流式日志、大模型微调数据集与百 GB 语料打造，支持逐行流式读取与追加写入，不撑爆内存 |
| **YAML** | 缩进层级清晰、支持注释，广泛用于 K8s / CI / Compose | 隐式类型转换陷阱多（如挪威国家码 `NO` 在 YAML 1.1 中被解析成布尔 `false`！）；Python 必须用 **`yaml.safe_load()`**，禁用 `yaml.load()` 防反序列化执行任意代码；注意锚点炸弹（Billion Laughs） |
| **TOML** | 强类型、显式节标题、无歧义缩进（`Cargo.toml` / `pyproject.toml`） | 人类手写配置文件的最佳现代选择；深层嵌套对象表达不如 JSON/YAML 紧凑 |
| **XML** | 强模式校验（XSD）、支持命名空间与属性（金融 ISO 20022、政企接口、SVG） | 解析不可信 XML 必须禁用外部实体解析，防止 **XXE（XML 外部实体注入）** 读取服务器本地文件与 SSRF |
| **CSV / TSV** | 通用二维表格交换格式 | 切忌用 `line.split(",")` 手写解析（字段内可含逗号、引号转义与换行，须用 RFC 4180 标准库）；导出用户填写内容给管理员用 Excel 打开时，需转义以 `=`、`+`、`-`、`@` 开头的单元格防 **CSV 公式注入** |

---

## 4. 二进制序列化、列式分析与 AI 模型权重格式

### 4.1 二进制序列化：Protobuf、MessagePack 与 FlatBuffers

JSON 文本冗余大（每条记录重复携带键名、数字要转十进制字符串）且解析耗 CPU。在微服务内部高吞吐 RPC 与高并发通信中常采用二进制格式：
- **Protocol Buffers（Protobuf，gRPC 默认）**：依赖 `.proto` Schema 为每个字段分配紧凑整数编号（Field Tag），用变长整数（Varint）编码，体积仅为 JSON 的 20%–35%、解析快数倍，且只要不复用已删字段编号即可天然支持前向与后向 Schema 演进；
- **MessagePack / CBOR**：无 Schema 的“二进制 JSON”，直接把字典、数组、字节串紧凑编码，适合缓存与 IoT 设备；
- **FlatBuffers / Cap'n Proto**：**零拷贝反序列化**——磁盘或网络字节缓冲直接按偏移量原位读取字段，无需遍历分配堆内存，适合游戏与极低延迟系统。

### 4.2 列式大数据（Parquet / Arrow）与 AI 模型权重格式（Safetensors / GGUF）

- **Apache Parquet（磁盘列存）与 Apache Arrow（内存列存）**：与 CSV/JSON 按行存储不同，Parquet 将同一列连续存放——因为同列数据类型一致且值高度重复，可施加字典编码、游程编码（RLE）与 zstd 压缩，体积缩至 CSV 的 1/5–1/10；查询只需读取涉及的少数几列并借统计 Min/Max 跳过无关行组（Predicate Pushdown）。Arrow 则定义了跨 Python/Rust/C++/DuckDB 统一的零拷贝内存列式标准。
- **AI 权重文件的安全与部署演进**：
  - **Pickle（`.pkl` / 传统 PyTorch `.pt` / `.bin`）—— 高危执行陷阱！** Python Pickle 本质上是一种栈虚拟机字节码，反序列化时可直接执行任意 Python 代码（`__reduce__`），**加载来历不明的 `.pt`/`.pkl` 模型文件等价于直接运行陌生人的恶意木马！**
  - **Safetensors（Hugging Face 现代标准）**：文件头仅为纯 JSON 张量元数据描述，后接连续对齐的原始张量字节块——**零代码执行风险**，且支持 OS `mmap` 零拷贝秒级加载模型；
  - **GGUF（llama.cpp 本地推理标准）**：单文件自包含模型架构超参数、词表与多种低比特量化张量块（如 Q4_K_M），专为本地单机 CPU/GPU 极速内存映射推理打造。

---

## 5. 压缩归档、图像、音视频与办公文档格式选型

### 5.1 归档（Archive）与压缩（Compression）的区别及算法权衡

- **归档 ≠ 压缩**：Unix 的 **`tar`** 只负责把大量目录、权限、符号链接和文件顺序拼成一个单一连续流（零压缩），随后再交给单一数据流压缩器压缩成 `.tar.gz` 或 `.tar.zst`（缺点：想单读包里最后一个文件也需从头顺序解压）；而 **`ZIP`** 对每个文件独立压缩并在末尾写入**中央目录索引（Central Directory）**，支持毫秒级随机定位解压单个文件——但解压用户上传的压缩包必须严防 **Zip Bomb（几 KB 压缩包解压膨胀出上百 GB 写爆磁盘）** 与 **Zip Slip（含 `../../` 路径穿越覆盖系统文件）**。
- **现代压缩算法帕累托前沿**：
  - **`gzip`（DEFLATE）**：兼容性最好，但压缩率与速度均已落后；
  - **`Brotli`**：静态 Web 资源（HTML/JS/CSS）HTTP 传输压缩率最高，适合构建期预压缩；
  - **`zstd`（Zstandard）**：现代综合首选，比 gzip 压缩率更高且解压速度快 3–5 倍，覆盖备份、数据库页、日志与软件分发；
  - **`LZ4`**：极限吞吐（GB/s 级解压速度），适合内存交换、实时网络包与数据库 WAL 帧压缩。

### 5.2 图像、音视频与文档格式关键特性

1. **图像格式选型与隐患**：
   - **PNG**：无损压缩 + 透明通道，适合图标、截图与文字清晰的 UI 界面，但存照片体积巨大；
   - **JPEG**：有损 DCT 压缩，适合自然照片；**隐私高危点**：手机拍的 JPEG 原图默认在 **EXIF 元数据**中内嵌精确 GPS 经纬度坐标与拍摄设备信息，后端接收用户上传图片公开展示前必须剥离 EXIF！
   - **WebP / AVIF**：现代 Web 首选（同画质比 JPEG 省 30%–50% 流量，同时支持透明与动图）；
   - **SVG**：基于 XML 的矢量图形，无限缩放不失真，但可内嵌 `<script>`——**绝不可将用户上传的未净化 SVG 在主站同源域名下直接内联或打开（高危 XSS）**。
2. **音视频编解码速览**：通用 Web 兼容组合为 **MP4 容器 + H.264 视频 + AAC 音频**；高压缩率免专利费新一代开源路线为 **WebM/MP4 + AV1 视频 + Opus 音频**（Opus 在低码率语音与实时 WebRTC 通话下音质全面领先传统 MP3）。
3. **办公文档与 PDF 的工程真相**：
   - **DOCX / XLSX / PPTX（OOXML）**：表面是单一文档，本质上都是标准 **ZIP 压缩包**（改后缀为 `.zip` 解压可见内部结构化 XML 与媒体资源），提取纯文本相对干净可控；
   - **PDF**：设计初衷是保证跨打印机像素级版面一致的**绘制指令流（PostScript 后代）**，而非语义结构文档！PDF 内部只记录“在坐标 `(x, y)` 画字符 `A`”，并不天然保存段落、双栏阅读顺序或表格语义，扫描版甚至只是整页图片——因此构建生产级 PDF RAG 解析管线时，必须针对版面分栏、跨页表格与扫描件引入版面分析（Layout Analysis）与 OCR 流程，不能指望简单纯文本抽取工具一劳永逸。

---

## 6. 上下游逻辑链

- **所属领域索引**：[领域八索引：软件架构、前后端工程与上线边界](00-software-engineering-index.md) (`swe-00-index`)
- **前置依赖**：[领域二基础：计算机组成原理与操作系统基础](../02-systems-compilers/00a-computer-arch-and-os-foundations.md) (`sys-00a-computer-arch-os-foundations`)
- **跨领域关联**：
  - [02｜后端架构、API 边界与对象存储文件安全](02-backend-api-data-flow-and-reliability.md) (`swe-02-backend-api-reliability`)（上传魔数校验与隔离域名）
  - [03｜各类型软件边界（CLI Zip Slip 与路径穿越）](03-app-archetypes-permissions-and-boundaries.md) (`swe-03-app-archetypes-boundaries`)
  - [领域一：现代 RAG 文档解析与幻觉控制](../01-ai-llm/05-modern-rag-retrieval-and-hallucination-control.md) (`ai-05-modern-rag`)
  - [领域一：大模型低比特量化（GGUF / 权重格式）](../01-ai-llm/06-llm-quantization-and-extreme-bit-compression.md) (`cw3-01-llm-quantization`)
