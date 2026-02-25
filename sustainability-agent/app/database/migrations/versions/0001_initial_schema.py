"""Initial schema for companies and company_documents tables

Revision ID: 0001
Revises: 
Create Date: 2024-02-18 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '0001'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create companies table
    op.create_table(
        'companies',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('company_name', sa.String(length=255), nullable=False),
        sa.Column('isin', sa.String(length=12), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create unique index on isin
    op.create_index('idx_companies_isin', 'companies', ['isin'], unique=True)
    
    # Create company_documents table
    op.create_table(
        'company_documents',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('company_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('document_title', sa.String(length=500), nullable=False),
        sa.Column('document_url', sa.Text(), nullable=False),
        sa.Column('published_date', sa.Date(), nullable=True),
        sa.Column('page_count', sa.Integer(), nullable=True),
        sa.Column('metadata', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('file_path', sa.Text(), nullable=True),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='pending'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.ForeignKeyConstraint(['company_id'], ['companies.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create indexes on company_documents
    op.create_index('idx_company_documents_company_id', 'company_documents', ['company_id'], unique=False)
    op.create_index('idx_company_documents_title', 'company_documents', ['document_title'], unique=False)
    op.create_index('idx_company_documents_published_date', 'company_documents', ['published_date'], unique=False)
    op.create_index('idx_company_documents_status', 'company_documents', ['status'], unique=False)


def downgrade() -> None:
    # Drop company_documents table and its indexes
    op.drop_index('idx_company_documents_status', table_name='company_documents')
    op.drop_index('idx_company_documents_published_date', table_name='company_documents')
    op.drop_index('idx_company_documents_title', table_name='company_documents')
    op.drop_index('idx_company_documents_company_id', table_name='company_documents')
    op.drop_table('company_documents')
    
    # Drop companies table and its indexes
    op.drop_index('idx_companies_isin', table_name='companies')
    op.drop_table('companies')
