"""
Health check utilities for the RAG application.
"""
from sqlalchemy import text
from app.database.connection import AsyncSessionLocal


async def check_database_health():
    """Check if database connection is healthy."""
    try:
        async with AsyncSessionLocal() as session:
            # Test basic database connectivity
            result = await session.execute(text("SELECT 1"))
            result.fetchone()
            
            # Test pgvector extension
            await session.execute(text("SELECT 1 FROM pg_extension WHERE extname = 'vector'"))
            
            return {"status": "healthy", "database": "connected", "pgvector": "enabled"}
    except Exception as e:
        return {"status": "unhealthy", "database": "disconnected", "error": str(e)}


async def check_system_health():
    """Comprehensive system health check."""
    health_status = {
        "application": "RAG Application",
        "version": "1.0.0",
        "status": "healthy"
    }
    
    # Check database
    db_health = await check_database_health()
    health_status["database"] = db_health
    
    if db_health["status"] != "healthy":
        health_status["status"] = "degraded"
    
    return health_status