# Design Document: VertexAI Sustainability Search Agent

## Overview

This feature implements an orchestrated AI agent using LangGraph to automatically discover and download sustainability reports for all companies in a database. The agent uses VertexAI Enterprise Web Search to find reports, LLM reasoning to select the most recent versions, extracts comprehensive metadata, checks for duplicates, and downloads new reports. The system is designed as a standalone microservice that can be deployed independently.

The agent workflow consists of multiple nodes orchestrated by LangGraph: query generation, document search, result selection, metadata extraction, duplicate checking, URL validation, and document download. Each company is processed sequentially with full state tracking and error handling.

## Architecture

### High-Level Architecture

```
┌─────────────────┐
│   API Client    │
└────────┬────────┘
         │ POST /api/v1/sustainability/process
         ▼
┌──────────────────────────────────────────────────────┐
│         FastAPI Application Layer                    │
│  ┌────────────────────────────────────────────────┐ │
│  │  SustainabilityProcessRouter                   │ │
│  │  - Trigger agent execution                     │ │
│  │  - Return processing summary                   │ │
│  └──────────────┬─────────────────────────────────┘ │
└─────────────────┼────────────────────────────────────┘
                  │
                  ▼
┌──────────────────────────────────────────────────────┐
│           LangGraph Agent Orchestration              │
│  ┌────────────────────────────────────────────────┐ │
│  │  Agent State (shared across nodes)             │ │
│  │  - companies: List[Company]                    │ │
│  │  - current_company: Company                    │ │
│  │  - search_results: List[SearchResult]          │ │
│  │  - selected_document: DocumentMetadata         │ │
│  │  - validation_result: ValidationResult         │ │
│  │  - download_result: DownloadResult             │ │
│  │  - processing_summary: ProcessingSummary       │ │
│  └────────────────────────────────────────────────┘ │
│                                                      │
│  ┌────────────────────────────────────────────────┐ │
│  │  Agent Workflow Nodes                          │ │
│  │  1. Load Companies Node                        │ │
│  │  2. Query Generation Node (LLM)                │ │
│  │  3. Search Node (VertexAI)                     │ │
│  │  4. Selection Node (LLM)                       │ │
│  │  5. Metadata Extraction Node (LLM)             │ │
│  │  6. Duplicate Check Node                       │ │
│  │  7. URL Validation Node                        │ │
│  │  8. Download Node                              │ │
│  │  9. Update Status Node                         │ │
│  └────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────┘
                  │
                  ▼
┌──────────────────────────────────────────────────────┐
│              Service Layer                           │
│  ┌────────────────────────────────────────────────┐ │
│  │  VertexAISearchService                         │ │
│  │  - Initialize VertexAI client                  │ │
│  │  - Execute grounded search                     │ │
│  │  - Extract URLs from results                   │ │
│  └────────────────────────────────────────────────┘ │
│  ┌────────────────────────────────────────────────┐ │
│  │  URLValidationService                          │ │
│  │  - Send HEAD requests                          │ │
│  │  - Verify Content-Type                         │ │
│  │  - Follow redirects                            │ │
│  └────────────────────────────────────────────────┘ │
│  ┌────────────────────────────────────────────────┐ │
│  │  DownloadService                               │ │
│  │  - Stream PDF downloads                        │ │
│  │  - Verify PDF headers                          │ │
│  │  - Save to file system                         │ │
│  └────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────┘
                  │
                  ▼
┌──────────────────────────────────────────────────────┐
│              Data Layer                              │
│  ┌────────────────────────────────────────────────┐ │
│  │  PostgreSQL Database                           │ │
│  │  - companies table                             │ │
│  │  - company_documents table                     │ │
│  └────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────┘
```

### Microservice Structure

The sustainability agent is organized as a separate microservice in the `sustainability-agent/` directory:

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
├── requirements.txt
├── .env
└── README.md
```

### LangGraph Workflow

The agent workflow is defined using LangGraph with the following node sequence:

1. **Load Companies Node**: Retrieves all companies from the database
2. **Iterate Companies**: For each company, execute the following sub-workflow:
   - **Query Generation Node**: Uses LLM to generate optimized search query
   - **Search Node**: Calls VertexAI Enterprise Web Search
   - **Selection Node**: Uses LLM to select the most recent report
   - **Metadata Extraction Node**: Uses LLM to extract document metadata
   - **Duplicate Check Node**: Queries database to check for existing documents
   - **URL Validation Node**: Validates that URL points to a PDF
   - **Download Node**: Downloads the PDF document
   - **Update Status Node**: Updates database with results
3. **Summarize Results**: Aggregates processing results across all companies

The workflow uses conditional edges to skip download when duplicates are detected or validation fails.

## Components and Interfaces

### Agent State

The agent state is shared across all nodes and contains:

```python
class AgentState(TypedDict):
    companies: List[Company]
    current_company_index: int
    current_company: Optional[Company]
    search_query: Optional[str]
    search_results: List[SearchResult]
    selected_document: Optional[DocumentMetadata]
    is_duplicate: bool
    validation_result: Optional[ValidationResult]
    download_result: Optional[DownloadResult]
    processing_summary: ProcessingSummary
    errors: List[ErrorInfo]
```

### Core Models

**Company Model**:
```python
class Company(BaseModel):
    id: UUID
    company_name: str
    isin: str
```

**DocumentMetadata Model**:
```python
class DocumentMetadata(BaseModel):
    company_id: UUID
    document_title: str
    document_url: str
    published_date: Optional[date]
    page_count: Optional[int]
    metadata: Dict[str, Any]
```

**SearchResult Model**:
```python
class SearchResult(BaseModel):
    title: str
    url: str
    snippet: str
    grounding_metadata: Dict[str, Any]
```

**ValidationResult Model**:
```python
class ValidationResult(BaseModel):
    is_valid: bool
    content_type: Optional[str]
    status_code: Optional[int]
    error_message: Optional[str]
```

**DownloadResult Model**:
```python
class DownloadResult(BaseModel):
    success: bool
    file_path: Optional[str]
    file_size: Optional[int]
    error_message: Optional[str]
```

**ProcessingSummary Model**:
```python
class ProcessingSummary(BaseModel):
    total_companies: int
    successful_downloads: int
    skipped_duplicates: int
    failed_validations: int
    failed_downloads: int
    errors: List[ErrorInfo]
```

### Service Interfaces

**VertexAISearchService**:
```python
class VertexAISearchService:
    def __init__(self, project_id: str, location: str, search_engine_id: str):
        """Initialize VertexAI search client"""
        
    async def search(self, query: str, max_results: int = 10) -> List[SearchResult]:
        """Execute grounded web search and return results"""
```

**URLValidationService**:
```python
class URLValidationService:
    async def validate_url(self, url: str, max_redirects: int = 5, timeout: int = 10) -> ValidationResult:
        """Validate that URL points to a valid PDF document"""
```

**DownloadService**:
```python
class DownloadService:
    def __init__(self, download_dir: str, max_file_size: int = 100_000_000):
        """Initialize download service with directory and size limits"""
        
    async def download_pdf(self, url: str, filename: str, max_retries: int = 3) -> DownloadResult:
        """Download PDF from URL with retry logic"""
```

### Agent Node Functions

Each node is a function that takes the agent state and returns updated state:

```python
async def load_companies_node(state: AgentState) -> AgentState:
    """Load all companies from database"""
    
async def query_generation_node(state: AgentState) -> AgentState:
    """Generate optimized search query using LLM"""
    
async def search_node(state: AgentState) -> AgentState:
    """Execute VertexAI search"""
    
async def selection_node(state: AgentState) -> AgentState:
    """Select most recent report using LLM"""
    
async def metadata_extraction_node(state: AgentState) -> AgentState:
    """Extract document metadata using LLM"""
    
async def duplicate_check_node(state: AgentState) -> AgentState:
    """Check if document already exists in database"""
    
async def url_validation_node(state: AgentState) -> AgentState:
    """Validate URL points to PDF"""
    
async def download_node(state: AgentState) -> AgentState:
    """Download PDF document"""
    
async def update_status_node(state: AgentState) -> AgentState:
    """Update database with processing results"""
```

### API Endpoints

**Process All Companies**:
```
POST /api/v1/sustainability/process
Response: ProcessingSummary
```

## Data Models

### Database Schema

**companies table**:
```sql
CREATE TABLE companies (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_name VARCHAR(255) NOT NULL,
    isin VARCHAR(12) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE UNIQUE INDEX idx_companies_isin ON companies(isin);
```

**company_documents table**:
```sql
CREATE TABLE company_documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    document_title VARCHAR(500) NOT NULL,
    document_url TEXT NOT NULL,
    published_date DATE,
    page_count INTEGER,
    metadata JSONB,
    file_path TEXT,
    status VARCHAR(50) NOT NULL DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_company_documents_company_id ON company_documents(company_id);
CREATE INDEX idx_company_documents_title ON company_documents(document_title);
CREATE INDEX idx_company_documents_published_date ON company_documents(published_date);
CREATE INDEX idx_company_documents_status ON company_documents(status);
```

### SQLAlchemy Models

**Company Model**:
```python
class Company(Base):
    __tablename__ = "companies"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    company_name = Column(String(255), nullable=False)
    isin = Column(String(12), nullable=False, unique=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    documents = relationship("CompanyDocument", back_populates="company", cascade="all, delete-orphan")
```

**CompanyDocument Model**:
```python
class CompanyDocument(Base):
    __tablename__ = "company_documents"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    company_id = Column(UUID(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
    document_title = Column(String(500), nullable=False)
    document_url = Column(Text, nullable=False)
    published_date = Column(Date, nullable=True)
    page_count = Column(Integer, nullable=True)
    metadata = Column(JSONB, nullable=True)
    file_path = Column(Text, nullable=True)
    status = Column(String(50), nullable=False, default="pending")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    company = relationship("Company", back_populates="documents")
```


## Correctness Properties

A property is a characteristic or behavior that should hold true across all valid executions of a system—essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.

### Property Reflection

After analyzing all acceptance criteria, I identified the following redundancies and consolidations:

- Properties 3.6, 3.7, 3.8, 12.1, 12.2, 12.3 all test status transitions - consolidated into Property 1
- Properties 4.1, 4.2, 4.3, 4.4, 4.5 all test duplicate detection - consolidated into Property 2
- Properties 5.1, 5.2, 5.3, 5.4, 5.5 all test latest version selection - consolidated into Property 3
- Properties 11.1, 11.2, 11.3, 11.4, 11.5, 11.6, 11.7 all test metadata extraction - consolidated into Property 4
- Properties 9.1, 9.2, 9.3, 9.4, 9.5 all test URL validation - consolidated into Property 5
- Properties 10.1, 10.3, 10.4, 10.6 all test PDF download - consolidated into Property 6
- Properties 6.1, 6.3, 6.4, 6.5 all test batch processing - consolidated into Property 7
- Properties 2.4, 8.1 both test query generation - consolidated into Property 8
- Properties 8.3, 8.4, 8.6 all test search result processing - consolidated into Property 9
- Properties 15.1, 15.2, 15.3, 15.4, 15.6 all test logging and metrics - consolidated into Property 10

### Core Properties

Property 1: Document Status Lifecycle
*For any* document processing workflow, the status should transition from 'pending' when metadata is stored, to 'completed' with file_path when download succeeds, or to 'failed' with error details when download fails
**Validates: Requirements 3.6, 3.7, 3.8, 12.1, 12.2, 12.3**

Property 2: Duplicate Detection and Prevention
*For any* document with matching company_id, document_title, and published_date, the system should detect it as a duplicate, skip metadata insertion, skip download, and log the skip action
**Validates: Requirements 4.1, 4.2, 4.3, 4.4, 4.5, 12.4**

Property 3: Latest Version Selection
*For any* set of search results for a company, the agent should select exactly one document representing the most recent sustainability report by extracting year information from titles, URLs, and metadata, preferring explicit year indicators over ambiguous terms
**Validates: Requirements 5.1, 5.2, 5.3, 5.4, 5.5, 5.7**

Property 4: Metadata Extraction Completeness
*For any* selected document, the agent should extract all available metadata fields (title, published_date, page_count, source_url) from search results, store NULL for missing fields, and store all metadata in JSON format in the database
**Validates: Requirements 11.1, 11.2, 11.3, 11.4, 11.5, 11.6, 11.7**

Property 5: URL Validation
*For any* URL from search results, the validator should send a HEAD request, verify HTTP status is 200-299, verify Content-Type is application/pdf, follow up to 5 redirects, and exclude invalid URLs from download with logged failure reasons
**Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5**

Property 6: PDF Download and Verification
*For any* validated URL, the downloader should retrieve the PDF via GET request, verify PDF file headers, retry up to 3 times on failure, and store the file with a unique identifier in the configured directory
**Validates: Requirements 10.1, 10.3, 10.4, 10.6**

Property 7: Batch Processing Resilience
*For any* set of companies in the database, the agent should process all companies, track progress for each, continue processing remaining companies when one fails, and return a summary with accurate counts of total processed, successful downloads, skipped duplicates, and failures
**Validates: Requirements 6.1, 6.3, 6.4, 6.5, 6.7**

Property 8: Search Query Generation
*For any* company name, the agent should generate an optimized search query using an LLM that includes the company name and sustainability-related keywords
**Validates: Requirements 2.4, 8.1**

Property 9: Search Result Processing
*For any* search results returned from VertexAI, the agent should extract URLs and metadata, filter results to identify sustainability report URLs based on patterns and content, and limit results to the configured maximum (default 10)
**Validates: Requirements 8.3, 8.4, 8.6**

Property 10: Comprehensive Logging and Metrics
*For any* operation (search, validation, download), the system should log the operation with correlation ID and contextual information, record metrics for latency/success rate/throughput, track active operations with gauge metrics, and apply privacy filters to sensitive information
**Validates: Requirements 15.1, 15.2, 15.3, 15.4, 15.6, 15.7**

Property 11: Agent State Preservation
*For any* workflow execution, the agent should maintain state across all nodes including company information, search results, selected documents, download status, and errors
**Validates: Requirements 2.2, 2.6**

Property 12: Conditional Workflow Branching
*For any* duplicate detection or validation failure, the agent should skip the download node and proceed to the next company
**Validates: Requirements 2.7**

Property 13: Company Loading
*For any* companies in the database, when the agent runs, all companies should be retrieved and loaded into the agent state for processing
**Validates: Requirements 1.5**

Property 14: LLM-Based Selection Reasoning
*For any* document selection, the agent should use LLM reasoning to determine the most recent report and include the reasoning in the stored metadata
**Validates: Requirements 2.5**

Property 15: Error Handling and Retry
*For any* transient failure during download or API calls, the system should implement retry logic with exponential backoff and log all errors with correlation IDs and error codes
**Validates: Requirements 14.2, 14.4**

Property 16: Partial Failure Handling
*For any* batch of URLs being processed, the system should handle cases where some URLs succeed and others fail, returning detailed status for each URL
**Validates: Requirements 14.6**

Property 17: API Response Format
*For any* request to the process endpoint, the response should be JSON containing a processing summary with counts for total_companies, successful_downloads, skipped_duplicates, and failures, along with correlation IDs
**Validates: Requirements 13.3, 13.4**

Property 18: Configuration Loading
*For any* VertexAI configuration setting, the system should support loading from environment variables and provide sensible defaults for timeout values, retry counts, and rate limits
**Validates: Requirements 16.2, 16.3**

Property 19: Download Directory Management
*For any* configured download directory path, the system should automatically create the directory if it doesn't exist and store files there
**Validates: Requirements 16.5**

Property 20: File Size Limits
*For any* download operation, the system should respect the configured maximum file size (default 100MB) and reject downloads exceeding the limit
**Validates: Requirements 16.6**

Property 21: Database Query Support
*For any* query by company, status, or date range, the system should return the correct set of documents matching the query criteria
**Validates: Requirements 12.6**

Property 22: Timestamp Tracking
*For any* document record, the system should automatically set created_at on insertion and update updated_at on modification
**Validates: Requirements 12.5**

## Error Handling

### Error Categories

1. **Configuration Errors**: Invalid or missing VertexAI credentials, misconfigured settings
   - Fail fast on startup with descriptive error messages
   - Prevent operations until configuration is fixed

2. **External Service Errors**: VertexAI API unavailable, rate limits exceeded, network timeouts
   - Implement circuit breaker for VertexAI API calls
   - Retry transient failures with exponential backoff
   - Return HTTP 429 for rate limit errors with retry-after information
   - Log all errors with correlation IDs

3. **Validation Errors**: Invalid URLs, non-PDF content, broken links
   - Log validation failures with detailed reasons
   - Exclude invalid URLs from download
   - Continue processing remaining companies

4. **Download Errors**: Network failures, timeouts, invalid PDF content, insufficient storage
   - Retry up to 3 times with exponential backoff
   - Update document status to 'failed' with error details
   - Continue processing remaining companies

5. **Database Errors**: Connection failures, constraint violations, transaction conflicts
   - Use database transactions for duplicate checking
   - Handle foreign key violations gracefully
   - Log errors and mark company as failed

### Error Recovery

- **Partial Failures**: When processing multiple companies, failures for one company should not stop processing of remaining companies
- **State Preservation**: Agent state should capture all errors for reporting in the final summary
- **Graceful Degradation**: Missing metadata fields should be stored as NULL rather than failing the entire operation
- **Idempotency**: Duplicate detection ensures the same report is not downloaded multiple times even if the agent is run repeatedly

## Testing Strategy

### Dual Testing Approach

This feature requires both unit tests and property-based tests for comprehensive coverage:

- **Unit tests**: Verify specific examples, edge cases, and error conditions
- **Property tests**: Verify universal properties across all inputs

### Property-Based Testing

We will use the `hypothesis` library for Python to implement property-based tests. Each correctness property will be implemented as a property-based test with minimum 100 iterations.

**Test Configuration**:
```python
from hypothesis import given, settings
import hypothesis.strategies as st

@settings(max_examples=100)
@given(...)
def test_property_name(...):
    # Test implementation
```

**Test Tagging**:
Each property test must include a comment referencing the design property:
```python
# Feature: vertexai-sustainability-search, Property 1: Document Status Lifecycle
```

### Unit Testing Focus

Unit tests should focus on:
- Specific examples of query generation, metadata extraction, and selection logic
- Edge cases: empty search results, missing metadata fields, invalid URLs
- Error conditions: API failures, network timeouts, invalid credentials
- Integration points: Database operations, VertexAI API calls, file system operations

### Property Testing Focus

Property tests should focus on:
- Status lifecycle transitions across all documents
- Duplicate detection across all possible document combinations
- Latest version selection across all search result sets
- Metadata extraction completeness across all search results
- URL validation across all URL formats
- Batch processing resilience across all company sets
- Logging and metrics across all operations

### Test Data Generation

For property-based tests, we need generators for:
- Random company names and ISINs
- Random search results with varying metadata
- Random URLs with different formats and content types
- Random document titles with year information in various formats
- Random dates and timestamps
- Random file sizes and content

### Integration Testing

Integration tests should verify:
- End-to-end workflow from API call to file download
- Database schema and migrations
- VertexAI API integration (with mocked responses)
- File system operations
- Error handling and recovery

### Test Environment

- Use pytest as the test framework
- Use hypothesis for property-based testing
- Use pytest-asyncio for async test support
- Use pytest-mock for mocking external services
- Use a test database (PostgreSQL) for integration tests
- Mock VertexAI API calls to avoid external dependencies

