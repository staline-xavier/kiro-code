#!/usr/bin/env python3
"""
Reset database script - drops all tables and recreates them.
Use this when you need to reset the database schema.
"""

import asyncio
import sys
from sqlalchemy import text
from app.database.connection import engine, Base
from app.core.config import settings

async def reset_database():
    """Drop all tables and recreate them."""
    try:
        async with engine.begin() as conn:
            print("Dropping existing tables...")
            
            # Drop tables if they exist
            await conn.execute(text("DROP TABLE IF EXISTS document_chunks CASCADE"))
            await conn.execute(text("DROP TABLE IF EXISTS documents CASCADE"))
            await conn.execute(text("DROP TABLE IF EXISTS alembic_version CASCADE"))
            
            print("Tables dropped successfully")
            
            # Enable pgvector extension
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            print("pgvector extension enabled")
            
        print("Database reset completed!")
        print("Now run: alembic upgrade head")
        
    except Exception as e:
        print(f"Database reset failed: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    sys.exit(asyncio.run(reset_database()))