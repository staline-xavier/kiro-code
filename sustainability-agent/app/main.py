"""FastAPI application for the sustainability agent.

This module initializes the FastAPI application, configures logging,
registers routes and error handlers, and validates configuration on startup.
"""

import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .api.routes import router
from .api.error_handlers import register_error_handlers
from .utils.logging import get_logger, log_with_context


logger = get_logger(__name__)


async def validate_configuration():
    """Validate application configuration on startup.
    
    This function validates:
    - VertexAI credentials are accessible
    - Database connection is valid
    - Download directory exists or can be created
    
    Raises:
        ValueError: If configuration is invalid or missing
        RuntimeError: If required resources cannot be accessed
    
    Requirements: 16.4
    """
    settings = get_settings()
    
    logger.info("Validating application configuration...")
    
    # Validate VertexAI credentials
    if settings.vertexai_credentials_path:
        credentials_path = Path(settings.vertexai_credentials_path)
        if not credentials_path.exists():
            error_msg = f"VertexAI credentials file not found: {settings.vertexai_credentials_path}"
            logger.error(error_msg)
            raise ValueError(error_msg)
        
        if not credentials_path.is_file():
            error_msg = f"VertexAI credentials path is not a file: {settings.vertexai_credentials_path}"
            logger.error(error_msg)
            raise ValueError(error_msg)
        
        logger.info(f"VertexAI credentials validated: {settings.vertexai_credentials_path}")
    else:
        # If no credentials path is provided, assume using default credentials
        logger.info("Using default Google Cloud credentials (no explicit credentials path provided)")
    
    # Validate VertexAI project configuration
    if not settings.vertexai_project_id:
        error_msg = "VertexAI project ID is required but not configured"
        logger.error(error_msg)
        raise ValueError(error_msg)
    
    if not settings.vertexai_search_engine_id:
        error_msg = "VertexAI search engine ID is required but not configured"
        logger.error(error_msg)
        raise ValueError(error_msg)
    
    logger.info(
        f"VertexAI configuration validated: project_id={settings.vertexai_project_id}, "
        f"location={settings.vertexai_location}, search_engine_id={settings.vertexai_search_engine_id}"
    )
    
    # Validate database configuration
    if not settings.database_url:
        error_msg = "Database URL is required but not configured"
        logger.error(error_msg)
        raise ValueError(error_msg)
    
    # Test database connection
    try:
        from .database.session import test_connection
        await test_connection()
        logger.info("Database connection validated successfully")
    except Exception as e:
        error_msg = f"Failed to connect to database: {str(e)}"
        logger.error(error_msg)
        raise RuntimeError(error_msg) from e
    
    # Create download directory if it doesn't exist
    download_dir = Path(settings.download_dir)
    try:
        download_dir.mkdir(parents=True, exist_ok=True)
        logger.info(f"Download directory validated/created: {settings.download_dir}")
    except Exception as e:
        error_msg = f"Failed to create download directory {settings.download_dir}: {str(e)}"
        logger.error(error_msg)
        raise RuntimeError(error_msg) from e
    
    # Verify download directory is writable
    test_file = download_dir / ".write_test"
    try:
        test_file.touch()
        test_file.unlink()
        logger.info("Download directory is writable")
    except Exception as e:
        error_msg = f"Download directory is not writable: {settings.download_dir}"
        logger.error(error_msg)
        raise RuntimeError(error_msg) from e
    
    logger.info("Configuration validation completed successfully")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for startup and shutdown events.
    
    This function runs on application startup to validate configuration
    and prepare resources. It also handles cleanup on shutdown.
    
    Args:
        app: FastAPI application instance
    
    Yields:
        None
    
    Requirements: 19.3, 16.4
    """
    # Startup
    logger.info("Starting sustainability agent application...")
    
    try:
        # Validate configuration on startup
        await validate_configuration()
        logger.info("Application startup completed successfully")
    except Exception as e:
        logger.error(f"Application startup failed: {str(e)}")
        # Fail fast with descriptive error
        sys.exit(1)
    
    yield
    
    # Shutdown
    logger.info("Shutting down sustainability agent application...")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application.
    
    This function:
    - Initializes the FastAPI app with metadata
    - Configures logging
    - Registers API routes
    - Registers error handlers
    - Adds CORS middleware if needed
    - Sets up startup validation
    
    Returns:
        FastAPI: Configured FastAPI application instance
    
    Requirements: 19.3
    """
    # Initialize FastAPI app
    app = FastAPI(
        title="Sustainability Agent API",
        description="AI agent for discovering and downloading sustainability reports using VertexAI and LangGraph",
        version="1.0.0",
        lifespan=lifespan
    )
    
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout)
        ]
    )
    
    # Include API routes
    app.include_router(router)
    logger.info("API routes registered")
    
    # Register error handlers
    register_error_handlers(app)
    
    # Add CORS middleware (configure as needed for your deployment)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Configure appropriately for production
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    logger.info("CORS middleware configured")
    
    return app


# Create the application instance
app = create_app()


@app.get("/health", tags=["health"])
async def health_check():
    """Health check endpoint.
    
    Returns:
        dict: Health status
    """
    return {"status": "healthy", "service": "sustainability-agent"}
