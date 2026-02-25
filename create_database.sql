-- Database setup script for RAG Application
-- Run this script as a PostgreSQL superuser to create the database and enable pgvector

-- Create database (if it doesn't exist)
-- Note: You may need to run this from psql command line as: CREATE DATABASE rag_db;

-- Connect to the rag_db database and run the following:
-- \c rag_db;

-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- Verify pgvector is installed
SELECT * FROM pg_extension WHERE extname = 'vector';

-- The application will create tables automatically when it starts
-- You can verify the setup by running: SELECT version();