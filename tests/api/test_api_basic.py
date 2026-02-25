"""
Basic test to verify API structure without external dependencies.
"""
import sys
import os

# Add the app directory to the Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '.'))

def test_api_models():
    """Test that API models can be imported and instantiated."""
    from app.api.models import (
        SearchRequest, SearchResponse, SearchResultResponse,
        DocumentUploadResponse, DocumentMetadataResponse,
        DocumentContextResponse, ErrorResponse, HealthResponse
    )
    
    # Test SearchRequest
    search_req = SearchRequest(query="test query")
    assert search_req.query == "test query"
    assert search_req.limit == 10
    assert search_req.threshold == 0.7
    
    # Test SearchResultResponse
    result = SearchResultResponse(
        chunk_id="test-chunk-id",
        document_id="test-doc-id",
        content="test content",
        similarity_score=0.85,
        document_title="Test Document",
        chunk_index=0
    )
    assert result.similarity_score == 0.85
    
    print("✓ API models test passed")

def test_search_models():
    """Test search models."""
    from app.processing.search_models import SearchResult, SearchResults, DocumentContext, SearchConfig
    
    # Test SearchResult
    result = SearchResult(
        chunk_id="test-chunk",
        document_id="test-doc",
        content="test content",
        similarity_score=0.9,
        document_title="Test Doc",
        chunk_index=0
    )
    assert result.similarity_score == 0.9
    
    # Test SearchResults
    results = SearchResults(
        results=[result],
        total_count=1,
        query="test",
        processing_time=0.1
    )
    assert len(results.results) == 1
    assert results.results[0].similarity_score == 0.9  # Should be sorted
    
    # Test SearchConfig
    config = SearchConfig()
    assert config.default_limit == 10
    assert config.similarity_threshold == 0.7
    
    print("✓ Search models test passed")

def test_processing_models():
    """Test processing models."""
    from app.processing.models import DocumentContent, DocumentChunk, ChunkingConfig, EmbeddingConfig
    
    # Test DocumentContent
    content = DocumentContent(
        text="test content",
        title="Test Title",
        file_type="txt"
    )
    assert content.text == "test content"
    assert content.metadata == {}
    
    # Test DocumentChunk
    chunk = DocumentChunk(
        content="chunk content",
        chunk_index=0,
        token_count=10
    )
    assert chunk.content == "chunk content"
    assert chunk.metadata == {}
    
    # Test configs
    chunking_config = ChunkingConfig()
    assert chunking_config.chunk_size == 600
    
    embedding_config = EmbeddingConfig()
    assert embedding_config.model_name == "all-mpnet-base-v2"
    
    print("✓ Processing models test passed")

if __name__ == "__main__":
    try:
        test_api_models()
        test_search_models()
        test_processing_models()
        print("\n✅ All basic tests passed!")
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)