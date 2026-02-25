"""Retry utilities with exponential backoff for transient failures.

This module provides decorators and utilities for implementing retry logic
with exponential backoff for handling transient failures in external service calls.
"""

import asyncio
import functools
import logging
from typing import Callable, TypeVar, Any, Optional, Tuple, Type
from ..utils.logging import get_logger, log_with_context, get_correlation_id


logger = get_logger(__name__)


T = TypeVar('T')


def exponential_backoff_retry(
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    exponential_base: float = 2.0,
    exceptions: Tuple[Type[Exception], ...] = (Exception,),
    error_code_prefix: str = "RETRY"
):
    """Decorator for retrying async functions with exponential backoff.
    
    This decorator implements retry logic with exponential backoff for handling
    transient failures. It logs all errors with correlation IDs and error codes.
    
    Args:
        max_retries: Maximum number of retry attempts (default: 3)
        base_delay: Initial delay in seconds before first retry (default: 1.0)
        max_delay: Maximum delay in seconds between retries (default: 60.0)
        exponential_base: Base for exponential backoff calculation (default: 2.0)
        exceptions: Tuple of exception types to catch and retry (default: all exceptions)
        error_code_prefix: Prefix for error codes in logs (default: "RETRY")
    
    Returns:
        Decorated function with retry logic
    
    Example:
        @exponential_backoff_retry(max_retries=3, base_delay=1.0)
        async def fetch_data():
            # Code that might fail transiently
            pass
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        async def wrapper(*args, **kwargs) -> T:
            correlation_id = get_correlation_id()
            last_exception = None
            
            for attempt in range(max_retries + 1):
                try:
                    # Attempt the function call
                    result = await func(*args, **kwargs)
                    
                    # Log success if this was a retry
                    if attempt > 0:
                        log_with_context(
                            logger,
                            logging.INFO,
                            f"Function {func.__name__} succeeded after {attempt} retries",
                            correlation_id=correlation_id,
                            function=func.__name__,
                            attempt=attempt
                        )
                    
                    return result
                    
                except exceptions as e:
                    last_exception = e
                    
                    # Check if we have retries left
                    if attempt < max_retries:
                        # Calculate delay with exponential backoff
                        delay = min(base_delay * (exponential_base ** attempt), max_delay)
                        
                        # Log the retry attempt with error code
                        error_code = f"{error_code_prefix}_{attempt + 1}"
                        log_with_context(
                            logger,
                            logging.WARNING,
                            f"Function {func.__name__} failed, retrying in {delay}s",
                            correlation_id=correlation_id,
                            error_code=error_code,
                            function=func.__name__,
                            attempt=attempt + 1,
                            max_retries=max_retries,
                            delay=delay,
                            exception_type=type(e).__name__,
                            exception_message=str(e)
                        )
                        
                        # Wait before retrying
                        await asyncio.sleep(delay)
                    else:
                        # All retries exhausted
                        error_code = f"{error_code_prefix}_EXHAUSTED"
                        log_with_context(
                            logger,
                            logging.ERROR,
                            f"Function {func.__name__} failed after {max_retries} retries",
                            correlation_id=correlation_id,
                            error_code=error_code,
                            function=func.__name__,
                            max_retries=max_retries,
                            exception_type=type(e).__name__,
                            exception_message=str(e)
                        )
            
            # Raise the last exception if all retries failed
            raise last_exception
        
        return wrapper
    return decorator


def sync_exponential_backoff_retry(
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    exponential_base: float = 2.0,
    exceptions: Tuple[Type[Exception], ...] = (Exception,),
    error_code_prefix: str = "RETRY"
):
    """Decorator for retrying synchronous functions with exponential backoff.
    
    This decorator implements retry logic with exponential backoff for handling
    transient failures in synchronous functions. It logs all errors with 
    correlation IDs and error codes.
    
    Args:
        max_retries: Maximum number of retry attempts (default: 3)
        base_delay: Initial delay in seconds before first retry (default: 1.0)
        max_delay: Maximum delay in seconds between retries (default: 60.0)
        exponential_base: Base for exponential backoff calculation (default: 2.0)
        exceptions: Tuple of exception types to catch and retry (default: all exceptions)
        error_code_prefix: Prefix for error codes in logs (default: "RETRY")
    
    Returns:
        Decorated function with retry logic
    
    Example:
        @sync_exponential_backoff_retry(max_retries=3, base_delay=1.0)
        def fetch_data():
            # Code that might fail transiently
            pass
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> T:
            import time
            
            correlation_id = get_correlation_id()
            last_exception = None
            
            for attempt in range(max_retries + 1):
                try:
                    # Attempt the function call
                    result = func(*args, **kwargs)
                    
                    # Log success if this was a retry
                    if attempt > 0:
                        log_with_context(
                            logger,
                            logging.INFO,
                            f"Function {func.__name__} succeeded after {attempt} retries",
                            correlation_id=correlation_id,
                            function=func.__name__,
                            attempt=attempt
                        )
                    
                    return result
                    
                except exceptions as e:
                    last_exception = e
                    
                    # Check if we have retries left
                    if attempt < max_retries:
                        # Calculate delay with exponential backoff
                        delay = min(base_delay * (exponential_base ** attempt), max_delay)
                        
                        # Log the retry attempt with error code
                        error_code = f"{error_code_prefix}_{attempt + 1}"
                        log_with_context(
                            logger,
                            logging.WARNING,
                            f"Function {func.__name__} failed, retrying in {delay}s",
                            correlation_id=correlation_id,
                            error_code=error_code,
                            function=func.__name__,
                            attempt=attempt + 1,
                            max_retries=max_retries,
                            delay=delay,
                            exception_type=type(e).__name__,
                            exception_message=str(e)
                        )
                        
                        # Wait before retrying
                        time.sleep(delay)
                    else:
                        # All retries exhausted
                        error_code = f"{error_code_prefix}_EXHAUSTED"
                        log_with_context(
                            logger,
                            logging.ERROR,
                            f"Function {func.__name__} failed after {max_retries} retries",
                            correlation_id=correlation_id,
                            error_code=error_code,
                            function=func.__name__,
                            max_retries=max_retries,
                            exception_type=type(e).__name__,
                            exception_message=str(e)
                        )
            
            # Raise the last exception if all retries failed
            raise last_exception
        
        return wrapper
    return decorator
