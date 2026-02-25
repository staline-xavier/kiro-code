"""
Unit tests for CompanyDocument query methods.

Tests the query methods added to the CompanyDocument model:
- query_by_company_id
- query_by_status
- query_by_date_range
"""
import pytest
import uuid
from datetime import date, timedelta
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker

from app.models.company import Company, Base
from app.models.document import CompanyDocument


async def setup_test_db():
    """Create an in-memory test database."""
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        echo=False
    )
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    AsyncSessionLocal = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False
    )
    
    return engine, AsyncSessionLocal


async def create_sample_data(session):
    """Create sample company and documents for testing."""
    today = date.today()
    
    # Create company
    company = Company(
        id=uuid.uuid4(),
        company_name="Test Company",
        isin="US1234567890"
    )
    session.add(company)
    await session.commit()
    await session.refresh(company)
    
    # Create documents
    documents = [
        CompanyDocument(
            id=uuid.uuid4(),
            company_id=company.id,
            document_title="Sustainability Report 2023",
            document_url="https://example.com/report2023.pdf",
            published_date=today - timedelta(days=365),
            status="completed",
            file_path="/downloads/report2023.pdf"
        ),
        CompanyDocument(
            id=uuid.uuid4(),
            company_id=company.id,
            document_title="Sustainability Report 2024",
            document_url="https://example.com/report2024.pdf",
            published_date=today,
            status="pending"
        ),
        CompanyDocument(
            id=uuid.uuid4(),
            company_id=uuid.uuid4(),  # Different company
            document_title="Other Company Report",
            document_url="https://example.com/other.pdf",
            published_date=today - timedelta(days=180),
            status="failed"
        )
    ]
    
    for doc in documents:
        session.add(doc)
    
    await session.commit()
    
    for doc in documents:
        await session.refresh(doc)
    
    return company, documents


@pytest.mark.asyncio
async def test_query_by_company_id():
    """Test querying documents by company_id."""
    engine, AsyncSessionLocal = await setup_test_db()
    
    async with AsyncSessionLocal() as session:
        company, documents = await create_sample_data(session)
        
        # Query documents for the sample company
        results = await CompanyDocument.query_by_company_id(session, company.id)
        
        # Should return 2 documents for this company
        assert len(results) == 2
        assert all(doc.company_id == company.id for doc in results)
        
        # Verify the document titles
        titles = {doc.document_title for doc in results}
        assert "Sustainability Report 2023" in titles
        assert "Sustainability Report 2024" in titles
    
    await engine.dispose()


@pytest.mark.asyncio
async def test_query_by_status():
    """Test querying documents by status."""
    engine, AsyncSessionLocal = await setup_test_db()
    
    async with AsyncSessionLocal() as session:
        await create_sample_data(session)
        
        # Query completed documents
        completed = await CompanyDocument.query_by_status(session, "completed")
        assert len(completed) == 1
        assert completed[0].status == "completed"
        assert completed[0].document_title == "Sustainability Report 2023"
        
        # Query pending documents
        pending = await CompanyDocument.query_by_status(session, "pending")
        assert len(pending) == 1
        assert pending[0].status == "pending"
        assert pending[0].document_title == "Sustainability Report 2024"
        
        # Query failed documents
        failed = await CompanyDocument.query_by_status(session, "failed")
        assert len(failed) == 1
        assert failed[0].status == "failed"
        assert failed[0].document_title == "Other Company Report"
    
    await engine.dispose()


@pytest.mark.asyncio
async def test_query_by_date_range_both_dates():
    """Test querying documents by date range with both start and end dates."""
    engine, AsyncSessionLocal = await setup_test_db()
    
    async with AsyncSessionLocal() as session:
        await create_sample_data(session)
        
        today = date.today()
        start_date = today - timedelta(days=200)
        end_date = today
        
        results = await CompanyDocument.query_by_date_range(session, start_date, end_date)
        
        # Should return 2 documents within the range
        assert len(results) == 2
        
        # Verify all dates are within range
        for doc in results:
            assert doc.published_date >= start_date
            assert doc.published_date <= end_date
    
    await engine.dispose()


@pytest.mark.asyncio
async def test_query_by_date_range_start_only():
    """Test querying documents by date range with only start date."""
    engine, AsyncSessionLocal = await setup_test_db()
    
    async with AsyncSessionLocal() as session:
        await create_sample_data(session)
        
        today = date.today()
        start_date = today - timedelta(days=200)
        
        results = await CompanyDocument.query_by_date_range(session, start_date=start_date)
        
        # Should return 2 documents after start date
        assert len(results) == 2
        
        # Verify all dates are after start date
        for doc in results:
            assert doc.published_date >= start_date
    
    await engine.dispose()


@pytest.mark.asyncio
async def test_query_by_date_range_end_only():
    """Test querying documents by date range with only end date."""
    engine, AsyncSessionLocal = await setup_test_db()
    
    async with AsyncSessionLocal() as session:
        await create_sample_data(session)
        
        today = date.today()
        end_date = today - timedelta(days=200)
        
        results = await CompanyDocument.query_by_date_range(session, end_date=end_date)
        
        # Should return 1 document before end date
        assert len(results) == 1
        assert results[0].document_title == "Sustainability Report 2023"
    
    await engine.dispose()


@pytest.mark.asyncio
async def test_query_by_date_range_no_dates():
    """Test querying documents by date range with no dates (returns all)."""
    engine, AsyncSessionLocal = await setup_test_db()
    
    async with AsyncSessionLocal() as session:
        await create_sample_data(session)
        
        results = await CompanyDocument.query_by_date_range(session)
        
        # Should return all 3 documents
        assert len(results) == 3
    
    await engine.dispose()


@pytest.mark.asyncio
async def test_query_empty_results():
    """Test queries that return no results."""
    engine, AsyncSessionLocal = await setup_test_db()
    
    async with AsyncSessionLocal() as session:
        company, _ = await create_sample_data(session)
        
        # Query with non-existent company ID
        results = await CompanyDocument.query_by_company_id(session, uuid.uuid4())
        assert len(results) == 0
        
        # Query with non-existent status
        results = await CompanyDocument.query_by_status(session, "non_existent_status")
        assert len(results) == 0
        
        # Query with date range that has no documents
        future_date = date.today() + timedelta(days=365)
        results = await CompanyDocument.query_by_date_range(session, start_date=future_date)
        assert len(results) == 0
    
    await engine.dispose()

