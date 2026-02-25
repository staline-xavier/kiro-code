"""URL validation service for verifying PDF document URLs.

This module provides the URLValidationService class for validating URLs before
downloading. It sends HEAD requests to verify HTTP status codes, Content-Type headers,
and follows redirects to ensure URLs point to valid PDF documents.
"""

import asyncio
import logging
from typing import Optional
from pydantic import BaseModel
import aiohttp
from aiohttp import ClientTimeout, ClientError
from ..utils.logging import get_logger, log_with_context, get_correlation_id
from ..utils.metrics import get_metrics_recorder
from ..utils.retry import exponential_backoff_retry


logger = get_logger(__name__)


class ValidationResult(BaseModel):
    """Model representing the result of URL validation.
    
    Attributes:
        is_valid: Whether the URL is valid and points to a PDF
        content_type: The Content-Type header from the response
        status_code: The HTTP status code from the response
        final_url: The final URL after following redirects
        error_message: Error message if validation failed
    """
    is_valid: bool
    content_type: Optional[str] = None
    status_code: Optional[int] = None
    final_url: Optional[str] = None
    error_message: Optional[str] = None


class URLValidationService:
    """Service for validating URLs before downloading PDF documents.
    
    This service sends HTTP HEAD requests to verify that URLs return successful
    status codes and have Content-Type indicating PDF documents. It follows
    redirects up to a configurable maximum.
    
    Attributes:
        max_redirects: Maximum number of redirects to follow
        timeout: Timeout in seconds for validation requests
    """
    
    def __init__(self, max_redirects: int = 5, timeout: int = 10):
        """Initialize URL validation service.
        
        Args:
            max_redirects: Maximum number of redirects to follow (default: 5)
            timeout: Timeout in seconds for HEAD requests (default: 10)
        """
        self.max_redirects = max_redirects
        self.timeout = timeout
        logger.info(
            f"URL validation service initialized: "
            f"max_redirects={max_redirects}, timeout={timeout}s"
        )
    
    @exponential_backoff_retry(
        max_retries=2,
        base_delay=1.0,
        exceptions=(aiohttp.ClientConnectorError, aiohttp.ServerTimeoutError),
        error_code_prefix="URL_VALIDATION"
    )
    async def validate_url(
        self,
        url: str,
        max_redirects: Optional[int] = None,
        timeout: Optional[int] = None
    ) -> ValidationResult:
        """Validate that URL points to a valid PDF document.
        
        This method sends an HTTP HEAD request to check the response status code
        and Content-Type header. It verifies that:
        - The HTTP status code is in the 200-299 range (success)
        - The Content-Type header indicates application/pdf
        - Redirects are followed up to max_redirects
        
        Implements retry logic with exponential backoff for transient network failures.
        
        Args:
            url: The URL to validate
            max_redirects: Override default max_redirects for this request
            timeout: Override default timeout for this request
        
        Returns:
            ValidationResult with detailed information about the validation outcome
        """
        # Use instance defaults if not overridden
        max_redirects = max_redirects if max_redirects is not None else self.max_redirects
        timeout = timeout if timeout is not None else self.timeout
        
        correlation_id = get_correlation_id()
        metrics_recorder = get_metrics_recorder()
        
        log_with_context(
            logger,
            logging.INFO,
            "Validating URL",
            correlation_id=correlation_id,
            url=url,
            max_redirects=max_redirects,
            timeout=timeout
        )
        
        try:
            # Configure timeout
            client_timeout = ClientTimeout(total=timeout)
            
            # Create aiohttp session with redirect handling
            async with aiohttp.ClientSession(timeout=client_timeout) as session:
                # Send HEAD request with redirect following
                async with session.head(
                    url,
                    allow_redirects=True,
                    max_redirects=max_redirects
                ) as response:
                    status_code = response.status
                    content_type = response.headers.get("Content-Type", "").lower()
                    final_url = str(response.url)
                    
                    log_with_context(
                        logger,
                        logging.DEBUG,
                        "URL validation response received",
                        correlation_id=correlation_id,
                        status_code=status_code,
                        content_type=content_type,
                        final_url=final_url
                    )
                    
                    # Check if status code is successful (200-299)
                    if not (200 <= status_code < 300):
                        error_msg = f"Invalid HTTP status code: {status_code}"
                        log_with_context(
                            logger,
                            logging.WARNING,
                            "URL validation failed - invalid status code",
                            correlation_id=correlation_id,
                            url=url,
                            status_code=status_code
                        )
                        metrics_recorder.record_validation(success=False)
                        return ValidationResult(
                            is_valid=False,
                            content_type=content_type,
                            status_code=status_code,
                            final_url=final_url,
                            error_message=error_msg
                        )
                    
                    # Check if Content-Type indicates PDF
                    if "application/pdf" not in content_type:
                        error_msg = f"Content-Type is not application/pdf: {content_type}"
                        log_with_context(
                            logger,
                            logging.WARNING,
                            "URL validation failed - invalid content type",
                            correlation_id=correlation_id,
                            url=url,
                            content_type=content_type
                        )
                        metrics_recorder.record_validation(success=False)
                        return ValidationResult(
                            is_valid=False,
                            content_type=content_type,
                            status_code=status_code,
                            final_url=final_url,
                            error_message=error_msg
                        )
                    
                    # Validation successful
                    log_with_context(
                        logger,
                        logging.INFO,
                        "URL validation successful",
                        correlation_id=correlation_id,
                        url=url,
                        content_type=content_type,
                        status_code=status_code
                    )
                    
                    # Record metrics
                    metrics_recorder.record_validation(success=True)
                    
                    return ValidationResult(
                        is_valid=True,
                        content_type=content_type,
                        status_code=status_code,
                        final_url=final_url,
                        error_message=None
                    )
        
        except aiohttp.TooManyRedirects as e:
            error_msg = f"Too many redirects (max: {max_redirects})"
            log_with_context(
                logger,
                logging.WARNING,
                "URL validation failed - too many redirects",
                correlation_id=correlation_id,
                url=url,
                max_redirects=max_redirects
            )
            metrics_recorder.record_validation(success=False)
            return ValidationResult(
                is_valid=False,
                error_message=error_msg
            )
        
        except aiohttp.ClientConnectorError as e:
            error_msg = f"Connection error: {str(e)}"
            log_with_context(
                logger,
                logging.WARNING,
                "URL validation failed - connection error",
                correlation_id=correlation_id,
                url=url
            )
            metrics_recorder.record_validation(success=False)
            return ValidationResult(
                is_valid=False,
                error_message=error_msg
            )
        
        except aiohttp.ClientResponseError as e:
            error_msg = f"HTTP error: {e.status} {e.message}"
            log_with_context(
                logger,
                logging.WARNING,
                "URL validation failed - HTTP error",
                correlation_id=correlation_id,
                url=url,
                status_code=e.status
            )
            metrics_recorder.record_validation(success=False)
            return ValidationResult(
                is_valid=False,
                status_code=e.status,
                error_message=error_msg
            )
        
        except asyncio.TimeoutError:
            error_msg = f"Request timeout after {timeout} seconds"
            log_with_context(
                logger,
                logging.WARNING,
                "URL validation failed - timeout",
                correlation_id=correlation_id,
                url=url,
                timeout=timeout
            )
            metrics_recorder.record_validation(success=False)
            return ValidationResult(
                is_valid=False,
                error_message=error_msg
            )
        
        except ClientError as e:
            error_msg = f"Client error: {str(e)}"
            log_with_context(
                logger,
                logging.WARNING,
                "URL validation failed - client error",
                correlation_id=correlation_id,
                url=url
            )
            metrics_recorder.record_validation(success=False)
            return ValidationResult(
                is_valid=False,
                error_message=error_msg
            )
        
        except Exception as e:
            error_msg = f"Unexpected error during validation: {str(e)}"
            log_with_context(
                logger,
                logging.ERROR,
                "URL validation failed - unexpected error",
                correlation_id=correlation_id,
                url=url
            )
            metrics_recorder.record_validation(success=False)
            return ValidationResult(
                is_valid=False,
                error_message=error_msg
            )
