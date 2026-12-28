"""Configuration defaults and stopwords for the local offline RAG engine."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
REPO_ROOT = PACKAGE_DIR.parent
DEFAULT_KNOWLEDGE_DIR = REPO_ROOT / "knowledge"
DEFAULT_DB_PATH = REPO_ROOT / ".rag_index" / "index.db"
DEFAULT_SYNONYMS_PATH = PACKAGE_DIR / "synonyms.json"

SCHEMA_VERSION = "5"

EN_STOPWORDS: frozenset[str] = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "been",
        "being",
        "by",
        "can",
        "do",
        "does",
        "did",
        "for",
        "from",
        "has",
        "have",
        "had",
        "how",
        "if",
        "in",
        "into",
        "is",
        "it",
        "its",
        "of",
        "on",
        "or",
        "so",
        "that",
        "the",
        "their",
        "them",
        "then",
        "there",
        "these",
        "they",
        "this",
        "to",
        "was",
        "we",
        "were",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "will",
        "with",
        "you",
        "your",
    }
)

ZH_CHAR_STOPWORDS: frozenset[str] = frozenset(
    {
        "的",
        "了",
        "是",
        "在",
        "和",
        "与",
        "及",
        "或",
        "而",
        "但",
        "却",
        "就",
        "都",
        "也",
        "还",
        "很",
        "太",
        "更",
        "最",
        "被",
        "把",
        "让",
        "给",
        "从",
        "向",
        "对",
        "以",
        "之",
        "这",
        "那",
        "个",
        "些",
        "中",
        "上",
        "下",
        "里",
        "吗",
        "呢",
        "吧",
        "啊",
        "呀",
        "哦",
        "我",
        "你",
        "他",
        "她",
        "它",
        "们",
        "着",
        "过",
        "要",
        "会",
        "能",
        "可",
        "去",
        "来",
    }
)

ZH_PHRASE_STOPWORDS: frozenset[str] = frozenset(
    {
        "什么",
        "为什么",
        "为何",
        "怎么",
        "怎样",
        "如何",
        "可以",
        "能够",
        "就是",
        "不是",
        "一个",
        "一种",
        "这个",
        "那个",
        "这些",
        "那些",
        "以及",
        "或者",
        "但是",
        "因为",
        "所以",
        "如果",
        "虽然",
        "然而",
        "而且",
        "并且",
        "还是",
        "比如",
        "例如",
        "其实",
        "一般",
        "通常",
        "主要",
        "通过",
        "进行",
        "使用",
        "我们",
        "他们",
        "自己",
        "一下",
        "哪些",
        "怎么回事",
        "到底",
        "请问",
        "是什么",
        "有什么",
        "是不是",
        "能不能",
        "有没有",
        "总是",
        "那么",
        "这么",
        "容易",
    }
)

# Multi-character interrogative/filler phrases stripped before CJK n-gram sliding
# so cross-boundary garbage tokens (e.g. "为什", "么训", "什么训") are never emitted.
ZH_SPLIT_PHRASES: tuple[str, ...] = tuple(
    sorted(
        {
            "怎么回事",
            "为什么",
            "是什么",
            "有什么",
            "是不是",
            "能不能",
            "有没有",
            "什么",
            "为何",
            "怎么",
            "怎样",
            "如何",
            "请问",
            "到底",
            "哪些",
            "总是",
            "那么",
            "这么",
            "可以",
            "能够",
            "就是",
            "不是",
            "一个",
            "一种",
            "这个",
            "那个",
            "这些",
            "那些",
            "以及",
            "或者",
            "但是",
            "因为",
            "所以",
            "如果",
            "虽然",
            "然而",
            "而且",
            "并且",
            "还是",
            "比如",
            "例如",
            "其实",
            "一般",
            "通常",
            "我们",
            "他们",
            "自己",
            "一下",
        },
        key=len,
        reverse=True,
    )
)

# Purely grammatical particles that practically never appear inside technical Chinese nouns.
# Deliberately excludes chars like 和/中/上/下/在/过/可/能/会 (used in 求和/上下文/潜在/过度/可验证).
ZH_SPLIT_CHARS: frozenset[str] = frozenset(
    {
        "的",
        "了",
        "吗",
        "呢",
        "吧",
        "啊",
        "呀",
        "哦",
        "很",
        "太",
        "却",
        "把",
        "被",
        "让",
        "给",
        "都",
        "也",
        "就",
        "着",
        "我",
        "你",
        "他",
        "她",
        "它",
        "们",
        "这",
        "那",
        "个",
        "些",
    }
)


@dataclass(frozen=True)
class RAGConfig:
    """Tunable parameters for chunking, indexing, and hybrid RRF retrieval."""

    knowledge_dir: Path = DEFAULT_KNOWLEDGE_DIR
    db_path: Path = DEFAULT_DB_PATH
    synonyms_path: Path = DEFAULT_SYNONYMS_PATH

    # Chunking parameters
    max_chunk_chars: int = 1400
    chunk_overlap_chars: int = 180
    min_chunk_chars: int = 40

    # BM25+ parameters
    bm25_k1: float = 1.3
    bm25_b: float = 0.72
    bm25_delta: float = 0.5

    # Field boost weights applied during lexical indexing
    title_weight: float = 2.0
    heading_weight: float = 2.6
    tag_weight: float = 3.2
    summary_weight: float = 1.3
    content_weight: float = 1.0

    # RRF fusion & optional reranking parameters
    rrf_k: int = 60
    bm25_rrf_weight: float = 1.0
    cosine_rrf_weight: float = 0.75
    dense_rrf_weight: float = 1.15
    rerank_rrf_weight: float = 1.4
    rerank_top_n: int = 20
    section_expand_max_chars: int = 6000
    min_cosine_score: float = 0.06
    min_cosine_only_score: float = 0.14
    min_dense_score: float = 0.25
    min_dense_only_score: float = 0.42
    phrase_heading_bonus: float = 0.0055
    phrase_content_bonus: float = 0.0025

    # Bilingual synonym expansion
    synonym_weight: float = 0.35
    max_synonyms_per_group: int = 12
