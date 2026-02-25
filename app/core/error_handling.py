"""
Comprehensive error handling utilities and middleware for the RAG application.
"""
import logging
import traceback
import uuid
from typing import Dict, Any, Optional, Union
from datetime import datetime
from contextlib import asynccontextmanager
import asyncio
import time

from fastapi import Request, HTTPException, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from sqlalchemy.exc import SQLAlchemyError, IntegrityError, OperationalError
import psycopg2

from app.processing.exceptions import (
    BaseRAGException, DocumentProcessingError, EmbeddingGenerationError,
    ValidationError, DatabaseConnectionError, EmbeddingServiceUnavailableError,
    VectorStoreError, SearchEngineError, APIError, SystemError,
    DatabaseTimeoutError, DatabaseConstraintError,
    FileSizeError, UnsupportedFormatError,
    QueryValidationError, SearchTimeoutError, RateLimitError
)
from app.core.config import settings

logger = logging.getLogger(__name__)


class ErrorResponse:
    """Standardized error response structure."""
    
    def __init__(
        self,
        error_type: str,
        message: str,
        correlation_id: str,
        details: Optional[Dict[str, Any]] = None,
        timestamp: Optional[datetime] = None
    ):
        self.error_type = error_type
        self.message = message
        self.correlation_id = correlation_id
        self.details = details or {}
        self.timestamp = timestamp or datetime.utcnow()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON response."""
        return {
            "error": self.error_type,
            "message": self.message,
            "correlation_id": self.correlation_id,
            "details": self.details,
            "timestamp": self.timestamp.isoformat()
        }


class CircuitBreaker:
    """Circuit breaker pattern implementation for resilient operations."""
    
    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: int = 60,
        expected_exception: type = Exception
    ):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.expected_exception = expected_exception
        self.failure_count = 0
        self.last_failure_time = None
        self.state = "CLOSED"  # CLOSED, OPEN, HALF_OPEN
    
    def __call__(self, func):
        """Decorator to apply circuit breaker to a function."""
        async def wrapper(*args, **kwargs):
            if self.state == "OPEN":
                if self._should_attempt_reset():
                    self.state = "HALF_OPEN"
                else:
                    raise SystemError(
                        "Circuit breaker is OPEN - service unavailable",
                        error_code="CIRCUIT_BREAKER_OPEN"
                    )
            
            try:
                result = await func(*args, **kwargs)
                self._on_success()
                return result
            except self.expected_exception as e:
                self._on_failure()
                raise
        
        return wrapper
    
    def _should_attempt_reset(self) -> bool:
        """Check if enough time has passed to attempt reset."""
        return (
            self.last_failure_time and
            time.time() - self.last_failure_time >= self.recovery_timeout
        )
    
    def _on_success(self):
        """Reset circuit breaker on successful operation."""
        self.failure_count = 0
        self.state = "CLOSED"
    
    def _on_failure(self):
        """Handle failure and potentially open circuit."""
        self.failure_count += 1
        self.last_failure_time = time.time()
        
        if self.failure_count >= self.failure_threshold:
            self.state = "OPEN"


class ExponentialBackoff:
    """Exponential backoff retry mechanism."""
    
    def __init__(
        self,
        max_retries: int = 3,
        base_delay: float = 1.0,
        max_delay: float = 60.0,
        backoff_factor: float = 2.0
    ):
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.backoff_factor = backoff_factor
    
    async def retry(self, func, *args, **kwargs):
        """Execute function with exponential backoff retry."""
        last_exception = None
        
        for attempt in range(self.max_retries + 1):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                last_exception = e
                
                if attempt == self.max_retries:
                    break
                
                delay = min(
                    self.base_delay * (self.backoff_factor ** attempt),
                    self.max_delay
                )
                
                logger.warning(
                    f"Attempt {attempt + 1} failed, retrying in {delay}s: {e}"
                )
                await asyncio.sleep(delay)
        
        raise last_exception


class TimeoutHandler:
    """Timeout handling for operations."""
    
    def __init__(self, timeout_seconds: float = 30.0):
        self.timeout_seconds = timeout_seconds
    
    @asynccontextmanager
    async def timeout_context(self):
        """Context manager for timeout handling."""
        try:
            async with asyncio.timeout(self.timeout_seconds):
                yield
        except asyncio.TimeoutError:
            raise SearchTimeoutError(
                f"Operation timed out after {self.timeout_seconds} seconds",
                error_code="OPERATION_TIMEOUT"
            )


def map_exception_to_http_status(exception: Exception) -> int:
    """Map exceptions to appropriate HTTP status codes."""
    if isinstance(exception, UnsupportedFormatError):
        return status.HTTP_400_BAD_REQUEST
    elif isinstance(exception, FileSizeError):
        return status.HTTP_413_REQUEST_ENTITY_TOO_LARGE
    elif isinstance(exception, QueryValidationError):
        return status.HTTP_400_BAD_REQUEST
    elif isinstance(exception, DatabaseConnectionError):
        return status.HTTP_503_SERVICE_UNAVAILABLE
    elif isinstance(exception, DatabaseTimeoutError):
        return status.HTTP_408_REQUEST_TIMEOUT
    elif isinstance(exception, SearchTimeoutError):
        return status.HTTP_408_REQUEST_TIMEOUT
    elif isinstance(exception, EmbeddingServiceUnavailableError):
        return status.HTTP_503_SERVICE_UNAVAILABLE
    elif isinstance(exception, RateLimitError):
        return status.HTTP_429_TOO_MANY_REQUESTS
    elif isinstance(exception, DocumentProcessingError):
        return status.HTTP_422_UNPROCESSABLE_ENTITY
    elif isinstance(exception, VectorStoreError):
        return status.HTTP_500_INTERNAL_SERVER_ERROR
    elif isinstance(exception, SearchEngineError):
        return status.HTTP_500_INTERNAL_SERVER_ERROR
    elif isinstance(exception, SystemError):
        return status.HTTP_503_SERVICE_UNAVAILABLE
    else:
        return status.HTTP_500_INTERNAL_SERVER_ERROR


def create_error_response(
    exception: Exception,
    correlation_id: Optional[str] = None
) -> JSONResponse:
    """Create standardized error response from exception."""
    if correlation_id is None:
        correlation_id = str(uuid.uuid4())
    
    # Handle RAG-specific exceptions
    if isinstance(exception, BaseRAGException):
        error_response = ErrorResponse(
            error_type=exception.error_code,
            message=exception.message,
            correlation_id=exception.correlation_id or correlation_id,
            details=exception.details
        )
        status_code = map_exception_to_http_status(exception)
    
    # Handle HTTP exceptions
    elif isinstance(exception, HTTPException):
        error_response = ErrorResponse(
            error_type="HTTP_ERROR",
            message=exception.detail,
            correlation_id=correlation_id
        )
        status_code = exception.status_code
    
    # Handle database exceptions
    elif isinstance(exception, (SQLAlchemyError, psycopg2.Error)):
        if isinstance(exception, IntegrityError):
            error_response = ErrorResponse(
                error_type="DATABASE_CONSTRAINT_ERROR",
                message="Database constraint violation",
                correlation_id=correlation_id,
                details={"constraint_error": str(exception)}
            )
            status_code = status.HTTP_409_CONFLICT
        elif isinstance(exception, OperationalError):
            error_response = ErrorResponse(
                error_type="DATABASE_CONNECTION_ERROR",
                message="Database connection error",
                correlation_id=correlation_id
            )
            status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        else:
            error_response = ErrorResponse(
                error_type="DATABASE_ERROR",
                message="Database operation failed",
                correlation_id=correlation_id
            )
            status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    
    # Handle generic exceptions
    else:
        error_response = ErrorResponse(
            error_type="INTERNAL_ERROR",
            message="An unexpected error occurred",
            correlation_id=correlation_id,
            details={"exception_type": type(exception).__name__}
        )
        status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    
    # Log error with correlation ID
    logger.error(
        f"Error [{correlation_id}]: {error_response.error_type} - {error_response.message}",
        extra={
            "correlation_id": correlation_id,
            "error_type": error_response.error_type,
            "exception": str(exception),
            "traceback": traceback.format_exc()
        }
    )
    
    # Also log a more detailed error to console for development
    if settings.debug:
        console_logger = logging.getLogger("app.error.console")
        console_logger.error(f"🚨 DETAILED ERROR [{correlation_id}]:")
        console_logger.error(f"   Type: {type(exception).__name__}")
        console_logger.error(f"   Message: {str(exception)}")
        console_logger.error(f"   Location: {traceback.format_exc().split('File')[-2:] if 'File' in traceback.format_exc() else 'Unknown'}")
    
    return JSONResponse(
        status_code=status_code,
        content=error_response.to_dict()
    )


class ErrorHandlingMiddleware(BaseHTTPMiddleware):
    """Middleware for global error handling and request tracing."""
    
    async def dispatch(self, request: Request, call_next):
        """Process request with error handling."""
        correlation_id = str(uuid.uuid4())
        
        # Add correlation ID to request state
        request.state.correlation_id = correlation_id
        
        # Log request start
        logger.info(
            f"Request [{correlation_id}]: {request.method} {request.url}",
            extra={
                "correlation_id": correlation_id,
                "method": request.method,
                "url": str(request.url),
                "client_ip": request.client.host if request.client else None
            }
        )
        
        start_time = time.time()
        
        try:
            response = await call_next(request)
            
            # Log successful response
            processing_time = time.time() - start_time
            logger.info(
                f"Response [{correlation_id}]: {response.status_code} in {processing_time:.3f}s",
                extra={
                    "correlation_id": correlation_id,
                    "status_code": response.status_code,
                    "processing_time": processing_time
                }
            )
            
            # Add correlation ID to response headers
            response.headers["X-Correlation-ID"] = correlation_id
            return response
            
        except Exception as e:
            # Create error response
            error_response = create_error_response(e, correlation_id)
            
            # Add correlation ID to error response headers
            error_response.headers["X-Correlation-ID"] = correlation_id
            
            return error_response


def graceful_degradation(fallback_value=None, log_error=True):
    """Decorator for graceful degradation of non-critical operations."""
    def decorator(func):
        async def wrapper(*args, **kwargs):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                if log_error:
                    logger.warning(
                        f"Non-critical operation failed, using fallback: {e}",
                        extra={"function": func.__name__, "exception": str(e)}
                    )
                return fallback_value
        return wrapper
    return decorator


# Global circuit breakers for different services
database_circuit_breaker = CircuitBreaker(
    failure_threshold=5,
    recovery_timeout=60,
    expected_exception=DatabaseConnectionError
)

embedding_service_circuit_breaker = CircuitBreaker(
    failure_threshold=3,
    recovery_timeout=30,
    expected_exception=EmbeddingServiceUnavailableError
)

# Global retry handler
default_retry_handler = ExponentialBackoff(
    max_retries=3,
    base_delay=1.0,
    max_delay=30.0
)