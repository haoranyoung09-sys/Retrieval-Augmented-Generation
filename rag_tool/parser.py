"""Zero-dependency Markdown + YAML-frontmatter parser with accurate line & fence tracking."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_FENCE_OPEN_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})(.*)$")
_FENCE_CLOSE_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})\s*$")
_INLINE_CODE_RE = re.compile(r"(`+)(?!`)(.+?)(?<!`)\1(?!`)")
_MD_LINK_RE = re.compile(r"(?<!!)\[([^\]]+)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")


@dataclass
class DocumentMeta:
    doc_id: str
    title: str
    rel_path: str
    stage: int = 0
    domain: str = "general"
    status: str = "active"
    difficulty: str = "intermediate"
    index_enabled: bool = True
    tags: list[str] = field(default_factory=list)
    aliases: list[str] = field(default_factory=list)
    prerequisites: list[str] = field(default_factory=list)
    related: list[str] = field(default_factory=list)
    summary: str = ""
    sha256: str = ""
    line_count: int = 0


@dataclass
class Section:
    heading: str
    parent_heading: str
    level: int
    breadcrumb: str
    content: str
    start_line: int
    end_line: int
    has_mermaid: bool = False


@dataclass
class ParsedDocument:
    meta: DocumentMeta
    sections: list[Section] = field(default_factory=list)
    links: list[str] = field(default_factory=list)


def _strip_inline_comment(value: str) -> str:
    """Strip an unquoted YAML inline comment (` # ...`) while preserving quoted `#`."""
    quote: str | None = None
    for idx, ch in enumerate(value):
        if quote:
            if ch == quote:
                quote = None
            continue
        if ch in ("'", '"'):
            quote = ch
        elif ch == "#" and (idx == 0 or value[idx - 1].isspace()):
            return value[:idx].rstrip()
    return value.strip()


def _strip_quotes(value: str) -> str:
    val = value.strip()
    if len(val) >= 2 and ((val[0] == '"' and val[-1] == '"') or (val[0] == "'" and val[-1] == "'")):
        return val[1:-1]
    return val


def _parse_inline_list(raw: str) -> list[str]:
    inner = raw.strip()[1:-1].strip()
    if not inner:
        return []
    items: list[str] = []
    buf: list[str] = []
    quote: str | None = None
    for ch in inner:
        if quote:
            if ch == quote:
                quote = None
            else:
                buf.append(ch)
        else:
            if ch in ("'", '"'):
                quote = ch
            elif ch == ",":
                token = "".join(buf).strip()
                if token:
                    items.append(_strip_quotes(token))
                buf = []
            else:
                buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        items.append(_strip_quotes(tail))
    return items


def _parse_scalar(raw: str) -> Any:
    val = raw.strip()
    if not val:
        return ""
    if val.startswith("[") and val.endswith("]"):
        return _parse_inline_list(val)
    low = val.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    if low in ("null", "none", "~"):
        return None
    if re.fullmatch(r"-?\d+", val):
        try:
            return int(val)
        except ValueError:
            pass
    return _strip_quotes(val)


def parse_frontmatter(lines: list[str]) -> tuple[dict[str, Any], int]:
    """Parse optional YAML frontmatter from lines.

    Returns (metadata_dict, body_start_index_0based).
    """
    if not lines or lines[0].strip() != "---":
        return {}, 0

    end_idx = -1
    for idx in range(1, len(lines)):
        stripped = lines[idx].strip()
        if stripped in ("---", "..."):
            end_idx = idx
            break
    if end_idx == -1:
        # Unclosed frontmatter — treat entire file as body rather than losing content
        return {}, 0

    fm_lines = lines[1:end_idx]
    data: dict[str, Any] = {}
    i = 0
    while i < len(fm_lines):
        raw_line = fm_lines[i]
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue

        if ":" not in raw_line:
            i += 1
            continue

        key_part, val_part = raw_line.split(":", 1)
        key = key_part.strip()
        val_str = _strip_inline_comment(val_part.strip())
        if not key:
            i += 1
            continue

        # Multi-line block scalar (> or |)
        if val_str in (">", "|", ">-", "|-"):
            block: list[str] = []
            i += 1
            while i < len(fm_lines):
                nxt = fm_lines[i]
                if nxt.startswith((" ", "\t")) or not nxt.strip():
                    block.append(nxt.strip())
                    i += 1
                else:
                    break
            joiner = "\n" if val_str.startswith("|") else " "
            data[key] = joiner.join(part for part in block if part).strip()
            continue

        # Multi-line YAML sequence under empty key value
        if val_str == "":
            seq: list[str] = []
            i += 1
            while i < len(fm_lines):
                nxt = fm_lines[i].strip()
                if nxt.startswith("- "):
                    item_val = _strip_inline_comment(nxt[2:].strip())
                    if item_val:
                        seq.append(_strip_quotes(item_val))
                    i += 1
                elif not nxt or nxt.startswith("#"):
                    i += 1
                else:
                    break
            data[key] = seq
            continue

        data[key] = _parse_scalar(val_str)
        i += 1

    return data, end_idx + 1


def _to_str_list(val: Any) -> list[str]:
    if val is None:
        return []
    if isinstance(val, list):
        return [str(x).strip() for x in val if str(x).strip()]
    if isinstance(val, str):
        s = val.strip()
        return [s] if s else []
    return [str(val).strip()]


def _to_int(val: Any, default: int = 0) -> int:
    if isinstance(val, bool):
        return default
    if isinstance(val, int):
        return val
    try:
        return int(str(val).strip())
    except (ValueError, TypeError):
        return default


def _to_bool(val: Any, default: bool = True) -> bool:
    if isinstance(val, bool):
        return val
    if val is None:
        return default
    low = str(val).strip().lower()
    if low in ("true", "yes", "1"):
        return True
    if low in ("false", "no", "0"):
        return False
    return default


def match_opening_fence(line: str) -> tuple[str, int, str] | None:
    """Return (fence_char, fence_len, info_string) if line opens a valid CommonMark fence."""
    m = _FENCE_OPEN_RE.match(line)
    if not m:
        return None
    fence_seq = m.group(1)
    info = m.group(2).strip()
    fence_char = fence_seq[0]
    # CommonMark §4.5: backtick fence info strings MUST NOT contain backticks.
    # This prevents inline triple-backtick code like ```inline``` from opening a fence.
    if fence_char == "`" and "`" in info:
        return None
    return fence_char, len(fence_seq), info


def is_closing_fence(line: str, fence_char: str, fence_len: int) -> bool:
    """Return True if line is a valid CommonMark closing code fence (<= 3 leading spaces)."""
    m = _FENCE_CLOSE_RE.match(line)
    if not m:
        return False
    seq = m.group(1)
    return seq[0] == fence_char and len(seq) >= fence_len


def _strip_inline_code(line: str) -> str:
    """Remove inline backtick code spans so literal examples like `[a](b.md)` aren't parsed as links."""
    return _INLINE_CODE_RE.sub("", line)


def _derive_default_id(rel_path: str) -> str:
    stem = Path(rel_path).with_suffix("").as_posix()
    return re.sub(r"[^a-zA-Z0-9_-]+", "-", stem).strip("-").lower() or "doc"


def parse_markdown_text(text: str, rel_path: str) -> ParsedDocument:
    """Parse Markdown text into DocumentMeta, heading-tree Sections, and relative links."""
    # Strip UTF-8 BOM and normalize line endings
    if text.startswith("\ufeff"):
        text = text[1:]
    sha256 = hashlib.sha256(text.encode("utf-8")).hexdigest()
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = normalized.split("\n")

    fm, body_start = parse_frontmatter(lines)

    # First scan body to build sections and collect links safely outside code fences
    raw_sections: list[dict[str, Any]] = []
    heading_stack: list[tuple[int, str]] = []
    links: list[str] = []

    current_heading = ""
    current_parent = ""
    current_level = 0
    current_breadcrumb = ""
    current_lines: list[str] = []
    current_start_line = body_start + 1  # 1-based line index
    current_has_mermaid = False

    first_h1_title = ""
    in_fence = False
    fence_char = ""
    fence_len = 0

    def flush_section(end_line_1based: int) -> None:
        # Trim trailing empty lines so end_line points to the last actual content line
        trimmed = list(current_lines)
        trimmed_end = end_line_1based
        while trimmed and not trimmed[-1].strip():
            trimmed.pop()
            trimmed_end -= 1
        body = "\n".join(trimmed).strip()
        if not body:
            return
        raw_sections.append(
            {
                "heading": current_heading,
                "parent_heading": current_parent,
                "level": current_level,
                "breadcrumb": current_breadcrumb,
                "content": body,
                "start_line": current_start_line,
                "end_line": max(current_start_line, trimmed_end),
                "has_mermaid": current_has_mermaid,
            }
        )

    for idx in range(body_start, len(lines)):
        line = lines[idx]
        line_no = idx + 1

        if in_fence:
            current_lines.append(line)
            if is_closing_fence(line, fence_char, fence_len):
                in_fence = False
                fence_char = ""
                fence_len = 0
            continue

        fence_open = match_opening_fence(line)
        if fence_open is not None:
            fence_char, fence_len, fence_info = fence_open
            in_fence = True
            if fence_info.lower().startswith("mermaid"):
                current_has_mermaid = True
            current_lines.append(line)
            continue

        # Collect markdown links outside fenced and inline code spans
        for link_match in _MD_LINK_RE.finditer(_strip_inline_code(line)):
            links.append(link_match.group(2).strip())

        heading_match = _HEADING_RE.match(line)
        if heading_match:
            level = len(heading_match.group(1))
            heading_text = heading_match.group(2).strip()
            if level == 1 and not first_h1_title:
                first_h1_title = heading_text

            # Flush previous section before starting new heading
            flush_section(line_no - 1)

            while heading_stack and heading_stack[-1][0] >= level:
                heading_stack.pop()
            parent_h = heading_stack[-1][1] if heading_stack else ""
            heading_stack.append((level, heading_text))

            current_heading = heading_text
            current_parent = parent_h
            current_level = level
            current_breadcrumb = " > ".join(h for _, h in heading_stack)
            current_lines = [line]
            current_start_line = line_no
            current_has_mermaid = False
            continue

        if not current_lines and not line.strip():
            # Skip leading blank lines before a section starts so start_line points to real content
            current_start_line = line_no + 1
            continue

        current_lines.append(line)

    flush_section(len(lines))

    # Build DocumentMeta with safe fallbacks
    doc_id = str(fm.get("id") or _derive_default_id(rel_path)).strip()
    title = str(fm.get("title") or first_h1_title or Path(rel_path).stem).strip()

    meta = DocumentMeta(
        doc_id=doc_id,
        title=title,
        rel_path=rel_path.replace("\\", "/"),
        stage=_to_int(fm.get("stage"), default=0),
        domain=str(fm.get("domain") or "general").strip(),
        status=str(fm.get("status") or "active").strip(),
        difficulty=str(fm.get("difficulty") or "intermediate").strip(),
        index_enabled=_to_bool(fm.get("index"), default=True),
        tags=_to_str_list(fm.get("tags")),
        aliases=_to_str_list(fm.get("aliases")),
        prerequisites=_to_str_list(fm.get("prerequisites")),
        related=_to_str_list(fm.get("related")),
        summary=str(fm.get("summary") or "").strip(),
        sha256=sha256,
        line_count=len(lines),
    )

    sections: list[Section] = []
    for item in raw_sections:
        heading = item["heading"] or title
        breadcrumb = item["breadcrumb"] or title
        # Prefix doc title if breadcrumb doesn't already start with it
        if breadcrumb != title and not breadcrumb.startswith(title):
            breadcrumb = f"{title} > {breadcrumb}"
        sections.append(
            Section(
                heading=heading,
                parent_heading=item["parent_heading"] or title,
                level=item["level"],
                breadcrumb=breadcrumb,
                content=item["content"],
                start_line=item["start_line"],
                end_line=item["end_line"],
                has_mermaid=item["has_mermaid"],
            )
        )

    return ParsedDocument(meta=meta, sections=sections, links=links)


def parse_markdown_file(file_path: Path, root_dir: Path) -> ParsedDocument:
    """Read a UTF-8 Markdown file and parse it with normalized POSIX relative path."""
    rel_path = file_path.resolve().relative_to(root_dir.resolve()).as_posix()
    text = file_path.read_text(encoding="utf-8")
    return parse_markdown_text(text, rel_path=rel_path)
