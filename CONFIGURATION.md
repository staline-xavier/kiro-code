# RAG Application Configuration Guide

This document describes all the configuration options available for the RAG application. All settings can be configured via environment variables in the `.env` file.

## Quick Start

1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```

2. Edit `.env` with your specific values, especially:
   - `DATABASE_URL` - Your PostgreSQL connection string
   - `OPENAI_API_KEY` - Your OpenAI API key (if using OpenAI embeddings)

3. Start the application:
   ```bash
   uvicorn app.main:app --reload
   ```

## Configuration Categories

### 🗄️ Database Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `postgresql+asyncpg://rag_user:rag_password@localhost:5432/rag_db` | PostgreSQL connection string |
| `DATABASE_POOL_SIZE` | `10` | Connection pool size |
| `DATABASE_MAX_OVERFLOW` | `20` | Maximum pool overflow |
| `DATABASE_POOL_TIMEOUT` | `30` | Pool timeout in seconds |

### 🚀 Application Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `APP_NAME` | `RAG Application` | Application name |
| `DEBUG` | `false` | Enable debug mode |
| `SECRET_KEY` | `your-secret-key-change-in-production` | Secret key for security |

### 📝 Logging Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `LOG_LEVEL` | `INFO` | Console log level (DEBUG, INFO, WARNING, ERROR, CRITICAL) |
| `CONSOLE_LOG_FORMAT` | `simple` | Console log format (simple, detailed, json) |

### 🤖 OpenAI API Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | `None` | **Required for OpenAI embeddings** - Your OpenAI API key |
| `OPENAI_BASE_URL` | `None` | Optional custom OpenAI endpoint |
| `OPENAI_TIMEOUT` | `60` | API timeout in seconds |

### 🧠 Embedding Model Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `EMBEDDING_MODEL` | `text-embedding-3-large` | Primary embedding model |
| `EMBEDDING_DIMENSION` | `3072` | Embedding vector dimension |
| `EMBEDDING_BATCH_SIZE` | `100` | Batch size for embedding generation |
| `USE_OPENAI_EMBEDDINGS` | `true` | Use OpenAI embeddings (vs local models) |
| `FALLBACK_EMBEDDING_MODEL` | `all-mpnet-base-v2` | Fallback model when OpenAI fails |
| `FALLBACK_EMBEDDING_DIMENSION` | `768` | Fallback model dimension |

### 🔤 Tokenizer Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `TOKENIZER_MODEL` | `gpt-3.5-turbo` | Model for tiktoken tokenizer |
| `FALLBACK_TOKENIZER_ENCODING` | `cl100k_base` | Fallback encoding when model fails |

### 📄 Document Processing Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `MAX_FILE_SIZE_MB` | `50` | Maximum file size in MB |
| `SUPPORTED_FILE_TYPES` | `pdf,docx,txt,md` | Comma-separated supported file types |

### ✂️ Chunking Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `DEFAULT_CHUNK_SIZE` | `600` | Default chunk size in tokens |
| `DEFAULT_CHUNK_OVERLAP` | `120` | Default overlap between chunks |
| `MIN_CHUNK_SIZE` | `100` | Minimum allowed chunk size |
| `MAX_CHUNK_SIZE` | `1000` | Maximum allowed chunk size |

### 🔍 Search Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `DEFAULT_SEARCH_LIMIT` | `10` | Default number of search results |
| `DEFAULT_SIMILARITY_THRESHOLD` | `0.7` | Default similarity threshold (0.0-1.0) |
| `MAX_CONTEXT_CHUNKS` | `5` | Maximum context chunks around results |
| `ENABLE_SEARCH_CACHING` | `true` | Enable search result caching |
| `SEARCH_CACHE_TTL_SECONDS` | `300` | Cache time-to-live in seconds |

### 🗂️ Vector Store Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `VECTOR_INDEX_TYPE` | `hnsw` | Vector index type (hnsw, ivfflat) |
| `VECTOR_DISTANCE_METRIC` | `cosine` | Distance metric (cosine, l2, inner_product) |

## Logging Format Examples

### Simple Format (Default)
```
18:45:54 | INFO     | app.main             | Application starting...
18:45:54 | WARNING  | app.database         | Connection retry attempt 1
18:45:54 | ERROR    | app.processing       | Failed to process document
```

### Detailed Format
```
2026-01-26 18:45:54 | INFO     | app.main                  | startup_event      | Application starting...
2026-01-26 18:45:54 | WARNING  | app.database              | connect            | Connection retry attempt 1
2026-01-26 18:45:54 | ERROR    | app.processing            | process_document   | Failed to process document
```

### JSON Format (File Logging)
```json
{"asctime": "2026-01-26 18:45:54,123", "name": "app.main", "levelname": "INFO", "message": "Application starting..."}
```

## Configuration Examples

### Development Setup
```env
# .env for development
DATABASE_URL=postgresql+asyncpg://postgres:password@localhost:5432/rag_dev
DEBUG=true
LOG_LEVEL=DEBUG
CONSOLE_LOG_FORMAT=detailed
USE_OPENAI_EMBEDDINGS=false  # Use local models for development
EMBEDDING_MODEL=all-mpnet-base-v2
EMBEDDING_DIMENSION=768
```

### Production Setup with OpenAI
```env
# .env for production
DATABASE_URL=postgresql+asyncpg://user:password@prod-db:5432/rag_prod
DEBUG=false
LOG_LEVEL=INFO
CONSOLE_LOG_FORMAT=simple
OPENAI_API_KEY=sk-your-actual-openai-key-here
USE_OPENAI_EMBEDDINGS=true
EMBEDDING_MODEL=text-embedding-3-large
EMBEDDING_DIMENSION=3072
SECRET_KEY=your-secure-production-secret-key
```

### High-Performance Setup
```env
# .env for high performance
DATABASE_POOL_SIZE=20
DATABASE_MAX_OVERFLOW=40
EMBEDDING_BATCH_SIZE=200
DEFAULT_CHUNK_SIZE=800
ENABLE_SEARCH_CACHING=true
SEARCH_CACHE_TTL_SECONDS=600
```

## Model Options

### Embedding Models

#### OpenAI Models (Recommended)
- `text-embedding-3-large` (3072 dimensions) - Best quality
- `text-embedding-3-small` (1536 dimensions) - Good balance
- `text-embedding-ada-002` (1536 dimensions) - Legacy, still good

#### Local Models (No API key required)
- `all-mpnet-base-v2` (768 dimensions) - Good general purpose
- `all-MiniLM-L6-v2` (384 dimensions) - Fast and lightweight
- `multi-qa-mpnet-base-dot-v1` (768 dimensions) - Optimized for Q&A

### Tokenizer Models
- `gpt-3.5-turbo` - Most common, good for general use
- `gpt-4` - More accurate for complex text
- `text-davinci-003` - Legacy but reliable

## Environment-Specific Configuration

### Using Different .env Files
```bash
# Development
cp .env.example .env.dev
# Edit .env.dev with development settings

# Production  
cp .env.example .env.prod
# Edit .env.prod with production settings

# Load specific environment
export ENV_FILE=.env.prod
uvicorn app.main:app
```

### Docker Configuration
```dockerfile
# In Dockerfile
ENV OPENAI_API_KEY=your-key-here
ENV DATABASE_URL=postgresql+asyncpg://user:pass@db:5432/rag_db
```

## Troubleshooting

### Common Issues

1. **OpenAI API Key Missing**
   ```
   Error: OpenAI API key is required
   Solution: Set OPENAI_API_KEY in .env file
   ```

2. **Database Connection Failed**
   ```
   Error: Connection refused
   Solution: Check DATABASE_URL and ensure PostgreSQL is running
   ```

3. **Embedding Dimension Mismatch**
   ```
   Error: Embedding dimension mismatch
   Solution: Ensure EMBEDDING_DIMENSION matches your model
   ```

4. **File Size Too Large**
   ```
   Error: File exceeds maximum size
   Solution: Increase MAX_FILE_SIZE_MB or reduce file size
   ```

### Validation

Test your configuration:
```bash
# Test configuration loading
python -c "from app.core.config import settings; print('Config OK')"

# Test database connection
python -c "from app.database.connection import engine; print('DB OK')"

# Test embedding configuration
python -c "from app.core.config_helper import config_helper; print(config_helper.get_embedding_config())"
```

## Security Notes

- **Never commit `.env` files** to version control
- **Use strong SECRET_KEY** in production
- **Rotate OPENAI_API_KEY** regularly
- **Use environment-specific configurations**
- **Limit DATABASE_URL** access in production

## Performance Tuning

### For Large Documents
```env
DEFAULT_CHUNK_SIZE=800
DEFAULT_CHUNK_OVERLAP=160
EMBEDDING_BATCH_SIZE=200
```

### For Fast Search
```env
ENABLE_SEARCH_CACHING=true
SEARCH_CACHE_TTL_SECONDS=600
DEFAULT_SEARCH_LIMIT=5
```

### For High Concurrency
```env
DATABASE_POOL_SIZE=30
DATABASE_MAX_OVERFLOW=50
OPENAI_TIMEOUT=30
```