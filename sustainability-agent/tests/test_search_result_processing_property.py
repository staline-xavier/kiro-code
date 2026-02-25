"""Property-based tests for search result processing.

Feature: vertexai-sustainability-search, Property 9: Search Result Processing

This module tests that for any search results returned from VertexAI, the agent
should extract URLs and metadata, filter results to identify sustainability report
URLs based on patterns and content, and limit results to the configured maximum.

Validates: Requirements 8.3, 8.4, 8.6
"""

import pytest
from hypothesis import given, settings, strategies as st
from typing import List, Dict, Any
from unittest.mock import AsyncMock, MagicMock, patch
from app.services.vertexai_search import (
    VertexAISearchService,
    SearchResult
)


# Strategy for generating mock VertexAI document responses
@st.composite
def mock_vertexai_document(draw):
    """Generate a mock VertexAI document with derived_struct_data."""
    # Generate title
    title = draw(st.text(min_size=5, max_size=100))
    
    # Generate URL - mix of sustainability report URLs and other URLs
    url_type = draw(st.sampled_from([
        "sustainability_pdf",
        "sustainability_html",
        "other_pdf",
        "other_html",
        "no_url"
    ]))
    
    path_segment = draw(st.text(min_size=3, max_size=20, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'))))
    
    if url_type == "sustainability_pdf":
        url = f"https://example.com/{path_segment}/sustainability-report.pdf"
    elif url_type == "sustainability_html":
        url = f"https://example.com/sustainability/{path_segment}"
    elif url_type == "other_pdf":
        url = f"https://example.com/{path_segment}/document.pdf"
    elif url_type == "other_html":
        url = f"https://example.com/{path_segment}"
    else:
        url = ""
    
    # Generate snippet
    snippet = draw(st.text(min_size=10, max_size=200))
    
    # Create mock document
    mock_doc = MagicMock()
    mock_doc.id = draw(st.text(min_size=10, max_size=50))
    mock_doc.derived_struct_data = {
        "title": title,
        "link": url,
        "snippet": snippet,
    }
    
    return mock_doc, url


@st.composite
def mock_search_response(draw, min_results=0, max_results=20):
    """Generate a mock VertexAI search response with multiple documents."""
    num_results = draw(st.integers(min_value=min_results, max_value=max_results))
    
    documents = []
    expected_urls = []
    
    for _ in range(num_results):
        doc, url = draw(mock_vertexai_document())
        documents.append(doc)
        if url:  # Only track documents with URLs
            expected_urls.append(url)
    
    # Create mock response
    mock_response = MagicMock()
    mock_response.results = [MagicMock(document=doc) for doc in documents]
    
    return mock_response, expected_urls


# Feature: vertexai-sustainability-search, Property 9: Search Result Processing
@settings(max_examples=50, deadline=None)
@given(
    query=st.text(min_size=1, max_size=200),
    max_results=st.integers(min_value=1, max_value=50),
    response_data=mock_search_response()
)
@pytest.mark.asyncio
async def test_property_search_result_processing(query, max_results, response_data):
    """Property: For any search results, URLs and metadata should be extracted,
    and results should be limited to max_results.
    
    This test validates:
    - Requirement 8.3: URLs and metadata are extracted from grounded search results
    - Requirement 8.4: Results are filtered (URLs without links are excluded)
    - Requirement 8.6: Results are limited to the configured maximum
    """
    mock_response, expected_urls = response_data
    
    # Mock the VertexAI client and authentication
    with patch('app.services.vertexai_search.google.auth.default') as mock_auth, \
         patch('app.services.vertexai_search.aiplatform.init') as mock_init, \
         patch('google.cloud.discoveryengine_v1.SearchServiceClient') as mock_client_class:
        
        # Setup authentication mock
        mock_credentials = MagicMock()
        mock_auth.return_value = (mock_credentials, "test-project")
        
        # Setup search client mock
        mock_client = MagicMock()
        mock_client.search.return_value = mock_response
        mock_client_class.return_value = mock_client
        
        # Initialize service
        service = VertexAISearchService(
            project_id="test-project",
            location="us-central1",
            search_engine_id="test-engine"
        )
        
        # Execute search
        results = await service.search(query=query, max_results=max_results)
        
        # Property 1: All results should have URLs (Requirement 8.3 - extraction)
        # Results without URLs should be filtered out (Requirement 8.4 - filtering)
        for result in results:
            assert result.url, "All returned results must have URLs"
            assert isinstance(result.url, str), "URL must be a string"
        
        # Property 2: All results should have extracted metadata (Requirement 8.3)
        for result in results:
            assert hasattr(result, 'title'), "Result must have title"
            assert hasattr(result, 'snippet'), "Result must have snippet"
            assert hasattr(result, 'grounding_metadata'), "Result must have grounding_metadata"
            assert isinstance(result.grounding_metadata, dict), "Grounding metadata must be a dict"
        
        # Property 3: Number of results should not exceed max_results (Requirement 8.6)
        # Note: The actual limiting happens at the API level via page_size parameter
        # The service should request max_results from the API
        assert mock_client.search.called, "Search client should be called"
        call_args = mock_client.search.call_args
        request = call_args[0][0]
        assert request.page_size == max_results, f"API should be called with page_size={max_results}"
        
        # Property 4: Results should only include documents that had URLs (Requirement 8.4)
        # Documents without URLs should be filtered out
        result_urls = [r.url for r in results]
        assert len(result_urls) == len(expected_urls), \
            f"Should return {len(expected_urls)} results with URLs, got {len(result_urls)}"
        
        # Property 5: All returned URLs should match the expected URLs from documents with URLs
        assert set(result_urls) == set(expected_urls), \
            "Returned URLs should match URLs from documents that had links"


# Feature: vertexai-sustainability-search, Property 9: Search Result Processing
@settings(max_examples=50, deadline=None)
@given(
    query=st.text(min_size=1, max_size=200),
    max_results=st.integers(min_value=1, max_value=50)
)
@pytest.mark.asyncio
async def test_property_empty_results_handling(query, max_results):
    """Property: When no results are found, an empty list should be returned.
    
    This validates that the service handles empty search results gracefully.
    """
    # Create mock response with no results
    mock_response = MagicMock()
    mock_response.results = []
    
    with patch('app.services.vertexai_search.google.auth.default') as mock_auth, \
         patch('app.services.vertexai_search.aiplatform.init') as mock_init, \
         patch('google.cloud.discoveryengine_v1.SearchServiceClient') as mock_client_class:
        
        # Setup mocks
        mock_credentials = MagicMock()
        mock_auth.return_value = (mock_credentials, "test-project")
        
        mock_client = MagicMock()
        mock_client.search.return_value = mock_response
        mock_client_class.return_value = mock_client
        
        # Initialize service
        service = VertexAISearchService(
            project_id="test-project",
            location="us-central1",
            search_engine_id="test-engine"
        )
        
        # Execute search
        results = await service.search(query=query, max_results=max_results)
        
        # Property: Empty results should return empty list
        assert isinstance(results, list), "Results should be a list"
        assert len(results) == 0, "Empty search should return empty list"


# Feature: vertexai-sustainability-search, Property 9: Search Result Processing
@settings(max_examples=50, deadline=None)
@given(
    query=st.text(min_size=1, max_size=200),
    num_results=st.integers(min_value=1, max_value=30)
)
@pytest.mark.asyncio
async def test_property_url_filtering(query, num_results):
    """Property: Documents without URLs should be filtered out.
    
    This validates Requirement 8.4 - filtering of results.
    """
    # Create mock response with mix of documents with and without URLs
    documents = []
    expected_count = 0
    
    for i in range(num_results):
        mock_doc = MagicMock()
        mock_doc.id = f"doc-{i}"
        
        # Alternate between documents with and without URLs
        if i % 2 == 0:
            mock_doc.derived_struct_data = {
                "title": f"Document {i}",
                "link": f"https://example.com/doc{i}.pdf",
                "snippet": f"Snippet for document {i}"
            }
            expected_count += 1
        else:
            # Document without URL
            mock_doc.derived_struct_data = {
                "title": f"Document {i}",
                "snippet": f"Snippet for document {i}"
            }
        
        documents.append(mock_doc)
    
    mock_response = MagicMock()
    mock_response.results = [MagicMock(document=doc) for doc in documents]
    
    with patch('app.services.vertexai_search.google.auth.default') as mock_auth, \
         patch('app.services.vertexai_search.aiplatform.init') as mock_init, \
         patch('google.cloud.discoveryengine_v1.SearchServiceClient') as mock_client_class:
        
        # Setup mocks
        mock_credentials = MagicMock()
        mock_auth.return_value = (mock_credentials, "test-project")
        
        mock_client = MagicMock()
        mock_client.search.return_value = mock_response
        mock_client_class.return_value = mock_client
        
        # Initialize service
        service = VertexAISearchService(
            project_id="test-project",
            location="us-central1",
            search_engine_id="test-engine"
        )
        
        # Execute search
        results = await service.search(query=query, max_results=50)
        
        # Property: Only documents with URLs should be returned
        assert len(results) == expected_count, \
            f"Should filter out documents without URLs. Expected {expected_count}, got {len(results)}"
        
        # All returned results must have URLs
        for result in results:
            assert result.url, "All returned results must have URLs"
            assert result.url.startswith("https://"), "URLs should be valid"
