"""
FastAPI routes for the RAG application.
"""
import logging
import os
import tempfile
import uuid
import time
from datetime import datetime
from typing import List, Optional
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from uuid import UUID

from app.api.models import (
    DocumentUploadResponse, DocumentMetadataResponse, SearchRequest, SearchResponse,
    SearchResultResponse, DocumentContextResponse, ErrorResponse, HealthResponse
)
from app.api.dependencies import get_search_engine, get_document_processor, get_vector_store, get_db_session
from app.database.models import Document, DocumentChunk
from app.processing.search_engine import SearchEngine, SearchEngineError
from app.processing.processor import DocumentProcessor
from app.processing.embeddings import get_default_embedding_generator
from app.database.vector_store import VectorStore, VectorStoreError
from app.processing.exceptions import (
    DocumentProcessingError, BaseRAGException, DatabaseConnectionError,
    EmbeddingServiceUnavailableError, ValidationError
)
from app.core.error_handling import (
    create_error_response, database_circuit_breaker, embedding_service_circuit_breaker,
    default_retry_handler, graceful_degradation, TimeoutHandler
)
from app.core.validation import (
    DocumentUploadValidator, SearchRequestValidator, UUIDValidator,
    SearchRequestModel, ContextRequestModel
)
from app.core.audit_logging import audit_logger, PrivacyFilter
from app.core.monitoring import metrics_collector

logger = logging.getLogger(__name__)

# Create API router
router = APIRouter()

# Timeout handlers for different operations
upload_timeout = TimeoutHandler(timeout_seconds=300.0)  # 5 minutes for uploads
search_timeout = TimeoutHandler(timeout_seconds=30.0)   # 30 seconds for searches


@router.post("/documents/upload", response_model=DocumentUploadResponse)
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    processor: DocumentProcessor = Depends(get_document_processor),
    vector_store: VectorStore = Depends(get_vector_store),
    db: AsyncSession = Depends(get_db_session)
) -> DocumentUploadResponse:
    """
    Upload and process a document.
    
    Supports PDF, DOCX, TXT, and MD files up to 50MB.
    """
    correlation_id = getattr(request.state, 'correlation_id', str(uuid.uuid4()))
    
    async with upload_timeout.timeout_context():
        try:
            # Validate file
            file_metadata = await DocumentUploadValidator.validate_file(file)
            
            # Read file content
            file_content = await file.read()
            
            # Create temporary file for processing
            with tempfile.NamedTemporaryFile(delete=False, suffix=file_metadata['file_extension']) as temp_file:
                temp_file.write(file_content)
                temp_file_path = temp_file.name
            
            try:
                # Create document record with retry mechanism
                @database_circuit_breaker
                async def create_document_record():
                    document = Document(
                        filename=file_metadata['filename'],
                        file_type=file_metadata['file_extension'][1:],  # Remove the dot
                        file_size=file_metadata['file_size'],
                        processing_status='processing'
                    )
                    
                    db.add(document)
                    await db.commit()
                    await db.refresh(document)
                    return document
                
                document = await default_retry_handler.retry(create_document_record)
                document_id = str(document.id)
                
                logger.info(
                    f"Created document record {document_id} for file {file_metadata['filename']}",
                    extra={"correlation_id": correlation_id, "document_id": document_id}
                )
                
                # Track upload start
                metrics_collector.increment_counter("document_uploads")
                metrics_collector.set_gauge("active_uploads", metrics_collector.get_gauge("active_uploads") + 1)
                
                start_processing_time = time.time()
                
                # Process document
                try:
                    content, chunks = processor.process_document(
                        temp_file_path, 
                        file_metadata['file_extension'][1:]
                    )
                    
                    # Update document with extracted metadata
                    document.title = content.title
                    document.doc_metadata = content.metadata
                    
                    if chunks:
                        # Generate embeddings with circuit breaker
                        @embedding_service_circuit_breaker
                        async def generate_and_store_embeddings():
                            embedding_generator = await get_default_embedding_generator()
                            
                            # Generate embeddings for all chunks
                            chunk_texts = [chunk.content for chunk in chunks]
                            embeddings = await embedding_generator.generate_embeddings(chunk_texts)
                            
                            # Store chunks with embeddings
                            return await vector_store.store_chunks(document_id, chunks, embeddings)
                        
                        chunk_ids = await default_retry_handler.retry(generate_and_store_embeddings)
                        
                        document.processing_status = 'completed'
                        logger.info(
                            f"Successfully processed document {document_id}: {len(chunks)} chunks, {len(chunk_ids)} stored",
                            extra={"correlation_id": correlation_id, "document_id": document_id, "chunk_count": len(chunks)}
                        )
                    else:
                        document.processing_status = 'completed'
                        logger.warning(
                            f"No chunks created for document {document_id}",
                            extra={"correlation_id": correlation_id, "document_id": document_id}
                        )
                    
                    await db.commit()
                    
                    # Calculate processing time and update metrics
                    processing_time_ms = (time.time() - start_processing_time) * 1000
                    metrics_collector.record_histogram("document_processing_time_ms", processing_time_ms)
                    metrics_collector.increment_counter("documents_processed")
                    
                    # Audit log successful upload
                    user_context = PrivacyFilter.extract_user_context(request)
                    audit_logger.log_document_upload(
                        correlation_id=correlation_id,
                        user_context=user_context,
                        filename=file_metadata['filename'],
                        file_size=file_metadata['file_size'],
                        file_type=file_metadata['file_extension'][1:],
                        document_id=document_id,
                        outcome="success",
                        processing_time_ms=processing_time_ms
                    )
                    
                    return DocumentUploadResponse(
                        document_id=document_id,
                        filename=file_metadata['filename'],
                        file_type=file_metadata['file_extension'][1:],
                        file_size=file_metadata['file_size'],
                        processing_status=document.processing_status,
                        upload_date=document.upload_date,
                        message=f"Document uploaded and processed successfully. Created {len(chunks) if chunks else 0} chunks."
                    )
                    
                except (DocumentProcessingError, EmbeddingServiceUnavailableError) as e:
                    # Update document status to failed
                    document.processing_status = 'failed'
                    document.doc_metadata = {
                        'error': str(e), 
                        'correlation_id': correlation_id,
                        'error_type': type(e).__name__
                    }
                    await db.commit()
                    
                    # Calculate processing time for failed upload
                    processing_time_ms = (time.time() - start_processing_time) * 1000
                    
                    # Audit log failed upload
                    user_context = PrivacyFilter.extract_user_context(request)
                    audit_logger.log_document_upload(
                        correlation_id=correlation_id,
                        user_context=user_context,
                        filename=file_metadata['filename'],
                        file_size=file_metadata['file_size'],
                        file_type=file_metadata['file_extension'][1:],
                        document_id=document_id,
                        outcome="failure",
                        processing_time_ms=processing_time_ms,
                        error_details={"error": str(e), "error_type": type(e).__name__}
                    )
                    
                    logger.error(
                        f"Document processing failed for {document_id}: {e}",
                        extra={"correlation_id": correlation_id, "document_id": document_id}
                    )
                    raise
                
                finally:
                    # Track upload completion
                    metrics_collector.set_gauge("active_uploads", max(0, metrics_collector.get_gauge("active_uploads") - 1))
                
            finally:
                # Clean up temporary file
                try:
                    os.unlink(temp_file_path)
                except OSError:
                    pass
        
        except BaseRAGException:
            raise
        except Exception as e:
            logger.error(
                f"Unexpected error during document upload: {e}",
                extra={"correlation_id": correlation_id}
            )
            # Log the full traceback for debugging
            import traceback
            logger.error(f"Full traceback: {traceback.format_exc()}")
            raise DocumentProcessingError(
                f"Unexpected error during document upload: {str(e)}",
                error_code="UPLOAD_UNEXPECTED_ERROR",
                correlation_id=correlation_id
            )


@router.get("/documents/{document_id}", response_model=DocumentMetadataResponse)
async def get_document_metadata(
    document_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db_session)
) -> DocumentMetadataResponse:
    """Get document metadata by ID."""
    correlation_id = getattr(request.state, 'correlation_id', str(uuid.uuid4()))
    
    try:
        # Validate UUID format
        UUIDValidator.validate_uuid(document_id, "document_id")
        doc_uuid = UUID(document_id)
        
        # Get document with retry mechanism
        @database_circuit_breaker
        async def get_document_with_chunks():
            document = await db.get(Document, doc_uuid)
            if not document:
                raise ValidationError(
                    f"Document {document_id} not found",
                    error_code="DOCUMENT_NOT_FOUND",
                    correlation_id=correlation_id
                )
            
            # Get chunk count
            chunk_count_query = select(func.count(DocumentChunk.id)).where(
                DocumentChunk.document_id == doc_uuid
            )
            result = await db.execute(chunk_count_query)
            chunk_count = result.scalar() or 0
            
            return document, chunk_count
        
        document, chunk_count = await default_retry_handler.retry(get_document_with_chunks)
        
        return DocumentMetadataResponse(
            id=str(document.id),
            filename=document.filename,
            file_type=document.file_type,
            file_size=document.file_size,
            upload_date=document.upload_date,
            title=document.title,
            author=document.author,
            metadata=document.doc_metadata,
            processing_status=document.processing_status,
            chunk_count=chunk_count
        )
        
    except BaseRAGException:
        raise
    except Exception as e:
        logger.error(
            f"Error retrieving document metadata: {e}",
            extra={"correlation_id": correlation_id, "document_id": document_id}
        )
        raise VectorStoreError(
            "Error retrieving document metadata",
            error_code="METADATA_RETRIEVAL_ERROR",
            correlation_id=correlation_id
        )


@router.delete("/documents/{document_id}")
async def delete_document(
    document_id: str,
    request: Request,
    vector_store: VectorStore = Depends(get_vector_store),
    db: AsyncSession = Depends(get_db_session)
):
    """Delete a document and all its associated chunks."""
    correlation_id = getattr(request.state, 'correlation_id', str(uuid.uuid4()))
    
    try:
        # Validate UUID format
        UUIDValidator.validate_uuid(document_id, "document_id")
        doc_uuid = UUID(document_id)
        
        # Check if document exists with retry mechanism
        @database_circuit_breaker
        async def check_and_delete_document():
            document = await db.get(Document, doc_uuid)
            if not document:
                raise ValidationError(
                    f"Document {document_id} not found",
                    error_code="DOCUMENT_NOT_FOUND",
                    correlation_id=correlation_id
                )
            
            # Delete document (chunks will be deleted via cascade)
            return await vector_store.delete_document(document_id)
        
        success = await default_retry_handler.retry(check_and_delete_document)
        
        if success:
            # Audit log successful deletion
            user_context = PrivacyFilter.extract_user_context(request)
            processing_time_ms = (time.time() - time.time()) * 1000  # Minimal time for deletion
            
            audit_logger.log_document_delete(
                correlation_id=correlation_id,
                user_context=user_context,
                document_id=document_id,
                outcome="success",
                processing_time_ms=processing_time_ms
            )
            
            # Update metrics
            metrics_collector.increment_counter("document_deletions")
            
            logger.info(
                f"Document {document_id} and all associated chunks deleted successfully",
                extra={"correlation_id": correlation_id, "document_id": document_id}
            )
            return {"message": f"Document {document_id} and all associated chunks deleted successfully"}
        else:
            # Audit log failed deletion
            user_context = PrivacyFilter.extract_user_context(request)
            processing_time_ms = (time.time() - time.time()) * 1000
            
            audit_logger.log_document_delete(
                correlation_id=correlation_id,
                user_context=user_context,
                document_id=document_id,
                outcome="failure",
                processing_time_ms=processing_time_ms,
                error_details={"error": "Failed to delete document"}
            )
            
            raise VectorStoreError(
                "Failed to delete document",
                error_code="DELETION_FAILED",
                correlation_id=correlation_id
            )
        
    except BaseRAGException:
        raise
    except Exception as e:
        logger.error(
            f"Error deleting document: {e}",
            extra={"correlation_id": correlation_id, "document_id": document_id}
        )
        raise VectorStoreError(
            "Error deleting document",
            error_code="DELETION_ERROR",
            correlation_id=correlation_id
        )


@router.post("/search", response_model=SearchResponse)
async def search_documents(
    search_request: SearchRequestModel,
    request: Request,
    search_engine: SearchEngine = Depends(get_search_engine)
) -> SearchResponse:
    """Perform semantic search across documents."""
    correlation_id = getattr(request.state, 'correlation_id', str(uuid.uuid4()))
    
    async with search_timeout.timeout_context():
        try:
            # Track search start
            metrics_collector.set_gauge("active_searches", metrics_collector.get_gauge("active_searches") + 1)
            start_search_time = time.time()
            
            # Perform search with circuit breaker
            @embedding_service_circuit_breaker
            async def perform_search():
                return await search_engine.search(
                    query=search_request.query,
                    limit=search_request.limit,
                    threshold=search_request.threshold,
                    document_ids=search_request.document_ids
                )
            
            search_results = await default_retry_handler.retry(perform_search)
            
            # Convert to response format
            result_responses = [
                SearchResultResponse(
                    chunk_id=result.chunk_id,
                    document_id=result.document_id,
                    content=result.content,
                    similarity_score=result.similarity_score,
                    document_title=result.document_title,
                    chunk_index=result.chunk_index,
                    metadata=result.metadata
                )
                for result in search_results.results
            ]
            
            # Calculate processing time and update metrics
            processing_time_ms = (time.time() - start_search_time) * 1000
            metrics_collector.record_histogram("search_processing_time_ms", processing_time_ms)
            metrics_collector.increment_counter("search_queries")
            
            # Audit log successful search
            user_context = PrivacyFilter.extract_user_context(request)
            audit_logger.log_search_query(
                correlation_id=correlation_id,
                user_context=user_context,
                query=search_request.query,
                result_count=len(result_responses),
                processing_time_ms=processing_time_ms,
                search_params={
                    "limit": search_request.limit,
                    "threshold": search_request.threshold,
                    "document_ids": search_request.document_ids
                },
                outcome="success"
            )
            
            logger.info(
                f"Search completed: {len(result_responses)} results for query '{search_request.query}'",
                extra={
                    "correlation_id": correlation_id,
                    "query": search_request.query,
                    "result_count": len(result_responses),
                    "processing_time": search_results.processing_time
                }
            )
            
            return SearchResponse(
                results=result_responses,
                total_count=search_results.total_count,
                query=search_results.query,
                processing_time=search_results.processing_time,
                threshold=search_results.threshold
            )
            
        except BaseRAGException as e:
            # Audit log failed search
            processing_time_ms = (time.time() - start_search_time) * 1000
            user_context = PrivacyFilter.extract_user_context(request)
            audit_logger.log_search_query(
                correlation_id=correlation_id,
                user_context=user_context,
                query=search_request.query,
                result_count=0,
                processing_time_ms=processing_time_ms,
                search_params={
                    "limit": search_request.limit,
                    "threshold": search_request.threshold,
                    "document_ids": search_request.document_ids
                },
                outcome="failure",
                error_details={"error": str(e), "error_type": type(e).__name__}
            )
            raise
        except Exception as e:
            # Audit log failed search
            processing_time_ms = (time.time() - start_search_time) * 1000
            user_context = PrivacyFilter.extract_user_context(request)
            audit_logger.log_search_query(
                correlation_id=correlation_id,
                user_context=user_context,
                query=search_request.query,
                result_count=0,
                processing_time_ms=processing_time_ms,
                search_params={
                    "limit": search_request.limit,
                    "threshold": search_request.threshold,
                    "document_ids": search_request.document_ids
                },
                outcome="failure",
                error_details={"error": str(e), "error_type": type(e).__name__}
            )
            
            logger.error(
                f"Error during search: {e}",
                extra={"correlation_id": correlation_id, "query": search_request.query}
            )
            raise SearchEngineError(
                "Error during search operation",
                error_code="SEARCH_ERROR",
                correlation_id=correlation_id
            )
        finally:
            # Track search completion
            metrics_collector.set_gauge("active_searches", max(0, metrics_collector.get_gauge("active_searches") - 1))


@router.get("/search/results/{chunk_id}/context", response_model=DocumentContextResponse)
async def get_search_result_context(
    chunk_id: str,
    request: Request,
    context_request: ContextRequestModel = Depends(),
    search_engine: SearchEngine = Depends(get_search_engine)
) -> DocumentContextResponse:
    """Get expanded context around a search result."""
    correlation_id = getattr(request.state, 'correlation_id', str(uuid.uuid4()))
    
    try:
        # Validate UUID format
        UUIDValidator.validate_uuid(chunk_id, "chunk_id")
        
        # Get context with retry mechanism
        @database_circuit_breaker
        async def get_context():
            return await search_engine.get_document_context(
                chunk_id, 
                context_request.context_size
            )
        
        context = await default_retry_handler.retry(get_context)
        
        return DocumentContextResponse(
            chunk_id=context.chunk_id,
            document_id=context.document_id,
            main_content=context.main_content,
            context_before=context.context_before,
            context_after=context.context_after,
            document_title=context.document_title,
            chunk_index=context.chunk_index
        )
        
    except BaseRAGException:
        raise
    except Exception as e:
        logger.error(
            f"Error retrieving context: {e}",
            extra={"correlation_id": correlation_id, "chunk_id": chunk_id}
        )
        raise SearchEngineError(
            "Error retrieving context",
            error_code="CONTEXT_RETRIEVAL_ERROR",
            correlation_id=correlation_id
        )


@router.get("/health", response_model=HealthResponse)
@graceful_degradation(fallback_value=HealthResponse(
    status="degraded",
    timestamp=datetime.utcnow(),
    version="1.0.0",
    components={"error": "Health check partially failed"}
))
async def health_check(
    request: Request,
    search_engine: SearchEngine = Depends(get_search_engine)
) -> HealthResponse:
    """Comprehensive health check endpoint."""
    correlation_id = getattr(request.state, 'correlation_id', str(uuid.uuid4()))
    
    try:
        # Get health status from search engine
        health_status = await search_engine.health_check()
        
        return HealthResponse(
            status=health_status.get("overall", "unknown"),
            timestamp=datetime.utcnow(),
            version="1.0.0",
            components=health_status
        )
        
    except Exception as e:
        logger.error(
            f"Health check failed: {e}",
            extra={"correlation_id": correlation_id}
        )
        return HealthResponse(
            status="unhealthy",
            timestamp=datetime.utcnow(),
            version="1.0.0",
            components={"error": str(e)}
        )