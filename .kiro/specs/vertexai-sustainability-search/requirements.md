# Requirements Document

## Introduction

This feature implements an orchestrated AI agent using LangGraph to automatically discover and download sustainability reports for companies. The agent will process all companies from a database table, use VertexAI Enterprise Web Search to find the latest sustainability reports, intelligently select the most recent versions, extract document metadata, check for duplicates, and download new reports. The system is designed as a standalone microservice that can be deployed independently from the existing RAG application.

## Glossary

- **Agent**: LangGraph-orchestrated workflow that coordinates search, selection, and download operations
- **VertexAI_Search_Service**: Google Cloud VertexAI service that provides enterprise-grade web search with grounding capabilities
- **Sustainability_Report**: A publicly disclosed document (typically PDF) containing environmental, social, and governance (ESG) information published by a company
- **Search_Endpoint**: The FastAPI endpoint `/api/v1/sustainability/process` that triggers agent execution for all companies
- **LangGraph**: Python framework for building stateful, multi-step agent workflows
- **Agent_Node**: Individual step in the LangGraph workflow (e.g., search, select, validate, download)
- **Agent_State**: Shared state object passed between agent nodes containing workflow data
- **Companies_Table**: Database table storing company information (name, ISIN) for processing
- **Company_Documents_Table**: Database table storing document metadata and download status
- **Document_Metadata**: Information extracted from search results including title, published date, page count, source URL
- **URL_Validator**: Component that verifies if a URL redirects to a valid PDF document
- **Report_Downloader**: Component that retrieves PDF documents from validated URLs
- **Grounding**: VertexAI feature that provides source attribution and direct links to web content
- **Latest_Version_Selection**: Agent capability to identify and select only the most recent report version

## Requirements

### Requirement 1: Company Management

**User Story:** As a system administrator, I want to maintain a list of companies in the database, so that the agent can process sustainability reports for all tracked companies.

#### Acceptance Criteria

1. THE System SHALL create a `companies` table with columns for id, company_name, and isin
2. THE System SHALL use UUID as the primary key for the `companies` table
3. THE System SHALL create a unique index on the isin column to prevent duplicate companies
4. THE System SHALL allow direct database management of company records (no API required)
5. WHEN the agent runs, THE System SHALL retrieve all companies from the `companies` table for processing

### Requirement 2: LangGraph Agent Orchestration

**User Story:** As a developer, I want an orchestrated agent workflow using LangGraph, so that the search and download process follows a structured, stateful flow with LLM-powered decision making.

#### Acceptance Criteria

1. THE System SHALL use LangGraph to define the agent workflow with distinct nodes for each processing step
2. THE Agent SHALL maintain state across nodes including company information, search results, selected documents, and download status
3. THE Agent SHALL define nodes for: search query generation, document search, result selection, metadata extraction, duplicate checking, URL validation, and document download
4. THE Agent SHALL use an LLM to generate optimized search queries based on company name
5. THE Agent SHALL use an LLM to analyze search results and select only the most recent sustainability report
6. THE Agent SHALL handle errors at each node and update state with error information
7. THE Agent SHALL support conditional edges based on node outcomes (e.g., skip download if duplicate found)

### Requirement 3: Document Metadata Management

**User Story:** As a user, I want document metadata stored before download begins, so that I can track discovered documents and avoid duplicate processing.

#### Acceptance Criteria

1. THE System SHALL create a `company_documents` table with columns for id, company_id, document_title, document_url, published_date, page_count, metadata, file_path, status, created_at, and updated_at
2. THE System SHALL use UUID as the primary key for the `company_documents` table
3. THE System SHALL create a foreign key relationship between `company_documents.company_id` and `companies.id`
4. THE System SHALL create indexes on company_id, document_title, and published_date for efficient querying
5. WHEN document URLs are identified, THE Agent SHALL extract metadata including document title, published date, page count, and source URL
6. THE Agent SHALL store extracted metadata in the `company_documents` table with status 'pending' before download begins
7. WHEN a download completes successfully, THE Agent SHALL update the `file_path` column and set status to 'completed'
8. WHEN a download fails, THE Agent SHALL update the status to 'failed' and store error information in the metadata column

### Requirement 4: Duplicate Detection

**User Story:** As a user, I want the system to detect duplicate documents, so that the same report is not downloaded multiple times.

#### Acceptance Criteria

1. WHEN the agent extracts document metadata, THE System SHALL check if a document already exists for the same company
2. THE System SHALL consider a document duplicate if it matches on company_id, document_title, and published_date
3. WHEN a duplicate is detected, THE Agent SHALL skip both metadata insertion and document download
4. WHEN a duplicate is detected, THE Agent SHALL log the skip action with document details
5. WHEN a document is not a duplicate, THE Agent SHALL proceed with metadata insertion and download
6. THE System SHALL perform duplicate checking within a database transaction to prevent race conditions

### Requirement 5: Latest Version Selection

**User Story:** As a user, I want the agent to select only the most recent sustainability report, so that I don't download outdated versions.

#### Acceptance Criteria

1. WHEN multiple sustainability reports are found for a company, THE Agent SHALL analyze the results to identify the latest version
2. THE Agent SHALL extract year information from document titles, URLs, and metadata
3. THE Agent SHALL use LLM reasoning to determine which document represents the most recent report
4. WHEN year information is ambiguous, THE Agent SHALL prefer documents with explicit year indicators (e.g., "2024" over "latest")
5. THE Agent SHALL select exactly one document per company (the most recent)
6. WHEN no clear latest version can be determined, THE Agent SHALL select the first result and log a warning
7. THE Agent SHALL include reasoning for version selection in the metadata

### Requirement 6: Batch Processing

**User Story:** As a user, I want to process all companies in a single API call, so that I can efficiently update sustainability reports for my entire portfolio.

#### Acceptance Criteria

1. THE Search_Endpoint SHALL process all companies from the `companies` table when invoked
2. THE Agent SHALL iterate through companies sequentially to avoid overwhelming external services
3. THE Agent SHALL track progress for each company including success/failure status
4. WHEN processing a company fails, THE Agent SHALL continue processing remaining companies
5. THE Agent SHALL return a summary response including total companies processed, successful downloads, skipped duplicates, and failures
6. THE Agent SHALL implement rate limiting between company processing to respect API limits
7. THE Agent SHALL log detailed progress for each company with correlation IDs

### Requirement 7: VertexAI Integration

**User Story:** As a system administrator, I want to integrate VertexAI Enterprise Web Search, so that the application can discover sustainability reports using Google Cloud's search capabilities.

#### Acceptance Criteria

1. THE System SHALL authenticate with Google Cloud using service account credentials
2. THE System SHALL initialize the VertexAI search client with project ID, location, and search engine configuration
3. WHEN VertexAI credentials are invalid or missing, THEN THE System SHALL return a descriptive error and prevent search operations
4. THE System SHALL configure VertexAI search parameters including grounding settings and result limits
5. THE System SHALL store VertexAI configuration (project_id, location, search_engine_id) in the application settings with environment variable support

### Requirement 8: Sustainability Report Search

**User Story:** As an agent, I want to search for sustainability reports by company name, so that I can discover the latest publicly disclosed reports.

#### Acceptance Criteria

1. WHEN processing a company, THE Agent SHALL generate an optimized search query using an LLM that includes the company name and sustainability-related keywords
2. THE Agent SHALL invoke VertexAI_Search_Service with grounding enabled to retrieve web search results
3. WHEN search results are returned, THE Agent SHALL extract URLs and metadata from grounded search results
4. THE Agent SHALL filter search results to identify URLs likely containing sustainability reports (based on URL patterns, file extensions, and content descriptions)
5. WHEN no results are found, THE Agent SHALL log the outcome and continue to the next company
6. THE Agent SHALL limit search results to a configurable maximum (default 10 results)
7. WHEN VertexAI_Search_Service is unavailable, THE Agent SHALL log the error and mark the company as failed

### Requirement 9: URL Validation

**User Story:** As a system, I want to validate URLs before downloading, so that I only retrieve valid PDF documents and avoid broken links.

#### Acceptance Criteria

1. WHEN a URL is identified from search results, THE URL_Validator SHALL send an HTTP HEAD request to check the response
2. THE URL_Validator SHALL verify that the URL returns a successful HTTP status code (200-299)
3. THE URL_Validator SHALL check if the Content-Type header indicates a PDF document (application/pdf)
4. THE URL_Validator SHALL follow redirects up to a configurable maximum (default 5 redirects)
5. WHEN a URL validation fails, THE System SHALL log the failure reason and exclude the URL from download
6. THE URL_Validator SHALL implement timeout protection (default 10 seconds per validation)
7. WHEN validating multiple URLs, THE System SHALL perform validations concurrently with rate limiting

### Requirement 10: Report Download

**User Story:** As a user, I want the system to download validated sustainability reports, so that I can access and analyze the documents.

#### Acceptance Criteria

1. WHEN a URL passes validation, THE Report_Downloader SHALL retrieve the PDF document via HTTP GET request
2. THE Report_Downloader SHALL stream large files to avoid memory exhaustion
3. THE Report_Downloader SHALL verify the downloaded content is a valid PDF by checking file headers
4. WHEN a download fails, THE System SHALL retry up to 3 times with exponential backoff
5. THE Report_Downloader SHALL implement timeout protection (default 300 seconds per download)
6. WHEN a download completes successfully, THE System SHALL store the PDF file with a unique identifier
7. THE System SHALL store downloaded files in a configurable directory path (default: `./downloads/sustainability_reports/`)
8. WHEN storage space is insufficient, THE System SHALL return an error and prevent download

### Requirement 11: Metadata Extraction

**User Story:** As a user, I want comprehensive metadata extracted from discovered documents, so that I can track document details without opening files.

#### Acceptance Criteria

1. WHEN a document URL is selected, THE Agent SHALL use an LLM to extract metadata from search result snippets and titles
2. THE Agent SHALL extract document title from search results or URL
3. THE Agent SHALL extract published date/year from document title, URL, or search result metadata
4. THE Agent SHALL attempt to extract page count from search result metadata when available
5. THE Agent SHALL store the source URL as part of the metadata
6. WHEN metadata extraction fails for a field, THE Agent SHALL store NULL for that field and continue processing
7. THE Agent SHALL store all extracted metadata in JSON format in the `company_documents` table

### Requirement 12: Download Record Management

**User Story:** As a user, I want to track document processing status, so that I can monitor downloads and troubleshoot failures.

#### Acceptance Criteria

1. WHEN metadata is extracted, THE Agent SHALL create a record in `company_documents` with status 'pending'
2. WHEN a download completes successfully, THE Agent SHALL update the record with file_path and status 'completed'
3. WHEN a download fails, THE Agent SHALL update the record with status 'failed' and error details in metadata
4. WHEN a duplicate is detected, THE Agent SHALL not create a new record
5. THE System SHALL track created_at and updated_at timestamps for all records
6. THE System SHALL support querying documents by company, status, or date range

### Requirement 13: API Endpoint Design

**User Story:** As a developer, I want a dedicated endpoint to trigger agent processing, so that the feature is accessible via REST API.

#### Acceptance Criteria

1. THE System SHALL expose a POST endpoint at `/api/v1/sustainability/process`
2. THE Search_Endpoint SHALL not require a request body (processes all companies)
3. THE Search_Endpoint SHALL return a JSON response containing processing summary with counts for total companies, successful downloads, skipped duplicates, and failures
4. THE Search_Endpoint SHALL include correlation IDs for request tracing
5. THE Search_Endpoint SHALL implement rate limiting to prevent concurrent executions (only one process at a time)
6. THE Search_Endpoint SHALL return HTTP 409 if a processing job is already running
7. THE Search_Endpoint SHALL implement timeout protection (default: 1 hour for full batch)

### Requirement 14: Error Handling and Resilience

**User Story:** As a system administrator, I want robust error handling, so that the system gracefully handles failures and provides actionable error messages.

#### Acceptance Criteria

1. THE System SHALL implement circuit breaker protection for VertexAI API calls
2. THE System SHALL implement retry logic with exponential backoff for transient failures
3. WHEN VertexAI API rate limits are exceeded, THE System SHALL return HTTP 429 with retry-after information
4. THE System SHALL log all errors with correlation IDs, error codes, and contextual information
5. WHEN network timeouts occur, THE System SHALL cancel operations and return timeout errors
6. THE System SHALL handle partial failures (some URLs succeed, others fail) and return detailed status for each URL
7. WHEN critical errors occur, THE System SHALL maintain system stability and prevent cascading failures

### Requirement 15: Audit Logging and Monitoring

**User Story:** As a system administrator, I want comprehensive logging and monitoring, so that I can track usage, diagnose issues, and ensure compliance.

#### Acceptance Criteria

1. THE System SHALL log all search requests with company name, user context, and correlation ID
2. THE System SHALL log all URL validation attempts with results and timing information
3. THE System SHALL log all download operations with file size, duration, and outcome
4. THE System SHALL record metrics for search latency, validation success rate, and download throughput
5. THE System SHALL integrate with the existing audit logging system following established patterns
6. THE System SHALL track active searches and downloads using gauge metrics
7. WHEN privacy-sensitive information is logged, THE System SHALL apply privacy filters consistent with existing patterns

### Requirement 16: Configuration Management

**User Story:** As a system administrator, I want externalized configuration, so that I can adjust settings without code changes.

#### Acceptance Criteria

1. THE System SHALL extend the existing Settings class with VertexAI-specific configuration
2. THE System SHALL support environment variables for all VertexAI settings (credentials path, project ID, location, search engine ID)
3. THE System SHALL provide sensible defaults for timeout values, retry counts, and rate limits
4. THE System SHALL validate configuration on startup and fail fast with descriptive errors if misconfigured
5. THE System SHALL support configurable download directory paths with automatic directory creation
6. THE System SHALL allow configuration of maximum file size for downloads (default: 100MB)

### Requirement 17: Dependency Management

**User Story:** As a developer, I want proper dependency management, so that required packages are installed in the correct virtual environment.

#### Acceptance Criteria

1. THE System SHALL install the `langgraph` package in the `venv` virtual environment
2. THE System SHALL install the `langchain` package for LLM integration in the `venv` virtual environment
3. THE System SHALL install the `google-cloud-aiplatform` package in the `venv` virtual environment
4. THE System SHALL install the `google-auth` package for authentication in the `venv` virtual environment
5. THE System SHALL install the `aiohttp` package for async HTTP operations in the `venv` virtual environment
6. THE System SHALL update `requirements.txt` with pinned versions of all new dependencies
7. THE System SHALL verify package compatibility with existing dependencies (Python 3.x, FastAPI 0.104.1)

### Requirement 18: Database Schema Extension

**User Story:** As a developer, I want to extend the database schema, so that company and document metadata can be persisted.

#### Acceptance Criteria

1. THE System SHALL create a new `companies` table with columns for id, company_name, and isin
2. THE System SHALL create a new `company_documents` table with columns for id, company_id, document_title, document_url, published_date, page_count, metadata, file_path, status, created_at, and updated_at
3. THE System SHALL use UUID as the primary key for both tables
4. THE System SHALL create a foreign key from `company_documents.company_id` to `companies.id` with CASCADE delete
5. THE System SHALL create a unique index on `companies.isin`
6. THE System SHALL create indexes on `company_documents` for company_id, document_title, published_date, and status
7. THE System SHALL use Alembic migrations to apply schema changes
8. THE System SHALL ensure tables follow existing database conventions (async SQLAlchemy, connection pooling)

### Requirement 19: Separate Microservice Architecture

### Requirement 19: Separate Microservice Architecture

**User Story:** As a developer, I want the sustainability agent as a separate codebase, so that it can be reviewed independently and deployed as a microservice if needed.

#### Acceptance Criteria

1. THE System SHALL be organized in a separate `sustainability-agent/` directory independent from the existing RAG application
2. THE System SHALL have its own `requirements.txt` with all necessary dependencies
3. THE System SHALL have its own FastAPI application instance and configuration
4. THE System SHALL have its own `.env` file for configuration
5. THE System SHALL be runnable as a standalone service on a different port
6. THE System SHALL share the same PostgreSQL database as the RAG application (but with separate tables)
7. THE System SHALL follow the same code organization patterns (separate modules for agent, services, API, models, database)
