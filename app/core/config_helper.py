"""
Configuration helper utilities for easy access to settings.
"""
from typing import List
from .config import settings


class ConfigHelper:
    """Helper class for accessing configuration values."""
    
    @staticmethod
    def get_supported_file_types() -> List[str]:
        """Get list of supported file types."""
        return [ext.strip().lower() for ext in settings.supported_file_types.split(',')]
    
    @staticmethod
    def get_max_file_size_bytes() -> int:
        """Get maximum file size in bytes."""
        return settings.max_file_size_mb * 1024 * 1024
    
    @staticmethod
    def get_openai_config() -> dict:
        """Get OpenAI configuration."""
        config = {
            "api_key": settings.openai_api_key,
            "timeout": settings.openai_timeout,
        }
        if settings.openai_base_url:
            config["base_url"] = settings.openai_base_url
        return config
    
    @staticmethod
    def get_embedding_config() -> dict:
        """Get embedding configuration."""
        return {
            "model_name": settings.embedding_model,
            "dimension": settings.embedding_dimension,
            "batch_size": settings.embedding_batch_size,
            "use_openai": settings.use_openai_embeddings,
            "fallback_model": settings.fallback_embedding_model,
            "fallback_dimension": settings.fallback_embedding_dimension,
        }
    
    @staticmethod
    def get_chunking_config() -> dict:
        """Get chunking configuration."""
        return {
            "chunk_size": settings.default_chunk_size,
            "overlap": settings.default_chunk_overlap,
            "min_chunk_size": settings.min_chunk_size,
            "max_chunk_size": settings.max_chunk_size,
        }
    
    @staticmethod
    def get_search_config() -> dict:
        """Get search configuration."""
        return {
            "default_limit": settings.default_search_limit,
            "similarity_threshold": settings.default_similarity_threshold,
            "max_context_chunks": settings.max_context_chunks,
            "enable_caching": settings.enable_search_caching,
            "cache_ttl_seconds": settings.search_cache_ttl_seconds,
        }
    
    @staticmethod
    def get_tokenizer_config() -> dict:
        """Get tokenizer configuration."""
        return {
            "model": settings.tokenizer_model,
            "fallback_encoding": settings.fallback_tokenizer_encoding,
        }
    
    @staticmethod
    def get_vector_store_config() -> dict:
        """Get vector store configuration."""
        return {
            "index_type": settings.vector_index_type,
            "distance_metric": settings.vector_distance_metric,
        }


# Create a global instance for easy access
config_helper = ConfigHelper()