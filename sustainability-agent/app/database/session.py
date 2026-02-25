"""
Database session management for the sustainability agent.

This module provides async SQLAlchemy engine configuration with connection pooling
and async session factory for database operations.
"""
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy import text


# Module-level variables that will be initialized when get_settings() is called
engine = None
AsyncSessionLocal = None


def init_engine(database_url: str):
    """Initialize the database engine and session factory.
    
    This should be called once during application startup with the database URL
    from the settings.
    
    Args:
        database_url: PostgreSQL database connection URL
    """
    global engine, AsyncSessionLocal
    
    if engine is None:
        # Create async engine with connection pooling
        engine = create_async_engine(
            database_url,
            pool_size=10,  # Number of connections to maintain in the pool
            max_overflow=20,  # Maximum number of connections that can be created beyond pool_size
            pool_timeout=30,  # Timeout in seconds for getting a connection from the pool
            pool_pre_ping=True,  # Verify connections before using them
            echo=False  # Set to True for SQL query logging during development
        )
        
        # Create async session factory
        AsyncSessionLocal = async_sessionmaker(
            engine,
            class_=AsyncSession,
            expire_on_commit=False,  # Prevent lazy-loading issues after commit
            autocommit=False,
            autoflush=False
        )


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency to get database session.
    
    This function provides an async context manager for database sessions.
    It ensures proper cleanup of database connections after use.
    
    Yields:
        AsyncSession: An async SQLAlchemy session
        
    Example:
        async for session in get_db():
            result = await session.execute(select(Company))
            companies = result.scalars().all()
    
    Raises:
        RuntimeError: If engine has not been initialized
    """
    if AsyncSessionLocal is None:
        raise RuntimeError("Database engine not initialized. Call init_engine() first.")
    
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


async def init_db():
    """Initialize database connection and verify connectivity.
    
    This function should be called on application startup to:
    - Verify database connectivity
    - Ensure required extensions are available
    
    Note: Table creation is handled by Alembic migrations, not here.
    
    Raises:
        RuntimeError: If engine has not been initialized
        Exception: If database connection fails
    """
    if engine is None:
        raise RuntimeError("Database engine not initialized. Call init_engine() first.")
    
    async with engine.begin() as conn:
        # Verify database connectivity
        await conn.execute(text("SELECT 1"))


async def test_connection():
    """Test database connection.
    
    This function verifies that the database is accessible and responsive.
    It initializes the engine if not already initialized and tests connectivity.
    
    Raises:
        RuntimeError: If database connection fails
    """
    from ..config import get_settings
    
    settings = get_settings()
    
    # Initialize engine if not already done
    if engine is None:
        init_engine(settings.database_url)
    
    # Test connection
    try:
        async with engine.begin() as conn:
            await conn.execute(text("SELECT 1"))
    except Exception as e:
        raise RuntimeError(f"Database connection test failed: {str(e)}") from e


async def close_db():
    """Close database connections and dispose of the engine.
    
    This function should be called on application shutdown to properly
    clean up database resources.
    """
    global engine, AsyncSessionLocal
    if engine is not None:
        await engine.dispose()
        engine = None
        AsyncSessionLocal = None
