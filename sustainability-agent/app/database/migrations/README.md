# Database Migrations

This directory contains Alembic migrations for the sustainability-agent database schema.

## Setup

The migrations are configured to use the same PostgreSQL database as the main RAG application, but with:
- Separate tables (`companies` and `company_documents`)
- Separate version tracking table (`alembic_version_sustainability_agent`)

This allows the sustainability agent to maintain its own migration history independently from the main application.

## Running Migrations

From the `sustainability-agent/` directory:

### Apply all pending migrations
```bash
python -m alembic upgrade head
```

### Revert the last migration
```bash
python -m alembic downgrade -1
```

### View migration history
```bash
python -m alembic history
```

### View current migration version
```bash
python -m alembic current
```

### Generate SQL without applying (dry-run)
```bash
python -m alembic upgrade --sql head
```

## Creating New Migrations

### Auto-generate a migration from model changes
```bash
python -m alembic revision --autogenerate -m "description of changes"
```

### Create an empty migration
```bash
python -m alembic revision -m "description of changes"
```

## Migration Files

- `env.py` - Alembic environment configuration (uses separate version table)
- `script.py.mako` - Template for new migration files
- `versions/` - Directory containing migration scripts
- `versions/0001_initial_schema.py` - Initial schema for companies and company_documents tables

## Database Schema

### companies table
- `id` (UUID) - Primary key
- `company_name` (VARCHAR(255)) - Company name
- `isin` (VARCHAR(12)) - International Securities Identification Number (unique)
- `created_at` (TIMESTAMP) - Record creation timestamp
- `updated_at` (TIMESTAMP) - Record update timestamp

### company_documents table
- `id` (UUID) - Primary key
- `company_id` (UUID) - Foreign key to companies.id (CASCADE delete)
- `document_title` (VARCHAR(500)) - Document title
- `document_url` (TEXT) - Source URL
- `published_date` (DATE) - Publication date (nullable)
- `page_count` (INTEGER) - Number of pages (nullable)
- `metadata` (JSONB) - Additional metadata (nullable)
- `file_path` (TEXT) - Local file path after download (nullable)
- `status` (VARCHAR(50)) - Processing status (pending/completed/failed)
- `created_at` (TIMESTAMP) - Record creation timestamp
- `updated_at` (TIMESTAMP) - Record update timestamp

### Indexes
- `idx_companies_isin` - Unique index on companies.isin
- `idx_company_documents_company_id` - Index on company_documents.company_id
- `idx_company_documents_title` - Index on company_documents.document_title
- `idx_company_documents_published_date` - Index on company_documents.published_date
- `idx_company_documents_status` - Index on company_documents.status

## Important Notes

- The sustainability agent uses a separate Alembic version table (`alembic_version_sustainability_agent`) to track its migrations independently from the main RAG application
- Both applications share the same PostgreSQL database but manage different tables
- Always run migrations from the `sustainability-agent/` directory to ensure the correct configuration is used
