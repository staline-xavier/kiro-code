-- Initialize database with pgvector extension and indexes
CREATE EXTENSION IF NOT EXISTS vector;

-- Create indexes for performance (will be created after tables are created by SQLAlchemy)
-- These will be applied when the application starts