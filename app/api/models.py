"""
Pydantic models for API request/response serialization.
"""
from pydantic import BaseModel, Field, validator
from typing import List, Optional, Dict, Any
from datetime import datetime
from uuid import UUID


class DocumentUploadResponse(BaseModel):
    """Response model for document upload."""
    document_id: str
    filename: str
    file_type: str
    file_size: int
    processing_status: str
    upload_date: datetime
    message: str


class DocumentMetadataResponse(BaseModel):
    """Response model for document metadata."""
    id: str
    filename: str
    file_type: str
    file_size: int
    upload_date: datetime
    title: Optional[str] = None
    author: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    processing_status: str
    chunk_count: Optional[int] = None


class SearchRequest(BaseModel):
    """Request model for search queries."""
    query: str = Field(..., min_length=1, max_length=1000, description="Search query text")
    limit: Optional[int] = Field(10, ge=1, le=100, description="Maximum number of results")
    threshold: Optional[float] = Field(0.7, ge=0.0, le=1.0, description="Minimum similarity threshold")
    document_ids: Optional[List[str]] = Field(None, description="Optional list of document IDs to search within")
    
    @validator('query')
    def validate_query(cls, v):
        if not v.strip():
            raise ValueError('Query cannot be empty or whitespace only')
        return v.strip()


class SearchResultResponse(BaseModel):
    """Response model for individual search results."""
    chunk_id: str
    document_id: str
    content: str
    similarity_score: float = Field(..., ge=0.0, le=1.0)
    document_title: str
    chunk_index: int
    metadata: Dict[str, Any] = {}


class SearchResponse(BaseModel):
    """Response model for search results."""
    results: List[SearchResultResponse]
    total_count: int
    query: str
    processing_time: float
    threshold: float
    page: Optional[int] = None
    page_size: Optional[int] = None


class DocumentContextResponse(BaseModel):
    """Response model for document context."""
    chunk_id: str
    document_id: str
    main_content: str
    context_before: List[str] = []
    context_after: List[str] = []
    document_title: str
    chunk_index: int


class ErrorResponse(BaseModel):
    """Standard error response model."""
    error: str
    message: str
    details: Optional[Dict[str, Any]] = None
    correlation_id: Optional[str] = None


class HealthResponse(BaseModel):
    """Health check response model."""
    status: str
    timestamp: datetime
    version: str
    components: Dict[str, Any] = {}