# VertexAI Sustainability Search Agent

An orchestrated AI agent using LangGraph to automatically discover and download sustainability reports for companies. The agent uses VertexAI Enterprise Web Search to find reports, LLM reasoning to select the most recent versions, and manages the complete workflow from search to download.

## Features

- **LangGraph Orchestration**: Multi-step agent workflow with conditional branching
- **VertexAI Integration**: Enterprise-grade web search with grounding capabilities
- **Intelligent Selection**: LLM-powered selection of the most recent sustainability reports
- **Duplicate Detection**: Prevents downloading the same report multiple times
- **Batch Processing**: Process all companies in a single API call
- **Comprehensive Metadata**: Extracts and stores document metadata before download
- **Resilient Design**: Retry logic, error handling, and partial failure support

## Architecture

This is a standalone microservice that:
- Runs independently on its own port (default: 8001)
- Shares the PostgreSQL database with the main RAG application
- Uses separate tables (`companies`, `company_documents`)
- Can be deployed independently

## Prerequisites

- Python 3.10 or higher
- PostgreSQL database (shared with RAG application)
- Google Cloud Platform account with VertexAI API enabled
- Service account credentials with VertexAI permissions

## Installation

### Step 1: Clone and Navigate

```bash
cd sustainability-agent
```

### Step 2: Create Virtual Environment

```bash
# Create virtual environment
python -m venv venv

# Activate virtual environment
# On Linux/Mac:
source venv/bin/activate

# On Windows (cmd):
venv\Scripts\activate

# On Windows (PowerShell):
venv\Scripts\Activate.ps1
```

### Step 3: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 4: Set Up Google Cloud VertexAI

1. **Enable VertexAI API** in your Google Cloud Project:
   - Go to [Google Cloud Console](https://console.cloud.google.com)
   - Navigate to APIs & Services > Library
   - Search for "Vertex AI API" and enable it

2. **Create a Service Account**:
   - Go to IAM & Admin > Service Accounts
   - Click "Create Service Account"
   - Grant the following roles:
     - `Vertex AI User`
     - `Discovery Engine Editor` (for Enterprise Search)
   - Create and download a JSON key file

3. **Create a Search Engine**:
   - Go to Vertex AI Search in Google Cloud Console
   - Create a new Search App with web search enabled
   - Note the Search Engine ID (also called Data Store ID)

4. **Save Credentials**:
   - Place the downloaded JSON key file in a secure location
   - Note the file path for configuration

### Step 5: Configure Environment Variables

```bash
# Copy the example environment file
cp .env.example .env
```

Edit `.env` with your configuration:

```bash
# VertexAI Configuration
VERTEXAI_PROJECT_ID=your-gcp-project-id
VERTEXAI_LOCATION=us-central1
VERTEXAI_SEARCH_ENGINE_ID=your-search-engine-id
VERTEXAI_CREDENTIALS_PATH=/path/to/service-account-key.json

# Database Configuration (shared with main RAG application)
DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/dbname

# Download Configuration
DOWNLOAD_DIR=./downloads/sustainability_reports
MAX_FILE_SIZE=104857600  # 100MB in bytes

# Timeout Configuration (in seconds)
VALIDATION_TIMEOUT=10
DOWNLOAD_TIMEOUT=300
SEARCH_TIMEOUT=30

# Retry Configuration
MAX_RETRIES=3
MAX_REDIRECTS=5

# LLM Configuration
OPENAI_API_KEY=your-openai-api-key  # For LangChain LLM operations
LLM_MODEL=gpt-4  # or gpt-3.5-turbo

# Logging
LOG_LEVEL=INFO
```

### Step 6: Set Up Database

Ensure PostgreSQL is running and accessible. The database should be shared with the main RAG application.

```bash
# Run database migrations to create tables
alembic upgrade head
```

This creates the following tables:
- `companies`: Stores company information (name, ISIN)
- `company_documents`: Stores document metadata and download status

### Step 7: Populate Companies Table

Add companies to process. You have three options:

**Option A: Use the Provided Script (Recommended)**

Run the included `populate_companies.py` script to add sample companies:

```bash
python populate_companies.py
```

This script:
- Inserts 10 sample companies (Apple, Microsoft, Tesla, Amazon, Google, Meta, NVIDIA, JPMorgan, J&J, Visa)
- Checks for duplicates before inserting
- Shows a summary of inserted, skipped, and failed companies
- Displays all companies currently in the database

**Option B: Direct SQL**

Connect to the database and insert companies manually:

```sql
INSERT INTO companies (company_name, isin) VALUES 
  ('Apple Inc.', 'US0378331005'),
  ('Microsoft Corporation', 'US5949181045'),
  ('Tesla Inc.', 'US88160R1014');
```

**Option C: Custom Python Script**

Create your own script to add specific companies:

```python
import asyncio
from app.config import get_settings
from app.database.session import init_engine, get_db
from app.models.company import Company

async def add_companies():
    settings = get_settings()
    init_engine(settings.database_url)
    
    async for session in get_db():
        companies = [
            Company(company_name="Your Company", isin="US1234567890"),
            # Add more companies here
        ]
        for company in companies:
            session.add(company)
        await session.commit()

if __name__ == "__main__":
    asyncio.run(add_companies())
```

## Configuration

All configuration is managed through environment variables defined in the `.env` file.

### Required Configuration

#### VertexAI Settings

| Variable | Description | Example |
|----------|-------------|---------|
| `VERTEXAI_PROJECT_ID` | Your Google Cloud Project ID | `my-project-123` |
| `VERTEXAI_LOCATION` | GCP region for VertexAI | `us-central1` |
| `VERTEXAI_SEARCH_ENGINE_ID` | Search engine/data store ID | `my-search-engine_1234567890` |
| `VERTEXAI_CREDENTIALS_PATH` | Path to service account JSON key | `/path/to/key.json` |

#### Database Settings

| Variable | Description | Example |
|----------|-------------|---------|
| `DATABASE_URL` | PostgreSQL connection string | `postgresql+asyncpg://user:pass@localhost:5432/db` |

#### LLM Settings

| Variable | Description | Example |
|----------|-------------|---------|
| `OPENAI_API_KEY` | OpenAI API key for LangChain | `sk-...` |
| `LLM_MODEL` | Model to use for LLM operations | `gpt-4` or `gpt-3.5-turbo` |

### Optional Configuration

#### Download Settings

| Variable | Description | Default |
|----------|-------------|---------|
| `DOWNLOAD_DIR` | Directory for downloaded PDFs | `./downloads/sustainability_reports` |
| `MAX_FILE_SIZE` | Maximum file size in bytes | `104857600` (100MB) |

#### Timeout Settings (in seconds)

| Variable | Description | Default |
|----------|-------------|---------|
| `VALIDATION_TIMEOUT` | URL validation timeout | `10` |
| `DOWNLOAD_TIMEOUT` | PDF download timeout | `300` |
| `SEARCH_TIMEOUT` | VertexAI search timeout | `30` |

#### Retry Settings

| Variable | Description | Default |
|----------|-------------|---------|
| `MAX_RETRIES` | Maximum retry attempts | `3` |
| `MAX_REDIRECTS` | Maximum URL redirects | `5` |

#### Logging Settings

| Variable | Description | Default |
|----------|-------------|---------|
| `LOG_LEVEL` | Logging level | `INFO` |

### Configuration Validation

The application validates configuration on startup and will fail fast with descriptive errors if:
- VertexAI credentials are invalid or missing
- Database connection cannot be established
- Required environment variables are not set

Check logs on startup for validation results.

## Usage

### Running the Service

#### Development Mode

Start the service with auto-reload for development:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

#### Production Mode

Start the service for production:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8001 --workers 4
```

The service will be available at `http://localhost:8001`

#### Health Check

Verify the service is running:

```bash
curl http://localhost:8001/health
```

Expected response:
```json
{
  "status": "healthy",
  "service": "sustainability-agent"
}
```

### API Endpoints

#### 1. Process All Companies

Triggers the agent to discover and download sustainability reports for all companies in the database.

**Endpoint**: `POST /api/v1/sustainability/process`

**Request**: No request body required

**Example**:
```bash
curl -X POST http://localhost:8001/api/v1/sustainability/process
```

**Response** (200 OK):
```json
{
  "total_companies": 10,
  "successful_downloads": 7,
  "skipped_duplicates": 2,
  "failed_validations": 0,
  "failed_downloads": 1,
  "correlation_id": "550e8400-e29b-41d4-a716-446655440000",
  "errors": [
    {
      "company_id": "123e4567-e89b-12d3-a456-426614174000",
      "company_name": "Example Corp",
      "error_message": "Download timeout after 300 seconds",
      "error_code": "DOWNLOAD_TIMEOUT"
    }
  ]
}
```

**Response Fields**:
- `total_companies`: Total number of companies processed
- `successful_downloads`: Number of PDFs successfully downloaded
- `skipped_duplicates`: Number of documents skipped (already exist)
- `failed_validations`: Number of URLs that failed validation
- `failed_downloads`: Number of download failures
- `correlation_id`: Unique ID for request tracing
- `errors`: Array of error details for failed operations

**Error Responses**:

- **409 Conflict**: Another processing job is already running
  ```json
  {
    "detail": "A processing job is already running. Please wait for it to complete."
  }
  ```

- **500 Internal Server Error**: Unexpected error during processing
  ```json
  {
    "detail": "Internal server error",
    "correlation_id": "550e8400-e29b-41d4-a716-446655440000"
  }
  ```

**Rate Limiting**: Only one processing job can run at a time. Concurrent requests will receive a 409 response.

**Timeout**: The endpoint has a default timeout of 1 hour for processing all companies.

#### 2. Health Check

Check service health and readiness.

**Endpoint**: `GET /health`

**Example**:
```bash
curl http://localhost:8001/health
```

**Response** (200 OK):
```json
{
  "status": "healthy",
  "service": "sustainability-agent",
  "version": "1.0.0"
}
```

### Workflow Execution

When you call the process endpoint, the agent executes the following workflow for each company:

1. **Load Companies**: Retrieves all companies from the `companies` table
2. **For Each Company**:
   - **Query Generation**: LLM generates an optimized search query (e.g., "Apple Inc. sustainability report 2024 ESG")
   - **Search**: Executes VertexAI Enterprise Web Search with grounding
   - **Selection**: LLM analyzes results and selects the most recent report
   - **Metadata Extraction**: LLM extracts title, published date, page count, source URL
   - **Duplicate Check**: Queries database to check if document already exists
   - **URL Validation**: Sends HEAD request to verify URL points to valid PDF
   - **Download**: Downloads PDF with retry logic (if not duplicate and validation passes)
   - **Update Status**: Creates/updates database record with results
3. **Return Summary**: Aggregates results and returns processing summary

### Managing Companies

Companies are managed directly in the PostgreSQL database. You can use SQL commands, database clients, or the provided script.

#### Using the Population Script

The `populate_companies.py` script provides an easy way to add sample companies:

```bash
python populate_companies.py
```

Features:
- Adds 10 sample companies with real ISINs
- Automatically skips duplicates
- Shows detailed progress and summary
- Lists all companies after completion

#### Direct Database Access

You can manage companies using any PostgreSQL client (psql, pgAdmin, DBeaver, etc.):

**Connect to the database:**
```bash
psql -h localhost -U postgres -d sustainability_db
```

**Add a Company:**
```sql
INSERT INTO companies (company_name, isin) 
VALUES ('Apple Inc.', 'US0378331005');
```

**View All Companies:**
```sql
SELECT id, company_name, isin, created_at 
FROM companies 
ORDER BY company_name;
```

**Update a Company:**
```sql
UPDATE companies 
SET company_name = 'Apple Inc. (Updated)' 
WHERE isin = 'US0378331005';
```

**Remove a Company:**
```sql
DELETE FROM companies 
WHERE isin = 'US0378331005';
```

**Important**: Deleting a company will cascade delete all associated documents due to the foreign key constraint.

#### ISIN Format

The ISIN (International Securities Identification Number) is a 12-character code:
- 2 letters: Country code (e.g., US for United States)
- 9 characters: National security identifier
- 1 digit: Check digit

Examples:
- Apple Inc.: `US0378331005`
- Microsoft: `US5949181045`
- Tesla: `US88160R1014`

You can find ISINs on financial websites like Bloomberg, Yahoo Finance, or the company's investor relations page.

#### View Company Documents

```sql
SELECT 
  c.company_name,
  cd.document_title,
  cd.published_date,
  cd.status,
  cd.file_path,
  cd.created_at
FROM company_documents cd
JOIN companies c ON cd.company_id = c.id
WHERE c.company_name = 'Apple Inc.'
ORDER BY cd.published_date DESC;
```

### Monitoring Progress

#### Check Processing Status

Query the `company_documents` table to see processing status:

```sql
SELECT 
  status,
  COUNT(*) as count
FROM company_documents
GROUP BY status;
```

Possible status values:
- `pending`: Metadata stored, download not yet attempted
- `completed`: PDF successfully downloaded
- `failed`: Download or processing failed

#### View Recent Downloads

```sql
SELECT 
  c.company_name,
  cd.document_title,
  cd.published_date,
  cd.file_path,
  cd.created_at
FROM company_documents cd
JOIN companies c ON cd.company_id = c.id
WHERE cd.status = 'completed'
ORDER BY cd.created_at DESC
LIMIT 10;
```

#### Check for Errors

```sql
SELECT 
  c.company_name,
  cd.document_title,
  cd.metadata->>'error_message' as error
FROM company_documents cd
JOIN companies c ON cd.company_id = c.id
WHERE cd.status = 'failed';
```

## Project Structure

```
sustainability-agent/
├── app/
│   ├── __init__.py
│   ├── main.py                    # FastAPI application
│   ├── config.py                  # Settings and configuration
│   ├── agent/
│   │   ├── __init__.py
│   │   ├── workflow.py            # LangGraph workflow definition
│   │   ├── nodes.py               # Agent node implementations
│   │   └── state.py               # Agent state models
│   ├── services/
│   │   ├── __init__.py
│   │   ├── vertexai_search.py    # VertexAI search service
│   │   ├── url_validator.py      # URL validation service
│   │   └── downloader.py          # PDF download service
│   ├── api/
│   │   ├── __init__.py
│   │   └── routes.py              # API endpoints
│   ├── models/
│   │   ├── __init__.py
│   │   ├── company.py             # Company model
│   │   └── document.py            # Document model
│   └── database/
│       ├── __init__.py
│       ├── session.py             # Database session management
│       └── migrations/            # Alembic migrations
├── tests/                         # Test suite
├── requirements.txt
├── .env.example
└── README.md
```

## Agent Workflow

The agent follows this workflow for each company:

1. **Load Companies**: Retrieve all companies from database
2. **Query Generation**: Generate optimized search query using LLM
3. **Search**: Execute VertexAI Enterprise Web Search
4. **Selection**: Use LLM to select the most recent report
5. **Metadata Extraction**: Extract document metadata using LLM
6. **Duplicate Check**: Query database for existing documents
7. **URL Validation**: Verify URL points to valid PDF
8. **Download**: Download PDF document with retry logic
9. **Update Status**: Update database with results

## Testing

Run the test suite:

```bash
# All tests
pytest

# Unit tests only
pytest tests/unit/

# Integration tests only
pytest tests/integration/

# Property-based tests only
pytest -m property

# With coverage
pytest --cov=app --cov-report=html
```

## Error Handling

The agent implements comprehensive error handling:

- **Circuit Breaker**: Protects against VertexAI API failures
- **Retry Logic**: Exponential backoff for transient failures
- **Partial Failures**: Continues processing when individual companies fail
- **Graceful Degradation**: Stores NULL for missing metadata fields

## Monitoring

The agent provides detailed logging and metrics:

- **Logging**: All operations logged with correlation IDs
- **Metrics**: Search latency, validation success rate, download throughput
- **Progress Tracking**: Detailed status for each company

## Troubleshooting

### Common Issues

#### 1. VertexAI Authentication Errors

**Error**: `Could not authenticate with VertexAI`

**Solutions**:
- Verify `VERTEXAI_CREDENTIALS_PATH` points to a valid JSON key file
- Ensure the service account has the following roles:
  - `Vertex AI User`
  - `Discovery Engine Editor`
- Check that the project ID matches the service account's project
- Verify VertexAI API is enabled in your GCP project

**Test credentials**:
```bash
gcloud auth activate-service-account --key-file=/path/to/key.json
gcloud projects list
```

#### 2. Database Connection Errors

**Error**: `Could not connect to database`

**Solutions**:
- Verify PostgreSQL is running: `pg_isready`
- Check `DATABASE_URL` format: `postgresql+asyncpg://user:password@host:port/database`
- Ensure database exists: `psql -l`
- Verify user has permissions: `GRANT ALL PRIVILEGES ON DATABASE dbname TO user;`
- Check network connectivity if database is remote

**Test connection**:
```bash
psql "postgresql://user:password@localhost:5432/dbname"
```

#### 3. Migration Errors

**Error**: `alembic.util.exc.CommandError: Can't locate revision identified by 'xyz'`

**Solutions**:
- Check if migrations directory exists: `app/database/migrations/versions/`
- Reset migrations (development only):
  ```bash
  # Drop tables
  psql -d dbname -c "DROP TABLE IF EXISTS company_documents, companies, alembic_version CASCADE;"
  
  # Re-run migrations
  alembic upgrade head
  ```

#### 4. Download Failures

**Error**: `Download timeout after 300 seconds`

**Solutions**:
- Increase `DOWNLOAD_TIMEOUT` in `.env`
- Check network connectivity to target URLs
- Verify firewall rules allow outbound HTTPS connections
- Check if `DOWNLOAD_DIR` exists and is writable:
  ```bash
  mkdir -p ./downloads/sustainability_reports
  chmod 755 ./downloads/sustainability_reports
  ```

**Error**: `File size exceeds maximum allowed size`

**Solutions**:
- Increase `MAX_FILE_SIZE` in `.env` (value in bytes)
- Default is 100MB (104857600 bytes)

#### 5. Search Engine Errors

**Error**: `Search engine not found`

**Solutions**:
- Verify `VERTEXAI_SEARCH_ENGINE_ID` is correct
- Check search engine exists in Google Cloud Console
- Ensure search engine is in the same project and location
- Verify search engine has web search enabled

**Find your search engine ID**:
1. Go to Vertex AI Search in Google Cloud Console
2. Click on your search app
3. Copy the Data Store ID (this is your search engine ID)

#### 6. LLM Errors

**Error**: `OpenAI API key not found`

**Solutions**:
- Set `OPENAI_API_KEY` in `.env`
- Verify API key is valid: `curl https://api.openai.com/v1/models -H "Authorization: Bearer $OPENAI_API_KEY"`
- Check API key has sufficient credits

**Error**: `Rate limit exceeded`

**Solutions**:
- Wait and retry (circuit breaker will handle this automatically)
- Upgrade OpenAI plan for higher rate limits
- Reduce concurrent processing by processing fewer companies

#### 7. Port Already in Use

**Error**: `Address already in use`

**Solutions**:
- Check if another service is using port 8001:
  ```bash
  # Linux/Mac
  lsof -i :8001
  
  # Windows
  netstat -ano | findstr :8001
  ```
- Kill the process or use a different port:
  ```bash
  uvicorn app.main:app --host 0.0.0.0 --port 8002
  ```

#### 8. Import Errors

**Error**: `ModuleNotFoundError: No module named 'langgraph'`

**Solutions**:
- Ensure virtual environment is activated
- Reinstall dependencies:
  ```bash
  pip install -r requirements.txt
  ```
- Verify Python version: `python --version` (requires 3.10+)

### Debugging Tips

#### Enable Debug Logging

Set `LOG_LEVEL=DEBUG` in `.env` to see detailed logs:

```bash
LOG_LEVEL=DEBUG
```

#### Check Application Logs

Logs are written to stdout. Redirect to a file for analysis:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8001 > app.log 2>&1
```

#### Test Individual Components

Test VertexAI search:
```python
from app.services.vertexai_search import VertexAISearchService
from app.config import get_settings

settings = get_settings()
service = VertexAISearchService(
    project_id=settings.vertexai_project_id,
    location=settings.vertexai_location,
    search_engine_id=settings.vertexai_search_engine_id
)

results = await service.search("Apple sustainability report 2024")
print(results)
```

Test URL validation:
```python
from app.services.url_validator import URLValidationService

validator = URLValidationService()
result = await validator.validate_url("https://example.com/report.pdf")
print(result)
```

#### Monitor Database Activity

Watch database queries in real-time:
```sql
-- PostgreSQL
SELECT pid, query, state 
FROM pg_stat_activity 
WHERE datname = 'your_database_name';
```

### Getting Help

If you encounter issues not covered here:

1. Check application logs for detailed error messages
2. Verify all configuration settings in `.env`
3. Test individual components (VertexAI, database, LLM) separately
4. Review the [Design Document](.kiro/specs/vertexai-sustainability-search/design.md) for architecture details
5. Check [Requirements Document](.kiro/specs/vertexai-sustainability-search/requirements.md) for expected behavior

## License

[Your License Here]

## Support

For issues and questions, please contact [Your Contact Info]
