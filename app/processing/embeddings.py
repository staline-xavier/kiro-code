"""
Embedding generation module with support for multiple models.
"""
import asyncio
import logging
from typing import List, Optional, Union, Any
import numpy as np
from abc import ABC, abstractmethod
import openai
from sentence_transformers import SentenceTransformer
import tiktoken

from app.core.config import settings
from app.processing.models import EmbeddingConfig
from app.processing.exceptions import EmbeddingGenerationError

logger = logging.getLogger(__name__)


class BaseEmbeddingGenerator(ABC):
    """Abstract base class for embedding generators."""
    
    def __init__(self, config: EmbeddingConfig):
        """Initialize the embedding generator with configuration."""
        self.config = config
        self.dimension = config.dimension
        self.batch_size = config.batch_size
        self.normalize = config.normalize
    
    @abstractmethod
    async def generate_embeddings(self, texts: List[str]) -> List[np.ndarray]:
        """Generate embeddings for a list of texts."""
        pass
    
    @abstractmethod
    async def generate_query_embedding(self, query: str) -> np.ndarray:
        """Generate embedding for a single query."""
        pass
    
    @abstractmethod
    def get_embedding_dimension(self) -> int:
        """Get the dimension of embeddings produced by this generator."""
        pass
    
    def _normalize_embedding(self, embedding: np.ndarray) -> np.ndarray:
        """Normalize embedding vector to unit length."""
        if self.normalize:
            norm = np.linalg.norm(embedding)
            if norm > 0:
                return embedding / norm
        return embedding
    
    def _validate_embedding(self, embedding: np.ndarray) -> None:
        """Validate embedding dimensions and values."""
        if embedding.shape[0] != self.dimension:
            raise EmbeddingGenerationError(
                f"Embedding dimension mismatch: expected {self.dimension}, got {embedding.shape[0]}"
            )
        
        if not np.isfinite(embedding).all():
            raise EmbeddingGenerationError("Embedding contains non-finite values")


class OpenAIEmbeddingGenerator(BaseEmbeddingGenerator):
    """OpenAI embedding generator using text-embedding-3-large model."""
    
    def __init__(self, config: EmbeddingConfig, api_key: Optional[str] = None):
        """Initialize OpenAI embedding generator."""
        super().__init__(config)
        
        self.api_key = api_key or settings.openai_api_key
        if not self.api_key:
            raise EmbeddingGenerationError("OpenAI API key is required")
        
        # Initialize OpenAI client with configurable settings
        client_kwargs = {"api_key": self.api_key}
        if settings.openai_base_url:
            client_kwargs["base_url"] = settings.openai_base_url
        if settings.openai_timeout:
            client_kwargs["timeout"] = settings.openai_timeout
            
        self.client = openai.AsyncOpenAI(**client_kwargs)
        self.model_name = config.model_name
        
        # Initialize tokenizer for token counting using configured model
        try:
            self.tokenizer = tiktoken.encoding_for_model(settings.tokenizer_model)
        except KeyError:
            self.tokenizer = tiktoken.get_encoding(settings.fallback_tokenizer_encoding)
    
    async def generate_embeddings(self, texts: List[str]) -> List[np.ndarray]:
        """Generate embeddings for a list of texts using OpenAI API."""
        if not texts:
            return []
        
        embeddings = []
        
        # Process texts in batches
        for i in range(0, len(texts), self.batch_size):
            batch = texts[i:i + self.batch_size]
            batch_embeddings = await self._generate_batch_embeddings(batch)
            embeddings.extend(batch_embeddings)
        
        return embeddings
    
    async def _generate_batch_embeddings(self, texts: List[str]) -> List[np.ndarray]:
        """Generate embeddings for a batch of texts."""
        try:
            # Filter out empty texts
            valid_texts = [text.strip() for text in texts if text.strip()]
            if not valid_texts:
                raise EmbeddingGenerationError("No valid texts to embed")
            
            # Check token limits (OpenAI has a limit of ~8191 tokens per text)
            for text in valid_texts:
                token_count = len(self.tokenizer.encode(text))
                if token_count > 8000:  # Leave some buffer
                    logger.warning(f"Text has {token_count} tokens, may exceed OpenAI limits")
            
            response = await self.client.embeddings.create(
                model=self.model_name,
                input=valid_texts,
                dimensions=self.dimension
            )
            
            embeddings = []
            for embedding_data in response.data:
                embedding = np.array(embedding_data.embedding, dtype=np.float32)
                self._validate_embedding(embedding)
                normalized_embedding = self._normalize_embedding(embedding)
                embeddings.append(normalized_embedding)
            
            return embeddings
            
        except openai.APIError as e:
            logger.error(f"OpenAI API error: {e}")
            raise EmbeddingGenerationError(f"OpenAI API error: {e}")
        except Exception as e:
            logger.error(f"Error generating embeddings: {e}")
            raise EmbeddingGenerationError(f"Failed to generate embeddings: {e}")
    
    async def generate_query_embedding(self, query: str) -> np.ndarray:
        """Generate embedding for a single query."""
        if not query.strip():
            raise EmbeddingGenerationError("Query cannot be empty")
        
        embeddings = await self.generate_embeddings([query])
        return embeddings[0]
    
    def get_embedding_dimension(self) -> int:
        """Get the dimension of embeddings produced by this generator."""
        return self.dimension

class SentenceTransformerEmbeddingGenerator(BaseEmbeddingGenerator):
    """Sentence Transformer embedding generator as fallback."""
    
    def __init__(self, config: EmbeddingConfig):
        """Initialize Sentence Transformer embedding generator."""
        super().__init__(config)
        
        try:
            self.model = SentenceTransformer(config.fallback_model)
            # Update dimension based on actual model
            self.dimension = self.model.get_sentence_embedding_dimension()
            logger.info(f"Loaded SentenceTransformer model: {config.fallback_model}, dimension: {self.dimension}")
        except Exception as e:
            logger.error(f"Failed to load SentenceTransformer model: {e}")
            raise EmbeddingGenerationError(f"Failed to load model {config.fallback_model}: {e}")
    
    async def generate_embeddings(self, texts: List[str]) -> List[np.ndarray]:
        """Generate embeddings for a list of texts using SentenceTransformer."""
        if not texts:
            return []
        
        try:
            # Filter out empty texts
            valid_texts = [text.strip() for text in texts if text.strip()]
            if not valid_texts:
                raise EmbeddingGenerationError("No valid texts to embed")
            
            # SentenceTransformer encode is CPU-bound, run in thread pool
            loop = asyncio.get_event_loop()
            embeddings_array = await loop.run_in_executor(
                None, self.model.encode, valid_texts
            )
            
            embeddings = []
            for embedding in embeddings_array:
                embedding = np.array(embedding, dtype=np.float32)
                self._validate_embedding(embedding)
                normalized_embedding = self._normalize_embedding(embedding)
                embeddings.append(normalized_embedding)
            
            return embeddings
            
        except Exception as e:
            logger.error(f"Error generating embeddings with SentenceTransformer: {e}")
            raise EmbeddingGenerationError(f"Failed to generate embeddings: {e}")
    
    async def generate_query_embedding(self, query: str) -> np.ndarray:
        """Generate embedding for a single query."""
        if not query.strip():
            raise EmbeddingGenerationError("Query cannot be empty")
        
        embeddings = await self.generate_embeddings([query])
        return embeddings[0]
    
    def get_embedding_dimension(self) -> int:
        """Get the dimension of embeddings produced by this generator."""
        return self.dimension

class EmbeddingGeneratorFactory:
    """Factory for creating embedding generators with model switching capability."""
    
    @staticmethod
    def create_generator(
        config: Optional[EmbeddingConfig] = None,
        use_openai: Optional[bool] = None,
        api_key: Optional[str] = None
    ) -> BaseEmbeddingGenerator:
        """Create an embedding generator based on configuration."""
        
        if config is None:
            config = EmbeddingConfig(
                model_name=settings.embedding_model,
                dimension=settings.embedding_dimension,
                batch_size=settings.embedding_batch_size,
                use_openai=settings.use_openai_embeddings
            )
        
        # Override use_openai if explicitly provided
        if use_openai is not None:
            config.use_openai = use_openai
        
        try:
            if config.use_openai:
                logger.info(f"Creating OpenAI embedding generator with model: {config.model_name}")
                return OpenAIEmbeddingGenerator(config, api_key)
            else:
                logger.info(f"Creating SentenceTransformer embedding generator with model: {config.fallback_model}")
                return SentenceTransformerEmbeddingGenerator(config)
                
        except EmbeddingGenerationError as e:
            logger.warning(f"Failed to create primary embedding generator: {e}")
            
            # Fallback to SentenceTransformer if OpenAI fails
            if config.use_openai:
                logger.info("Falling back to SentenceTransformer embedding generator")
                fallback_config = EmbeddingConfig(
                    model_name=config.fallback_model,
                    dimension=768,  # Common dimension for sentence-transformers
                    batch_size=config.batch_size,
                    normalize=config.normalize,
                    use_openai=False
                )
                return SentenceTransformerEmbeddingGenerator(fallback_config)
            else:
                raise
    
    @staticmethod
    async def test_generator(generator: BaseEmbeddingGenerator) -> bool:
        """Test if an embedding generator is working correctly."""
        try:
            test_texts = ["This is a test sentence.", "Another test sentence for validation."]
            embeddings = await generator.generate_embeddings(test_texts)
            
            # Validate results
            if len(embeddings) != len(test_texts):
                return False
            
            for embedding in embeddings:
                if not isinstance(embedding, np.ndarray):
                    return False
                if embedding.shape[0] != generator.get_embedding_dimension():
                    return False
                if not np.isfinite(embedding).all():
                    return False
            
            # Test query embedding
            query_embedding = await generator.generate_query_embedding("test query")
            if not isinstance(query_embedding, np.ndarray):
                return False
            if query_embedding.shape[0] != generator.get_embedding_dimension():
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"Generator test failed: {e}")
            return False


# Convenience function for creating default generator
async def get_default_embedding_generator() -> BaseEmbeddingGenerator:
    """Get the default embedding generator based on settings."""
    generator = EmbeddingGeneratorFactory.create_generator()
    
    # Test the generator
    if not await EmbeddingGeneratorFactory.test_generator(generator):
        logger.warning("Default generator failed test, trying fallback")
        fallback_generator = EmbeddingGeneratorFactory.create_generator(use_openai=False)
        if await EmbeddingGeneratorFactory.test_generator(fallback_generator):
            return fallback_generator
        else:
            raise EmbeddingGenerationError("No working embedding generator available")
    
    return generator