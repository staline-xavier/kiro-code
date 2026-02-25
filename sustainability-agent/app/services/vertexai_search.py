"""VertexAI Enterprise Web Search service integration.

This module provides the VertexAISearchService class for executing grounded web searches
using Google Cloud's VertexAI Enterprise Search API. It handles authentication, search
execution, and extraction of URLs and metadata from grounded search results.
"""

import logging
from typing import List, Dict, Any, Optional
from pydantic import BaseModel
from google.cloud import aiplatform
from google.api_core import exceptions as google_exceptions
import google.auth
from google.auth.exceptions import DefaultCredentialsError
from ..utils.logging import get_logger, log_with_context, get_correlation_id
from ..utils.metrics import get_metrics_recorder
from ..utils.retry import exponential_backoff_retry
from ..utils.circuit_breaker import circuit_breaker, CircuitBreakerError
from ..utils.exceptions import RateLimitError
import time


logger = get_logger(__name__)


class SearchResult(BaseModel):
    """Model representing a single search result from VertexAI.
    
    Attributes:
        title: The title of the search result
        url: The URL of the search result
        snippet: A brief excerpt or description from the search result
        grounding_metadata: Additional metadata from VertexAI grounding
    """
    title: str
    url: str
    snippet: str
    grounding_metadata: Dict[str, Any]


class VertexAISearchService:
    """Service for executing grounded web searches using VertexAI Enterprise Search.
    
    This service initializes a VertexAI client with authentication and provides
    methods to execute searches with grounding enabled, extracting URLs and
    metadata from the results.
    
    Attributes:
        project_id: Google Cloud project ID
        location: Google Cloud location (e.g., 'us-central1')
        search_engine_id: VertexAI search engine ID
        credentials: Google Cloud credentials
    """
    
    def __init__(
        self,
        project_id: str,
        location: str,
        search_engine_id: str,
        credentials_path: Optional[str] = None
    ):
        """Initialize VertexAI search client with authentication.
        
        Args:
            project_id: Google Cloud project ID for VertexAI
            location: Google Cloud location for VertexAI services
            search_engine_id: VertexAI search engine ID for enterprise web search
            credentials_path: Optional path to service account credentials JSON file.
                            If not provided, uses default credentials.
        
        Raises:
            ValueError: If authentication fails or credentials are invalid
        """
        self.project_id = project_id
        self.location = location
        self.search_engine_id = search_engine_id
        
        try:
            # Initialize credentials
            if credentials_path:
                import os
                os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = credentials_path
                logger.info(f"Using credentials from: {credentials_path}")
            
            # Authenticate and get credentials
            credentials, project = google.auth.default()
            self.credentials = credentials
            
            # Initialize VertexAI
            aiplatform.init(
                project=self.project_id,
                location=self.location,
                credentials=self.credentials
            )
            
            logger.info(
                f"VertexAI search service initialized: "
                f"project={self.project_id}, location={self.location}, "
                f"search_engine={self.search_engine_id}"
            )
            
        except DefaultCredentialsError as e:
            error_msg = (
                f"Failed to authenticate with Google Cloud: {str(e)}. "
                "Please ensure GOOGLE_APPLICATION_CREDENTIALS is set or "
                "default credentials are configured."
            )
            logger.error(error_msg)
            raise ValueError(error_msg) from e
        except Exception as e:
            error_msg = f"Failed to initialize VertexAI client: {str(e)}"
            logger.error(error_msg)
            raise ValueError(error_msg) from e
    
    @circuit_breaker(
        failure_threshold=5,
        recovery_timeout=60.0,
        expected_exceptions=(google_exceptions.GoogleAPIError, RuntimeError),
        name="VertexAI_Search"
    )
    @exponential_backoff_retry(
        max_retries=3,
        base_delay=1.0,
        exceptions=(google_exceptions.GoogleAPIError, google_exceptions.ServiceUnavailable),
        error_code_prefix="VERTEXAI_SEARCH"
    )
    async def search(
        self,
        query: str,
        max_results: int = 10
    ) -> List[SearchResult]:
        """Execute grounded web search and return results.
        
        This method performs a web search using VertexAI Enterprise Search with
        grounding enabled to provide source attribution and direct links to web content.
        It extracts URLs and metadata from the grounded search results.
        
        Implements circuit breaker pattern to prevent cascading failures and
        retry logic with exponential backoff for transient failures.
        
        Args:
            query: The search query string
            max_results: Maximum number of results to return (default: 10)
        
        Returns:
            List of SearchResult objects containing title, URL, snippet, and metadata
        
        Raises:
            CircuitBreakerError: If circuit breaker is open (service unavailable)
            RuntimeError: If the VertexAI API call fails or returns an error
        """
        correlation_id = get_correlation_id()
        metrics_recorder = get_metrics_recorder()
        
        # Track active searches
        metrics_recorder.increment_active_searches()
        start_time = time.time()
        
        try:
            log_with_context(
                logger,
                logging.INFO,
                "Executing VertexAI search",
                correlation_id=correlation_id,
                query=query,
                max_results=max_results
            )
            
            # Import the discovery search client
            from google.cloud.discoveryengine_v1 import SearchServiceClient
            from google.cloud.discoveryengine_v1.types import SearchRequest
            
            # Create the search client
            client = SearchServiceClient(credentials=self.credentials)
            
            # Construct the serving config path
            serving_config = (
                f"projects/{self.project_id}/locations/{self.location}/"
                f"collections/default_collection/engines/{self.search_engine_id}/"
                f"servingConfigs/default_config"
            )
            
            # Create the search request with grounding enabled
            request = SearchRequest(
                serving_config=serving_config,
                query=query,
                page_size=max_results,
                # Enable content search spec for grounding
                content_search_spec={
                    "snippet_spec": {
                        "return_snippet": True
                    },
                    "extractive_content_spec": {
                        "max_extractive_answer_count": 1,
                        "max_extractive_segment_count": 1
                    }
                }
            )
            
            # Execute the search
            response = client.search(request)
            
            # Extract results
            search_results = []
            for result in response.results:
                document = result.document
                
                # Extract title
                title = document.derived_struct_data.get("title", "Untitled")
                
                # Extract URL/link
                url = document.derived_struct_data.get("link", "")
                if not url:
                    # Try alternative field names
                    url = document.derived_struct_data.get("url", "")
                
                # Extract snippet
                snippet = document.derived_struct_data.get("snippet", "")
                if not snippet:
                    # Try alternative snippet fields
                    snippet = document.derived_struct_data.get("snippets", [""])[0] if document.derived_struct_data.get("snippets") else ""
                
                # Skip results without URLs
                if not url:
                    logger.warning(f"Skipping result without URL: title='{title}'")
                    continue
                
                # Extract grounding metadata
                grounding_metadata = {
                    "document_id": document.id,
                    "derived_struct_data": dict(document.derived_struct_data),
                }
                
                search_result = SearchResult(
                    title=title,
                    url=url,
                    snippet=snippet,
                    grounding_metadata=grounding_metadata
                )
                
                search_results.append(search_result)
                logger.debug(f"[{correlation_id}] Extracted search result: title='{title}', url='{url}'")
            
            log_with_context(
                logger,
                logging.INFO,
                "VertexAI search completed",
                correlation_id=correlation_id,
                results_count=len(search_results)
            )
            
            # Record metrics
            duration = time.time() - start_time
            metrics_recorder.record_search(duration=duration, success=True)
            metrics_recorder.decrement_active_searches()
            
            return search_results
            
        except google_exceptions.GoogleAPIError as e:
            duration = time.time() - start_time
            metrics_recorder.record_search(duration=duration, success=False)
            metrics_recorder.decrement_active_searches()
            
            # Check if this is a rate limit error
            if hasattr(e, 'code') and e.code == 429:
                correlation_id = get_correlation_id()
                error_msg = f"VertexAI API rate limit exceeded: {str(e)}"
                log_with_context(
                    logger,
                    logging.ERROR,
                    "VertexAI rate limit exceeded",
                    correlation_id=correlation_id,
                    error_code="VERTEXAI_RATE_LIMIT"
                )
                # Raise RateLimitError to be handled by API layer
                raise RateLimitError(
                    message=error_msg,
                    retry_after=60,  # Suggest 60 seconds retry
                    error_code="VERTEXAI_RATE_LIMIT",
                    correlation_id=correlation_id
                ) from e
            
            error_msg = f"VertexAI API error during search: {str(e)}"
            logger.error(error_msg)
            raise RuntimeError(error_msg) from e
        except google_exceptions.ResourceExhausted as e:
            duration = time.time() - start_time
            metrics_recorder.record_search(duration=duration, success=False)
            metrics_recorder.decrement_active_searches()
            
            correlation_id = get_correlation_id()
            error_msg = f"VertexAI API rate limit exceeded (ResourceExhausted): {str(e)}"
            log_with_context(
                logger,
                logging.ERROR,
                "VertexAI rate limit exceeded",
                correlation_id=correlation_id,
                error_code="VERTEXAI_RATE_LIMIT"
            )
            # Raise RateLimitError to be handled by API layer
            raise RateLimitError(
                message=error_msg,
                retry_after=60,  # Suggest 60 seconds retry
                error_code="VERTEXAI_RATE_LIMIT",
                correlation_id=correlation_id
            ) from e
        except google_exceptions.PermissionDenied as e:
            duration = time.time() - start_time
            metrics_recorder.record_search(duration=duration, success=False)
            metrics_recorder.decrement_active_searches()
            
            error_msg = f"Permission denied for VertexAI search: {str(e)}"
            logger.error(error_msg)
            raise RuntimeError(error_msg) from e
        except google_exceptions.NotFound as e:
            duration = time.time() - start_time
            metrics_recorder.record_search(duration=duration, success=False)
            metrics_recorder.decrement_active_searches()
            
            error_msg = (
                f"VertexAI search engine not found: {str(e)}. "
                f"Please verify search_engine_id: {self.search_engine_id}"
            )
            logger.error(error_msg)
            raise RuntimeError(error_msg) from e
        except Exception as e:
            duration = time.time() - start_time
            metrics_recorder.record_search(duration=duration, success=False)
            metrics_recorder.decrement_active_searches()
            
            error_msg = f"Unexpected error during VertexAI search: {str(e)}"
            logger.error(error_msg)
            raise RuntimeError(error_msg) from e
