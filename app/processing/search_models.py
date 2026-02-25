"""
Search-related data models for the RAG application.
"""
from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional
from datetime import datetime


def get_default_search_limit():
    """Get default search limit from settings."""
    from app.core.config import settings
    return settings.default_search_limit


def get_default_similarity_threshold():
    """Get default similarity threshold from settings."""
    from app.core.config import settings
    return settings.default_similarity_threshold


def get_default_max_context_chunks():
    """Get default max context chunks from settings."""
    from app.core.config import settings
    return settings.max_context_chunks


def get_default_enable_caching():
    """Get default enable caching from settings."""
    from app.core.config import settings
    return settings.enable_search_caching


def get_default_cache_ttl():
    """Get default cache TTL from settings."""
    from app.core.config import settings
    return settings.search_cache_ttl_seconds


@dataclass
class SearchResult:
    """Individual search result with metadata."""
    chunk_id: str
    document_id: str
    content: str
    similarity_score: float
    document_title: str
    chunk_index: int
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


@dataclass
class SearchResults:
    """Collection of search results with query metadata."""
    results: List[SearchResult]
    total_count: int
    query: str
    processing_time: float
    threshold: float = field(default_factory=get_default_similarity_threshold)
    
    def __post_init__(self):
        # Ensure results are sorted by similarity score descending
        self.results.sort(key=lambda x: x.similarity_score, reverse=True)


@dataclass
class DocumentContext:
    """Extended context around a search result."""
    chunk_id: str
    document_id: str
    main_content: str
    context_before: List[str] = None
    context_after: List[str] = None
    document_title: str = ""
    chunk_index: int = 0
    
    def __post_init__(self):
        if self.context_before is None:
            self.context_before = []
        if self.context_after is None:
            self.context_after = []


@dataclass
class SearchConfig:
    """Configuration for search operations."""
    default_limit: int = field(default_factory=get_default_search_limit)
    similarity_threshold: float = field(default_factory=get_default_similarity_threshold)
    max_context_chunks: int = field(default_factory=get_default_max_context_chunks)
    enable_caching: bool = field(default_factory=get_default_enable_caching)
    cache_ttl_seconds: int = field(default_factory=get_default_cache_ttl)