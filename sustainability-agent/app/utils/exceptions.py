"""Custom exceptions for the sustainability agent application.

This module defines custom exception classes for handling various error
conditions in the sustainability agent, including rate limiting, circuit
breaker errors, and service-specific failures.
"""


class SustainabilityAgentError(Exception):
    """Base exception for sustainability agent errors."""
    
    def __init__(self, message: str, error_code: str = None, correlation_id: str = None):
        """Initialize the exception.
        
        Args:
            message: Error message
            error_code: Optional error code for categorization
            correlation_id: Optional correlation ID for request tracing
        """
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.correlation_id = correlation_id


class RateLimitError(SustainabilityAgentError):
    """Exception raised when API rate limits are exceeded.
    
    This exception should be caught by the API layer and converted to
    HTTP 429 (Too Many Requests) with appropriate retry-after headers.
    
    Attributes:
        retry_after: Suggested number of seconds to wait before retrying
    """
    
    def __init__(
        self,
        message: str = "Rate limit exceeded",
        retry_after: int = 60,
        error_code: str = "RATE_LIMIT_EXCEEDED",
        correlation_id: str = None
    ):
        """Initialize rate limit error.
        
        Args:
            message: Error message (default: "Rate limit exceeded")
            retry_after: Seconds to wait before retrying (default: 60)
            error_code: Error code (default: "RATE_LIMIT_EXCEEDED")
            correlation_id: Optional correlation ID for request tracing
        """
        super().__init__(message, error_code, correlation_id)
        self.retry_after = retry_after


class ServiceUnavailableError(SustainabilityAgentError):
    """Exception raised when an external service is unavailable.
    
    This can be due to circuit breaker being open, network failures,
    or service downtime.
    """
    
    def __init__(
        self,
        message: str = "Service temporarily unavailable",
        error_code: str = "SERVICE_UNAVAILABLE",
        correlation_id: str = None
    ):
        """Initialize service unavailable error.
        
        Args:
            message: Error message
            error_code: Error code (default: "SERVICE_UNAVAILABLE")
            correlation_id: Optional correlation ID for request tracing
        """
        super().__init__(message, error_code, correlation_id)


class ValidationError(SustainabilityAgentError):
    """Exception raised when input validation fails."""
    
    def __init__(
        self,
        message: str,
        error_code: str = "VALIDATION_ERROR",
        correlation_id: str = None
    ):
        """Initialize validation error.
        
        Args:
            message: Error message
            error_code: Error code (default: "VALIDATION_ERROR")
            correlation_id: Optional correlation ID for request tracing
        """
        super().__init__(message, error_code, correlation_id)


class ProcessingError(SustainabilityAgentError):
    """Exception raised when document processing fails."""
    
    def __init__(
        self,
        message: str,
        error_code: str = "PROCESSING_ERROR",
        correlation_id: str = None
    ):
        """Initialize processing error.
        
        Args:
            message: Error message
            error_code: Error code (default: "PROCESSING_ERROR")
            correlation_id: Optional correlation ID for request tracing
        """
        super().__init__(message, error_code, correlation_id)
