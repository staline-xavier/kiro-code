"""External service integrations (VertexAI, URL validation, downloads)."""

from .vertexai_search import VertexAISearchService, SearchResult

__all__ = ["VertexAISearchService", "SearchResult"]
