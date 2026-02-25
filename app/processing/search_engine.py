"""
Search engine that orchestrates the complete search pipeline.
"""
import asyncio
import logging
import time
from typing import List, Optional, Dict, Any, TYPE_CHECKING
import numpy as np
from cachetools import TTLCache

# Use TYPE_CHECKING to avoid circular imports and dependency issues
if TYPE_CHECKING:
    from app.processing.embeddings import BaseEmbeddingGenerator

from app.database.vector_store import VectorStore, VectorStoreError
from app.processing.search_models import SearchResults, SearchResult, DocumentContext, SearchConfig
from app.processing.exceptions import DocumentProcessingError

logger = logging.getLogger(__name__)


class SearchEngineError(Exception):
    """Base exception for search engine operations."""
    pass


class SearchEngine:
    """
    Search engine that orchestrates the complete search pipeline.
    
    Provides functionality for:
    - Query embedding generation
    - Semantic similarity search
    - Result ranking and filtering
    - Context retrieval for expanded document chunks
    - Search result caching for performance optimization
    """
    
    def __init__(
        self, 
        embedding_generator: Optional["BaseEmbeddingGenerator"] = None,
        vector_store: Optional[VectorStore] = None,
        config: Optional[SearchConfig] = None
    ):
        """
        Initialize the search engine.
        
        Args:
            embedding_generator: Embedding generator for query embeddings
            vector_store: Vector store for similarity search
            config: Search configuration, uses defaults if None
        """
        self.config = config or SearchConfig()
        self.vector_store = vector_store or VectorStore(self.config)
        self.embedding_generator = embedding_generator  # Will be initialized lazily
        
        # Initialize cache if enabled
        self.cache = None
        if self.config.enable_caching:
            self.cache = TTLCache(
                maxsize=1000,  # Cache up to 1000 search results
                ttl=self.config.cache_ttl_seconds
            )
        
        logger.info("SearchEngine initialized with config: %s", self.config)
    
    async def _get_embedding_generator(self) -> "BaseEmbeddingGenerator":
        """Get or initialize the embedding generator."""
        if self.embedding_generator is None:
            logger.info("Initializing default embedding generator")
            # Import here to avoid circular imports and dependency issues at module level
            from app.processing.embeddings import get_default_embedding_generator
            self.embedding_generator = await get_default_embedding_generator()
        return self.embedding_generator
    
    def _get_cache_key(self, query: str, limit: int, threshold: float, document_ids: Optional[List[str]]) -> str:
        """Generate cache key for search query."""
        doc_ids_str = ",".join(sorted(document_ids)) if document_ids else "all"
        return f"search:{hash(query)}:{limit}:{threshold}:{doc_ids_str}"
    
    async def search(
        self, 
        query: str, 
        limit: int = None,
        threshold: float = None,
        document_ids: Optional[List[str]] = None
    ) -> SearchResults:
        """
        Perform semantic search with query processing.
        
        Args:
            query: Natural language search query
            limit: Maximum number of results to return
            threshold: Minimum similarity score threshold
            document_ids: Optional list of document IDs to search within
            
        Returns:
            SearchResults object with ranked results and metadata
            
        Raises:
            SearchEngineError: If search operation fails
        """
        if not query or not query.strip():
            raise SearchEngineError("Search query cannot be empty")
        
        query = query.strip()
        
        # Use defaults from config if not provided
        if limit is None:
            limit = self.config.default_limit
        if threshold is None:
            threshold = self.config.similarity_threshold
        
        # Check cache if enabled
        cache_key = None
        if self.cache is not None:
            cache_key = self._get_cache_key(query, limit, threshold, document_ids)
            cached_result = self.cache.get(cache_key)
            if cached_result is not None:
                logger.info(f"Returning cached search result for query: {query[:50]}...")
                return cached_result
        
        start_time = time.time()
        
        try:
            # Generate query embedding
            logger.info(f"Generating embedding for query: {query[:100]}...")
            embedding_generator = await self._get_embedding_generator()
            query_embedding = await embedding_generator.generate_query_embedding(query)
            
            # Perform similarity search
            logger.info(f"Performing similarity search with threshold {threshold}, limit {limit}")
            search_results = await self.vector_store.search_with_metadata(
                query_embedding=query_embedding,
                query=query,
                limit=limit,
                threshold=threshold,
                document_ids=document_ids
            )
            
            # Cache the result if caching is enabled
            if self.cache is not None and cache_key is not None:
                self.cache[cache_key] = search_results
                logger.debug(f"Cached search result for query: {query[:50]}...")
            
            logger.info(f"Search completed in {search_results.processing_time:.3f}s, found {len(search_results.results)} results")
            return search_results
            
        except VectorStoreError as e:
            logger.error(f"Vector store error during search: {e}")
            raise SearchEngineError(f"Search failed: {e}")
        except Exception as e:
            logger.error(f"Unexpected error during search: {e}")
            raise SearchEngineError(f"Search operation failed: {e}")
    
    async def get_document_context(
        self, 
        chunk_id: str, 
        context_size: int = None
    ) -> DocumentContext:
        """
        Get expanded context around a specific chunk.
        
        Args:
            chunk_id: ID of the chunk to get context for
            context_size: Number of chunks before and after to include
            
        Returns:
            DocumentContext object with expanded context
            
        Raises:
            SearchEngineError: If context retrieval fails
        """
        if not chunk_id or not chunk_id.strip():
            raise SearchEngineError("Chunk ID cannot be empty")
        
        if context_size is None:
            context_size = self.config.max_context_chunks
        
        try:
            logger.info(f"Retrieving context for chunk {chunk_id} with context size {context_size}")
            context = await self.vector_store.get_document_context(chunk_id, context_size)
            
            logger.info(f"Retrieved context: {len(context.context_before)} before, {len(context.context_after)} after")
            return context
            
        except VectorStoreError as e:
            logger.error(f"Vector store error during context retrieval: {e}")
            raise SearchEngineError(f"Context retrieval failed: {e}")
        except Exception as e:
            logger.error(f"Unexpected error during context retrieval: {e}")
            raise SearchEngineError(f"Context retrieval operation failed: {e}")
    
    async def search_similar_chunks(
        self, 
        chunk_id: str, 
        limit: int = None,
        threshold: float = None,
        exclude_same_document: bool = True
    ) -> SearchResults:
        """
        Find chunks similar to a given chunk.
        
        Args:
            chunk_id: ID of the reference chunk
            limit: Maximum number of results to return
            threshold: Minimum similarity score threshold
            exclude_same_document: Whether to exclude chunks from the same document
            
        Returns:
            SearchResults object with similar chunks
            
        Raises:
            SearchEngineError: If similarity search fails
        """
        if not chunk_id or not chunk_id.strip():
            raise SearchEngineError("Chunk ID cannot be empty")
        
        try:
            # Get the reference chunk to extract its embedding
            from app.database.connection import AsyncSessionLocal
            async with AsyncSessionLocal() as session:
                from app.database.models import DocumentChunk
                from uuid import UUID
                
                chunk = await session.get(DocumentChunk, UUID(chunk_id))
                if not chunk:
                    raise SearchEngineError(f"Chunk {chunk_id} not found")
                
                # Convert embedding back to numpy array
                chunk_embedding = np.array(chunk.embedding, dtype=np.float32)
                
                # Determine document IDs to exclude if needed
                document_ids_to_exclude = None
                if exclude_same_document:
                    document_ids_to_exclude = [str(chunk.document_id)]
                
                # Perform similarity search
                results = await self.vector_store.similarity_search(
                    query_embedding=chunk_embedding,
                    limit=limit or self.config.default_limit,
                    threshold=threshold or self.config.similarity_threshold
                )
                
                # Filter out chunks from the same document if requested
                if exclude_same_document:
                    results = [r for r in results if r.document_id != str(chunk.document_id)]
                
                # Filter out the original chunk itself
                results = [r for r in results if r.chunk_id != chunk_id]
                
                # Create SearchResults object
                search_results = SearchResults(
                    results=results,
                    total_count=len(results),
                    query=f"Similar to chunk {chunk_id}",
                    processing_time=0.0,  # Not tracking time for this operation
                    threshold=threshold or self.config.similarity_threshold
                )
                
                logger.info(f"Found {len(results)} similar chunks to {chunk_id}")
                return search_results
                
        except Exception as e:
            logger.error(f"Error finding similar chunks: {e}")
            raise SearchEngineError(f"Similar chunks search failed: {e}")
    
    async def clear_cache(self) -> None:
        """Clear the search result cache."""
        if self.cache is not None:
            self.cache.clear()
            logger.info("Search cache cleared")
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        if self.cache is None:
            return {"caching_enabled": False}
        
        return {
            "caching_enabled": True,
            "cache_size": len(self.cache),
            "cache_maxsize": self.cache.maxsize,
            "cache_ttl": self.cache.ttl,
            "cache_hits": getattr(self.cache, 'hits', 0),
            "cache_misses": getattr(self.cache, 'misses', 0)
        }
    
    async def health_check(self) -> Dict[str, Any]:
        """Perform health check on search engine components."""
        health_status = {
            "search_engine": "healthy",
            "embedding_generator": "unknown",
            "vector_store": "unknown",
            "cache": "disabled" if self.cache is None else "enabled"
        }
        
        try:
            # Test embedding generator
            embedding_generator = await self._get_embedding_generator()
            test_embedding = await embedding_generator.generate_query_embedding("test")
            if isinstance(test_embedding, np.ndarray) and test_embedding.size > 0:
                health_status["embedding_generator"] = "healthy"
            else:
                health_status["embedding_generator"] = "unhealthy"
        except Exception as e:
            logger.error(f"Embedding generator health check failed: {e}")
            health_status["embedding_generator"] = "unhealthy"
        
        try:
            # Test vector store by getting chunk count
            chunk_count = await self.vector_store.get_chunk_count()
            health_status["vector_store"] = "healthy"
            health_status["total_chunks"] = chunk_count
        except Exception as e:
            logger.error(f"Vector store health check failed: {e}")
            health_status["vector_store"] = "unhealthy"
        
        # Overall health
        if all(status == "healthy" for key, status in health_status.items() 
               if key not in ["cache", "total_chunks"]):
            health_status["overall"] = "healthy"
        else:
            health_status["overall"] = "unhealthy"
        
        return health_status


# Convenience function for creating default search engine
async def get_default_search_engine() -> SearchEngine:
    """Get the default search engine with default configuration."""
    return SearchEngine()