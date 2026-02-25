"""
Tests for embedding generation functionality.
"""
import pytest
import numpy as np
from unittest.mock import Mock, patch, AsyncMock
import asyncio

from app.processing.embeddings import (
    BaseEmbeddingGenerator,
    OpenAIEmbeddingGenerator,
    SentenceTransformerEmbeddingGenerator,
    EmbeddingGeneratorFactory,
    get_default_embedding_generator
)
from app.processing.models import EmbeddingConfig
from app.processing.exceptions import EmbeddingGenerationError


class TestEmbeddingConfig:
    """Test EmbeddingConfig model."""
    
    def test_default_config(self):
        """Test default configuration values."""
        config = EmbeddingConfig()
        assert config.model_name == "text-embedding-3-large"
        assert config.dimension == 3072
        assert config.batch_size == 100
        assert config.normalize is True
        assert config.fallback_model == "all-mpnet-base-v2"
        assert config.use_openai is True


class TestSentenceTransformerEmbeddingGenerator:
    """Test SentenceTransformer embedding generator."""
    
    @pytest.fixture
    def config(self):
        """Create test configuration."""
        return EmbeddingConfig(
            fallback_model="all-mpnet-base-v2",
            dimension=768,
            batch_size=10,
            normalize=True,
            use_openai=False
        )
    
    @patch('app.processing.embeddings.SentenceTransformer')
    def test_initialization(self, mock_sentence_transformer, config):
        """Test SentenceTransformer generator initialization."""
        mock_model = Mock()
        mock_model.get_sentence_embedding_dimension.return_value = 768
        mock_sentence_transformer.return_value = mock_model
        
        generator = SentenceTransformerEmbeddingGenerator(config)
        
        assert generator.dimension == 768
        assert generator.batch_size == 10
        assert generator.normalize is True
        mock_sentence_transformer.assert_called_once_with("all-mpnet-base-v2")
    
    @patch('app.processing.embeddings.SentenceTransformer')
    @pytest.mark.asyncio
    async def test_generate_embeddings(self, mock_sentence_transformer, config):
        """Test embedding generation."""
        mock_model = Mock()
        mock_model.get_sentence_embedding_dimension.return_value = 768
        mock_model.encode.return_value = np.array([
            [0.1, 0.2, 0.3] + [0.0] * 765,  # 768 dimensions
            [0.4, 0.5, 0.6] + [0.0] * 765
        ])
        mock_sentence_transformer.return_value = mock_model
        
        generator = SentenceTransformerEmbeddingGenerator(config)
        texts = ["Hello world", "Test sentence"]
        
        embeddings = await generator.generate_embeddings(texts)
        
        assert len(embeddings) == 2
        assert all(isinstance(emb, np.ndarray) for emb in embeddings)
        assert all(emb.shape[0] == 768 for emb in embeddings)
        mock_model.encode.assert_called_once_with(texts)
    
    @patch('app.processing.embeddings.SentenceTransformer')
    @pytest.mark.asyncio
    async def test_generate_query_embedding(self, mock_sentence_transformer, config):
        """Test single query embedding generation."""
        mock_model = Mock()
        mock_model.get_sentence_embedding_dimension.return_value = 768
        mock_model.encode.return_value = np.array([[0.1, 0.2, 0.3] + [0.0] * 765])
        mock_sentence_transformer.return_value = mock_model
        
        generator = SentenceTransformerEmbeddingGenerator(config)
        query = "test query"
        
        embedding = await generator.generate_query_embedding(query)
        
        assert isinstance(embedding, np.ndarray)
        assert embedding.shape[0] == 768
        mock_model.encode.assert_called_once_with([query])
    
    @patch('app.processing.embeddings.SentenceTransformer')
    @pytest.mark.asyncio
    async def test_empty_texts_error(self, mock_sentence_transformer, config):
        """Test error handling for empty texts."""
        mock_model = Mock()
        mock_model.get_sentence_embedding_dimension.return_value = 768
        mock_sentence_transformer.return_value = mock_model
        
        generator = SentenceTransformerEmbeddingGenerator(config)
        
        with pytest.raises(EmbeddingGenerationError, match="No valid texts to embed"):
            await generator.generate_embeddings(["", "   ", ""])


class TestOpenAIEmbeddingGenerator:
    """Test OpenAI embedding generator."""
    
    @pytest.fixture
    def config(self):
        """Create test configuration."""
        return EmbeddingConfig(
            model_name="text-embedding-3-large",
            dimension=3072,
            batch_size=10,
            normalize=True,
            use_openai=True
        )
    
    def test_initialization_without_api_key(self, config):
        """Test initialization fails without API key."""
        with patch('app.processing.embeddings.settings.openai_api_key', None):
            with pytest.raises(EmbeddingGenerationError, match="OpenAI API key is required"):
                OpenAIEmbeddingGenerator(config)
    
    @patch('app.processing.embeddings.openai.AsyncOpenAI')
    @patch('app.processing.embeddings.tiktoken.encoding_for_model')
    def test_initialization_with_api_key(self, mock_tiktoken, mock_openai, config):
        """Test successful initialization with API key."""
        mock_tokenizer = Mock()
        mock_tiktoken.return_value = mock_tokenizer
        
        generator = OpenAIEmbeddingGenerator(config, api_key="test-key")
        
        assert generator.api_key == "test-key"
        assert generator.model_name == "text-embedding-3-large"
        assert generator.dimension == 3072
        mock_openai.assert_called_once_with(api_key="test-key", timeout=60)
    
    @patch('app.processing.embeddings.openai.AsyncOpenAI')
    @patch('app.processing.embeddings.tiktoken.encoding_for_model')
    @pytest.mark.asyncio
    async def test_generate_embeddings_success(self, mock_tiktoken, mock_openai, config):
        """Test successful embedding generation."""
        # Mock tokenizer
        mock_tokenizer = Mock()
        mock_tokenizer.encode.return_value = [1, 2, 3, 4, 5]  # Mock tokens
        mock_tiktoken.return_value = mock_tokenizer
        
        # Mock OpenAI client
        mock_client = AsyncMock()
        mock_response = Mock()
        mock_response.data = [
            Mock(embedding=[0.1] * 3072),
            Mock(embedding=[0.2] * 3072)
        ]
        mock_client.embeddings.create.return_value = mock_response
        mock_openai.return_value = mock_client
        
        generator = OpenAIEmbeddingGenerator(config, api_key="test-key")
        texts = ["Hello world", "Test sentence"]
        
        embeddings = await generator.generate_embeddings(texts)
        
        assert len(embeddings) == 2
        assert all(isinstance(emb, np.ndarray) for emb in embeddings)
        assert all(emb.shape[0] == 3072 for emb in embeddings)
        
        mock_client.embeddings.create.assert_called_once_with(
            model="text-embedding-3-large",
            input=texts,
            dimensions=3072
        )


class TestEmbeddingGeneratorFactory:
    """Test EmbeddingGeneratorFactory."""
    
    @patch('app.processing.embeddings.settings')
    def test_create_openai_generator(self, mock_settings):
        """Test creating OpenAI generator."""
        mock_settings.embedding_model = "text-embedding-3-large"
        mock_settings.embedding_dimension = 3072
        mock_settings.embedding_batch_size = 100
        mock_settings.use_openai_embeddings = True
        mock_settings.openai_api_key = "test-key"
        
        with patch('app.processing.embeddings.OpenAIEmbeddingGenerator') as mock_openai_gen:
            generator = EmbeddingGeneratorFactory.create_generator()
            mock_openai_gen.assert_called_once()
    
    @patch('app.processing.embeddings.settings')
    def test_create_sentence_transformer_generator(self, mock_settings):
        """Test creating SentenceTransformer generator."""
        mock_settings.embedding_model = "all-mpnet-base-v2"
        mock_settings.embedding_dimension = 768
        mock_settings.embedding_batch_size = 100
        mock_settings.use_openai_embeddings = False
        
        with patch('app.processing.embeddings.SentenceTransformerEmbeddingGenerator') as mock_st_gen:
            generator = EmbeddingGeneratorFactory.create_generator(use_openai=False)
            mock_st_gen.assert_called_once()
    
    @patch('app.processing.embeddings.settings')
    def test_fallback_to_sentence_transformer(self, mock_settings):
        """Test fallback to SentenceTransformer when OpenAI fails."""
        mock_settings.embedding_model = "text-embedding-3-large"
        mock_settings.embedding_dimension = 3072
        mock_settings.embedding_batch_size = 100
        mock_settings.use_openai_embeddings = True
        mock_settings.openai_api_key = None  # This will cause OpenAI to fail
        
        with patch('app.processing.embeddings.SentenceTransformerEmbeddingGenerator') as mock_st_gen:
            generator = EmbeddingGeneratorFactory.create_generator()
            mock_st_gen.assert_called_once()
    
    @patch('app.processing.embeddings.SentenceTransformerEmbeddingGenerator')
    @pytest.mark.asyncio
    async def test_generator_test_success(self, mock_st_gen):
        """Test successful generator testing."""
        mock_generator = AsyncMock()
        mock_generator.generate_embeddings.return_value = [
            np.array([0.1] * 768),
            np.array([0.2] * 768)
        ]
        mock_generator.generate_query_embedding.return_value = np.array([0.3] * 768)
        # Make get_embedding_dimension a regular method, not async
        mock_generator.get_embedding_dimension = Mock(return_value=768)
        mock_st_gen.return_value = mock_generator
        
        result = await EmbeddingGeneratorFactory.test_generator(mock_generator)
        
        assert result is True
        mock_generator.generate_embeddings.assert_called_once()
        mock_generator.generate_query_embedding.assert_called_once()
    
    @patch('app.processing.embeddings.SentenceTransformerEmbeddingGenerator')
    @pytest.mark.asyncio
    async def test_generator_test_failure(self, mock_st_gen):
        """Test generator testing failure."""
        mock_generator = AsyncMock()
        mock_generator.generate_embeddings.side_effect = Exception("Test error")
        mock_st_gen.return_value = mock_generator
        
        result = await EmbeddingGeneratorFactory.test_generator(mock_generator)
        
        assert result is False


if __name__ == "__main__":
    pytest.main([__file__])