"""
Data models for document processing.
"""
from dataclasses import dataclass, field
from typing import Dict, Any, Optional, List
from datetime import datetime


def get_default_chunk_size():
    """Get default chunk size from settings."""
    from app.core.config import settings
    return settings.default_chunk_size


def get_default_chunk_overlap():
    """Get default chunk overlap from settings."""
    from app.core.config import settings
    return settings.default_chunk_overlap


def get_default_min_chunk_size():
    """Get default min chunk size from settings."""
    from app.core.config import settings
    return settings.min_chunk_size


def get_default_max_chunk_size():
    """Get default max chunk size from settings."""
    from app.core.config import settings
    return settings.max_chunk_size


def get_default_embedding_model():
    """Get default embedding model from settings."""
    from app.core.config import settings
    return settings.embedding_model


def get_default_embedding_dimension():
    """Get default embedding dimension from settings."""
    from app.core.config import settings
    return settings.embedding_dimension


def get_default_embedding_batch_size():
    """Get default embedding batch size from settings."""
    from app.core.config import settings
    return settings.embedding_batch_size


def get_default_fallback_model():
    """Get default fallback model from settings."""
    from app.core.config import settings
    return settings.fallback_embedding_model


def get_default_use_openai():
    """Get default use OpenAI setting from settings."""
    from app.core.config import settings
    return settings.use_openai_embeddings


@dataclass
class DocumentContent:
    """Unified data model for parsed document content."""
    text: str
    title: Optional[str] = None
    metadata: Dict[str, Any] = None
    file_type: str = ""
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


@dataclass
class DocumentChunk:
    """Data model for document chunks with metadata."""
    content: str
    chunk_index: int
    token_count: int
    metadata: Dict[str, Any] = None
    document_id: Optional[str] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


@dataclass
class DocumentMetadata:
    """Document metadata extracted during parsing."""
    title: Optional[str] = None
    author: Optional[str] = None
    creation_date: Optional[datetime] = None
    modification_date: Optional[datetime] = None
    page_count: Optional[int] = None
    word_count: Optional[int] = None
    language: Optional[str] = None
    file_size: Optional[int] = None
    additional_metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.additional_metadata is None:
            self.additional_metadata = {}
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert metadata to dictionary format."""
        result = {}
        for key, value in self.__dict__.items():
            if value is not None:
                if isinstance(value, datetime):
                    result[key] = value.isoformat()
                else:
                    result[key] = value
        return result


@dataclass
class ChunkingConfig:
    """Configuration for document chunking."""
    chunk_size: int = field(default_factory=get_default_chunk_size)
    overlap: int = field(default_factory=get_default_chunk_overlap)
    respect_sentence_boundaries: bool = True
    min_chunk_size: int = field(default_factory=get_default_min_chunk_size)
    max_chunk_size: int = field(default_factory=get_default_max_chunk_size)


@dataclass
class EmbeddingConfig:
    """Configuration for embedding generation."""
    model_name: str = field(default_factory=get_default_embedding_model)
    dimension: int = field(default_factory=get_default_embedding_dimension)
    batch_size: int = field(default_factory=get_default_embedding_batch_size)
    normalize: bool = True
    fallback_model: str = field(default_factory=get_default_fallback_model)
    use_openai: bool = field(default_factory=get_default_use_openai)