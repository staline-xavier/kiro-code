"""Tests for FastAPI application startup and configuration validation.

This module tests the main application initialization, configuration validation,
and startup behavior.
"""

import pytest
from pathlib import Path
from unittest.mock import patch, AsyncMock, MagicMock
from fastapi.testclient import TestClient


@pytest.fixture
def mock_settings():
    """Mock settings for testing."""
    from app.config import Settings
    
    return Settings(
        vertexai_project_id="test-project",
        vertexai_location="us-central1",
        vertexai_search_engine_id="test-engine",
        vertexai_credentials_path=None,  # Use default credentials
        download_dir="./test_downloads/",
        database_url="postgresql+asyncpg://test:test@localhost:5432/test_db",
        max_file_size=100_000_000,
        validation_timeout=10,
        download_timeout=300,
        batch_timeout=3600,
        max_retries=3,
        max_redirects=5,
        max_search_results=10,
        llm_model="gemini-pro",
        llm_temperature=0.0
    )


@pytest.mark.asyncio
async def test_validate_configuration_success(mock_settings, tmp_path):
    """Test successful configuration validation."""
    from app.main import validate_configuration
    
    # Update download_dir to use tmp_path
    mock_settings.download_dir = str(tmp_path / "downloads")
    
    with patch("app.main.get_settings", return_value=mock_settings):
        with patch("app.database.session.test_connection", new_callable=AsyncMock) as mock_test_conn:
            # Should not raise any exceptions
            await validate_configuration()
            
            # Verify database connection was tested
            mock_test_conn.assert_called_once()
            
            # Verify download directory was created
            assert Path(mock_settings.download_dir).exists()


@pytest.mark.asyncio
async def test_validate_configuration_missing_credentials_file(mock_settings):
    """Test validation fails when credentials file doesn't exist."""
    from app.main import validate_configuration
    
    # Set a non-existent credentials path
    mock_settings.vertexai_credentials_path = "/nonexistent/credentials.json"
    
    with patch("app.main.get_settings", return_value=mock_settings):
        with pytest.raises(ValueError, match="VertexAI credentials file not found"):
            await validate_configuration()


@pytest.mark.asyncio
async def test_validate_configuration_missing_project_id(mock_settings):
    """Test validation fails when project ID is missing."""
    from app.main import validate_configuration
    
    # Clear project ID
    mock_settings.vertexai_project_id = ""
    
    with patch("app.main.get_settings", return_value=mock_settings):
        with pytest.raises(ValueError, match="VertexAI project ID is required"):
            await validate_configuration()


@pytest.mark.asyncio
async def test_validate_configuration_missing_search_engine_id(mock_settings):
    """Test validation fails when search engine ID is missing."""
    from app.main import validate_configuration
    
    # Clear search engine ID
    mock_settings.vertexai_search_engine_id = ""
    
    with patch("app.main.get_settings", return_value=mock_settings):
        with pytest.raises(ValueError, match="VertexAI search engine ID is required"):
            await validate_configuration()


@pytest.mark.asyncio
async def test_validate_configuration_database_connection_failure(mock_settings, tmp_path):
    """Test validation fails when database connection fails."""
    from app.main import validate_configuration
    
    # Update download_dir to use tmp_path
    mock_settings.download_dir = str(tmp_path / "downloads")
    
    with patch("app.main.get_settings", return_value=mock_settings):
        with patch("app.database.session.test_connection", new_callable=AsyncMock) as mock_test_conn:
            # Simulate database connection failure
            mock_test_conn.side_effect = Exception("Connection refused")
            
            with pytest.raises(RuntimeError, match="Failed to connect to database"):
                await validate_configuration()


@pytest.mark.asyncio
async def test_validate_configuration_download_dir_not_writable(mock_settings, tmp_path):
    """Test validation fails when download directory is not writable."""
    from app.main import validate_configuration
    
    # Create a directory and make it read-only
    download_dir = tmp_path / "readonly_dir"
    download_dir.mkdir()
    
    # Make the directory read-only (this test may behave differently on Windows)
    import os
    import stat
    
    # Remove write permissions
    os.chmod(download_dir, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
    
    mock_settings.download_dir = str(download_dir)
    
    try:
        with patch("app.main.get_settings", return_value=mock_settings):
            with patch("app.database.session.test_connection", new_callable=AsyncMock):
                # On Windows, this might not raise an error, so we'll skip if it doesn't
                try:
                    await validate_configuration()
                    # If we get here on Unix-like systems, the test should fail
                    import platform
                    if platform.system() != "Windows":
                        pytest.fail("Expected RuntimeError for non-writable directory")
                except RuntimeError as e:
                    assert "not writable" in str(e)
    finally:
        # Restore write permissions for cleanup
        os.chmod(download_dir, stat.S_IWUSR | stat.S_IRUSR)


def test_create_app():
    """Test FastAPI application creation."""
    from app.main import create_app
    
    # Mock the lifespan to avoid startup validation
    with patch("app.main.lifespan"):
        app = create_app()
        
        # Verify app is created
        assert app is not None
        assert app.title == "Sustainability Agent API"
        assert app.version == "1.0.0"


def test_health_endpoint():
    """Test health check endpoint."""
    from app.main import app
    
    # Mock the lifespan to avoid startup validation
    with patch("app.main.lifespan"):
        client = TestClient(app)
        response = client.get("/health")
        
        assert response.status_code == 200
        assert response.json() == {
            "status": "healthy",
            "service": "sustainability-agent"
        }


@pytest.mark.asyncio
async def test_validate_configuration_with_valid_credentials_file(mock_settings, tmp_path):
    """Test validation succeeds with valid credentials file."""
    from app.main import validate_configuration
    
    # Create a temporary credentials file
    credentials_file = tmp_path / "credentials.json"
    credentials_file.write_text('{"type": "service_account"}')
    
    mock_settings.vertexai_credentials_path = str(credentials_file)
    mock_settings.download_dir = str(tmp_path / "downloads")
    
    with patch("app.main.get_settings", return_value=mock_settings):
        with patch("app.database.session.test_connection", new_callable=AsyncMock):
            # Should not raise any exceptions
            await validate_configuration()
