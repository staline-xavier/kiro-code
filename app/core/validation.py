"""
Input validation middleware and utilities for the RAG application.
"""
import re
from typing import Any, Dict, List, Optional, Union
from pathlib import Path

from fastapi import HTTPException, status, UploadFile
from pydantic import BaseModel, validator, Field

from app.processing.exceptions import ValidationError, FileSizeError, UnsupportedFormatError


class FileValidationConfig:
    """Configuration for file validation."""
    
    SUPPORTED_EXTENSIONS = {'.pdf', '.txt', '.docx', '.md'}
    MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB
    MIN_FILE_SIZE = 1  # 1 byte
    MAX_FILENAME_LENGTH = 255
    
    # MIME type mappings
    MIME_TYPE_MAPPINGS = {
        'application/pdf': '.pdf',
        'text/plain': '.txt',
        'text/markdown': '.md',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document': '.docx',
        'application/msword': '.doc'  # Legacy format, not supported
    }


class SearchValidationConfig:
    """Configuration for search validation."""
    
    MIN_QUERY_LENGTH = 1
    MAX_QUERY_LENGTH = 1000
    MIN_LIMIT = 1
    MAX_LIMIT = 100
    MIN_THRESHOLD = 0.0
    MAX_THRESHOLD = 1.0
    MAX_CONTEXT_SIZE = 10


class DocumentUploadValidator:
    """Validator for document upload operations."""
    
    @staticmethod
    async def validate_file(file: UploadFile) -> Dict[str, Any]:
        """Validate uploaded file and return metadata."""
        if not file.filename:
            raise ValidationError(
                "No filename provided",
                error_code="MISSING_FILENAME"
            )
        
        # Validate filename length
        if len(file.filename) > FileValidationConfig.MAX_FILENAME_LENGTH:
            raise ValidationError(
                f"Filename too long (max {FileValidationConfig.MAX_FILENAME_LENGTH} characters)",
                error_code="FILENAME_TOO_LONG",
                details={"filename": file.filename, "length": len(file.filename)}
            )
        
        # Validate filename characters (basic security check)
        if not re.match(r'^[a-zA-Z0-9._\-\s()]+$', file.filename):
            raise ValidationError(
                "Filename contains invalid characters",
                error_code="INVALID_FILENAME_CHARACTERS",
                details={"filename": file.filename}
            )
        
        # Get file extension
        file_ext = Path(file.filename).suffix.lower()
        
        # Validate file extension
        if file_ext not in FileValidationConfig.SUPPORTED_EXTENSIONS:
            raise UnsupportedFormatError(
                f"Unsupported file type: {file_ext}",
                error_code="UNSUPPORTED_FILE_TYPE",
                details={
                    "provided_extension": file_ext,
                    "supported_extensions": list(FileValidationConfig.SUPPORTED_EXTENSIONS)
                }
            )
        
        # Read and validate file content
        file_content = await file.read()
        file_size = len(file_content)
        
        # Reset file pointer for later use
        await file.seek(0)
        
        # Validate file size
        if file_size < FileValidationConfig.MIN_FILE_SIZE:
            raise ValidationError(
                "File is empty",
                error_code="EMPTY_FILE",
                details={"file_size": file_size}
            )
        
        if file_size > FileValidationConfig.MAX_FILE_SIZE:
            raise FileSizeError(
                f"File size ({file_size} bytes) exceeds maximum allowed size ({FileValidationConfig.MAX_FILE_SIZE} bytes)",
                error_code="FILE_TOO_LARGE",
                details={
                    "file_size": file_size,
                    "max_size": FileValidationConfig.MAX_FILE_SIZE
                }
            )
        
        # Validate MIME type if available
        if hasattr(file, 'content_type') and file.content_type:
            expected_ext = FileValidationConfig.MIME_TYPE_MAPPINGS.get(file.content_type)
            if expected_ext and expected_ext != file_ext:
                raise ValidationError(
                    f"File extension {file_ext} doesn't match MIME type {file.content_type}",
                    error_code="MIME_TYPE_MISMATCH",
                    details={
                        "file_extension": file_ext,
                        "mime_type": file.content_type,
                        "expected_extension": expected_ext
                    }
                )
        
        return {
            "filename": file.filename,
            "file_extension": file_ext,
            "file_size": file_size,
            "mime_type": getattr(file, 'content_type', None)
        }


class SearchRequestValidator:
    """Validator for search requests."""
    
    @staticmethod
    def validate_query(query: str) -> str:
        """Validate search query."""
        if not query or not query.strip():
            raise ValidationError(
                "Search query cannot be empty",
                error_code="EMPTY_QUERY"
            )
        
        query = query.strip()
        
        if len(query) < SearchValidationConfig.MIN_QUERY_LENGTH:
            raise ValidationError(
                f"Query too short (minimum {SearchValidationConfig.MIN_QUERY_LENGTH} characters)",
                error_code="QUERY_TOO_SHORT",
                details={"query_length": len(query), "min_length": SearchValidationConfig.MIN_QUERY_LENGTH}
            )
        
        if len(query) > SearchValidationConfig.MAX_QUERY_LENGTH:
            raise ValidationError(
                f"Query too long (maximum {SearchValidationConfig.MAX_QUERY_LENGTH} characters)",
                error_code="QUERY_TOO_LONG",
                details={"query_length": len(query), "max_length": SearchValidationConfig.MAX_QUERY_LENGTH}
            )
        
        # Check for potentially malicious patterns
        suspicious_patterns = [
            r'<script',
            r'javascript:',
            r'data:',
            r'vbscript:',
            r'onload=',
            r'onerror='
        ]
        
        for pattern in suspicious_patterns:
            if re.search(pattern, query, re.IGNORECASE):
                raise ValidationError(
                    "Query contains potentially malicious content",
                    error_code="MALICIOUS_QUERY_CONTENT",
                    details={"detected_pattern": pattern}
                )
        
        return query
    
    @staticmethod
    def validate_limit(limit: int) -> int:
        """Validate search result limit."""
        if limit < SearchValidationConfig.MIN_LIMIT:
            raise ValidationError(
                f"Limit too small (minimum {SearchValidationConfig.MIN_LIMIT})",
                error_code="LIMIT_TOO_SMALL",
                details={"provided_limit": limit, "min_limit": SearchValidationConfig.MIN_LIMIT}
            )
        
        if limit > SearchValidationConfig.MAX_LIMIT:
            raise ValidationError(
                f"Limit too large (maximum {SearchValidationConfig.MAX_LIMIT})",
                error_code="LIMIT_TOO_LARGE",
                details={"provided_limit": limit, "max_limit": SearchValidationConfig.MAX_LIMIT}
            )
        
        return limit
    
    @staticmethod
    def validate_threshold(threshold: float) -> float:
        """Validate similarity threshold."""
        if threshold < SearchValidationConfig.MIN_THRESHOLD:
            raise ValidationError(
                f"Threshold too low (minimum {SearchValidationConfig.MIN_THRESHOLD})",
                error_code="THRESHOLD_TOO_LOW",
                details={"provided_threshold": threshold, "min_threshold": SearchValidationConfig.MIN_THRESHOLD}
            )
        
        if threshold > SearchValidationConfig.MAX_THRESHOLD:
            raise ValidationError(
                f"Threshold too high (maximum {SearchValidationConfig.MAX_THRESHOLD})",
                error_code="THRESHOLD_TOO_HIGH",
                details={"provided_threshold": threshold, "max_threshold": SearchValidationConfig.MAX_THRESHOLD}
            )
        
        return threshold
    
    @staticmethod
    def validate_context_size(context_size: int) -> int:
        """Validate context size for result expansion."""
        if context_size < 1:
            raise ValidationError(
                "Context size must be at least 1",
                error_code="CONTEXT_SIZE_TOO_SMALL",
                details={"provided_context_size": context_size}
            )
        
        if context_size > SearchValidationConfig.MAX_CONTEXT_SIZE:
            raise ValidationError(
                f"Context size too large (maximum {SearchValidationConfig.MAX_CONTEXT_SIZE})",
                error_code="CONTEXT_SIZE_TOO_LARGE",
                details={"provided_context_size": context_size, "max_context_size": SearchValidationConfig.MAX_CONTEXT_SIZE}
            )
        
        return context_size


class UUIDValidator:
    """Validator for UUID strings."""
    
    @staticmethod
    def validate_uuid(uuid_string: str, field_name: str = "ID") -> str:
        """Validate UUID format."""
        import uuid
        
        try:
            uuid.UUID(uuid_string)
            return uuid_string
        except ValueError:
            raise ValidationError(
                f"Invalid {field_name} format",
                error_code="INVALID_UUID_FORMAT",
                details={"provided_value": uuid_string, "field_name": field_name}
            )


# Pydantic models for request validation
class SearchRequestModel(BaseModel):
    """Pydantic model for search request validation."""
    
    query: str = Field(..., min_length=1, max_length=1000)
    limit: int = Field(default=10, ge=1, le=100)
    threshold: float = Field(default=0.7, ge=0.0, le=1.0)
    document_ids: Optional[List[str]] = Field(default=None)
    
    @validator('query')
    def validate_query_content(cls, v):
        return SearchRequestValidator.validate_query(v)
    
    @validator('document_ids')
    def validate_document_ids(cls, v):
        if v is not None:
            for doc_id in v:
                UUIDValidator.validate_uuid(doc_id, "document_id")
        return v


class ContextRequestModel(BaseModel):
    """Pydantic model for context request validation."""
    
    context_size: int = Field(default=5, ge=1, le=10)
    
    @validator('context_size')
    def validate_context_size_value(cls, v):
        return SearchRequestValidator.validate_context_size(v)


def validate_request_size(content_length: Optional[int], max_size: int = 100 * 1024 * 1024):
    """Validate request content length."""
    if content_length and content_length > max_size:
        raise ValidationError(
            f"Request too large (maximum {max_size} bytes)",
            error_code="REQUEST_TOO_LARGE",
            details={"content_length": content_length, "max_size": max_size}
        )


def sanitize_filename(filename: str) -> str:
    """Sanitize filename for safe storage."""
    # Remove path separators and other potentially dangerous characters
    sanitized = re.sub(r'[<>:"/\\|?*]', '_', filename)
    
    # Limit length
    if len(sanitized) > FileValidationConfig.MAX_FILENAME_LENGTH:
        name, ext = Path(sanitized).stem, Path(sanitized).suffix
        max_name_length = FileValidationConfig.MAX_FILENAME_LENGTH - len(ext)
        sanitized = name[:max_name_length] + ext
    
    return sanitized


def validate_json_payload(payload: Dict[str, Any], max_depth: int = 10) -> Dict[str, Any]:
    """Validate JSON payload structure and depth."""
    def check_depth(obj, current_depth=0):
        if current_depth > max_depth:
            raise ValidationError(
                f"JSON payload too deeply nested (maximum depth: {max_depth})",
                error_code="JSON_TOO_DEEP",
                details={"max_depth": max_depth, "current_depth": current_depth}
            )
        
        if isinstance(obj, dict):
            for value in obj.values():
                check_depth(value, current_depth + 1)
        elif isinstance(obj, list):
            for item in obj:
                check_depth(item, current_depth + 1)
    
    check_depth(payload)
    return payload