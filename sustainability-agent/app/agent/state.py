"""
Agent state and supporting models for LangGraph workflow.

This module defines the agent state structure and all supporting data models
used throughout the sustainability report discovery and download workflow.
"""
from typing import TypedDict, List, Optional, Dict, Any
from datetime import date, datetime
from uuid import UUID
from pydantic import BaseModel


class SearchResult(BaseModel):
    """Search result from VertexAI Enterprise Web Search."""
    title: str
    url: str
    snippet: str
    grounding_metadata: Dict[str, Any]


class DocumentMetadata(BaseModel):
    """Metadata for a discovered sustainability document."""
    company_id: UUID
    document_title: str
    document_url: str
    published_date: Optional[date] = None
    page_count: Optional[int] = None
    metadata: Dict[str, Any] = {}


class ValidationResult(BaseModel):
    """Result of URL validation check."""
    is_valid: bool
    content_type: Optional[str] = None
    status_code: Optional[int] = None
    error_message: Optional[str] = None


class DownloadResult(BaseModel):
    """Result of PDF download operation."""
    success: bool
    file_path: Optional[str] = None
    file_size: Optional[int] = None
    error_message: Optional[str] = None


class ErrorInfo(BaseModel):
    """Error information for tracking failures."""
    company_id: Optional[UUID] = None
    company_name: Optional[str] = None
    error_type: str
    error_message: str
    timestamp: datetime


class ProcessingSummary(BaseModel):
    """Summary of batch processing results."""
    total_companies: int = 0
    successful_downloads: int = 0
    skipped_duplicates: int = 0
    failed_validations: int = 0
    failed_downloads: int = 0
    errors: List[ErrorInfo] = []


class CompanyInfo(BaseModel):
    """Company information for agent processing."""
    id: UUID
    company_name: str
    isin: str


class AgentState(TypedDict):
    """
    Shared state for LangGraph agent workflow.
    
    This state is passed between all agent nodes and maintains
    the current processing context and results.
    """
    companies: List[CompanyInfo]
    current_company_index: int
    current_company: Optional[CompanyInfo]
    search_query: Optional[str]
    search_results: List[SearchResult]
    selected_document: Optional[DocumentMetadata]
    is_duplicate: bool
    validation_result: Optional[ValidationResult]
    download_result: Optional[DownloadResult]
    processing_summary: ProcessingSummary
    errors: List[ErrorInfo]
