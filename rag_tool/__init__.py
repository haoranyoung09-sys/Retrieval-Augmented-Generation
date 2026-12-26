"""Personal Knowledge RAG — zero-dependency local offline hybrid retrieval engine."""

__version__ = "1.0.0"

from .config import RAGConfig
from .retriever import HybridRetriever, SearchResult
from .storage import IndexStats, SQLiteIndexStore

__all__ = [
    "__version__",
    "RAGConfig",
    "HybridRetriever",
    "SearchResult",
    "IndexStats",
    "SQLiteIndexStore",
]
