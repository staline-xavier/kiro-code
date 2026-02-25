"""
Configuration settings for the RAG application.
"""
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings with environment variable support."""
    
    # Database settings
    database_url: str = "postgresql+asyncpg://postgres:Enilats@localhost:5432/rag_db"
    database_pool_size: int = 10
    database_max_overflow: int = 20
    database_pool_timeout: int = 30
    
    # Application settings
    app_name: str = "RAG Application"
    debug: bool = False
    
    # Logging settings
    log_level: str = "INFO"
    console_log_format: str = "simple"  # simple, detailed, or json
    
    # Security settings
    secret_key: str = "your-secret-key-change-in-production"
    
    # OpenAI API settings
    openai_api_key: Optional[str] = None
    openai_base_url: Optional[str] = None  # For custom OpenAI endpoints
    openai_timeout: int = 60  # Timeout in seconds
    
    # Embedding model settings
    embedding_model: str = "text-embedding-3-large"
    embedding_dimension: int = 3072
    embedding_batch_size: int = 100
    use_openai_embeddings: bool = True
    fallback_embedding_model: str = "all-mpnet-base-v2"
    fallback_embedding_dimension: int = 768
    
    # Tokenizer settings
    tokenizer_model: str = "gpt-3.5-turbo"  # Model for tiktoken tokenizer
    fallback_tokenizer_encoding: str = "cl100k_base"  # Fallback encoding
    
    # Document processing settings
    max_file_size_mb: int = 50
    supported_file_types: str = "pdf,docx,txt,md"  # Comma-separated
    
    # Chunking settings
    default_chunk_size: int = 600
    default_chunk_overlap: int = 120
    min_chunk_size: int = 100
    max_chunk_size: int = 1000
    
    # Search settings
    default_search_limit: int = 10
    default_similarity_threshold: float = 0.7
    max_context_chunks: int = 5
    enable_search_caching: bool = True
    search_cache_ttl_seconds: int = 300
    
    # Vector store settings
    vector_index_type: str = "hnsw"  # HNSW or IVFFlat
    vector_distance_metric: str = "cosine"  # cosine, l2, inner_product
    
    class Config:
        env_file = ".env"
        case_sensitive = False


settings = Settings()