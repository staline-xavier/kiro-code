"""
Custom exceptions for document processing and system operations.
"""
from typing import Optional, Dict, Any
import uuid


class BaseRAGException(Exception):
    """Base exception for all RAG application errors."""
    
    def __init__(
        self, 
        message: str, 
        error_code: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        correlation_id: Optional[str] = None
    ):
        super().__init__(message)
        self.message = message
        self.error_code = error_code or self.__class__.__name__
        self.details = details or {}
        self.correlation_id = correlation_id or str(uuid.uuid4())


class DocumentProcessingError(BaseRAGException):
    """Base exception for document processing errors."""
    pass


class UnsupportedFormatError(DocumentProcessingError):
    """Exception raised when document format is not supported."""
    pass


class ChunkingError(DocumentProcessingError):
    """Exception raised during document chunking."""
    pass


class ValidationError(DocumentProcessingError):
    """Exception raised during document validation."""
    pass


class FileSizeError(DocumentProcessingError):
    """Exception raised when file size exceeds limits."""
    pass


class FileCorruptionError(DocumentProcessingError):
    """Exception raised when file is corrupted or malformed."""
    pass


class EncodingError(DocumentProcessingError):
    """Exception raised when file encoding cannot be determined."""
    pass


class EmbeddingGenerationError(BaseRAGException):
    """Exception raised during embedding generation."""
    pass


class EmbeddingServiceUnavailableError(EmbeddingGenerationError):
    """Exception raised when embedding service is unavailable."""
    pass


class EmbeddingDimensionMismatchError(EmbeddingGenerationError):
    """Exception raised when embedding dimensions don't match expected values."""
    pass


class VectorStoreError(BaseRAGException):
    """Base exception for vector store operations."""
    pass


class DatabaseConnectionError(VectorStoreError):
    """Exception raised when database connection fails."""
    pass


class DatabaseTimeoutError(VectorStoreError):
    """Exception raised when database operations timeout."""
    pass


class DatabaseConstraintError(VectorStoreError):
    """Exception raised when database constraints are violated."""
    pass


class SearchEngineError(BaseRAGException):
    """Base exception for search engine operations."""
    pass


class QueryValidationError(SearchEngineError):
    """Exception raised when search query is invalid."""
    pass


class SearchTimeoutError(SearchEngineError):
    """Exception raised when search operations timeout."""
    pass


class APIError(BaseRAGException):
    """Base exception for API-related errors."""
    pass


class AuthenticationError(APIError):
    """Exception raised for authentication failures."""
    pass


class AuthorizationError(APIError):
    """Exception raised for authorization failures."""
    pass


class RateLimitError(APIError):
    """Exception raised when rate limits are exceeded."""
    pass


class SystemError(BaseRAGException):
    """Base exception for system-level errors."""
    pass


class ConfigurationError(SystemError):
    """Exception raised for configuration-related errors."""
    pass


class ResourceExhaustionError(SystemError):
    """Exception raised when system resources are exhausted."""
    pass