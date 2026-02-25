"""
Agent workflow nodes for LangGraph orchestration.

This module implements all agent nodes for the sustainability report discovery
and download workflow. Each node is a function that takes the agent state and
returns updated state.
"""
import logging
from typing import Dict, Any
from datetime import datetime
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .state import (
    AgentState,
    CompanyInfo,
    ProcessingSummary,
    ErrorInfo,
    SearchResult,
    DocumentMetadata,
    ValidationResult,
    DownloadResult,
)
from ..models.company import Company
from ..models.document import CompanyDocument
from ..database.session import get_db
from ..services.vertexai_search import VertexAISearchService
from ..services.url_validator import URLValidationService
from ..services.downloader import DownloadService
from ..config import get_settings
from ..utils.logging import get_logger, log_with_context, get_correlation_id


logger = get_logger(__name__)


async def load_companies_node(state: AgentState) -> AgentState:
    """Load all companies from database and initialize processing summary.
    
    This node retrieves all companies from the companies table and initializes
    the processing_summary counters for tracking batch processing results.
    
    Args:
        state: Current agent state
        
    Returns:
        Updated agent state with companies loaded and processing_summary initialized
        
    Requirements: 1.5, 6.1
    """
    correlation_id = get_correlation_id()
    log_with_context(
        logger,
        logging.INFO,
        "Loading companies from database",
        correlation_id=correlation_id
    )
    
    try:
        # Get database session
        async for session in get_db():
            # Query all companies
            result = await session.execute(select(Company))
            companies_db = result.scalars().all()
            
            # Convert to CompanyInfo objects
            companies = [
                CompanyInfo(
                    id=company.id,
                    company_name=company.company_name,
                    isin=company.isin
                )
                for company in companies_db
            ]
            
            log_with_context(
                logger,
                logging.INFO,
                "Loaded companies from database",
                correlation_id=correlation_id,
                companies_count=len(companies)
            )
            
            # Initialize processing summary
            processing_summary = ProcessingSummary(
                total_companies=len(companies),
                successful_downloads=0,
                skipped_duplicates=0,
                failed_validations=0,
                failed_downloads=0,
                errors=[]
            )
            
            # Update state
            state["companies"] = companies
            state["current_company_index"] = 0
            state["processing_summary"] = processing_summary
            state["errors"] = []
            
            return state
            
    except Exception as e:
        error_msg = f"Failed to load companies from database: {str(e)}"
        logger.error(error_msg)
        
        # Create error info
        error_info = ErrorInfo(
            company_id=None,
            company_name=None,
            error_type="DatabaseError",
            error_message=error_msg,
            timestamp=datetime.utcnow()
        )
        
        # Update state with error
        state["errors"] = state.get("errors", []) + [error_info]
        state["companies"] = []
        state["processing_summary"] = ProcessingSummary(
            total_companies=0,
            successful_downloads=0,
            skipped_duplicates=0,
            failed_validations=0,
            failed_downloads=0,
            errors=[error_info]
        )
        
        return state



async def query_generation_node(state: AgentState) -> AgentState:
    """Generate optimized search query using LLM.
    
    This node uses an LLM to generate an optimized search query based on the
    company name, including sustainability-related keywords to improve search
    relevance for sustainability reports.
    
    Args:
        state: Current agent state with current_company set
        
    Returns:
        Updated agent state with search_query generated
        
    Requirements: 2.4, 8.1
    """
    current_company = state.get("current_company")
    
    if not current_company:
        logger.warning("No current company set for query generation")
        return state
    
    company_name = current_company.company_name
    correlation_id = get_correlation_id()
    
    log_with_context(
        logger,
        logging.INFO,
        "Generating search query for company",
        correlation_id=correlation_id,
        company_name=company_name,
        company_id=str(current_company.id)
    )
    
    try:
        # Import LangChain components
        from langchain_google_vertexai import ChatVertexAI
        from langchain.prompts import ChatPromptTemplate
        
        # Get settings
        settings = get_settings()
        
        # Initialize LLM
        llm = ChatVertexAI(
            model_name=settings.llm_model,
            temperature=settings.llm_temperature,
            project=settings.vertexai_project_id,
            location=settings.vertexai_location,
        )
        
        # Create prompt template
        prompt = ChatPromptTemplate.from_messages([
            ("system", """You are an expert at generating search queries for finding corporate sustainability reports.
Your task is to create an optimized search query that will find the most recent sustainability report for a given company.

Guidelines:
- Include the company name
- Add relevant sustainability keywords (e.g., "sustainability report", "ESG report", "annual sustainability")
- Keep the query concise and focused
- Prioritize finding official published reports
- Return ONLY the search query, no explanations"""),
            ("human", "Generate a search query to find the latest sustainability report for: {company_name}")
        ])
        
        # Generate query
        chain = prompt | llm
        response = await chain.ainvoke({"company_name": company_name})
        
        # Extract query from response
        search_query = response.content.strip()
        
        log_with_context(
            logger,
            logging.INFO,
            "Generated search query",
            correlation_id=correlation_id,
            company_name=company_name,
            search_query=search_query
        )
        
        # Update state
        state["search_query"] = search_query
        
        return state
        
    except Exception as e:
        error_msg = f"Failed to generate search query for {company_name}: {str(e)}"
        logger.error(error_msg)
        
        # Fallback to simple query
        fallback_query = f"{company_name} sustainability report"
        logger.info(f"Using fallback query: '{fallback_query}'")
        state["search_query"] = fallback_query
        
        # Log error
        error_info = ErrorInfo(
            company_id=current_company.id,
            company_name=company_name,
            error_type="QueryGenerationError",
            error_message=error_msg,
            timestamp=datetime.utcnow()
        )
        state["errors"] = state.get("errors", []) + [error_info]
        
        return state



async def search_node(state: AgentState) -> AgentState:
    """Execute VertexAI search with generated query.
    
    This node calls the VertexAISearchService with the generated query to find
    sustainability reports. It handles empty results and service errors gracefully.
    
    Args:
        state: Current agent state with search_query set
        
    Returns:
        Updated agent state with search_results populated
        
    Requirements: 8.2, 8.5, 8.7
    """
    search_query = state.get("search_query")
    current_company = state.get("current_company")
    
    if not search_query:
        logger.warning("No search query available for search")
        state["search_results"] = []
        return state
    
    company_name = current_company.company_name if current_company else "Unknown"
    correlation_id = get_correlation_id()
    
    log_with_context(
        logger,
        logging.INFO,
        "Executing search for company",
        correlation_id=correlation_id,
        company_name=company_name,
        search_query=search_query
    )
    
    try:
        # Get settings
        settings = get_settings()
        
        # Initialize VertexAI search service
        search_service = VertexAISearchService(
            project_id=settings.vertexai_project_id,
            location=settings.vertexai_location,
            search_engine_id=settings.vertexai_search_engine_id,
            credentials_path=settings.vertexai_credentials_path
        )
        
        # Execute search
        search_results = await search_service.search(
            query=search_query,
            max_results=settings.max_search_results
        )
        
        # Convert to agent SearchResult format (they should be compatible)
        state["search_results"] = search_results
        
        if not search_results:
            log_with_context(
                logger,
                logging.INFO,
                "No search results found for company",
                correlation_id=correlation_id,
                company_name=company_name
            )
        else:
            log_with_context(
                logger,
                logging.INFO,
                "Found search results for company",
                correlation_id=correlation_id,
                company_name=company_name,
                results_count=len(search_results)
            )
        
        return state
        
    except RuntimeError as e:
        # VertexAI service errors
        error_msg = f"VertexAI search failed for {company_name}: {str(e)}"
        logger.error(error_msg)
        
        # Set empty results
        state["search_results"] = []
        
        # Log error
        error_info = ErrorInfo(
            company_id=current_company.id if current_company else None,
            company_name=company_name,
            error_type="SearchError",
            error_message=error_msg,
            timestamp=datetime.utcnow()
        )
        state["errors"] = state.get("errors", []) + [error_info]
        
        return state
        
    except Exception as e:
        # Unexpected errors
        error_msg = f"Unexpected error during search for {company_name}: {str(e)}"
        logger.error(error_msg)
        
        # Set empty results
        state["search_results"] = []
        
        # Log error
        error_info = ErrorInfo(
            company_id=current_company.id if current_company else None,
            company_name=company_name,
            error_type="UnexpectedSearchError",
            error_message=error_msg,
            timestamp=datetime.utcnow()
        )
        state["errors"] = state.get("errors", []) + [error_info]
        
        return state



async def selection_node(state: AgentState) -> AgentState:
    """Select the most recent sustainability report using LLM.
    
    This node uses an LLM to analyze search results and select the most recent
    sustainability report. It extracts year information from titles, URLs, and
    metadata, preferring explicit year indicators over ambiguous terms.
    
    Args:
        state: Current agent state with search_results populated
        
    Returns:
        Updated agent state with selected_document set
        
    Requirements: 2.5, 5.1, 5.2, 5.3, 5.4, 5.5, 5.6, 5.7
    """
    search_results = state.get("search_results", [])
    current_company = state.get("current_company")
    
    if not search_results:
        logger.info("No search results available for selection")
        state["selected_document"] = None
        return state
    
    company_name = current_company.company_name if current_company else "Unknown"
    logger.info(f"Selecting most recent report for company: {company_name} from {len(search_results)} results")
    
    try:
        # Import LangChain components
        from langchain_google_vertexai import ChatVertexAI
        from langchain.prompts import ChatPromptTemplate
        from langchain.output_parsers import PydanticOutputParser
        from pydantic import BaseModel, Field
        
        # Get settings
        settings = get_settings()
        
        # Define output schema
        class SelectionOutput(BaseModel):
            selected_index: int = Field(description="Index of the selected result (0-based)")
            reasoning: str = Field(description="Explanation for why this result was selected")
            extracted_year: str = Field(description="Year extracted from the selected result")
        
        # Initialize LLM
        llm = ChatVertexAI(
            model_name=settings.llm_model,
            temperature=settings.llm_temperature,
            project=settings.vertexai_project_id,
            location=settings.vertexai_location,
        )
        
        # Create parser
        parser = PydanticOutputParser(pydantic_object=SelectionOutput)
        
        # Format search results for prompt
        results_text = ""
        for idx, result in enumerate(search_results):
            results_text += f"\n[{idx}] Title: {result.title}\n"
            results_text += f"    URL: {result.url}\n"
            results_text += f"    Snippet: {result.snippet}\n"
        
        # Create prompt template
        prompt = ChatPromptTemplate.from_messages([
            ("system", """You are an expert at analyzing search results to identify the most recent sustainability report.

Your task is to:
1. Analyze all search results
2. Extract year information from titles, URLs, and snippets
3. Prefer explicit year indicators (e.g., "2024", "2023") over ambiguous terms (e.g., "latest", "current")
4. Select exactly ONE result that represents the most recent sustainability report
5. Provide clear reasoning for your selection

{format_instructions}"""),
            ("human", """Company: {company_name}

Search Results:{results_text}

Select the most recent sustainability report from the results above.""")
        ])
        
        # Generate selection
        chain = prompt | llm | parser
        response = await chain.ainvoke({
            "company_name": company_name,
            "results_text": results_text,
            "format_instructions": parser.get_format_instructions()
        })
        
        # Get selected result
        selected_index = response.selected_index
        
        # Validate index
        if selected_index < 0 or selected_index >= len(search_results):
            logger.warning(f"Invalid selection index {selected_index}, using first result")
            selected_index = 0
        
        selected_result = search_results[selected_index]
        
        logger.info(
            f"Selected result {selected_index}: '{selected_result.title}' "
            f"(Year: {response.extracted_year}, Reasoning: {response.reasoning})"
        )
        
        # Create DocumentMetadata (will be populated with full metadata in next node)
        selected_document = DocumentMetadata(
            company_id=current_company.id,
            document_title=selected_result.title,
            document_url=selected_result.url,
            metadata={
                "selection_reasoning": response.reasoning,
                "extracted_year": response.extracted_year,
                "snippet": selected_result.snippet,
                "grounding_metadata": selected_result.grounding_metadata
            }
        )
        
        state["selected_document"] = selected_document
        
        return state
        
    except Exception as e:
        error_msg = f"Failed to select document for {company_name}: {str(e)}"
        logger.error(error_msg)
        
        # Fallback: select first result
        if search_results:
            logger.info("Using fallback selection: first result")
            selected_result = search_results[0]
            
            selected_document = DocumentMetadata(
                company_id=current_company.id,
                document_title=selected_result.title,
                document_url=selected_result.url,
                metadata={
                    "selection_reasoning": "Fallback selection due to LLM error",
                    "snippet": selected_result.snippet,
                    "grounding_metadata": selected_result.grounding_metadata
                }
            )
            
            state["selected_document"] = selected_document
        else:
            state["selected_document"] = None
        
        # Log error
        error_info = ErrorInfo(
            company_id=current_company.id if current_company else None,
            company_name=company_name,
            error_type="SelectionError",
            error_message=error_msg,
            timestamp=datetime.utcnow()
        )
        state["errors"] = state.get("errors", []) + [error_info]
        
        return state



async def metadata_extraction_node(state: AgentState) -> AgentState:
    """Extract comprehensive metadata from selected document using LLM.
    
    This node uses an LLM to extract metadata from the selected document including
    title, published_date, page_count, and source_url. It stores NULL for missing
    fields and formats metadata as JSON.
    
    Args:
        state: Current agent state with selected_document set
        
    Returns:
        Updated agent state with selected_document metadata enriched
        
    Requirements: 3.5, 11.1, 11.2, 11.3, 11.4, 11.5, 11.6, 11.7
    """
    selected_document = state.get("selected_document")
    current_company = state.get("current_company")
    
    if not selected_document:
        logger.info("No selected document available for metadata extraction")
        return state
    
    company_name = current_company.company_name if current_company else "Unknown"
    logger.info(f"Extracting metadata for document: {selected_document.document_title}")
    
    try:
        # Import LangChain components
        from langchain_google_vertexai import ChatVertexAI
        from langchain.prompts import ChatPromptTemplate
        from langchain.output_parsers import PydanticOutputParser
        from pydantic import BaseModel, Field
        from typing import Optional
        
        # Get settings
        settings = get_settings()
        
        # Define output schema
        class MetadataOutput(BaseModel):
            published_date: Optional[str] = Field(description="Published date in YYYY-MM-DD format, or null if not found")
            page_count: Optional[int] = Field(description="Number of pages in the document, or null if not found")
        
        # Initialize LLM
        llm = ChatVertexAI(
            model_name=settings.llm_model,
            temperature=settings.llm_temperature,
            project=settings.vertexai_project_id,
            location=settings.vertexai_location,
        )
        
        # Create parser
        parser = PydanticOutputParser(pydantic_object=MetadataOutput)
        
        # Create prompt template
        prompt = ChatPromptTemplate.from_messages([
            ("system", """You are an expert at extracting metadata from document information.

Your task is to:
1. Extract the published date from the title, URL, or snippet (format as YYYY-MM-DD)
2. Extract the page count if mentioned in the snippet
3. Return null for any field that cannot be determined

{format_instructions}"""),
            ("human", """Document Information:
Title: {title}
URL: {url}
Snippet: {snippet}

Extract the metadata from this document information.""")
        ])
        
        # Generate metadata
        chain = prompt | llm | parser
        response = await chain.ainvoke({
            "title": selected_document.document_title,
            "url": selected_document.document_url,
            "snippet": selected_document.metadata.get("snippet", ""),
            "format_instructions": parser.get_format_instructions()
        })
        
        # Parse published_date
        published_date = None
        if response.published_date:
            try:
                from datetime import datetime
                published_date = datetime.strptime(response.published_date, "%Y-%m-%d").date()
            except ValueError:
                logger.warning(f"Invalid date format: {response.published_date}")
        
        # Update selected_document with extracted metadata
        selected_document.published_date = published_date
        selected_document.page_count = response.page_count
        
        logger.info(
            f"Extracted metadata - Published Date: {published_date}, "
            f"Page Count: {response.page_count}"
        )
        
        state["selected_document"] = selected_document
        
        return state
        
    except Exception as e:
        error_msg = f"Failed to extract metadata for {company_name}: {str(e)}"
        logger.error(error_msg)
        
        # Keep selected_document with NULL values for missing fields
        logger.info("Continuing with NULL values for missing metadata fields")
        
        # Log error
        error_info = ErrorInfo(
            company_id=current_company.id if current_company else None,
            company_name=company_name,
            error_type="MetadataExtractionError",
            error_message=error_msg,
            timestamp=datetime.utcnow()
        )
        state["errors"] = state.get("errors", []) + [error_info]
        
        return state



async def duplicate_check_node(state: AgentState) -> AgentState:
    """Check if document already exists in database.
    
    This node queries the database for existing documents matching company_id,
    document_title, and published_date. It sets the is_duplicate flag in state
    and logs duplicate detection.
    
    Args:
        state: Current agent state with selected_document set
        
    Returns:
        Updated agent state with is_duplicate flag set
        
    Requirements: 4.1, 4.2, 4.4
    """
    selected_document = state.get("selected_document")
    current_company = state.get("current_company")
    
    if not selected_document:
        logger.info("No selected document available for duplicate check")
        state["is_duplicate"] = False
        return state
    
    company_name = current_company.company_name if current_company else "Unknown"
    logger.info(f"Checking for duplicate document: {selected_document.document_title}")
    
    try:
        # Get database session
        async for session in get_db():
            # Build query to check for duplicates
            query = select(CompanyDocument).where(
                CompanyDocument.company_id == selected_document.company_id,
                CompanyDocument.document_title == selected_document.document_title
            )
            
            # Add published_date to query if available
            if selected_document.published_date:
                query = query.where(
                    CompanyDocument.published_date == selected_document.published_date
                )
            
            # Execute query
            result = await session.execute(query)
            existing_document = result.scalars().first()
            
            # Set is_duplicate flag
            is_duplicate = existing_document is not None
            state["is_duplicate"] = is_duplicate
            
            if is_duplicate:
                logger.info(
                    f"Duplicate detected for company {company_name}: "
                    f"'{selected_document.document_title}' "
                    f"(Published: {selected_document.published_date})"
                )
            else:
                logger.info(f"No duplicate found for document: {selected_document.document_title}")
            
            return state
            
    except Exception as e:
        error_msg = f"Failed to check for duplicates for {company_name}: {str(e)}"
        logger.error(error_msg)
        
        # Assume not duplicate to allow processing to continue
        state["is_duplicate"] = False
        
        # Log error
        error_info = ErrorInfo(
            company_id=current_company.id if current_company else None,
            company_name=company_name,
            error_type="DuplicateCheckError",
            error_message=error_msg,
            timestamp=datetime.utcnow()
        )
        state["errors"] = state.get("errors", []) + [error_info]
        
        return state



async def url_validation_node(state: AgentState) -> AgentState:
    """Validate that selected document URL points to a valid PDF.
    
    This node calls the URLValidationService to verify that the URL returns
    a successful HTTP status and points to a PDF document. It stores the
    validation result in state.
    
    Args:
        state: Current agent state with selected_document set
        
    Returns:
        Updated agent state with validation_result set
        
    Requirements: 9.1, 9.2, 9.3, 9.4, 9.5
    """
    selected_document = state.get("selected_document")
    current_company = state.get("current_company")
    is_duplicate = state.get("is_duplicate", False)
    
    # Skip validation if duplicate
    if is_duplicate:
        logger.info("Skipping URL validation for duplicate document")
        state["validation_result"] = None
        return state
    
    if not selected_document:
        logger.info("No selected document available for URL validation")
        state["validation_result"] = None
        return state
    
    company_name = current_company.company_name if current_company else "Unknown"
    url = selected_document.document_url
    logger.info(f"Validating URL for company {company_name}: {url}")
    
    try:
        # Get settings
        settings = get_settings()
        
        # Initialize URL validation service
        validator = URLValidationService()
        
        # Validate URL
        validation_result = await validator.validate_url(
            url=url,
            max_redirects=settings.max_redirects,
            timeout=settings.validation_timeout
        )
        
        # Store result in state
        state["validation_result"] = validation_result
        
        if validation_result.is_valid:
            logger.info(
                f"URL validation successful: {url} "
                f"(Content-Type: {validation_result.content_type}, "
                f"Status: {validation_result.status_code})"
            )
        else:
            logger.warning(
                f"URL validation failed: {url} "
                f"(Error: {validation_result.error_message})"
            )
        
        return state
        
    except Exception as e:
        error_msg = f"Failed to validate URL for {company_name}: {str(e)}"
        logger.error(error_msg)
        
        # Create failed validation result
        validation_result = ValidationResult(
            is_valid=False,
            content_type=None,
            status_code=None,
            error_message=error_msg
        )
        state["validation_result"] = validation_result
        
        # Log error
        error_info = ErrorInfo(
            company_id=current_company.id if current_company else None,
            company_name=company_name,
            error_type="ValidationError",
            error_message=error_msg,
            timestamp=datetime.utcnow()
        )
        state["errors"] = state.get("errors", []) + [error_info]
        
        return state



async def download_node(state: AgentState) -> AgentState:
    """Download PDF document from validated URL.
    
    This node calls the DownloadService to retrieve the PDF document from
    the validated URL. It stores the download result in state.
    
    Args:
        state: Current agent state with validation_result set
        
    Returns:
        Updated agent state with download_result set
        
    Requirements: 10.1, 10.2, 10.3, 10.4, 10.5, 10.6
    """
    selected_document = state.get("selected_document")
    current_company = state.get("current_company")
    validation_result = state.get("validation_result")
    is_duplicate = state.get("is_duplicate", False)
    
    # Skip download if duplicate
    if is_duplicate:
        logger.info("Skipping download for duplicate document")
        state["download_result"] = None
        return state
    
    # Skip download if validation failed
    if not validation_result or not validation_result.is_valid:
        logger.info("Skipping download due to failed validation")
        state["download_result"] = DownloadResult(
            success=False,
            file_path=None,
            file_size=None,
            error_message="URL validation failed"
        )
        return state
    
    if not selected_document:
        logger.info("No selected document available for download")
        state["download_result"] = None
        return state
    
    company_name = current_company.company_name if current_company else "Unknown"
    url = selected_document.document_url
    logger.info(f"Downloading PDF for company {company_name}: {url}")
    
    try:
        # Get settings
        settings = get_settings()
        
        # Initialize download service
        downloader = DownloadService(
            download_dir=settings.download_dir,
            max_file_size=settings.max_file_size
        )
        
        # Download PDF
        download_result = await downloader.download_pdf(
            url=url,
            max_retries=settings.max_retries
        )
        
        # Store result in state
        state["download_result"] = download_result
        
        if download_result.success:
            logger.info(
                f"Download successful: {download_result.file_path} "
                f"(Size: {download_result.file_size} bytes)"
            )
        else:
            logger.warning(
                f"Download failed: {url} "
                f"(Error: {download_result.error_message})"
            )
        
        return state
        
    except Exception as e:
        error_msg = f"Failed to download PDF for {company_name}: {str(e)}"
        logger.error(error_msg)
        
        # Create failed download result
        download_result = DownloadResult(
            success=False,
            file_path=None,
            file_size=None,
            error_message=error_msg
        )
        state["download_result"] = download_result
        
        # Log error
        error_info = ErrorInfo(
            company_id=current_company.id if current_company else None,
            company_name=company_name,
            error_type="DownloadError",
            error_message=error_msg,
            timestamp=datetime.utcnow()
        )
        state["errors"] = state.get("errors", []) + [error_info]
        
        return state



async def update_status_node(state: AgentState) -> AgentState:
    """Update database with processing results and update summary counters.
    
    This node creates or updates database records based on processing results:
    - Creates record with status 'pending' if not duplicate
    - Updates record with file_path and status 'completed' on success
    - Updates record with status 'failed' and error details on failure
    - Updates processing_summary counters
    
    Args:
        state: Current agent state with all processing results
        
    Returns:
        Updated agent state with processing_summary updated
        
    Requirements: 3.6, 3.7, 3.8, 4.3, 4.5, 12.1, 12.2, 12.3, 12.4
    """
    selected_document = state.get("selected_document")
    current_company = state.get("current_company")
    is_duplicate = state.get("is_duplicate", False)
    validation_result = state.get("validation_result")
    download_result = state.get("download_result")
    processing_summary = state.get("processing_summary")
    
    if not selected_document or not current_company:
        logger.info("No selected document or current company for status update")
        return state
    
    company_name = current_company.company_name
    logger.info(f"Updating status for company {company_name}")
    
    try:
        # Get database session
        async for session in get_db():
            # Handle duplicate case
            if is_duplicate:
                logger.info(f"Skipping database update for duplicate: {selected_document.document_title}")
                processing_summary.skipped_duplicates += 1
                state["processing_summary"] = processing_summary
                return state
            
            # Handle validation failure
            if not validation_result or not validation_result.is_valid:
                logger.info(f"Recording failed validation for: {selected_document.document_title}")
                
                # Create record with failed status
                document = CompanyDocument(
                    company_id=selected_document.company_id,
                    document_title=selected_document.document_title,
                    document_url=selected_document.document_url,
                    published_date=selected_document.published_date,
                    page_count=selected_document.page_count,
                    document_metadata={
                        **selected_document.metadata,
                        "validation_error": validation_result.error_message if validation_result else "Validation skipped"
                    },
                    file_path=None,
                    status="failed"
                )
                
                session.add(document)
                await session.commit()
                
                processing_summary.failed_validations += 1
                state["processing_summary"] = processing_summary
                return state
            
            # Handle download failure
            if not download_result or not download_result.success:
                logger.info(f"Recording failed download for: {selected_document.document_title}")
                
                # Create record with failed status
                document = CompanyDocument(
                    company_id=selected_document.company_id,
                    document_title=selected_document.document_title,
                    document_url=selected_document.document_url,
                    published_date=selected_document.published_date,
                    page_count=selected_document.page_count,
                    document_metadata={
                        **selected_document.metadata,
                        "download_error": download_result.error_message if download_result else "Download skipped"
                    },
                    file_path=None,
                    status="failed"
                )
                
                session.add(document)
                await session.commit()
                
                processing_summary.failed_downloads += 1
                state["processing_summary"] = processing_summary
                return state
            
            # Handle successful download
            logger.info(f"Recording successful download for: {selected_document.document_title}")
            
            # Create record with completed status
            document = CompanyDocument(
                company_id=selected_document.company_id,
                document_title=selected_document.document_title,
                document_url=selected_document.document_url,
                published_date=selected_document.published_date,
                page_count=selected_document.page_count,
                document_metadata={
                    **selected_document.metadata,
                    "file_size": download_result.file_size,
                    "content_type": validation_result.content_type
                },
                file_path=download_result.file_path,
                status="completed"
            )
            
            session.add(document)
            await session.commit()
            
            processing_summary.successful_downloads += 1
            state["processing_summary"] = processing_summary
            
            logger.info(
                f"Successfully processed company {company_name}: "
                f"file saved to {download_result.file_path}"
            )
            
            return state
            
    except Exception as e:
        error_msg = f"Failed to update status for {company_name}: {str(e)}"
        logger.error(error_msg)
        
        # Log error
        error_info = ErrorInfo(
            company_id=current_company.id if current_company else None,
            company_name=company_name,
            error_type="StatusUpdateError",
            error_message=error_msg,
            timestamp=datetime.utcnow()
        )
        state["errors"] = state.get("errors", []) + [error_info]
        
        # Increment failed downloads counter
        processing_summary.failed_downloads += 1
        state["processing_summary"] = processing_summary
        
        return state
