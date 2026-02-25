"""
Vector storage operations using PostgreSQL with pgvector extension.
"""
import logging
import time
from typing import List, Optional, Dict, Any, Tuple
import numpy as np
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete, func, text
from sqlalchemy.orm import selectinload
from uuid import UUID

from app.database.models import Document, DocumentChunk
from app.database.connection import AsyncSessionLocal
from app.processing.models import DocumentChunk as ProcessingDocumentChunk
from app.processing.search_models import SearchResult, SearchResults, DocumentContext, SearchConfig
from app.processing.exceptions import DocumentProcessingError

logger = logging.getLogger(__name__)


class VectorStoreError(Exception):
    """Base exception for vector store operations."""
    pass


class VectorStore:
    """
    Vector storage operations using PostgreSQL with pgvector extension.
    
    Provides functionality for:
    - Storing document chunks with embeddings
    - Similarity search using cosine distance
    - Batch operations for efficient storage
    - Result ranking and metadata retrieval
    """
    
    def __init__(self, config: Optional[SearchConfig] = None):
        """
        Initialize the vector store.
        
        Args:
            config: Search configuration, uses defaults if None
        """
        self.config = config or SearchConfig()
        logger.info("VectorStore initialized with config: %s", self.config)
    
    async def store_chunks(
        self, 
        document_id: str,
        chunks: List[ProcessingDocumentChunk], 
        embeddings: List[np.ndarray]
    ) -> List[str]:
        """
        Store document chunks with their embeddings.
        
        Args:
            document_id: ID of the parent document
            chunks: List of document chunks to store
            embeddings: List of embedding vectors corresponding to chunks
            
        Returns:
            List of chunk IDs that were stored
            
        Raises:
            VectorStoreError: If storage operation fails
        """
        if len(chunks) != len(embeddings):
            raise VectorStoreError(
                f"Mismatch between chunks ({len(chunks)}) and embeddings ({len(embeddings)})"
            )
        
        if not chunks:
            logger.warning("No chunks to store")
            return []
        
        try:
            async with AsyncSessionLocal() as session:
                chunk_ids = []
                
                # Verify document exists
                document = await session.get(Document, UUID(document_id))
                if not document:
                    raise VectorStoreError(f"Document {document_id} not found")
                
                # Create DocumentChunk instances
                db_chunks = []
                for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
                    # Validate embedding
                    if not isinstance(embedding, np.ndarray):
                        raise VectorStoreError(f"Embedding {i} is not a numpy array")
                    
                    if not np.isfinite(embedding).all():
                        raise VectorStoreError(f"Embedding {i} contains non-finite values")
                    
                    # Convert embedding to list for PostgreSQL
                    embedding_list = embedding.tolist()
                    
                    db_chunk = DocumentChunk(
                        document_id=UUID(document_id),
                        chunk_index=chunk.chunk_index,
                        content=chunk.content,
                        token_count=chunk.token_count,
                        embedding=embedding_list,
                        chunk_metadata=chunk.metadata
                    )
                    db_chunks.append(db_chunk)
                    session.add(db_chunk)
                
                # Commit all chunks in a single transaction
                await session.commit()
                
                # Collect chunk IDs
                for db_chunk in db_chunks:
                    chunk_ids.append(str(db_chunk.id))
                
                logger.info(f"Successfully stored {len(chunk_ids)} chunks for document {document_id}")
                return chunk_ids
                
        except Exception as e:
            logger.error(f"Failed to store chunks: {e}")
            if isinstance(e, VectorStoreError):
                raise
            raise VectorStoreError(f"Storage operation failed: {e}")
    
    async def store_chunks_batch(
        self, 
        document_chunks_embeddings: List[Tuple[str, List[ProcessingDocumentChunk], List[np.ndarray]]]
    ) -> Dict[str, List[str]]:
        """
        Store multiple documents' chunks with embeddings in a batch operation.
        
        Args:
            document_chunks_embeddings: List of tuples (document_id, chunks, embeddings)
            
        Returns:
            Dictionary mapping document_id to list of chunk_ids
            
        Raises:
            VectorStoreError: If batch storage operation fails
        """
        result = {}
        
        try:
            async with AsyncSessionLocal() as session:
                all_db_chunks = []
                
                # Prepare all chunks for batch insert
                for document_id, chunks, embeddings in document_chunks_embeddings:
                    if len(chunks) != len(embeddings):
                        raise VectorStoreError(
                            f"Mismatch for document {document_id}: {len(chunks)} chunks, {len(embeddings)} embeddings"
                        )
                    
                    # Verify document exists
                    document = await session.get(Document, UUID(document_id))
                    if not document:
                        raise VectorStoreError(f"Document {document_id} not found")
                    
                    document_chunk_ids = []
                    
                    for chunk, embedding in zip(chunks, embeddings):
                        # Validate embedding
                        if not isinstance(embedding, np.ndarray):
                            raise VectorStoreError(f"Invalid embedding type for document {document_id}")
                        
                        if not np.isfinite(embedding).all():
                            raise VectorStoreError(f"Non-finite embedding values for document {document_id}")
                        
                        # Convert embedding to list for PostgreSQL
                        embedding_list = embedding.tolist()
                        
                        db_chunk = DocumentChunk(
                            document_id=UUID(document_id),
                            chunk_index=chunk.chunk_index,
                            content=chunk.content,
                            token_count=chunk.token_count,
                            embedding=embedding_list,
                            chunk_metadata=chunk.metadata
                        )
                        all_db_chunks.append(db_chunk)
                        session.add(db_chunk)
                
                # Commit all chunks in a single transaction
                await session.commit()
                
                # Organize chunk IDs by document
                chunk_idx = 0
                for document_id, chunks, _ in document_chunks_embeddings:
                    document_chunk_ids = []
                    for _ in chunks:
                        document_chunk_ids.append(str(all_db_chunks[chunk_idx].id))
                        chunk_idx += 1
                    result[document_id] = document_chunk_ids
                
                total_chunks = sum(len(chunk_ids) for chunk_ids in result.values())
                logger.info(f"Successfully stored {total_chunks} chunks across {len(result)} documents")
                return result
                
        except Exception as e:
            logger.error(f"Failed to store chunks in batch: {e}")
            if isinstance(e, VectorStoreError):
                raise
            raise VectorStoreError(f"Batch storage operation failed: {e}")
    
    async def similarity_search(
        self, 
        query_embedding: np.ndarray, 
        limit: int = None,
        threshold: float = None,
        document_ids: Optional[List[str]] = None
    ) -> List[SearchResult]:
        """
        Perform similarity search using cosine distance.
        
        Args:
            query_embedding: Query embedding vector
            limit: Maximum number of results to return
            threshold: Minimum similarity score threshold
            document_ids: Optional list of document IDs to search within
            
        Returns:
            List of SearchResult objects ordered by similarity score
            
        Raises:
            VectorStoreError: If search operation fails
        """
        if limit is None:
            limit = self.config.default_limit
        if threshold is None:
            threshold = self.config.similarity_threshold
        
        try:
            # Validate query embedding
            if not isinstance(query_embedding, np.ndarray):
                raise VectorStoreError("Query embedding must be a numpy array")
            
            if not np.isfinite(query_embedding).all():
                raise VectorStoreError("Query embedding contains non-finite values")
            
            # Convert to list for PostgreSQL
            query_embedding_list = query_embedding.tolist()
            
            async with AsyncSessionLocal() as session:
                # Build the query
                query = select(
                    DocumentChunk.id,
                    DocumentChunk.document_id,
                    DocumentChunk.content,
                    DocumentChunk.chunk_index,
                    DocumentChunk.chunk_metadata,
                    Document.title,
                    Document.filename,
                    # Calculate cosine similarity using pgvector
                    (1 - func.cosine_distance(DocumentChunk.embedding, query_embedding_list)).label('similarity_score')
                ).join(Document).where(
                    # Filter by similarity threshold
                    (1 - func.cosine_distance(DocumentChunk.embedding, query_embedding_list)) >= threshold
                )
                
                # Filter by document IDs if provided
                if document_ids:
                    document_uuids = [UUID(doc_id) for doc_id in document_ids]
                    query = query.where(DocumentChunk.document_id.in_(document_uuids))
                
                # Order by similarity score descending and limit results
                query = query.order_by(
                    (1 - func.cosine_distance(DocumentChunk.embedding, query_embedding_list)).desc()
                ).limit(limit)
                
                result = await session.execute(query)
                rows = result.fetchall()
                
                # Convert to SearchResult objects
                search_results = []
                for row in rows:
                    search_result = SearchResult(
                        chunk_id=str(row.id),
                        document_id=str(row.document_id),
                        content=row.content,
                        similarity_score=float(row.similarity_score),
                        document_title=row.title or row.filename,
                        chunk_index=row.chunk_index,
                        metadata=row.chunk_metadata or {}
                    )
                    search_results.append(search_result)
                
                logger.info(f"Found {len(search_results)} results above threshold {threshold}")
                return search_results
                
        except Exception as e:
            logger.error(f"Similarity search failed: {e}")
            if isinstance(e, VectorStoreError):
                raise
            raise VectorStoreError(f"Search operation failed: {e}")
    
    async def search_with_metadata(
        self, 
        query_embedding: np.ndarray, 
        query: str,
        limit: int = None,
        threshold: float = None,
        document_ids: Optional[List[str]] = None
    ) -> SearchResults:
        """
        Perform similarity search and return results with metadata.
        
        Args:
            query_embedding: Query embedding vector
            query: Original query string
            limit: Maximum number of results to return
            threshold: Minimum similarity score threshold
            document_ids: Optional list of document IDs to search within
            
        Returns:
            SearchResults object with results and metadata
        """
        start_time = time.time()
        
        try:
            results = await self.similarity_search(
                query_embedding=query_embedding,
                limit=limit,
                threshold=threshold,
                document_ids=document_ids
            )
            
            processing_time = time.time() - start_time
            
            return SearchResults(
                results=results,
                total_count=len(results),
                query=query,
                processing_time=processing_time,
                threshold=threshold or self.config.similarity_threshold
            )
            
        except Exception as e:
            logger.error(f"Search with metadata failed: {e}")
            if isinstance(e, VectorStoreError):
                raise
            raise VectorStoreError(f"Search with metadata failed: {e}")
    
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
            VectorStoreError: If context retrieval fails
        """
        if context_size is None:
            context_size = self.config.max_context_chunks
        
        try:
            async with AsyncSessionLocal() as session:
                # Get the main chunk
                main_chunk = await session.get(DocumentChunk, UUID(chunk_id))
                if not main_chunk:
                    raise VectorStoreError(f"Chunk {chunk_id} not found")
                
                # Get the document
                document = await session.get(Document, main_chunk.document_id)
                if not document:
                    raise VectorStoreError(f"Document {main_chunk.document_id} not found")
                
                # Get surrounding chunks
                context_query = select(DocumentChunk).where(
                    DocumentChunk.document_id == main_chunk.document_id
                ).where(
                    DocumentChunk.chunk_index.between(
                        max(0, main_chunk.chunk_index - context_size),
                        main_chunk.chunk_index + context_size
                    )
                ).order_by(DocumentChunk.chunk_index)
                
                result = await session.execute(context_query)
                context_chunks = result.scalars().all()
                
                # Separate into before, main, and after
                context_before = []
                context_after = []
                
                for chunk in context_chunks:
                    if chunk.chunk_index < main_chunk.chunk_index:
                        context_before.append(chunk.content)
                    elif chunk.chunk_index > main_chunk.chunk_index:
                        context_after.append(chunk.content)
                
                return DocumentContext(
                    chunk_id=chunk_id,
                    document_id=str(main_chunk.document_id),
                    main_content=main_chunk.content,
                    context_before=context_before,
                    context_after=context_after,
                    document_title=document.title or document.filename,
                    chunk_index=main_chunk.chunk_index
                )
                
        except Exception as e:
            logger.error(f"Failed to get document context: {e}")
            if isinstance(e, VectorStoreError):
                raise
            raise VectorStoreError(f"Context retrieval failed: {e}")
    
    async def delete_document(self, document_id: str) -> bool:
        """
        Delete a document and all its associated chunks.
        
        Args:
            document_id: ID of the document to delete
            
        Returns:
            True if deletion was successful, False if document not found
            
        Raises:
            VectorStoreError: If deletion operation fails
        """
        try:
            async with AsyncSessionLocal() as session:
                # Check if document exists
                document = await session.get(Document, UUID(document_id))
                if not document:
                    logger.warning(f"Document {document_id} not found for deletion")
                    return False
                
                # Delete all chunks (will cascade due to foreign key constraint)
                chunks_deleted = await session.execute(
                    delete(DocumentChunk).where(DocumentChunk.document_id == UUID(document_id))
                )
                
                # Delete the document
                await session.delete(document)
                await session.commit()
                
                logger.info(f"Deleted document {document_id} and {chunks_deleted.rowcount} chunks")
                return True
                
        except Exception as e:
            logger.error(f"Failed to delete document {document_id}: {e}")
            raise VectorStoreError(f"Document deletion failed: {e}")
    
    async def delete_chunks(self, chunk_ids: List[str]) -> int:
        """
        Delete specific chunks by their IDs.
        
        Args:
            chunk_ids: List of chunk IDs to delete
            
        Returns:
            Number of chunks actually deleted
            
        Raises:
            VectorStoreError: If deletion operation fails
        """
        if not chunk_ids:
            return 0
        
        try:
            async with AsyncSessionLocal() as session:
                chunk_uuids = [UUID(chunk_id) for chunk_id in chunk_ids]
                
                result = await session.execute(
                    delete(DocumentChunk).where(DocumentChunk.id.in_(chunk_uuids))
                )
                
                await session.commit()
                
                deleted_count = result.rowcount
                logger.info(f"Deleted {deleted_count} chunks")
                return deleted_count
                
        except Exception as e:
            logger.error(f"Failed to delete chunks: {e}")
            raise VectorStoreError(f"Chunk deletion failed: {e}")
    
    async def get_chunk_count(self, document_id: Optional[str] = None) -> int:
        """
        Get the total number of chunks, optionally filtered by document.
        
        Args:
            document_id: Optional document ID to filter by
            
        Returns:
            Number of chunks
        """
        try:
            async with AsyncSessionLocal() as session:
                query = select(func.count(DocumentChunk.id))
                
                if document_id:
                    query = query.where(DocumentChunk.document_id == UUID(document_id))
                
                result = await session.execute(query)
                count = result.scalar()
                
                return count or 0
                
        except Exception as e:
            logger.error(f"Failed to get chunk count: {e}")
            raise VectorStoreError(f"Chunk count query failed: {e}")
    
    async def get_document_chunks(self, document_id: str) -> List[DocumentChunk]:
        """
        Get all chunks for a specific document.
        
        Args:
            document_id: ID of the document
            
        Returns:
            List of DocumentChunk objects
            
        Raises:
            VectorStoreError: If retrieval fails
        """
        try:
            async with AsyncSessionLocal() as session:
                query = select(DocumentChunk).where(
                    DocumentChunk.document_id == UUID(document_id)
                ).order_by(DocumentChunk.chunk_index)
                
                result = await session.execute(query)
                chunks = result.scalars().all()
                
                return list(chunks)
                
        except Exception as e:
            logger.error(f"Failed to get document chunks: {e}")
            raise VectorStoreError(f"Document chunks retrieval failed: {e}")