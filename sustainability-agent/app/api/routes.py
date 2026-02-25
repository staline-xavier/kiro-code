"""
FastAPI routes for the sustainability agent.

This module provides the API endpoint to trigger the LangGraph workflow
for processing all companies and discovering sustainability reports.
"""
import logging
import uuid
import asyncio
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from ..agent.workflow import run_workflow
from ..agent.state import ProcessingSummary, ErrorInfo
from ..utils.exceptions import RateLimitError, ProcessingError
from ..utils.logging import get_logger, log_with_context, get_correlation_id


logger = get_logger(__name__)

# Create API router
router = APIRouter(prefix="/api/v1/sustainability", tags=["sustainability"])

# Global flag to track if a processing job is running
_processing_lock = asyncio.Lock()
_is_processing = False


class ProcessingSummaryResponse(BaseModel):
    """Response model for processing summary.
    
    This model represents the results of processing all companies,
    including counts of successful downloads, duplicates, and failures.
    """
    total_companies: int
    successful_downloads: int
    skipped_duplicates: int
    failed_validations: int
    failed_downloads: int
    correlation_id: str
    timestamp: datetime
    errors: list[dict] = []


@router.post("/process", response_model=ProcessingSummaryResponse, status_code=status.HTTP_200_OK)
async def process_sustainability_reports(request: Request) -> ProcessingSummaryResponse:
    """
    Process all companies to discover and download sustainability reports.
    
    This endpoint triggers the LangGraph workflow to:
    1. Load all companies from the database
    2. For each company:
       - Generate optimized search query
       - Execute VertexAI search
       - Select most recent report
       - Extract metadata
       - Check for duplicates
       - Validate URL
       - Download PDF
       - Update database with results
    3. Return processing summary with counts and correlation IDs
    
    The endpoint implements rate limiting to ensure only one processing job
    runs at a time. If a job is already running, it returns HTTP 409.
    
    Returns:
        ProcessingSummaryResponse: Summary of processing results including:
            - total_companies: Total number of companies processed
            - successful_downloads: Number of successful PDF downloads
            - skipped_duplicates: Number of documents skipped due to duplicates
            - failed_validations: Number of URLs that failed validation
            - failed_downloads: Number of downloads that failed
            - correlation_id: Unique ID for request tracing
            - timestamp: Processing completion timestamp
            - errors: List of error details for failed operations
    
    Raises:
        RateLimitError: If a processing job is already running (HTTP 409)
        ProcessingError: If workflow execution fails (HTTP 500)
    
    Requirements: 13.1, 13.2, 13.3, 13.4, 13.5, 13.6
    """
    global _is_processing
    
    # Generate correlation ID for request tracing
    correlation_id = get_correlation_id()
    
    log_with_context(
        logger,
        logging.INFO,
        "Received request to process sustainability reports",
        correlation_id=correlation_id
    )
    
    # Check if a processing job is already running (rate limiting)
    if _processing_lock.locked():
        log_with_context(
            logger,
            logging.WARNING,
            "Processing job already running - rejecting request",
            correlation_id=correlation_id
        )
        raise RateLimitError(
            message="A processing job is already running. Please wait for it to complete.",
            error_code="PROCESSING_JOB_RUNNING",
            correlation_id=correlation_id,
            retry_after=60  # Suggest retry after 60 seconds
        )
    
    # Acquire lock to prevent concurrent processing
    async with _processing_lock:
        _is_processing = True
        
        try:
            log_with_context(
                logger,
                logging.INFO,
                "Starting workflow execution",
                correlation_id=correlation_id
            )
            
            # Execute the LangGraph workflow
            final_state = await run_workflow()
            
            # Extract processing summary from final state
            summary: ProcessingSummary = final_state.get("processing_summary")
            
            if summary is None:
                # This should not happen, but handle gracefully
                log_with_context(
                    logger,
                    logging.ERROR,
                    "Workflow completed but processing_summary is None",
                    correlation_id=correlation_id
                )
                raise ProcessingError(
                    message="Workflow execution completed but no summary was generated",
                    error_code="MISSING_PROCESSING_SUMMARY",
                    correlation_id=correlation_id
                )
            
            # Convert errors to dict format for JSON serialization
            error_dicts = []
            for error in summary.errors:
                error_dict = {
                    "company_id": str(error.company_id) if error.company_id else None,
                    "company_name": error.company_name,
                    "error_type": error.error_type,
                    "error_message": error.error_message,
                    "timestamp": error.timestamp.isoformat()
                }
                error_dicts.append(error_dict)
            
            log_with_context(
                logger,
                logging.INFO,
                "Workflow execution completed successfully",
                correlation_id=correlation_id,
                total_companies=summary.total_companies,
                successful_downloads=summary.successful_downloads,
                skipped_duplicates=summary.skipped_duplicates,
                failed_validations=summary.failed_validations,
                failed_downloads=summary.failed_downloads
            )
            
            # Return processing summary response
            return ProcessingSummaryResponse(
                total_companies=summary.total_companies,
                successful_downloads=summary.successful_downloads,
                skipped_duplicates=summary.skipped_duplicates,
                failed_validations=summary.failed_validations,
                failed_downloads=summary.failed_downloads,
                correlation_id=correlation_id,
                timestamp=datetime.utcnow(),
                errors=error_dicts
            )
            
        except Exception as e:
            log_with_context(
                logger,
                logging.ERROR,
                f"Workflow execution failed: {str(e)}",
                correlation_id=correlation_id,
                error_type=type(e).__name__
            )
            
            # Re-raise if it's already a known exception type
            if isinstance(e, (RateLimitError, ProcessingError)):
                raise
            
            # Wrap unknown exceptions as ProcessingError
            raise ProcessingError(
                message=f"Workflow execution failed: {str(e)}",
                error_code="WORKFLOW_EXECUTION_ERROR",
                correlation_id=correlation_id
            )
        
        finally:
            _is_processing = False
            log_with_context(
                logger,
                logging.INFO,
                "Processing lock released",
                correlation_id=correlation_id
            )
