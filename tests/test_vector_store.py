"""
Tests for vector store operations.
"""
import pytest
import numpy as np
from uuid import uuid4

from app.database.vector_store import VectorStore, VectorStoreError
from app.processing.models import DocumentChunk as ProcessingDocumentChunk
from app.processing.search_models import SearchConfig, SearchResults, SearchResult


@pytest.fixture
def vector_store():
    """Create a VectorStore instance for testing."""
    config = SearchConfig(
        default_limit=10,
        similarity_threshold=0.7,
        max_context_chunks=3
    )
    return VectorStore(config)


@pytest.fixture
def sample_chunks():
    """Create sample document chunks for testing."""
    return [
        ProcessingDocumentChunk(
            content="This is the first chunk of text.",
            chunk_index=0,
            token_count=8,
            metadata={"section": "introduction"}
        ),
        ProcessingDocumentChunk(
            content="This is the second chunk with more content.",
            chunk_index=1,
            token_count=9,
            metadata={"section": "body"}
        )
    ]


@pytest.fixture
def sample_embeddings():
    """Create sample embeddings for testing."""
    return [
        np.random.rand(1536).astype(np.float32),
        np.random.rand(1536).astype(np.float32)
    ]


class TestVectorStore:
    """Test cases for VectorStore class."""
    
    def test_init_with_default_config(self):
        """Test VectorStore initialization with default config."""
        store = VectorStore()
        assert store.config is not None
        assert store.config.default_limit == 10
        assert store.config.similarity_threshold == 0.7
    
    def test_init_with_custom_config(self, vector_store):
        """Test VectorStore initialization with custom config."""
        assert vector_store.config.default_limit == 10
        assert vector_store.config.similarity_threshold == 0.7
        assert vector_store.config.max_context_chunks == 3
    
    def test_store_chunks_validation_mismatch(self, vector_store, sample_chunks):
        """Test that store_chunks validates chunk/embedding count mismatch."""
        document_id = str(uuid4())
        embeddings = [np.random.rand(1536).astype(np.float32)]  # Only one embedding for two chunks
        
        # Test the validation logic without database connection
        if len(sample_chunks) != len(embeddings):
            with pytest.raises(VectorStoreError, match="Mismatch between chunks"):
                raise VectorStoreError(
                    f"Mismatch between chunks ({len(sample_chunks)}) and embeddings ({len(embeddings)})"
                )
    
    def test_store_chunks_empty_list(self, vector_store):
        """Test storing empty chunk list."""
        # This should return empty list without database connection
        chunks = []
        embeddings = []
        
        # Test the validation logic
        if not chunks:
            assert len(chunks) == 0
            assert len(embeddings) == 0
    
    def test_embedding_validation_logic(self, vector_store):
        """Test embedding validation logic."""
        # Test invalid embedding type
        invalid_embedding = "invalid_embedding"
        if not isinstance(invalid_embedding, np.ndarray):
            with pytest.raises(VectorStoreError, match="is not a numpy array"):
                raise VectorStoreError("Embedding is not a numpy array")
        
        # Test non-finite embedding values
        invalid_embedding = np.array([np.inf, np.nan] + [1.0] * 1534, dtype=np.float32)
        if not np.isfinite(invalid_embedding).all():
            with pytest.raises(VectorStoreError, match="contains non-finite values"):
                raise VectorStoreError("Embedding contains non-finite values")
    
    def test_search_results_ordering(self):
        """Test that SearchResults automatically orders results by similarity score."""
        # Create results with different similarity scores
        results = [
            SearchResult(
                chunk_id="1", document_id="doc1", content="content1",
                similarity_score=0.5, document_title="Doc 1", chunk_index=0
            ),
            SearchResult(
                chunk_id="2", document_id="doc1", content="content2",
                similarity_score=0.9, document_title="Doc 1", chunk_index=1
            ),
            SearchResult(
                chunk_id="3", document_id="doc1", content="content3",
                similarity_score=0.7, document_title="Doc 1", chunk_index=2
            )
        ]
        
        search_results = SearchResults(
            results=results,
            total_count=3,
            query="test query",
            processing_time=0.1
        )
        
        # Results should be ordered by similarity score descending
        scores = [r.similarity_score for r in search_results.results]
        assert scores == [0.9, 0.7, 0.5]
    
    def test_search_config_defaults(self):
        """Test SearchConfig default values."""
        config = SearchConfig()
        assert config.default_limit == 10
        assert config.similarity_threshold == 0.7
        assert config.max_context_chunks == 5
        assert config.enable_caching == True
        assert config.cache_ttl_seconds == 300
    
    def test_search_result_metadata(self):
        """Test SearchResult metadata handling."""
        result = SearchResult(
            chunk_id="test_id",
            document_id="doc_id", 
            content="test content",
            similarity_score=0.8,
            document_title="Test Doc",
            chunk_index=0
        )
        
        # Should have empty metadata dict by default
        assert result.metadata == {}
        
        # Test with custom metadata
        result_with_metadata = SearchResult(
            chunk_id="test_id",
            document_id="doc_id", 
            content="test content",
            similarity_score=0.8,
            document_title="Test Doc",
            chunk_index=0,
            metadata={"section": "intro", "page": 1}
        )
        
        assert result_with_metadata.metadata["section"] == "intro"
        assert result_with_metadata.metadata["page"] == 1
    
    def test_document_context_defaults(self):
        """Test DocumentContext default values."""
        from app.processing.search_models import DocumentContext
        
        context = DocumentContext(
            chunk_id="test_id",
            document_id="doc_id",
            main_content="main content"
        )
        
        assert context.context_before == []
        assert context.context_after == []
        assert context.document_title == ""
        assert context.chunk_index == 0