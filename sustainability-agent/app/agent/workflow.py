"""
LangGraph workflow definition for sustainability report discovery and download.

This module defines the agent workflow using LangGraph with all nodes, edges,
and conditional branching logic. The workflow processes all companies sequentially,
discovering and downloading sustainability reports with full error handling.
"""
import logging
from typing import Literal
from langgraph.graph import StateGraph, END

from .state import AgentState
from .nodes import (
    load_companies_node,
    query_generation_node,
    search_node,
    selection_node,
    metadata_extraction_node,
    duplicate_check_node,
    url_validation_node,
    download_node,
    update_status_node,
)


logger = logging.getLogger(__name__)


def should_continue_processing(state: AgentState) -> Literal["process_company", "end"]:
    """Determine if there are more companies to process.
    
    This function checks if there are remaining companies in the list
    and routes the workflow accordingly.
    
    Args:
        state: Current agent state
        
    Returns:
        "process_company" if more companies exist, "end" otherwise
    """
    companies = state.get("companies", [])
    current_index = state.get("current_company_index", 0)
    
    if current_index < len(companies):
        logger.info(f"Processing company {current_index + 1} of {len(companies)}")
        return "process_company"
    else:
        logger.info("All companies processed")
        return "end"


def set_current_company(state: AgentState) -> AgentState:
    """Set the current company for processing.
    
    This function updates the state with the current company based on
    the current_company_index.
    
    Args:
        state: Current agent state
        
    Returns:
        Updated agent state with current_company set
    """
    companies = state.get("companies", [])
    current_index = state.get("current_company_index", 0)
    
    if current_index < len(companies):
        state["current_company"] = companies[current_index]
        logger.info(f"Set current company: {companies[current_index].company_name}")
    else:
        state["current_company"] = None
    
    return state


def increment_company_index(state: AgentState) -> AgentState:
    """Increment the company index to move to the next company.
    
    This function increments the current_company_index to prepare
    for processing the next company in the list.
    
    Args:
        state: Current agent state
        
    Returns:
        Updated agent state with incremented index
    """
    current_index = state.get("current_company_index", 0)
    state["current_company_index"] = current_index + 1
    
    return state


def should_skip_download(state: AgentState) -> Literal["download", "update_status"]:
    """Determine if download should be skipped based on duplicate detection.
    
    This function implements conditional branching to skip download when
    a duplicate is detected.
    
    Args:
        state: Current agent state
        
    Returns:
        "update_status" if duplicate detected, "download" otherwise
        
    Requirements: 2.7
    """
    is_duplicate = state.get("is_duplicate", False)
    
    if is_duplicate:
        logger.info("Skipping download due to duplicate detection")
        return "update_status"
    else:
        return "download"


def should_skip_validation(state: AgentState) -> Literal["url_validation", "update_status"]:
    """Determine if validation should be skipped based on search results.
    
    This function implements conditional branching to skip validation when
    no document was selected (e.g., no search results).
    
    Args:
        state: Current agent state
        
    Returns:
        "update_status" if no document selected, "url_validation" otherwise
        
    Requirements: 2.7
    """
    selected_document = state.get("selected_document")
    
    if selected_document is None:
        logger.info("Skipping validation - no document selected")
        return "update_status"
    else:
        return "url_validation"


def create_workflow() -> StateGraph:
    """Create and configure the LangGraph workflow.
    
    This function builds the complete agent workflow with all nodes,
    edges, and conditional branching logic. The workflow:
    
    1. Loads all companies from the database
    2. Iterates through each company sequentially
    3. For each company:
       - Generates optimized search query
       - Executes VertexAI search
       - Selects most recent report
       - Extracts metadata
       - Checks for duplicates
       - Validates URL (if not duplicate)
       - Downloads PDF (if not duplicate and validation passes)
       - Updates database with results
    4. Returns processing summary
    
    The workflow includes error handling at each node and conditional
    edges for duplicate detection and validation failures.
    
    Returns:
        StateGraph: Configured LangGraph workflow
        
    Requirements: 2.1, 2.3, 2.6, 2.7
    """
    # Create workflow graph
    workflow = StateGraph(AgentState)
    
    # Add all nodes
    workflow.add_node("load_companies", load_companies_node)
    workflow.add_node("set_current_company", set_current_company)
    workflow.add_node("query_generation", query_generation_node)
    workflow.add_node("search", search_node)
    workflow.add_node("selection", selection_node)
    workflow.add_node("metadata_extraction", metadata_extraction_node)
    workflow.add_node("duplicate_check", duplicate_check_node)
    workflow.add_node("url_validation", url_validation_node)
    workflow.add_node("download", download_node)
    workflow.add_node("update_status", update_status_node)
    workflow.add_node("increment_index", increment_company_index)
    
    # Set entry point
    workflow.set_entry_point("load_companies")
    
    # Add edges for main workflow
    workflow.add_edge("load_companies", "set_current_company")
    
    # Add conditional edge to check if more companies to process
    workflow.add_conditional_edges(
        "set_current_company",
        should_continue_processing,
        {
            "process_company": "query_generation",
            "end": END
        }
    )
    
    # Add edges for company processing workflow
    workflow.add_edge("query_generation", "search")
    workflow.add_edge("search", "selection")
    workflow.add_edge("selection", "metadata_extraction")
    workflow.add_edge("metadata_extraction", "duplicate_check")
    
    # Add conditional edge to skip validation if no document selected
    workflow.add_conditional_edges(
        "duplicate_check",
        should_skip_validation,
        {
            "url_validation": "url_validation",
            "update_status": "update_status"
        }
    )
    
    # Add conditional edge to skip download if duplicate detected
    workflow.add_conditional_edges(
        "url_validation",
        should_skip_download,
        {
            "download": "download",
            "update_status": "update_status"
        }
    )
    
    # Add edge from download to update_status
    workflow.add_edge("download", "update_status")
    
    # Add edge from update_status to increment_index
    workflow.add_edge("update_status", "increment_index")
    
    # Add edge from increment_index back to set_current_company (loop)
    workflow.add_edge("increment_index", "set_current_company")
    
    logger.info("Workflow graph created successfully")
    
    return workflow


def compile_workflow() -> StateGraph:
    """Create and compile the workflow for execution.
    
    This function creates the workflow graph and compiles it for execution.
    The compiled workflow can be invoked with an initial state.
    
    Returns:
        Compiled workflow ready for execution
    """
    workflow = create_workflow()
    compiled = workflow.compile()
    
    logger.info("Workflow compiled successfully")
    
    return compiled


async def run_workflow() -> AgentState:
    """Execute the complete workflow for all companies.
    
    This function initializes the agent state and runs the complete
    workflow to process all companies in the database.
    
    Returns:
        Final agent state with processing summary
        
    Raises:
        Exception: If workflow execution fails
    """
    logger.info("Starting workflow execution")
    
    # Initialize state
    initial_state: AgentState = {
        "companies": [],
        "current_company_index": 0,
        "current_company": None,
        "search_query": None,
        "search_results": [],
        "selected_document": None,
        "is_duplicate": False,
        "validation_result": None,
        "download_result": None,
        "processing_summary": None,
        "errors": []
    }
    
    # Compile workflow
    compiled_workflow = compile_workflow()
    
    # Execute workflow
    try:
        final_state = await compiled_workflow.ainvoke(initial_state)
        
        logger.info("Workflow execution completed")
        logger.info(
            f"Processing summary: "
            f"Total={final_state['processing_summary'].total_companies}, "
            f"Success={final_state['processing_summary'].successful_downloads}, "
            f"Duplicates={final_state['processing_summary'].skipped_duplicates}, "
            f"Failed Validations={final_state['processing_summary'].failed_validations}, "
            f"Failed Downloads={final_state['processing_summary'].failed_downloads}"
        )
        
        return final_state
        
    except Exception as e:
        logger.error(f"Workflow execution failed: {str(e)}")
        raise
