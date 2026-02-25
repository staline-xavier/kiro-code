"""
FastAPI dependencies for the RAG application.
"""
import logging
from typing import Optional
from fastapi import Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_db, AsyncSessionLocal
from app.processing.search_engine import SearchEngine, get_default_search_engine
from app.processing.processor import DocumentProcessor
from app.processing.embeddings import get_default_embedding_generator
from app.database.vector_store import VectorStore

logger = logging.getLogger(__name__)


# Global instances (will be initialized on startup)
_search_engine: Optional[SearchEngine] = None
_document_processor: Optional[DocumentProcessor] = None
_vector_store: Optional[VectorStore] = None


async def get_search_engine() -> SearchEngine:
    """Dependency to get the search engine instance."""
    global _search_engine
    if _search_engine is None:
        logger.info("Initializing search engine")
        _search_engine = await get_default_search_engine()
    return _search_engine


async def get_document_processor() -> DocumentProcessor:
    """Dependency to get the document processor instance."""
    global _document_processor
    if _document_processor is None:
        logger.info("Initializing document processor")
        _document_processor = DocumentProcessor()
    return _document_processor


async def get_vector_store() -> VectorStore:
    """Dependency to get the vector store instance."""
    global _vector_store
    if _vector_store is None:
        logger.info("Initializing vector store")
        _vector_store = VectorStore()
    return _vector_store


async def get_db_session():
    """Dependency to get database session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


async def initialize_dependencies():
    """Initialize all dependencies on application startup."""
    global _search_engine, _document_processor, _vector_store
    
    try:
        logger.info("Initializing application dependencies...")
        
        # Initialize document processor
        _document_processor = DocumentProcessor()
        logger.info("Document processor initialized")
        
        # Initialize vector store
        _vector_store = VectorStore()
        logger.info("Vector store initialized")
        
        # Initialize search engine
        _search_engine = await get_default_search_engine()
        logger.info("Search engine initialized")
        
        logger.info("All dependencies initialized successfully")
        
    except Exception as e:
        logger.error(f"Failed to initialize dependencies: {e}")
        raise


async def cleanup_dependencies():
    """Cleanup dependencies on application shutdown."""
    global _search_engine, _document_processor, _vector_store
    
    logger.info("Cleaning up application dependencies...")
    
    # Clear search cache if enabled
    if _search_engine:
        await _search_engine.clear_cache()
    
    # Reset global instances
    _search_engine = None
    _document_processor = None
    _vector_store = None
    
    logger.info("Dependencies cleanup completed")