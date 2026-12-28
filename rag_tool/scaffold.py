"""Document scaffolder (`python rag.py new`) for adding new knowledge monographs cleanly."""

from __future__ import annotations

from pathlib import Path
import re

DOMAIN_REGISTRY: dict[str, tuple[str, int, str, str]] = {
    "ai-llm": ("01-ai-llm", 1, "ai", "ai-00-index"),
    "systems-compilers": ("02-systems-compilers", 2, "sys", "sys-00-index"),
    "network-data": ("03-network-data", 3, "net", "net-00-index"),
    "security-trust": ("04-security-trust", 4, "sec", "sec-00-index"),
    "distributed-web3": ("05-distributed-web3", 5, "dist", "cw3-00-index"),
    "finance-markets": ("06-finance-markets", 6, "fin", "soc-00-index"),
    "energy-industry": ("07-energy-industry", 7, "eng", "found-00-index"),
    "software-engineering": ("08-software-engineering", 8, "swe", "swe-00-index"),
    "math-stats-decisions": ("09-math-stats-decisions", 9, "math", "math-00-index"),
}

_NUM_PREFIX_RE = re.compile(r"^(\d{2})-")


def _slugify(raw: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", raw.strip().lower()).strip("-")
    if not cleaned:
        raise ValueError("slug 必须包含至少一个英文字母或数字。")
    return cleaned


def _next_sequence_number(domain_dir: Path) -> int:
    highest = 0
    if domain_dir.exists():
        for path in domain_dir.glob("*.md"):
            m = _NUM_PREFIX_RE.match(path.name)
            if m:
                highest = max(highest, int(m.group(1)))
    return highest + 1


def create_monograph_scaffold(
    knowledge_dir: Path,
    domain: str,
    slug: str,
    title: str,
    *,
    difficulty: str = "advanced",
    tags: list[str] | None = None,
    doc_id: str | None = None,
) -> tuple[Path, str]:
    """Create a properly numbered monograph file under the target domain directory."""
    dom = domain.strip().lower()
    if dom not in DOMAIN_REGISTRY:
        raise ValueError(
            f"未知领域 '{domain}'，可选：{', '.join(sorted(DOMAIN_REGISTRY))}"
        )
    dir_name, stage, id_prefix, index_id = DOMAIN_REGISTRY[dom]
    safe_slug = _slugify(slug)
    domain_dir = knowledge_dir / dir_name
    domain_dir.mkdir(parents=True, exist_ok=True)

    seq = _next_sequence_number(domain_dir)
    filename = f"{seq:02d}-{safe_slug}.md"
    target_path = domain_dir / filename
    if target_path.exists():
        raise FileExistsError(f"目标文件已存在：{target_path}")

    resolved_id = (doc_id or f"{id_prefix}-{seq:02d}-{safe_slug}").strip()
    tag_list = tags if tags else [dom, safe_slug]
    tags_yaml = ", ".join(tag_list)
    index_filename = f"00-{dom}-index.md"
    # Match actual existing index filename inside domain_dir if present
    existing_indices = sorted(domain_dir.glob("00-*-index.md"))
    if existing_indices:
        index_filename = existing_indices[0].name

    content = f"""---
id: {resolved_id}
title: {title.strip()}
stage: {stage}
domain: {dom}
status: draft
difficulty: {difficulty}
tags: [{tags_yaml}]
aliases: []
prerequisites: [{index_id}]
related: []
summary: 待补充：{title.strip()}的核心第一性原理、物理/数学边界、工程权衡与典型故障排障链。
---

# {title.strip()}

## 0. 范围与核心内容

| 前置基础（参见基础篇与进阶篇） | 本篇核心内容 |
| :--- | :--- |
| 阅读本篇所需的基础概念与前置文档 | 核心机制、底层物理/数学边界与关键架构权衡 |
| 常见表层直觉或工程误区 | 抽象泄漏时的典型故障成因、排障思维链与工程根治动作 |

## 1. 思维导图与因果逻辑链

```mermaid
flowchart TB
    A["前置物理或协议约束"] -->|"引发核心工程瓶颈"| B["关键矛盾与边界"]
    B -->|"第一性原理演进"| C["主流架构方案"]
    C -->|"引入新代价与权衡"| D["适用边界与治理策略"]
```

---

## 2. 核心原理与架构机理

### 2.1 第一性原理与核心模型

请在此编写核心机制（建议单小节 400–1200 字，首次出现关键术语使用「中文术语（English Term）」双语标注，避免在 `##` 与 `###` 之间留不足 300 字短导语）。

### 2.2 典型工程故障与排障决策对照

| 线上故障现象 | 常见误判 | 底层根因 | 工程根治动作 |
| :--- | :--- | :--- | :--- |
| 待补充典型症状 | 待补充常见误判 | 待补充底层根因 | 待补充可落地修复动作 |

---

## 3. 上下游逻辑链

- **所属领域索引**：[{dom} 领域索引]({index_filename}) (`{index_id}`)（回归领域全景导图与因果演进链，核对本专题在领域内的上下游坐标）
- **前置依赖**：请补充上游前置文档相对链接及衔接说明，确保单节字数充实、依赖构成严格 DAG 无环图谱。
- **跨领域关联**：请补充关联文档相对链接及跨层耦合说明，完成后同步更新领域索引、`00-atlas`、`README.md` 与 `rag_tool/synonyms.json`。
"""
    target_path.write_text(content, encoding="utf-8")
    return target_path, resolved_id
