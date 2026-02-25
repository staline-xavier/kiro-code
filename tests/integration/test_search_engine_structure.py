"""
Test search engine structure without external dependencies.
"""
import sys
import os
import asyncio
from unittest.mock import Mock, AsyncMock
import numpy as np

# Add the app directory to the Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '.'))

async def test_search_engine_structure():
    """Test that SearchEngine can be instantiated with mocked dependencies."""
    from app.processing.search_engine import SearchEngine, SearchEngineError
    from app.processing.search_models import SearchConfig, SearchResults, SearchResult
    
    # Create mock dependencies
    mock_embedding_generator = Mock()
    mock_embedding_generator.generate_query_embedding = AsyncMock(
        return_value=np.array([0.1, 0.2, 0.3], dtype=np.float32)
    )
    
    mock_vector_store = Mock()
    mock_search_results = SearchResults(
        results=[
            SearchResult(
                chunk_id="test-chunk-1",
                document_id="test-doc-1",
                content="Test content 1",
                similarity_score=0.9,
                document_title="Test Document 1",
                chunk_index=0
            )
        ],
        total_count=1,
        query="test query",
        processing_time=0.1
    )
    mock_vector_store.search_with_metadata = AsyncMock(return_value=mock_search_results)
    
    # Create search engine with mocked dependencies
    config = SearchConfig(enable_caching=False)  # Disable caching for simplicity
    search_engine = SearchEngine(
        embedding_generator=mock_embedding_generator,
        vector_store=mock_vector_store,
        config=config
    )
    
    # Test search functionality
    results = await search_engine.search("test query")
    
    assert isinstance(results, SearchResults)
    assert len(results.results) == 1
    assert results.results[0].similarity_score == 0.9
    assert results.query == "test query"
    
    # Verify mocks were called
    mock_embedding_generator.generate_query_embedding.assert_called_once_with("test query")
    mock_vector_store.search_with_metadata.assert_called_once()
    
    print("✓ SearchEngine structure test passed")

async def test_search_engine_error_handling():
    """Test SearchEngine error handling."""
    from app.processing.search_engine import SearchEngine, SearchEngineError
    from app.processing.search_models import SearchConfig
    
    # Create search engine with minimal config
    config = SearchConfig(enable_caching=False)
    search_engine = SearchEngine(config=config)
    
    # Test empty query error
    try:
        await search_engine.search("")
        assert False, "Should have raised SearchEngineError"
    except SearchEngineError as e:
        assert "empty" in str(e).lower()
    
    # Test empty chunk ID error
    try:
        await search_engine.get_document_context("")
        assert False, "Should have raised SearchEngineError"
    except SearchEngineError as e:
        assert "empty" in str(e).lower()
    
    print("✓ SearchEngine error handling test passed")

def test_search_engine_cache_config():
    """Test SearchEngine cache configuration."""
    from app.processing.search_engine import SearchEngine
    from app.processing.search_models import SearchConfig
    
    # Test with caching enabled
    config_with_cache = SearchConfig(enable_caching=True, cache_ttl_seconds=300)
    engine_with_cache = SearchEngine(config=config_with_cache)
    assert engine_with_cache.cache is not None
    
    # Test with caching disabled
    config_no_cache = SearchConfig(enable_caching=False)
    engine_no_cache = SearchEngine(config=config_no_cache)
    assert engine_no_cache.cache is None
    
    # Test cache stats
    stats_with_cache = engine_with_cache.get_cache_stats()
    assert stats_with_cache["caching_enabled"] is True
    
    stats_no_cache = engine_no_cache.get_cache_stats()
    assert stats_no_cache["caching_enabled"] is False
    
    print("✓ SearchEngine cache configuration test passed")

async def main():
    """Run all tests."""
    try:
        await test_search_engine_structure()
        await test_search_engine_error_handling()
        test_search_engine_cache_config()
        print("\n✅ All SearchEngine structure tests passed!")
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())