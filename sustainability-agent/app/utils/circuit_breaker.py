"""Circuit breaker pattern implementation for external service calls.

This module provides a circuit breaker implementation to prevent cascading failures
when external services are unavailable. The circuit breaker has three states:
- CLOSED: Normal operation, requests pass through
- OPEN: Service is failing, requests are rejected immediately
- HALF_OPEN: Testing if service has recovered

The circuit breaker opens after a threshold of consecutive failures and closes
after a successful request in the half-open state.
"""

import asyncio
import functools
import logging
import time
from enum import Enum
from typing import Callable, TypeVar, Any, Optional, Type, Tuple
from ..utils.logging import get_logger, log_with_context, get_correlation_id


logger = get_logger(__name__)


T = TypeVar('T')


class CircuitState(Enum):
    """Circuit breaker states."""
    CLOSED = "closed"  # Normal operation
    OPEN = "open"  # Failing, reject requests
    HALF_OPEN = "half_open"  # Testing recovery


class CircuitBreakerError(Exception):
    """Exception raised when circuit breaker is open."""
    pass


class CircuitBreaker:
    """Circuit breaker for protecting against cascading failures.
    
    The circuit breaker monitors failures and opens the circuit when a failure
    threshold is reached. While open, requests are rejected immediately without
    calling the protected function. After a timeout, the circuit enters half-open
    state to test if the service has recovered.
    
    Attributes:
        failure_threshold: Number of consecutive failures before opening circuit
        recovery_timeout: Seconds to wait before attempting recovery (half-open)
        expected_exceptions: Tuple of exception types that count as failures
        name: Name of the circuit breaker for logging
    """
    
    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: float = 60.0,
        expected_exceptions: Tuple[Type[Exception], ...] = (Exception,),
        name: str = "CircuitBreaker"
    ):
        """Initialize circuit breaker.
        
        Args:
            failure_threshold: Number of consecutive failures before opening (default: 5)
            recovery_timeout: Seconds before attempting recovery (default: 60.0)
            expected_exceptions: Exception types that trigger the circuit (default: all)
            name: Name for logging purposes (default: "CircuitBreaker")
        """
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.expected_exceptions = expected_exceptions
        self.name = name
        
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._last_failure_time: Optional[float] = None
        self._lock = asyncio.Lock()
        
        logger.info(
            f"Circuit breaker '{name}' initialized: "
            f"threshold={failure_threshold}, timeout={recovery_timeout}s"
        )
    
    @property
    def state(self) -> CircuitState:
        """Get current circuit state."""
        return self._state
    
    @property
    def is_open(self) -> bool:
        """Check if circuit is open."""
        return self._state == CircuitState.OPEN
    
    async def _check_and_update_state(self) -> None:
        """Check if circuit should transition to half-open state."""
        if self._state == CircuitState.OPEN and self._last_failure_time:
            time_since_failure = time.time() - self._last_failure_time
            if time_since_failure >= self.recovery_timeout:
                async with self._lock:
                    # Double-check after acquiring lock
                    if self._state == CircuitState.OPEN:
                        self._state = CircuitState.HALF_OPEN
                        correlation_id = get_correlation_id()
                        log_with_context(
                            logger,
                            logging.INFO,
                            f"Circuit breaker '{self.name}' entering HALF_OPEN state",
                            correlation_id=correlation_id,
                            circuit_breaker=self.name,
                            state="HALF_OPEN"
                        )
    
    async def _record_success(self) -> None:
        """Record successful call and close circuit if in half-open state."""
        async with self._lock:
            if self._state == CircuitState.HALF_OPEN:
                self._state = CircuitState.CLOSED
                self._failure_count = 0
                self._last_failure_time = None
                correlation_id = get_correlation_id()
                log_with_context(
                    logger,
                    logging.INFO,
                    f"Circuit breaker '{self.name}' recovered, entering CLOSED state",
                    correlation_id=correlation_id,
                    circuit_breaker=self.name,
                    state="CLOSED"
                )
            elif self._state == CircuitState.CLOSED:
                # Reset failure count on success
                self._failure_count = 0
    
    async def _record_failure(self, exception: Exception) -> None:
        """Record failed call and open circuit if threshold reached."""
        async with self._lock:
            self._failure_count += 1
            self._last_failure_time = time.time()
            
            correlation_id = get_correlation_id()
            
            if self._state == CircuitState.HALF_OPEN:
                # Failure in half-open state immediately opens circuit
                self._state = CircuitState.OPEN
                log_with_context(
                    logger,
                    logging.WARNING,
                    f"Circuit breaker '{self.name}' failed in HALF_OPEN, returning to OPEN",
                    correlation_id=correlation_id,
                    circuit_breaker=self.name,
                    state="OPEN",
                    exception_type=type(exception).__name__
                )
            elif self._state == CircuitState.CLOSED and self._failure_count >= self.failure_threshold:
                # Threshold reached, open circuit
                self._state = CircuitState.OPEN
                log_with_context(
                    logger,
                    logging.ERROR,
                    f"Circuit breaker '{self.name}' opened after {self._failure_count} failures",
                    correlation_id=correlation_id,
                    circuit_breaker=self.name,
                    state="OPEN",
                    failure_count=self._failure_count,
                    threshold=self.failure_threshold
                )
    
    def __call__(self, func: Callable[..., T]) -> Callable[..., T]:
        """Decorator to protect a function with circuit breaker.
        
        Args:
            func: Async function to protect
            
        Returns:
            Wrapped function with circuit breaker protection
        """
        @functools.wraps(func)
        async def wrapper(*args, **kwargs) -> T:
            # Check if we should transition to half-open
            await self._check_and_update_state()
            
            # Reject if circuit is open
            if self._state == CircuitState.OPEN:
                correlation_id = get_correlation_id()
                error_msg = (
                    f"Circuit breaker '{self.name}' is OPEN. "
                    f"Service is currently unavailable. "
                    f"Will retry after {self.recovery_timeout}s."
                )
                log_with_context(
                    logger,
                    logging.WARNING,
                    f"Request rejected by circuit breaker '{self.name}'",
                    correlation_id=correlation_id,
                    circuit_breaker=self.name,
                    state="OPEN",
                    failure_count=self._failure_count
                )
                raise CircuitBreakerError(error_msg)
            
            # Attempt the call
            try:
                result = await func(*args, **kwargs)
                await self._record_success()
                return result
            except self.expected_exceptions as e:
                await self._record_failure(e)
                raise
        
        return wrapper


def circuit_breaker(
    failure_threshold: int = 5,
    recovery_timeout: float = 60.0,
    expected_exceptions: Tuple[Type[Exception], ...] = (Exception,),
    name: str = "CircuitBreaker"
):
    """Decorator factory for creating circuit breaker protection.
    
    Args:
        failure_threshold: Number of consecutive failures before opening (default: 5)
        recovery_timeout: Seconds before attempting recovery (default: 60.0)
        expected_exceptions: Exception types that trigger the circuit (default: all)
        name: Name for logging purposes (default: "CircuitBreaker")
    
    Returns:
        Circuit breaker decorator
    
    Example:
        @circuit_breaker(failure_threshold=3, recovery_timeout=30.0, name="MyService")
        async def call_external_service():
            # Code that might fail
            pass
    """
    breaker = CircuitBreaker(
        failure_threshold=failure_threshold,
        recovery_timeout=recovery_timeout,
        expected_exceptions=expected_exceptions,
        name=name
    )
    return breaker
