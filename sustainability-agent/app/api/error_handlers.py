"""Error handlers for FastAPI routes.

This module provides error handling utilities for converting application
exceptions into appropriate HTTP responses with proper status codes and
error details.
"""

from fastapi import Request, status
from fastapi.responses import JSONResponse
from ..utils.exceptions import RateLimitError, ServiceUnavailableError, ValidationError, ProcessingError
from ..utils.circuit_breaker import CircuitBreakerError
from ..utils.logging import get_logger, log_with_context, get_correlation_id
import logging


logger = get_logger(__name__)


def create_error_response(
    status_code: int,
    error_code: str,
    message: str,
    correlation_id: str = None,
    retry_after: int = None
) -> JSONResponse:
    """Create a standardized error response.
    
    Args:
        status_code: HTTP status code
        error_code: Application-specific error code
        message: Error message
        correlation_id: Optional correlation ID for request tracing
        retry_after: Optional retry-after value in seconds (for 429 responses)
    
    Returns:
        JSONResponse with error details
    """
    response_data = {
        "error": {
            "code": error_code,
            "message": message,
            "correlation_id": correlation_id or get_correlation_id()
        }
    }
    
    headers = {}
    if retry_after is not None:
        headers["Retry-After"] = str(retry_after)
    
    return JSONResponse(
        status_code=status_code,
        content=response_data,
        headers=headers
    )


async def rate_limit_error_handler(request: Request, exc: RateLimitError) -> JSONResponse:
    """Handle rate limit errors by returning HTTP 429.
    
    Args:
        request: FastAPI request object
        exc: RateLimitError exception
    
    Returns:
        JSONResponse with 429 status and Retry-After header
    """
    correlation_id = exc.correlation_id or get_correlation_id()
    
    log_with_context(
        logger,
        logging.WARNING,
        "Rate limit exceeded",
        correlation_id=correlation_id,
        error_code=exc.error_code,
        retry_after=exc.retry_after
    )
    
    return create_error_response(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        error_code=exc.error_code,
        message=exc.message,
        correlation_id=correlation_id,
        retry_after=exc.retry_after
    )


async def circuit_breaker_error_handler(request: Request, exc: CircuitBreakerError) -> JSONResponse:
    """Handle circuit breaker errors by returning HTTP 503.
    
    Args:
        request: FastAPI request object
        exc: CircuitBreakerError exception
    
    Returns:
        JSONResponse with 503 status
    """
    correlation_id = get_correlation_id()
    
    log_with_context(
        logger,
        logging.WARNING,
        "Circuit breaker open",
        correlation_id=correlation_id,
        error=str(exc)
    )
    
    return create_error_response(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        error_code="CIRCUIT_BREAKER_OPEN",
        message=str(exc),
        correlation_id=correlation_id,
        retry_after=60  # Suggest retry after 60 seconds
    )


async def service_unavailable_error_handler(request: Request, exc: ServiceUnavailableError) -> JSONResponse:
    """Handle service unavailable errors by returning HTTP 503.
    
    Args:
        request: FastAPI request object
        exc: ServiceUnavailableError exception
    
    Returns:
        JSONResponse with 503 status
    """
    correlation_id = exc.correlation_id or get_correlation_id()
    
    log_with_context(
        logger,
        logging.ERROR,
        "Service unavailable",
        correlation_id=correlation_id,
        error_code=exc.error_code
    )
    
    return create_error_response(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        error_code=exc.error_code,
        message=exc.message,
        correlation_id=correlation_id
    )


async def validation_error_handler(request: Request, exc: ValidationError) -> JSONResponse:
    """Handle validation errors by returning HTTP 400.
    
    Args:
        request: FastAPI request object
        exc: ValidationError exception
    
    Returns:
        JSONResponse with 400 status
    """
    correlation_id = exc.correlation_id or get_correlation_id()
    
    log_with_context(
        logger,
        logging.WARNING,
        "Validation error",
        correlation_id=correlation_id,
        error_code=exc.error_code
    )
    
    return create_error_response(
        status_code=status.HTTP_400_BAD_REQUEST,
        error_code=exc.error_code,
        message=exc.message,
        correlation_id=correlation_id
    )


async def processing_error_handler(request: Request, exc: ProcessingError) -> JSONResponse:
    """Handle processing errors by returning HTTP 500.
    
    Args:
        request: FastAPI request object
        exc: ProcessingError exception
    
    Returns:
        JSONResponse with 500 status
    """
    correlation_id = exc.correlation_id or get_correlation_id()
    
    log_with_context(
        logger,
        logging.ERROR,
        "Processing error",
        correlation_id=correlation_id,
        error_code=exc.error_code
    )
    
    return create_error_response(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        error_code=exc.error_code,
        message=exc.message,
        correlation_id=correlation_id
    )


def register_error_handlers(app):
    """Register all error handlers with the FastAPI application.
    
    This function should be called during application initialization to
    register custom exception handlers for all application-specific exceptions.
    
    Args:
        app: FastAPI application instance
    
    Example:
        from fastapi import FastAPI
        from app.api.error_handlers import register_error_handlers
        
        app = FastAPI()
        register_error_handlers(app)
    """
    app.add_exception_handler(RateLimitError, rate_limit_error_handler)
    app.add_exception_handler(CircuitBreakerError, circuit_breaker_error_handler)
    app.add_exception_handler(ServiceUnavailableError, service_unavailable_error_handler)
    app.add_exception_handler(ValidationError, validation_error_handler)
    app.add_exception_handler(ProcessingError, processing_error_handler)
    
    logger.info("Error handlers registered successfully")
