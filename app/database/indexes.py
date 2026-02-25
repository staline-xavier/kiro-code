"""
Database indexes for performance optimization.
This module contains index creation statements that will be applied after table creation.
"""

# Index creation statements for PostgreSQL with pgvector
PERFORMANCE_INDEXES = [
    # Document indexes
    "CREATE INDEX IF NOT EXISTS idx_documents_upload_date ON documents(upload_date);",
    "CREATE INDEX IF NOT EXISTS idx_documents_processing_status ON documents(processing_status);",
    "CREATE INDEX IF NOT EXISTS idx_documents_file_type ON documents(file_type);",
    
    # Document chunks indexes
    "CREATE INDEX IF NOT EXISTS idx_document_chunks_document_id ON document_chunks(document_id);",
    "CREATE INDEX IF NOT EXISTS idx_document_chunks_chunk_index ON document_chunks(chunk_index);",
    
    # Vector similarity index using HNSW for fast approximate nearest neighbor search
    "CREATE INDEX IF NOT EXISTS idx_document_chunks_embedding ON document_chunks USING hnsw (embedding vector_cosine_ops);",
    
    # Composite indexes for common queries
    "CREATE INDEX IF NOT EXISTS idx_document_chunks_doc_id_chunk_idx ON document_chunks(document_id, chunk_index);",
]


async def create_performance_indexes(connection):
    """Create performance indexes for the database."""
    from sqlalchemy import text
    
    for index_sql in PERFORMANCE_INDEXES:
        try:
            await connection.execute(text(index_sql))
        except Exception as e:
            print(f"Warning: Could not create index: {e}")
            # Continue with other indexes even if one fails