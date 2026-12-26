"""Structure-aware hierarchical Markdown chunker with block & line-range preservation."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .config import RAGConfig
from .parser import ParsedDocument, Section, is_closing_fence, match_opening_fence

_HEADING_LINE_RE = re.compile(r"^#{1,6}\s+.+$")
_HR_LINE_RE = re.compile(r"^\s*([-*_])(?:\s*\1){2,}\s*$")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[。！？\n])|(?<=[.!?])(?=\s|$)")
_ORDERED_LIST_MARKER_RE = re.compile(r"^[ \t]*\d+(?:\.\d+)*\.$")


def _split_sentences(text: str) -> list[str]:
    """Split text at sentence/newline boundaries without breaking IPs, domains, or ordered-list markers."""
    parts: list[str] = []
    last = 0
    for match in _SENTENCE_SPLIT_RE.finditer(text):
        idx = match.start()
        if idx <= last:
            continue
        if idx > 0 and text[idx - 1] == ".":
            line_start = text.rfind("\n", 0, idx) + 1
            if _ORDERED_LIST_MARKER_RE.match(text[line_start:idx]):
                continue
        parts.append(text[last:idx])
        last = idx
    if last < len(text):
        parts.append(text[last:])
    return parts


@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    rel_path: str
    doc_title: str
    stage: int
    domain: str
    tags: list[str]
    heading: str
    parent_heading: str
    breadcrumb: str
    chunk_index: int
    start_line: int
    end_line: int
    content: str
    contextual_text: str
    prev_chunk_id: str | None = None
    next_chunk_id: str | None = None


@dataclass
class _AtomicBlock:
    text: str
    start_line: int
    end_line: int
    is_code_or_table: bool = False
    is_heading: bool = False


def _has_substantive_body(section: Section) -> bool:
    """Return True if section contains non-empty content beyond its own heading line and HRs."""
    lines = section.content.split("\n")
    body_lines: list[str] = []
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if idx == 0 and _HEADING_LINE_RE.match(stripped):
            continue
        if not stripped or _HR_LINE_RE.match(stripped):
            continue
        body_lines.append(stripped)
    return bool(body_lines)


def _strip_trailing_hr_lines(content: str, start_line: int, end_line: int) -> tuple[str, int, int]:
    """Trim trailing blank lines and standalone horizontal rules (---) from a section span."""
    lines = content.split("\n")
    adj_end = end_line
    while lines and (not lines[-1].strip() or _HR_LINE_RE.match(lines[-1])):
        lines.pop()
        adj_end -= 1
    cleaned = "\n".join(lines).strip()
    return cleaned, start_line, max(start_line, adj_end)


def _blocks_have_substantive_body(blocks: list[_AtomicBlock]) -> bool:
    """Return True if blocks contain substantive content beyond heading-only or HR lines."""
    for blk in blocks:
        if blk.is_heading:
            continue
        for ln in blk.text.split("\n"):
            st = ln.strip()
            if st and not _HR_LINE_RE.match(st):
                return True
    return False


def _split_into_atomic_blocks(content: str, section_start_line: int) -> list[_AtomicBlock]:
    """Split section text into atomic Markdown blocks (headings, paragraphs, code fences, tables)."""
    lines = content.split("\n")
    blocks: list[_AtomicBlock] = []

    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        if not line.strip() or _HR_LINE_RE.match(line):
            i += 1
            continue

        # 1. Fenced code / Mermaid block (indivisible, CommonMark-safe)
        fence_open = match_opening_fence(line)
        if fence_open is not None:
            f_char, f_len, _info = fence_open
            start_i = i
            i += 1
            while i < n and not is_closing_fence(lines[i], f_char, f_len):
                i += 1
            if i < n:
                i += 1  # include closing fence
            blocks.append(
                _AtomicBlock(
                    text="\n".join(lines[start_i:i]),
                    start_line=section_start_line + start_i,
                    end_line=section_start_line + i - 1,
                    is_code_or_table=True,
                )
            )
            continue

        # 2. Markdown table block (consecutive lines starting with '|')
        if line.lstrip().startswith("|"):
            start_i = i
            while i < n and lines[i].lstrip().startswith("|"):
                i += 1
            blocks.append(
                _AtomicBlock(
                    text="\n".join(lines[start_i:i]),
                    start_line=section_start_line + start_i,
                    end_line=section_start_line + i - 1,
                    is_code_or_table=True,
                )
            )
            continue

        # 3. Single heading line (kept separate so we never emit heading-only orphan chunks)
        if _HEADING_LINE_RE.match(line.strip()):
            blocks.append(
                _AtomicBlock(
                    text=line,
                    start_line=section_start_line + i,
                    end_line=section_start_line + i,
                    is_code_or_table=False,
                    is_heading=True,
                )
            )
            i += 1
            continue

        # 4. Normal paragraph / list block until blank line, HR, fence, heading, or table
        start_i = i
        i += 1
        while i < n:
            nxt = lines[i]
            if not nxt.strip() or _HR_LINE_RE.match(nxt):
                break
            if (
                match_opening_fence(nxt) is not None
                or nxt.lstrip().startswith("|")
                or _HEADING_LINE_RE.match(nxt.strip())
            ):
                break
            i += 1
        blocks.append(
            _AtomicBlock(
                text="\n".join(lines[start_i:i]),
                start_line=section_start_line + start_i,
                end_line=section_start_line + i - 1,
                is_code_or_table=False,
            )
        )

    return blocks


def _hard_slice_span(
    full_text: str,
    span_start: int,
    span_end: int,
    max_chars: int,
    overlap_chars: int,
) -> list[tuple[str, int, int]]:
    """Slice an overly long single unpunctuated span into bounded (text, start_off, end_off) pieces."""
    seg = full_text[span_start:span_end]
    if len(seg) <= max_chars:
        return [(seg, span_start, span_end)]
    pieces: list[tuple[str, int, int]] = []
    eff_overlap = min(overlap_chars, max(0, max_chars // 2))
    step = max(1, max_chars - eff_overlap)
    for rel_start in range(0, len(seg), step):
        rel_end = min(len(seg), rel_start + max_chars)
        pieces.append((seg[rel_start:rel_end], span_start + rel_start, span_start + rel_end))
        if rel_end >= len(seg):
            break
    return pieces


def _split_oversized_block(
    blk: _AtomicBlock,
    max_chars: int,
    overlap_chars: int,
) -> list[_AtomicBlock]:
    """Split an unusually long plain-text block into bounded sub-blocks with accurate line numbers."""
    text = blk.text
    if len(text) <= max_chars:
        return [blk]

    # Collect sentence spans with exact character offsets in blk.text.
    # If an oversized unpunctuated span immediately follows a short sentence, split its
    # leading segment to fill the current chunk cleanly instead of leaving a tiny stub.
    raw_spans: list[tuple[str, int, int]] = []
    pos = 0
    pending_len = 0
    for part in _split_sentences(text):
        if not part:
            continue
        end_pos = pos + len(part)
        if len(part) > max_chars:
            slice_start = pos
            if 0 < pending_len < max_chars // 2:
                first_take = max_chars - pending_len
                raw_spans.append((text[slice_start : slice_start + first_take], slice_start, slice_start + first_take))
                slice_start += first_take
                pending_len = 0
            sliced = _hard_slice_span(text, slice_start, end_pos, max_chars, overlap_chars)
            raw_spans.extend(sliced)
            pending_len = len(sliced[-1][0]) if sliced else 0
        else:
            raw_spans.append((part, pos, end_pos))
            pending_len = (pending_len + len(part)) if pending_len + len(part) <= max_chars else len(part)
        pos = end_pos

    if not raw_spans:
        return [blk]

    def _to_block(spans: list[tuple[str, int, int]]) -> _AtomicBlock | None:
        joined = "".join(s[0] for s in spans)
        stripped = joined.strip()
        if not stripped:
            return None
        # Compute accurate start/end lines using exact offsets inside blk.text
        leading_ws = len(joined) - len(joined.lstrip())
        trailing_ws = len(joined) - len(joined.rstrip())
        char_start = spans[0][1] + leading_ws
        char_end = max(char_start, spans[-1][2] - trailing_ws - 1)
        s_line = blk.start_line + text[:char_start].count("\n")
        e_line = min(blk.end_line, blk.start_line + text[:char_end].count("\n"))
        return _AtomicBlock(
            text=stripped,
            start_line=s_line,
            end_line=max(s_line, e_line),
            is_code_or_table=False,
        )

    eff_overlap = min(overlap_chars, max(0, max_chars // 2))
    out: list[_AtomicBlock] = []
    buf: list[tuple[str, int, int]] = []
    buf_len = 0

    for span in raw_spans:
        seg_len = len(span[0])
        if buf and buf_len + seg_len > max_chars:
            emitted = _to_block(buf)
            if emitted is not None:
                out.append(emitted)
            # Only keep trailing overlap sentences that actually fit within both overlap_chars
            # and leave room for the incoming span so chunks never balloon beyond max_chars.
            ov: list[tuple[str, int, int]] = []
            ov_len = 0
            for prev in reversed(buf):
                p_len = len(prev[0])
                if ov_len + p_len > eff_overlap:
                    break
                if ov_len + p_len + seg_len > max_chars:
                    break
                ov.insert(0, prev)
                ov_len += p_len
            buf = ov
            buf_len = ov_len
        buf.append(span)
        buf_len += seg_len

    if buf:
        emitted = _to_block(buf)
        if emitted is not None:
            out.append(emitted)

    return out or [blk]


def _chunk_section(section: Section, cfg: RAGConfig) -> list[tuple[str, int, int]]:
    """Split a single Section into one or more (content, start_line, end_line) spans."""
    cleaned_content, sec_start, sec_end = _strip_trailing_hr_lines(
        section.content, section.start_line, section.end_line
    )
    if not cleaned_content:
        return []
    if len(cleaned_content) <= cfg.max_chunk_chars:
        return [(cleaned_content, sec_start, sec_end)]

    blocks = _split_into_atomic_blocks(cleaned_content, sec_start)
    if not blocks:
        return [(cleaned_content, sec_start, sec_end)]

    # Expand any single huge plain paragraph block into bounded sub-blocks with accurate line numbers
    expanded: list[_AtomicBlock] = []
    for blk in blocks:
        if not blk.is_code_or_table and not blk.is_heading and len(blk.text) > cfg.max_chunk_chars:
            expanded.extend(_split_oversized_block(blk, cfg.max_chunk_chars, cfg.chunk_overlap_chars))
        else:
            expanded.append(blk)

    results: list[tuple[str, int, int]] = []
    current_blocks: list[_AtomicBlock] = []
    current_len = 0
    last_emitted_end_line = -1

    for blk in expanded:
        blk_len = len(blk.text)
        sep_len = 2 if current_blocks else 0
        should_flush = (
            bool(current_blocks)
            and current_len + sep_len + blk_len > cfg.max_chunk_chars
            # Never emit a heading-only orphan chunk before a large diagram/table/list
            and _blocks_have_substantive_body(current_blocks)
            # Avoid emitting a tiny lead-in stub right before a huge atomic table/diagram
            # when it would immediately be duplicated in full as overlap
            and not (blk.is_code_or_table and current_len <= cfg.chunk_overlap_chars)
        )
        if should_flush:
            chunk_text = "\n\n".join(b.text for b in current_blocks).strip()
            results.append((chunk_text, current_blocks[0].start_line, current_blocks[-1].end_line))
            last_emitted_end_line = current_blocks[-1].end_line

            # Build overlap from trailing non-giant blocks that still leave room for blk
            overlap_blocks: list[_AtomicBlock] = []
            overlap_len = 0
            for prev_blk in reversed(current_blocks):
                if prev_blk.is_code_or_table and len(prev_blk.text) > cfg.chunk_overlap_chars * 2:
                    break
                add_len = len(prev_blk.text) + (2 if overlap_blocks else 0)
                if overlap_len + add_len > cfg.chunk_overlap_chars:
                    break
                if overlap_len + add_len + 2 + blk_len > int(cfg.max_chunk_chars * 1.15) and not blk.is_code_or_table:
                    break
                overlap_blocks.insert(0, prev_blk)
                overlap_len += add_len
            current_blocks = overlap_blocks
            current_len = sum(len(b.text) for b in current_blocks) + max(0, len(current_blocks) - 1) * 2

        current_blocks.append(blk)
        current_len += (2 if len(current_blocks) > 1 else 0) + blk_len

    if current_blocks and _blocks_have_substantive_body(current_blocks):
        chunk_text = "\n\n".join(b.text for b in current_blocks).strip()
        if chunk_text:
            c_start = current_blocks[0].start_line
            c_end = current_blocks[-1].end_line
            # Avoid emitting a tiny trailing stub if it can be merged cleanly or is pure overlap
            if results and len(chunk_text) < cfg.min_chunk_chars:
                if c_end <= last_emitted_end_line:
                    pass  # pure duplicate of previous chunk's tail
                else:
                    new_tail = [b for b in current_blocks if b.start_line > last_emitted_end_line]
                    if new_tail:
                        prev_text, prev_s, _prev_e = results[-1]
                        merged = f"{prev_text}\n\n" + "\n\n".join(b.text for b in new_tail)
                        results[-1] = (merged.strip(), prev_s, new_tail[-1].end_line)
            else:
                results.append((chunk_text, c_start, c_end))

    return results


def _build_contextual_text(
    doc_title: str,
    breadcrumb: str,
    tags: list[str],
    content: str,
) -> str:
    tag_part = f" | 标签: {', '.join(tags)}" if tags else ""
    header = f"[文档: {doc_title} | 路径: {breadcrumb}{tag_part}]"
    return f"{header}\n{content}"


def chunk_document(doc: ParsedDocument, config: RAGConfig | None = None) -> list[Chunk]:
    """Convert a ParsedDocument into contextualized, linked Chunks."""
    cfg = config or RAGConfig()
    meta = doc.meta
    chunks: list[Chunk] = []

    substantive_sections = [sec for sec in doc.sections if _has_substantive_body(sec)]
    target_sections = substantive_sections
    if not target_sections and doc.sections:
        # Fallback if a document only has headings or short intro
        target_sections = doc.sections

    for sec in target_sections:
        spans = _chunk_section(sec, cfg)
        for text, s_line, e_line in spans:
            if not text.strip():
                continue
            idx = len(chunks)
            chunk_id = f"{meta.doc_id}::c{idx:03d}"
            ctx_text = _build_contextual_text(
                doc_title=meta.title,
                breadcrumb=sec.breadcrumb,
                tags=meta.tags,
                content=text,
            )
            chunks.append(
                Chunk(
                    chunk_id=chunk_id,
                    doc_id=meta.doc_id,
                    rel_path=meta.rel_path,
                    doc_title=meta.title,
                    stage=meta.stage,
                    domain=meta.domain,
                    tags=list(meta.tags),
                    heading=sec.heading,
                    parent_heading=sec.parent_heading,
                    breadcrumb=sec.breadcrumb,
                    chunk_index=idx,
                    start_line=s_line,
                    end_line=e_line,
                    content=text,
                    contextual_text=ctx_text,
                )
            )

    # Link previous/next neighbor chunks within the same document
    for i, chunk in enumerate(chunks):
        chunk.prev_chunk_id = chunks[i - 1].chunk_id if i > 0 else None
        chunk.next_chunk_id = chunks[i + 1].chunk_id if i + 1 < len(chunks) else None

    return chunks
