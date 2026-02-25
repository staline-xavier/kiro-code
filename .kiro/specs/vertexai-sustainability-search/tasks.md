# Implementation Plan: VertexAI Sustainability Search Agent

## Overview

This implementation plan breaks down the VertexAI Sustainability Search Agent into discrete coding tasks. The agent is built as a standalone microservice using LangGraph for workflow orchestration, VertexAI for search, and PostgreSQL for data persistence. Each task builds incrementally, with property-based tests integrated throughout to validate correctness.

## Tasks

- [x] 1. Set up project structure and dependencies
  - Create `sustainability-agent/` directory with subdirectories: `app/`, `app/agent/`, `app/services/`, `app/api/`, `app/models/`, `app/database/`
  - Create `requirements.txt` with dependencies: langgraph, langchain, google-cloud-aiplatform, google-auth, aiohttp, fastapi, uvicorn, sqlalchemy, alembic, asyncpg, pydantic, python-dotenv, hypothesis, pytest, pytest-asyncio, pytest-mock
  - Create `.env.example` file with configuration template
  - Create `README.md` with setup instructions
  - _Requirements: 17.1, 17.2, 17.3, 17.4, 17.5, 17.6, 19.1, 19.2, 19.4_

- [x] 2. Implement configuration management
  - [x] 2.1 Create `app/config.py` with Settings class
    - Define VertexAI configuration fields (project_id, location, search_engine_id, credentials_path)
    - Define download configuration (download_dir, max_file_size)
    - Define timeout and retry configuration (validation_timeout, download_timeout, max_retries, max_redirects)
    - Support environment variable loading with sensible defaults
    - _Requirements: 7.5, 16.1, 16.2, 16.3, 16.5, 16.6_
  
  - [ ]* 2.2 Write property test for configuration loading
    - **Property 18: Configuration Loading**
    - **Validates: Requirements 16.2, 16.3**
  
  - [ ]* 2.3 Write unit tests for configuration validation
    - Test invalid configuration raises descriptive errors
    - Test default values are set correctly
    - _Requirements: 16.4_

- [ ] 3. Set up database models and migrations
  - [x] 3.1 Create `app/models/company.py` with Company SQLAlchemy model
    - Define companies table with id (UUID), company_name, isin, created_at, updated_at
    - Add unique constraint on isin
    - _Requirements: 1.1, 1.2, 1.3, 18.1, 18.3, 18.5_
  
  - [x] 3.2 Create `app/models/document.py` with CompanyDocument SQLAlchemy model
    - Define company_documents table with all required columns
    - Add foreign key to companies with CASCADE delete
    - Add indexes on company_id, document_title, published_date, status
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 18.2, 18.4, 18.6_
  
  - [x] 3.3 Create `app/database/session.py` with async database session management
    - Configure async SQLAlchemy engine with connection pooling
    - Create async session factory
    - _Requirements: 18.8_
  
  - [x] 3.4 Create Alembic migration for companies and company_documents tables
    - Initialize Alembic in `app/database/migrations/`
    - Create migration script for both tables with indexes
    - _Requirements: 18.7_
  
  - [ ]* 3.5 Write unit tests for database models
    - Test ISIN uniqueness constraint
    - Test foreign key cascade delete
    - Test timestamp auto-population
    - _Requirements: 1.3, 3.3, 12.5, 18.4_

- [ ] 4. Checkpoint - Ensure database setup is complete
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 5. Implement VertexAI search service
  - [x] 5.1 Create `app/services/vertexai_search.py` with VertexAISearchService class
    - Initialize VertexAI client with authentication
    - Implement `search()` method with grounding enabled
    - Extract URLs and metadata from grounded search results
    - Handle VertexAI API errors and return descriptive messages
    - _Requirements: 7.1, 7.2, 7.3, 7.4, 8.2, 8.3_
  
  - [x] 5.2 Write property test for search result processing
    - **Property 9: Search Result Processing**
    - **Validates: Requirements 8.3, 8.4, 8.6**
  
  - [ ]* 5.3 Write unit tests for VertexAI service
    - Test initialization with valid credentials
    - Test error handling for invalid credentials
    - Test search result extraction
    - Test result limiting to max_results
    - _Requirements: 7.3, 8.5, 8.6, 8.7_

- [ ] 6. Implement URL validation service
  - [x] 6.1 Create `app/services/url_validator.py` with URLValidationService class
    - Implement `validate_url()` method with HEAD request
    - Verify HTTP status code (200-299)
    - Verify Content-Type is application/pdf
    - Follow redirects up to max_redirects
    - Return ValidationResult with detailed information
    - _Requirements: 9.1, 9.2, 9.3, 9.4, 9.5_
  
  - [ ]* 6.2 Write property test for URL validation
    - **Property 5: URL Validation**
    - **Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5**
  
  - [ ]* 6.3 Write unit tests for URL validator
    - Test validation with various status codes
    - Test validation with various content types
    - Test redirect following
    - Test timeout handling
    - _Requirements: 9.2, 9.3, 9.4, 9.6_

- [ ] 7. Implement PDF download service
  - [x] 7.1 Create `app/services/downloader.py` with DownloadService class
    - Implement `download_pdf()` method with streaming
    - Verify PDF file headers (magic bytes)
    - Implement retry logic with exponential backoff (max 3 retries)
    - Generate unique filenames using UUID
    - Create download directory if it doesn't exist
    - Handle storage errors gracefully
    - _Requirements: 10.1, 10.2, 10.3, 10.4, 10.6, 10.7, 10.8, 16.5_
  
  - [ ]* 7.2 Write property test for PDF download
    - **Property 6: PDF Download and Verification**
    - **Validates: Requirements 10.1, 10.3, 10.4, 10.6**
  
  - [ ]* 7.3 Write property test for download directory management
    - **Property 19: Download Directory Management**
    - **Validates: Requirements 16.5**
  
  - [ ]* 7.4 Write property test for file size limits
    - **Property 20: File Size Limits**
    - **Validates: Requirements 16.6**
  
  - [ ]* 7.5 Write unit tests for downloader
    - Test PDF header verification
    - Test retry logic on failure
    - Test unique filename generation
    - Test directory creation
    - Test file size limit enforcement
    - _Requirements: 10.3, 10.4, 10.6, 10.8, 16.6_

- [ ] 8. Checkpoint - Ensure all services are implemented
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 9. Implement agent state and models
  - [x] 9.1 Create `app/agent/state.py` with AgentState TypedDict
    - Define all state fields: companies, current_company_index, current_company, search_query, search_results, selected_document, is_duplicate, validation_result, download_result, processing_summary, errors
    - Define supporting models: SearchResult, DocumentMetadata, ValidationResult, DownloadResult, ProcessingSummary, ErrorInfo
    - _Requirements: 2.2_
  
  - [ ]* 9.2 Write property test for agent state preservation
    - **Property 11: Agent State Preservation**
    - **Validates: Requirements 2.2, 2.6**

- [x] 10. Implement agent workflow nodes
  - [x] 10.1 Create `app/agent/nodes.py` with load_companies_node
    - Query database for all companies
    - Initialize processing_summary counters
    - _Requirements: 1.5, 6.1_
  
  - [x] 10.2 Implement query_generation_node
    - Use LLM to generate optimized search query from company name
    - Include sustainability-related keywords
    - _Requirements: 2.4, 8.1_
  
  - [x] 10.3 Implement search_node
    - Call VertexAISearchService with generated query
    - Handle empty results and service errors
    - _Requirements: 8.2, 8.5, 8.7_
  
  - [x] 10.4 Implement selection_node
    - Use LLM to analyze search results and select most recent report
    - Extract year information from titles, URLs, and metadata
    - Prefer explicit year indicators over ambiguous terms
    - Select exactly one document per company
    - Include selection reasoning in metadata
    - _Requirements: 2.5, 5.1, 5.2, 5.3, 5.4, 5.5, 5.6, 5.7_
  
  - [x] 10.5 Implement metadata_extraction_node
    - Use LLM to extract metadata from search results
    - Extract title, published_date, page_count, source_url
    - Store NULL for missing fields
    - Format metadata as JSON
    - _Requirements: 3.5, 11.1, 11.2, 11.3, 11.4, 11.5, 11.6, 11.7_
  
  - [x] 10.6 Implement duplicate_check_node
    - Query database for existing documents matching company_id, document_title, and published_date
    - Set is_duplicate flag in state
    - Log duplicate detection
    - _Requirements: 4.1, 4.2, 4.4_
  
  - [x] 10.7 Implement url_validation_node
    - Call URLValidationService for selected document URL
    - Store validation result in state
    - _Requirements: 9.1, 9.2, 9.3, 9.4, 9.5_
  
  - [x] 10.8 Implement download_node
    - Call DownloadService for validated URL
    - Store download result in state
    - _Requirements: 10.1, 10.2, 10.3, 10.4, 10.5, 10.6_
  
  - [x] 10.9 Implement update_status_node
    - Create database record with status 'pending' if not duplicate
    - Update record with file_path and status 'completed' on success
    - Update record with status 'failed' and error details on failure
    - Update processing_summary counters
    - _Requirements: 3.6, 3.7, 3.8, 4.3, 4.5, 12.1, 12.2, 12.3, 12.4_
  
  - [ ]* 10.10 Write property test for query generation
    - **Property 8: Search Query Generation**
    - **Validates: Requirements 2.4, 8.1**
  
  - [ ]* 10.11 Write property test for latest version selection
    - **Property 3: Latest Version Selection**
    - **Validates: Requirements 5.1, 5.2, 5.3, 5.4, 5.5, 5.7**
  
  - [ ]* 10.12 Write property test for metadata extraction
    - **Property 4: Metadata Extraction Completeness**
    - **Validates: Requirements 11.1, 11.2, 11.3, 11.4, 11.5, 11.6, 11.7**
  
  - [ ]* 10.13 Write property test for duplicate detection
    - **Property 2: Duplicate Detection and Prevention**
    - **Validates: Requirements 4.1, 4.2, 4.3, 4.4, 4.5, 12.4**
  
  - [ ]* 10.14 Write property test for document status lifecycle
    - **Property 1: Document Status Lifecycle**
    - **Validates: Requirements 3.6, 3.7, 3.8, 12.1, 12.2, 12.3**
  
  - [ ]* 10.15 Write unit tests for agent nodes
    - Test empty search results handling
    - Test error handling in each node
    - Test fallback selection when version is ambiguous
    - Test NULL storage for missing metadata fields
    - _Requirements: 5.6, 8.5, 11.6_

- [ ] 11. Checkpoint - Ensure all agent nodes are implemented
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 12. Implement LangGraph workflow
  - [x] 12.1 Create `app/agent/workflow.py` with LangGraph workflow definition
    - Define workflow graph with all nodes
    - Add conditional edges for duplicate detection and validation failures
    - Implement company iteration loop
    - Add error handling at each node
    - _Requirements: 2.1, 2.3, 2.6, 2.7_
  
  - [ ]* 12.2 Write property test for conditional workflow branching
    - **Property 12: Conditional Workflow Branching**
    - **Validates: Requirements 2.7**
  
  - [ ]* 12.3 Write property test for company loading
    - **Property 13: Company Loading**
    - **Validates: Requirements 1.5**
  
  - [ ]* 12.4 Write integration tests for workflow
    - Test end-to-end workflow execution
    - Test error recovery and continuation
    - Test state preservation across nodes
    - _Requirements: 2.2, 2.6, 6.4_

- [x] 13. Implement logging and monitoring
  - [x] 13.1 Add logging to all services and nodes
    - Log search requests with company name and correlation ID
    - Log URL validation attempts with results
    - Log download operations with file size and outcome
    - Apply privacy filters to sensitive information
    - _Requirements: 15.1, 15.2, 15.3, 15.7_
  
  - [x] 13.2 Add metrics recording
    - Record search latency, validation success rate, download throughput
    - Track active searches and downloads with gauge metrics
    - _Requirements: 15.4, 15.6_
  
  - [ ]* 13.3 Write property test for logging and metrics
    - **Property 10: Comprehensive Logging and Metrics**
    - **Validates: Requirements 15.1, 15.2, 15.3, 15.4, 15.6, 15.7**

- [x] 14. Implement error handling and resilience
  - [x] 14.1 Add retry logic with exponential backoff to services
    - Implement retry decorator for transient failures
    - Log all errors with correlation IDs and error codes
    - _Requirements: 14.2, 14.4_
  
  - [x] 14.2 Add circuit breaker for VertexAI API calls
    - Implement circuit breaker pattern
    - Return descriptive errors when circuit is open
    - _Requirements: 14.1_
  
  - [x] 14.3 Add rate limit handling
    - Detect rate limit errors from VertexAI
    - Return HTTP 429 with retry-after information
    - _Requirements: 14.3_
  
  - [ ]* 14.4 Write property test for error handling and retry
    - **Property 15: Error Handling and Retry**
    - **Validates: Requirements 14.2, 14.4**
  
  - [ ]* 14.5 Write property test for partial failure handling
    - **Property 16: Partial Failure Handling**
    - **Validates: Requirements 14.6**
  
  - [ ]* 14.6 Write unit tests for error handling
    - Test circuit breaker behavior
    - Test rate limit handling
    - Test timeout handling
    - _Requirements: 14.1, 14.3, 14.5_

- [x] 15. Implement API endpoints
  - [x] 15.1 Create `app/api/routes.py` with sustainability process endpoint
    - Define POST `/api/v1/sustainability/process` endpoint
    - Trigger LangGraph workflow execution
    - Return ProcessingSummary with all counts and correlation IDs
    - Implement rate limiting (only one process at a time)
    - Return HTTP 409 if job already running
    - _Requirements: 13.1, 13.2, 13.3, 13.4, 13.5, 13.6_
  
  - [ ]* 15.2 Write property test for batch processing
    - **Property 7: Batch Processing Resilience**
    - **Validates: Requirements 6.1, 6.3, 6.4, 6.5, 6.7**
  
  - [ ]* 15.3 Write property test for API response format
    - **Property 17: API Response Format**
    - **Validates: Requirements 13.3, 13.4**
  
  - [ ]* 15.4 Write unit tests for API endpoint
    - Test endpoint without request body
    - Test concurrent request handling (409 response)
    - Test response structure
    - _Requirements: 13.2, 13.5, 13.6_

- [x] 16. Implement database query support
  - [x] 16.1 Add query methods to CompanyDocument model
    - Implement query by company_id
    - Implement query by status
    - Implement query by date range
    - _Requirements: 12.6_
  
  - [ ]* 16.2 Write property test for database queries
    - **Property 21: Database Query Support**
    - **Validates: Requirements 12.6**
  
  - [ ]* 16.3 Write property test for timestamp tracking
    - **Property 22: Timestamp Tracking**
    - **Validates: Requirements 12.5**

- [x] 17. Create FastAPI application
  - [x] 17.1 Create `app/main.py` with FastAPI application
    - Initialize FastAPI app
    - Include API routes
    - Add startup event to validate configuration
    - Add CORS middleware if needed
    - Configure logging
    - _Requirements: 19.3_
  
  - [x] 17.2 Add startup configuration validation
    - Validate VertexAI credentials on startup
    - Validate database connection
    - Create download directory if missing
    - Fail fast with descriptive errors if misconfigured
    - _Requirements: 16.4_
  
  - [ ]* 17.3 Write integration tests for application startup
    - Test startup with valid configuration
    - Test startup with invalid configuration
    - Test download directory creation
    - _Requirements: 16.4, 16.5_

- [ ] 18. Checkpoint - Ensure complete application is functional
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 19. Create deployment configuration
  - [x] 19.1 Create `.env.example` with all configuration variables
    - Document all VertexAI settings
    - Document all download settings
    - Document all timeout and retry settings
    - Document database connection settings
    - _Requirements: 16.1, 16.2_
  
  - [x] 19.2 Update README.md with setup and usage instructions
    - Document installation steps
    - Document configuration steps
    - Document how to run the service
    - Document API endpoints
    - _Requirements: 19.1, 19.2, 19.5_
  
  - [x] 19.3 Create example script to populate companies table
    - Create script to insert sample companies
    - Document how to manage companies via direct database access
    - _Requirements: 1.4_

- [ ] 20. Final integration testing
  - [ ]* 20.1 Write end-to-end integration tests
    - Test complete workflow from API call to file download
    - Test with multiple companies
    - Test with duplicate documents
    - Test with invalid URLs
    - Test error recovery
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5_
  
  - [ ]* 20.2 Write property test for LLM-based selection reasoning
    - **Property 14: LLM-Based Selection Reasoning**
    - **Validates: Requirements 2.5**

- [ ] 21. Final checkpoint - Ensure all tests pass
  - Run full test suite
  - Verify all property tests pass with 100+ iterations
  - Verify all unit tests pass
  - Verify all integration tests pass
  - Ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP
- Each task references specific requirements for traceability
- Checkpoints ensure incremental validation
- Property tests validate universal correctness properties with minimum 100 iterations
- Unit tests validate specific examples and edge cases
- All Python packages should be installed in the `venv` virtual environment
- The microservice runs independently on its own port but shares the PostgreSQL database
- LangGraph orchestrates the multi-step agent workflow with conditional branching
- VertexAI Enterprise Web Search provides grounding for source attribution
- All async operations use asyncio and aiohttp for performance

