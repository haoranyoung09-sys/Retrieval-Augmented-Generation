"""Bilingual Chinese + English zero-dependency tokenizer and concept bridge."""

from __future__ import annotations

import json
import math
import re
import unicodedata
from collections import Counter
from functools import lru_cache
from pathlib import Path

from .config import (
    DEFAULT_SYNONYMS_PATH,
    EN_STOPWORDS,
    ZH_CHAR_STOPWORDS,
    ZH_PHRASE_STOPWORDS,
    ZH_SPLIT_CHARS,
    ZH_SPLIT_PHRASES,
)

# Matches either contiguous CJK Unified Ideographs or ASCII technical tokens.
_TOKEN_SPAN_RE = re.compile(
    r"[\u4e00-\u9fff]+|[a-z0-9]+(?:[-_./+][a-z0-9]+)*\+?"
)
_SUBPART_RE = re.compile(r"[a-z0-9]+")
_VERSION_PROTO_RE = re.compile(r"^[a-z]+/\d+(?:\.\d+)*$")
_ATTACHED_VER_RE = re.compile(r"^([a-z]{2,})(\d+\.\d+(?:\.\d+)*)$")
_IP_CIDR_RE = re.compile(r"^\d+(?:\.\d+){2,3}(?:/\d+)?$")
_SYN_SEGMENT_RE = re.compile(r"[\u4e00-\u9fff]+|[^\u4e00-\u9fff\s]+")
_ZH_SPLIT_RE = re.compile(
    "|".join(
        [re.escape(p) for p in ZH_SPLIT_PHRASES]
        + [f"[{''.join(re.escape(c) for c in sorted(ZH_SPLIT_CHARS))}]"]
    )
)

_IRREGULAR_SINGULARS = {
    "matrices": "matrix",
    "indices": "index",
    "vertices": "vertex",
    "analyses": "analysis",
    "hypotheses": "hypothesis",
    "axes": "axis",
}
_PROTECTED_S_ENDINGS = ("ss", "us", "is", "as", "os", "ens", "ics", "sis")


def normalize_text(text: str) -> str:
    """Normalize Unicode width (NFKC) and lowercase while preserving CJK & tech symbols."""
    if not text:
        return ""
    norm = unicodedata.normalize("NFKC", text).lower()
    norm = norm.replace("\u2018", "'").replace("\u2019", "'")
    norm = norm.replace("\u201c", '"').replace("\u201d", '"')
    norm = norm.replace("\u2013", "-").replace("\u2014", "-")
    return norm


def _normalize_en_word(word: str) -> str:
    """Apply conservative, deterministic singularization without mangling acronyms."""
    if word in _IRREGULAR_SINGULARS:
        return _IRREGULAR_SINGULARS[word]
    if len(word) < 5 or not word.isalpha():
        return word
    if word.endswith("ies") and len(word) >= 5:
        return word[:-3] + "y"
    if word.endswith("s") and not word.endswith(_PROTECTED_S_ENDINGS):
        return word[:-1]
    return word


def split_cjk_subspans(span: str) -> list[str]:
    """Split a contiguous CJK run on interrogative/filler phrases & particles before n-gramming."""
    if not span:
        return []
    return [part for part in _ZH_SPLIT_RE.split(span) if part]


def _extract_cjk_tokens(span: str) -> list[str]:
    """Extract informative CJK bigrams and trigrams without cross-stopword leakage."""
    tokens: list[str] = []
    for sub in split_cjk_subspans(span):
        n = len(sub)
        if n == 0:
            continue
        if n == 1:
            if sub not in ZH_CHAR_STOPWORDS:
                tokens.append(sub)
            continue

        # Bigrams
        for i in range(n - 1):
            bg = sub[i : i + 2]
            if bg in ZH_PHRASE_STOPWORDS:
                continue
            if bg[0] in ZH_CHAR_STOPWORDS and bg[1] in ZH_CHAR_STOPWORDS:
                continue
            tokens.append(bg)

        # Trigrams preserve multi-character technical phrases ("残差流", "旋转位", "注意力")
        for i in range(n - 2):
            tg = sub[i : i + 3]
            if tg in ZH_PHRASE_STOPWORDS:
                continue
            if (
                tg[0] in ZH_CHAR_STOPWORDS
                and tg[1] in ZH_CHAR_STOPWORDS
                and tg[2] in ZH_CHAR_STOPWORDS
            ):
                continue
            tokens.append(tg)

    return tokens


def tokenize_lexical(text: str) -> list[str]:
    """Tokenize mixed Chinese/English technical text for BM25+ indexing & querying."""
    norm = normalize_text(text)
    if not norm:
        return []

    tokens: list[str] = []
    for match in _TOKEN_SPAN_RE.finditer(norm):
        span = match.group(0)
        if "\u4e00" <= span[0] <= "\u9fff":
            tokens.extend(_extract_cjk_tokens(span))
            continue

        # ASCII / alphanumeric technical token
        if _VERSION_PROTO_RE.match(span) or _IP_CIDR_RE.match(span):
            # Keep versioned protocol names ("http/3", "http/1.1") and IP/CIDR literals
            # ("1.1.1.1", "100.64.0.0/10") intact without leaking bare digits or generic "http".
            tokens.append(span)
            continue

        attached_ver = _ATTACHED_VER_RE.match(span)
        if attached_ver is not None:
            # Handle attached protocol versions like "tls1.3", "tls1.2", "oauth2.0" cleanly
            # without dropping the protocol stem or producing dead tokens like "tls1".
            tokens.append(span)
            proto_stem = attached_ver.group(1)
            if proto_stem not in EN_STOPWORDS:
                tokens.append(proto_stem)
            continue

        if "_" in span and len(span) >= 3 and span not in EN_STOPWORDS:
            # Keep snake_case identifiers ("time_wait", "nf_conntrack", "io_uring",
            # "proxy_buffering") atomic so generic fragments ("time", "io") do not leak.
            tokens.append(span)
            continue

        subparts = _SUBPART_RE.findall(span)
        if not subparts:
            continue

        # Keep meaningful compound tokens like "bi-encoder", "pre-ln", "ivf-pq", "bm25+",
        # "b+tree", "0-rtt", and dotted technical identifiers ("memory.high", "cpu.max",
        # "torch.compile", "libssl.so") while skipping bare decimal numbers ("3.35") and "e.g".
        is_dotted_ident = (
            "." in span
            and any("a" <= ch <= "z" for ch in span)
            and any(len(p) >= 2 for p in subparts)
        )
        if ("-" in span or "+" in span or is_dotted_ident) and len(span) >= 3 and span not in EN_STOPWORDS:
            tokens.append(span)

        for part in subparts:
            if part in EN_STOPWORDS:
                continue
            if len(part) <= 1:
                # Skip isolated single ASCII letters and bare single digits (e.g. "0" from "0-rtt",
                # "3" from "http/3", or section numbers) to prevent cross-domain noise.
                continue
            stem = _normalize_en_word(part)
            if stem and stem not in EN_STOPWORDS:
                tokens.append(stem)

    return tokens


_NGRAM_SPAN_RE = re.compile(r"[\u4e00-\u9fff]+|[a-z0-9]+")


def tokenize_char_ngrams(text: str) -> list[str]:
    """Extract compact CJK 2/3-grams and ASCII 3/4-grams for TF-IDF cosine retrieval."""
    norm = normalize_text(text)
    if not norm:
        return []

    ngrams: list[str] = []
    for match in _NGRAM_SPAN_RE.finditer(norm):
        segment = match.group(0)
        seg_len = len(segment)
        is_cjk = "\u4e00" <= segment[0] <= "\u9fff"

        if seg_len > 64:
            segment = segment[:64]
            seg_len = 64

        if is_cjk:
            for sub in split_cjk_subspans(segment):
                sub_len = len(sub)
                if sub_len == 1:
                    if sub not in ZH_CHAR_STOPWORDS:
                        ngrams.append(sub)
                    continue
                for i in range(sub_len - 1):
                    g2 = sub[i : i + 2]
                    if g2 not in ZH_PHRASE_STOPWORDS:
                        ngrams.append(g2)
                for i in range(sub_len - 2):
                    g3 = sub[i : i + 3]
                    if g3 not in ZH_PHRASE_STOPWORDS:
                        ngrams.append(g3)
        else:
            if seg_len <= 1 or segment in EN_STOPWORDS:
                continue
            if seg_len == 2:
                ngrams.append(segment)
                continue
            if seg_len == 3:
                ngrams.append(segment)
                continue
            # ASCII 3-grams and 4-grams avoid noisy 2-char collisions ("st", "on", "en")
            for i in range(seg_len - 2):
                ngrams.append(segment[i : i + 3])
            for i in range(seg_len - 3):
                ngrams.append(segment[i : i + 4])

    return ngrams


def load_synonym_groups(path: Path | None = None) -> list[list[str]]:
    """Load bilingual concept synonym groups from JSON."""
    target = path or DEFAULT_SYNONYMS_PATH
    if not target.exists():
        return []
    data = json.loads(target.read_text(encoding="utf-8"))
    raw_groups = data.get("groups", []) if isinstance(data, dict) else []
    cleaned: list[list[str]] = []
    for group in raw_groups:
        if not isinstance(group, list):
            continue
        norm_members = [normalize_text(str(item)).strip() for item in group if str(item).strip()]
        if len(norm_members) >= 2:
            cleaned.append(norm_members)
    return cleaned


@lru_cache(maxsize=2048)
def _compile_synonym_pattern(term: str) -> re.Pattern[str]:
    """Compile boundary-safe, CJK/ASCII-spacing-tolerant regex for a normalized synonym term."""
    segments = _SYN_SEGMENT_RE.findall(term)
    if not segments:
        return re.compile(re.escape(term))

    parts: list[str] = []
    for idx, seg in enumerate(segments):
        is_cjk = "\u4e00" <= seg[0] <= "\u9fff"
        if idx > 0:
            prev_is_cjk = "\u4e00" <= segments[idx - 1][0] <= "\u9fff"
            # Between CJK and ASCII (either order), whitespace is purely typographic
            # so "SQL注入"/"SQL 注入", "TLS终止"/"TLS 终止", and "DNS重绑定"/"DNS 重绑定" all match.
            parts.append(r"\s*" if (is_cjk != prev_is_cjk) else r"\s+")
        parts.append(re.escape(seg))

    body = "".join(parts)
    if not ("\u4e00" <= segments[0][0] <= "\u9fff"):
        body = rf"(?<![a-z0-9_]){body}"
    if not ("\u4e00" <= segments[-1][-1] <= "\u9fff"):
        body = rf"{body}(?![a-z0-9_])"
    return re.compile(body)


def _term_matches_query(term: str, norm_query: str) -> bool:
    """Safely check whether a synonym anchor matches the query without false ASCII substrings."""
    if not term or not norm_query:
        return False
    return _compile_synonym_pattern(term).search(norm_query) is not None


def _find_active_synonym_groups(
    norm_query: str,
    synonym_groups: list[list[str]],
) -> list[tuple[list[str], list[str], set[str]]]:
    """Return active (group, dominant_members, all_matched_members) with longest-match span dominance."""
    if not norm_query or not synonym_groups:
        return []

    all_hits: list[tuple[int, str, int, int]] = []
    group_all_matched: dict[int, set[str]] = {}
    for g_idx, group in enumerate(synonym_groups):
        for member in group:
            if not member:
                continue
            pat = _compile_synonym_pattern(member)
            for match in pat.finditer(norm_query):
                all_hits.append((g_idx, member, match.start(), match.end()))
                group_all_matched.setdefault(g_idx, set()).add(member)

    if not all_hits:
        return []

    # Longest-match span dominance prevents shorter anchors contained inside a specific compound
    # (e.g. "zero" inside "zero trust", or "dns" inside "dns 重绑定"/"dns rebinding") from
    # firing unrelated cross-stage synonym groups.
    dominant_by_group: dict[int, list[str]] = {}
    for g_idx, member, start, end in all_hits:
        subsumed = any(
            s2 <= start and end <= e2 and (s2, e2) != (start, end)
            for _, _, s2, e2 in all_hits
        )
        if subsumed:
            continue
        bucket = dominant_by_group.setdefault(g_idx, [])
        if member not in bucket:
            bucket.append(member)

    return [
        (synonym_groups[g_idx], dom_members, group_all_matched[g_idx])
        for g_idx, dom_members in dominant_by_group.items()
    ]


def expand_query_terms(
    query: str,
    synonym_groups: list[list[str]],
    synonym_weight: float = 0.30,
    max_per_group: int = 12,
) -> tuple[dict[str, float], list[str]]:
    """Return weighted query lexical terms (base=1.0, expanded=synonym_weight) and matched bridges."""
    norm_query = normalize_text(query)
    base_tokens = tokenize_lexical(norm_query)

    weighted: dict[str, float] = {}
    for tok in base_tokens:
        # Slight sublinear boost if a term is repeated intentionally, capped gently
        weighted[tok] = min(1.5, weighted.get(tok, 0.0) + (1.0 if tok not in weighted else 0.15))

    expanded_anchors: list[str] = []
    if not norm_query or not synonym_groups:
        return weighted, expanded_anchors

    for group, dominant_members, matched_set in _find_active_synonym_groups(
        norm_query, synonym_groups
    ):
        expanded_anchors.append(dominant_members[0])
        added_siblings = 0
        for sibling in group:
            if sibling in matched_set:
                continue
            sib_toks = tokenize_lexical(sibling)
            if not sib_toks:
                continue
            # Add every token of a sibling atomically so multi-token CJK/English siblings
            # are never sliced mid-phrase (which would otherwise defeat sibling-completeness checks).
            for sib_tok in sib_toks:
                if sib_tok not in weighted:
                    weighted[sib_tok] = synonym_weight
            added_siblings += 1
            if added_siblings >= max_per_group:
                break

    return weighted, expanded_anchors


def get_expanded_sibling_token_sets(
    query: str,
    synonym_groups: list[list[str]],
    queried_terms: set[str],
) -> list[frozenset[str]]:
    """Return full lexical token sets for synonym siblings active in queried_terms."""
    norm_query = normalize_text(query)
    if not norm_query or not synonym_groups or not queried_terms:
        return []

    sibling_sets: list[frozenset[str]] = []
    seen: set[frozenset[str]] = set()
    for group, _dominant_members, matched_set in _find_active_synonym_groups(
        norm_query, synonym_groups
    ):
        for sibling in group:
            if sibling in matched_set:
                continue
            sib_toks = frozenset(tokenize_lexical(sibling))
            if not sib_toks:
                continue
            if sib_toks.issubset(queried_terms) and sib_toks not in seen:
                seen.add(sib_toks)
                sibling_sets.append(sib_toks)
    return sibling_sets


def expand_query_ngrams(
    query: str,
    synonym_groups: list[list[str]],
    synonym_weight: float = 0.35,
    max_per_group: int = 12,
) -> dict[str, float]:
    """Return weighted query char n-grams with complete, L2-balanced sibling synonym bridging."""
    norm_query = normalize_text(query)
    base_ngrams = tokenize_char_ngrams(norm_query)
    counts = Counter(base_ngrams)
    weighted: dict[str, float] = {
        ng: 1.0 + math.log(count) for ng, count in counts.items()
    }
    base_set = set(weighted.keys())

    if not norm_query or not synonym_groups:
        return weighted

    for group, _dominant_members, matched_set in _find_active_synonym_groups(
        norm_query, synonym_groups
    ):
        added_siblings = 0
        for sibling in group:
            if sibling in matched_set:
                continue
            sib_ngs = list(dict.fromkeys(tokenize_char_ngrams(sibling)))
            if not sib_ngs:
                continue
            # Keep every n-gram of the sibling (no prefix mutilation) and normalize per-n-gram
            # weight by 1/sqrt(len) so each sibling contributes equal L2 norm (= synonym_weight).
            per_ng_weight = synonym_weight / math.sqrt(len(sib_ngs))
            for ng in sib_ngs:
                if ng in base_set:
                    continue
                if ng not in weighted or per_ng_weight > weighted[ng]:
                    weighted[ng] = per_ng_weight
            added_siblings += 1
            if added_siblings >= max_per_group:
                break

    return weighted


def get_expanded_sibling_ngram_sets(
    query: str,
    synonym_groups: list[list[str]],
    queried_ngrams: set[str],
) -> list[frozenset[str]]:
    """Return full char n-gram sets for synonym siblings active in queried_ngrams."""
    norm_query = normalize_text(query)
    if not norm_query or not synonym_groups or not queried_ngrams:
        return []

    sibling_sets: list[frozenset[str]] = []
    seen: set[frozenset[str]] = set()
    for group, _dominant_members, matched_set in _find_active_synonym_groups(
        norm_query, synonym_groups
    ):
        for sibling in group:
            if sibling in matched_set:
                continue
            sib_ngs = frozenset(tokenize_char_ngrams(sibling))
            if not sib_ngs:
                continue
            if sib_ngs.issubset(queried_ngrams) and sib_ngs not in seen:
                seen.add(sib_ngs)
                sibling_sets.append(sib_ngs)
    return sibling_sets
