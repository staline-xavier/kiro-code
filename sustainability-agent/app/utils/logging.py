"""Logging utilities with correlation ID support and privacy filters.

This module provides utilities for structured logging with correlation IDs
and privacy-aware filtering of sensitive information.
"""

import logging
import re
import uuid
from contextvars import ContextVar
from typing import Optional, Dict, Any


# Context variable for correlation ID
correlation_id_var: ContextVar[Optional[str]] = ContextVar('correlation_id', default=None)


def get_correlation_id() -> str:
    """Get the current correlation ID or generate a new one.
    
    Returns:
        str: Current correlation ID or newly generated UUID
    """
    correlation_id = correlation_id_var.get()
    if correlation_id is None:
        correlation_id = str(uuid.uuid4())
        correlation_id_var.set(correlation_id)
    return correlation_id


def set_correlation_id(correlation_id: str) -> None:
    """Set the correlation ID for the current context.
    
    Args:
        correlation_id: Correlation ID to set
    """
    correlation_id_var.set(correlation_id)


def reset_correlation_id() -> None:
    """Reset the correlation ID (generate new one on next get)."""
    correlation_id_var.set(None)


class PrivacyFilter(logging.Filter):
    """Logging filter that redacts sensitive information.
    
    This filter applies privacy-aware redaction to log messages to prevent
    accidental logging of sensitive data like credentials, tokens, and
    personal information.
    """
    
    # Patterns for sensitive data
    SENSITIVE_PATTERNS = [
        # API keys and tokens
        (re.compile(r'(api[_-]?key|token|secret|password|credential)["\']?\s*[:=]\s*["\']?([^"\'\s]+)', re.IGNORECASE), r'\1=***REDACTED***'),
        # Email addresses
        (re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'), '***EMAIL***'),
        # Credit card numbers (basic pattern)
        (re.compile(r'\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b'), '***CARD***'),
        # Social security numbers (US format)
        (re.compile(r'\b\d{3}-\d{2}-\d{4}\b'), '***SSN***'),
        # Bearer tokens
        (re.compile(r'Bearer\s+[A-Za-z0-9\-._~+/]+=*', re.IGNORECASE), 'Bearer ***REDACTED***'),
    ]
    
    def filter(self, record: logging.LogRecord) -> bool:
        """Apply privacy filters to log record.
        
        Args:
            record: Log record to filter
            
        Returns:
            bool: Always True (record is not suppressed, just modified)
        """
        # Apply privacy filters to message
        if hasattr(record, 'msg') and isinstance(record.msg, str):
            for pattern, replacement in self.SENSITIVE_PATTERNS:
                record.msg = pattern.sub(replacement, record.msg)
        
        # Apply privacy filters to args
        if hasattr(record, 'args') and record.args:
            filtered_args = []
            for arg in record.args:
                if isinstance(arg, str):
                    for pattern, replacement in self.SENSITIVE_PATTERNS:
                        arg = pattern.sub(replacement, arg)
                filtered_args.append(arg)
            record.args = tuple(filtered_args)
        
        return True


class CorrelationIdFilter(logging.Filter):
    """Logging filter that adds correlation ID to log records."""
    
    def filter(self, record: logging.LogRecord) -> bool:
        """Add correlation ID to log record.
        
        Args:
            record: Log record to enhance
            
        Returns:
            bool: Always True (record is not suppressed)
        """
        record.correlation_id = get_correlation_id()
        return True


def get_logger(name: str) -> logging.Logger:
    """Get a logger with correlation ID and privacy filters configured.
    
    Args:
        name: Logger name (typically __name__)
        
    Returns:
        logging.Logger: Configured logger instance
    """
    logger = logging.getLogger(name)
    
    # Add filters if not already present
    if not any(isinstance(f, CorrelationIdFilter) for f in logger.filters):
        logger.addFilter(CorrelationIdFilter())
    
    if not any(isinstance(f, PrivacyFilter) for f in logger.filters):
        logger.addFilter(PrivacyFilter())
    
    return logger


def log_with_context(
    logger: logging.Logger,
    level: int,
    message: str,
    **context: Any
) -> None:
    """Log a message with additional context fields.
    
    Args:
        logger: Logger instance
        level: Log level (e.g., logging.INFO)
        message: Log message
        **context: Additional context fields to include
    """
    correlation_id = get_correlation_id()
    context_str = ", ".join(f"{k}={v}" for k, v in context.items())
    
    if context_str:
        full_message = f"[{correlation_id}] {message} | {context_str}"
    else:
        full_message = f"[{correlation_id}] {message}"
    
    logger.log(level, full_message)
