# RAG Application

A Retrieval-Augmented Generation (RAG) application that enables semantic document search using PostgreSQL with pgvector extension.

## Features

- Document upload and processing (PDF, DOCX, TXT, MD)
- Vector embeddings for semantic search
- PostgreSQL with pgvector for efficient similarity search
- FastAPI backend with async support
- Docker Compose for local development

## Prerequisites

- PostgreSQL 12+ with pgvector extension installed
- Python 3.11+
- Docker (optional, for containerized deployment)

## Database Setup

Since you have PostgreSQL with pgvector already installed, follow these steps:

1. **Create the database:**
   ```sql
   CREATE DATABASE rag_db;
   ```

2. **Connect to the database and enable pgvector:**
   ```sql
   \c rag_db;
   CREATE EXTENSION IF NOT EXISTS vector;
   ```
   
   Or run the provided script:
   ```bash
   psql -U postgres -f create_database.sql
   ```

3. **Update connection settings:**
   Edit the `.env` file with your PostgreSQL connection details:
   ```bash
   DATABASE_URL=postgresql+asyncpg://your_username:your_password@localhost:5432/rag_db
   ```

## Quick Start (Local PostgreSQL)

1. Clone the repository and navigate to the project directory

2. Update database connection in `.env` file with your PostgreSQL credentials

3. Install Python dependencies:
```bash
pip install -r requirements.txt
```

4. Run database migrations:
```bash
alembic upgrade head
```

5. Start the FastAPI development server:
```bash
uvicorn app.main:app --reload
```

6. The application will be available at:
   - API: http://localhost:8000
   - API Documentation: http://localhost:8000/docs

## Alternative: Docker Setup

If you prefer to use Docker for the application (while keeping your local PostgreSQL):

1. Update the DATABASE_URL in docker-compose.yml to point to your local PostgreSQL
2. Run: `docker-compose up app`

## Local Development Setup

1. **Database Setup:**
   - Ensure PostgreSQL is running with pgvector extension
   - Create database: `CREATE DATABASE rag_db;`
   - Enable extension: `CREATE EXTENSION IF NOT EXISTS vector;`

2. **Python Environment:**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. **Configuration:**
   ```bash
   cp .env.example .env
   # Edit .env with your PostgreSQL connection details
   ```

4. **Database Migration:**
   ```bash
   alembic upgrade head
   ```

5. **Start Application:**
   ```bash
   uvicorn app.main:app --reload
   ```

## Environment Configuration

Copy `.env.example` to `.env` and adjust the settings as needed:

```bash
cp .env.example .env
```

## Database Schema

The application uses two main tables:

- `documents`: Stores document metadata
- `document_chunks`: Stores document chunks with vector embeddings

## API Endpoints

- `GET /`: Health check
- `GET /health`: Detailed health check
- `GET /docs`: Interactive API documentation

## Development

The project structure follows FastAPI best practices:

```
app/
├── __init__.py
├── main.py              # FastAPI application
├── core/
│   ├── __init__.py
│   └── config.py        # Configuration settings
└── database/
    ├── __init__.py
    ├── connection.py    # Database connection and session management
    └── models.py        # SQLAlchemy models
```

## Testing

Run tests with:
```bash
pytest
```

## License

MIT License