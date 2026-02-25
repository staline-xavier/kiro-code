"""
FastAPI main application module for RAG Application.
"""
import logging
import logging.config
import json
from datetime import datetime
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.database.connection import init_db
from app.utils.health import check_system_health
from app.api.routes import router as api_router
from app.api.monitoring import monitoring_router
from app.api.dependencies import initialize_dependencies, cleanup_dependencies
from app.core.error_handling import ErrorHandlingMiddleware
from app.core.audit_logging import audit_logger, AuditEventType, AuditEvent
from app.core.monitoring import metrics_collector

# Configure structured logging
def get_logging_config():
    """Get logging configuration based on environment settings."""
    # Determine console format and level from settings
    console_formatter = settings.console_log_format
    if console_formatter not in ["simple", "detailed", "json"]:
        console_formatter = "simple"
    
    console_level = settings.log_level.upper()
    if console_level not in ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]:
        console_level = "INFO"
    
    return {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "json": {
                "()": "pythonjsonlogger.jsonlogger.JsonFormatter",
                "format": "%(asctime)s %(name)s %(levelname)s %(message)s %(pathname)s %(lineno)d"
            },
            "simple": {
                "format": "%(asctime)s | %(levelname)-8s | %(name)-20s | %(message)s",
                "datefmt": "%H:%M:%S"
            },
            "detailed": {
                "format": "%(asctime)s | %(levelname)-8s | %(name)-25s | %(funcName)-15s | %(message)s",
                "datefmt": "%Y-%m-%d %H:%M:%S"
            }
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "level": console_level,
                "formatter": console_formatter,
                "stream": "ext://sys.stdout"
            },
            "file": {
                "class": "logging.handlers.RotatingFileHandler",
                "level": "INFO",
                "formatter": "json",
                "filename": "logs/app.log",
                "maxBytes": 10485760,  # 10MB
                "backupCount": 5
            },
            "audit": {
                "class": "logging.handlers.RotatingFileHandler",
                "level": "INFO",
                "formatter": "json",
                "filename": "logs/audit.log",
                "maxBytes": 10485760,  # 10MB
                "backupCount": 10
            }
        },
        "loggers": {
            "": {
                "handlers": ["console", "file"],
                "level": console_level,
                "propagate": False
            },
            "audit": {
                "handlers": ["audit"],
                "level": "INFO",
                "propagate": False
            },
            "uvicorn": {
                "handlers": ["console"],
                "level": "INFO",
                "propagate": False
            },
            "uvicorn.access": {
                "handlers": ["console"],
                "level": "WARNING",  # Reduce access log noise
                "propagate": False
            },
            # Reduce SQLAlchemy noise in console
            "sqlalchemy.engine": {
                "handlers": ["file"],  # Only log to file
                "level": "WARNING",
                "propagate": False
            },
            "sqlalchemy.pool": {
                "handlers": ["file"],  # Only log to file
                "level": "WARNING", 
                "propagate": False
            }
        }
    }

LOGGING_CONFIG = get_logging_config()

# Create logs directory
import os
os.makedirs("logs", exist_ok=True)

# Apply logging configuration
logging.config.dictConfig(LOGGING_CONFIG)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="RAG Application",
    description="Retrieval-Augmented Generation application with semantic document search",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Add error handling middleware (should be first)
app.add_middleware(ErrorHandlingMiddleware)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routes
app.include_router(api_router, prefix="/api/v1", tags=["RAG API"])
app.include_router(monitoring_router, prefix="/api/v1")

@app.on_event("startup")
async def startup_event():
    """Initialize database connection and dependencies on startup."""
    logger.info("Starting RAG Application...")
    
    # Log system startup
    from app.core.audit_logging import AuditEvent
    audit_logger.log_event(
        AuditEvent(
            event_id="startup",
            event_type=AuditEventType.SYSTEM_STARTUP,
            timestamp=datetime.now(),
            correlation_id="system-startup",
            user_context={"system": "rag-application"},
            resource_info={"version": "1.0.0"},
            operation_details={"operation": "system_startup"},
            outcome="success"
        )
    )
    
    # Initialize database
    await init_db()
    logger.info("Database initialized")
    
    # Initialize application dependencies
    await initialize_dependencies()
    logger.info("Application dependencies initialized")
    
    # Initialize metrics
    metrics_collector.set_gauge("system_startup_timestamp", datetime.now().timestamp())
    
    logger.info("RAG Application startup completed")

@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on application shutdown."""
    logger.info("Shutting down RAG Application...")
    
    # Log system shutdown
    audit_logger.log_event(
        AuditEvent(
            event_id="shutdown",
            event_type=AuditEventType.SYSTEM_SHUTDOWN,
            timestamp=datetime.now(),
            correlation_id="system-shutdown",
            user_context={"system": "rag-application"},
            resource_info={"version": "1.0.0"},
            operation_details={"operation": "system_shutdown"},
            outcome="success"
        )
    )
    
    # Cleanup dependencies
    await cleanup_dependencies()
    logger.info("Dependencies cleanup completed")
    
    logger.info("RAG Application shutdown completed")

@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "message": "RAG Application is running", 
        "version": "1.0.0",
        "docs": "/docs",
        "api": "/api/v1",
        "monitoring": "/api/v1/monitoring"
    }

@app.get("/health")
async def health_check():
    """Basic health check endpoint for monitoring."""
    return await check_system_health()