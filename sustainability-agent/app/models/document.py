"""
CompanyDocument model for sustainability report metadata and tracking.
"""
from sqlalchemy import Column, String, DateTime, Date, Integer, Text, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import uuid

from .company import Base


class CompanyDocument(Base):
    """Company documents table for tracking sustainability reports."""
    __tablename__ = "company_documents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    company_id = Column(UUID(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
    document_title = Column(String(500), nullable=False)
    document_url = Column(Text, nullable=False)
    published_date = Column(Date, nullable=True)
    page_count = Column(Integer, nullable=True)
    document_metadata = Column("metadata", JSONB, nullable=True)  # Use column name override
    file_path = Column(Text, nullable=True)
    status = Column(String(50), nullable=False, default="pending")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Relationship to company
    company = relationship("Company", back_populates="documents")

    # Indexes for efficient querying
    __table_args__ = (
        Index('idx_company_documents_company_id', 'company_id'),
        Index('idx_company_documents_title', 'document_title'),
        Index('idx_company_documents_published_date', 'published_date'),
        Index('idx_company_documents_status', 'status'),
    )
    
    @classmethod
    async def query_by_company_id(cls, session, company_id: uuid.UUID):
        """Query documents by company_id.
        
        Args:
            session: AsyncSession instance
            company_id: UUID of the company
            
        Returns:
            List of CompanyDocument instances for the specified company
        """
        from sqlalchemy import select
        
        query = select(cls).where(cls.company_id == company_id)
        result = await session.execute(query)
        return result.scalars().all()
    
    @classmethod
    async def query_by_status(cls, session, status: str):
        """Query documents by status.
        
        Args:
            session: AsyncSession instance
            status: Document status (e.g., 'pending', 'completed', 'failed')
            
        Returns:
            List of CompanyDocument instances with the specified status
        """
        from sqlalchemy import select
        
        query = select(cls).where(cls.status == status)
        result = await session.execute(query)
        return result.scalars().all()
    
    @classmethod
    async def query_by_date_range(cls, session, start_date=None, end_date=None):
        """Query documents by published date range.
        
        Args:
            session: AsyncSession instance
            start_date: Optional start date (inclusive)
            end_date: Optional end date (inclusive)
            
        Returns:
            List of CompanyDocument instances within the specified date range
        """
        from sqlalchemy import select
        
        query = select(cls)
        
        if start_date is not None:
            query = query.where(cls.published_date >= start_date)
        
        if end_date is not None:
            query = query.where(cls.published_date <= end_date)
        
        result = await session.execute(query)
        return result.scalars().all()


