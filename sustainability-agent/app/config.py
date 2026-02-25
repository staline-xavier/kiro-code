"""Configuration management for the sustainability agent.

This module defines the Settings class that loads configuration from environment
variables with sensible defaults for VertexAI, download, timeout, and retry settings.
"""

from typing import Optional
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables.
    
    This class defines all configuration for the sustainability agent including:
    - VertexAI configuration (project_id, location, search_engine_id, credentials_path)
    - Download configuration (download_dir, max_file_size)
    - Timeout and retry configuration (validation_timeout, download_timeout, max_retries, max_redirects)
    
    All settings can be overridden via environment variables with the SUSTAINABILITY_ prefix.
    """
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="SUSTAINABILITY_",
        case_sensitive=False,
        extra="ignore"
    )
    
    # VertexAI Configuration
    vertexai_project_id: str = Field(
        ...,
        description="Google Cloud project ID for VertexAI"
    )
    
    vertexai_location: str = Field(
        default="us-central1",
        description="Google Cloud location for VertexAI services"
    )
    
    vertexai_search_engine_id: str = Field(
        ...,
        description="VertexAI search engine ID for enterprise web search"
    )
    
    vertexai_credentials_path: Optional[str] = Field(
        default=None,
        description="Path to Google Cloud service account credentials JSON file"
    )
    
    # Download Configuration
    download_dir: str = Field(
        default="./downloads/sustainability_reports/",
        description="Directory path for storing downloaded PDF files"
    )
    
    max_file_size: int = Field(
        default=100_000_000,  # 100MB
        description="Maximum file size in bytes for downloads (default: 100MB)"
    )
    
    # Timeout Configuration
    validation_timeout: int = Field(
        default=10,
        description="Timeout in seconds for URL validation HEAD requests"
    )
    
    download_timeout: int = Field(
        default=300,
        description="Timeout in seconds for PDF download operations"
    )
    
    batch_timeout: int = Field(
        default=3600,
        description="Timeout in seconds for full batch processing (default: 1 hour)"
    )
    
    # Retry Configuration
    max_retries: int = Field(
        default=3,
        description="Maximum number of retry attempts for failed downloads"
    )
    
    max_redirects: int = Field(
        default=5,
        description="Maximum number of redirects to follow during URL validation"
    )
    
    # Search Configuration
    max_search_results: int = Field(
        default=10,
        description="Maximum number of search results to retrieve per company"
    )
    
    # Database Configuration
    database_url: str = Field(
        ...,
        description="PostgreSQL database connection URL"
    )
    
    # LLM Configuration
    llm_model: str = Field(
        default="gemini-pro",
        description="LLM model to use for query generation, selection, and metadata extraction"
    )
    
    llm_temperature: float = Field(
        default=0.0,
        description="Temperature for LLM generation (0.0 for deterministic)"
    )
    
    @field_validator("max_file_size")
    @classmethod
    def validate_max_file_size(cls, v: int) -> int:
        """Validate that max_file_size is positive."""
        if v <= 0:
            raise ValueError("max_file_size must be positive")
        return v
    
    @field_validator("validation_timeout", "download_timeout", "batch_timeout")
    @classmethod
    def validate_timeouts(cls, v: int) -> int:
        """Validate that timeout values are positive."""
        if v <= 0:
            raise ValueError("Timeout values must be positive")
        return v
    
    @field_validator("max_retries", "max_redirects", "max_search_results")
    @classmethod
    def validate_positive_integers(cls, v: int) -> int:
        """Validate that retry and redirect counts are non-negative."""
        if v < 0:
            raise ValueError("Retry, redirect, and search result counts must be non-negative")
        return v
    
    @field_validator("llm_temperature")
    @classmethod
    def validate_temperature(cls, v: float) -> float:
        """Validate that temperature is between 0.0 and 1.0."""
        if not 0.0 <= v <= 1.0:
            raise ValueError("llm_temperature must be between 0.0 and 1.0")
        return v


# Global settings instance
settings: Optional[Settings] = None


def get_settings() -> Settings:
    """Get or create the global settings instance.
    
    Returns:
        Settings: The application settings instance
        
    Raises:
        ValueError: If required configuration is missing or invalid
    """
    global settings
    if settings is None:
        settings = Settings()
    return settings
