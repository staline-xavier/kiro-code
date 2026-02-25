#!/usr/bin/env python3
"""
Script to populate the companies table with sample data.

This script demonstrates how to manage companies in the database by inserting
sample company records. It can be used as a template for adding your own companies.

Usage:
    python populate_companies.py

Requirements:
    - Database must be running and accessible
    - .env file must be configured with SUSTAINABILITY_DATABASE_URL
    - Database migrations must be applied (alembic upgrade head)

Direct Database Management:
    You can also manage companies directly using SQL:
    
    # Connect to the database
    psql -h localhost -U postgres -d sustainability_db
    
    # Insert a new company
    INSERT INTO companies (company_name, isin) 
    VALUES ('Company Name', 'US1234567890');
    
    # View all companies
    SELECT * FROM companies;
    
    # Update a company
    UPDATE companies SET company_name = 'New Name' WHERE isin = 'US1234567890';
    
    # Delete a company (will cascade delete all associated documents)
    DELETE FROM companies WHERE isin = 'US1234567890';
"""

import asyncio
import sys
from pathlib import Path

# Add the app directory to the Python path
sys.path.insert(0, str(Path(__file__).parent))

from app.config import get_settings
from app.database.session import init_engine, get_db
from app.models.company import Company
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError


# Sample companies with real ISINs for demonstration
SAMPLE_COMPANIES = [
    {
        "company_name": "Apple Inc.",
        "isin": "US0378331005"
    },
    {
        "company_name": "Microsoft Corporation",
        "isin": "US5949181045"
    },
    {
        "company_name": "Tesla Inc.",
        "isin": "US88160R1014"
    },
    {
        "company_name": "Amazon.com Inc.",
        "isin": "US0231351067"
    },
    {
        "company_name": "Alphabet Inc. (Google)",
        "isin": "US02079K3059"
    },
    {
        "company_name": "Meta Platforms Inc. (Facebook)",
        "isin": "US30303M1027"
    },
    {
        "company_name": "NVIDIA Corporation",
        "isin": "US67066G1040"
    },
    {
        "company_name": "JPMorgan Chase & Co.",
        "isin": "US46625H1005"
    },
    {
        "company_name": "Johnson & Johnson",
        "isin": "US4781601046"
    },
    {
        "company_name": "Visa Inc.",
        "isin": "US92826C8394"
    }
]


async def populate_companies():
    """Populate the companies table with sample data.
    
    This function:
    1. Initializes the database connection
    2. Checks for existing companies
    3. Inserts sample companies (skipping duplicates)
    4. Reports the results
    """
    print("=" * 70)
    print("Sustainability Agent - Company Population Script")
    print("=" * 70)
    print()
    
    # Load settings
    try:
        settings = get_settings()
        print(f"✓ Configuration loaded")
        print(f"  Database: {settings.database_url.split('@')[-1]}")  # Hide credentials
    except Exception as e:
        print(f"✗ Failed to load configuration: {e}")
        print("  Make sure .env file exists and contains SUSTAINABILITY_DATABASE_URL")
        return 1
    
    # Initialize database engine
    try:
        init_engine(settings.database_url)
        print(f"✓ Database engine initialized")
    except Exception as e:
        print(f"✗ Failed to initialize database engine: {e}")
        return 1
    
    print()
    print("Populating companies table...")
    print("-" * 70)
    
    inserted_count = 0
    skipped_count = 0
    error_count = 0
    
    # Insert companies
    async for session in get_db():
        for company_data in SAMPLE_COMPANIES:
            try:
                # Check if company already exists
                result = await session.execute(
                    select(Company).where(Company.isin == company_data["isin"])
                )
                existing_company = result.scalar_one_or_none()
                
                if existing_company:
                    print(f"⊘ Skipped: {company_data['company_name']} (ISIN: {company_data['isin']}) - already exists")
                    skipped_count += 1
                    continue
                
                # Insert new company
                company = Company(
                    company_name=company_data["company_name"],
                    isin=company_data["isin"]
                )
                session.add(company)
                await session.commit()
                
                print(f"✓ Inserted: {company_data['company_name']} (ISIN: {company_data['isin']})")
                inserted_count += 1
                
            except IntegrityError as e:
                await session.rollback()
                print(f"✗ Error: {company_data['company_name']} - duplicate ISIN: {company_data['isin']}")
                error_count += 1
            except Exception as e:
                await session.rollback()
                print(f"✗ Error: {company_data['company_name']} - {str(e)}")
                error_count += 1
    
    print("-" * 70)
    print()
    print("Summary:")
    print(f"  Inserted: {inserted_count}")
    print(f"  Skipped:  {skipped_count}")
    print(f"  Errors:   {error_count}")
    print()
    
    # Display all companies
    print("Current companies in database:")
    print("-" * 70)
    async for session in get_db():
        result = await session.execute(select(Company).order_by(Company.company_name))
        companies = result.scalars().all()
        
        if companies:
            for i, company in enumerate(companies, 1):
                print(f"{i:2d}. {company.company_name:<40} ISIN: {company.isin}")
            print()
            print(f"Total: {len(companies)} companies")
        else:
            print("No companies found in database")
    
    print("-" * 70)
    print()
    print("✓ Population complete!")
    print()
    print("Next steps:")
    print("  1. Run the sustainability agent: python -m app.main")
    print("  2. Trigger processing: POST http://localhost:8001/api/v1/sustainability/process")
    print()
    
    return 0


async def main():
    """Main entry point for the script."""
    try:
        exit_code = await populate_companies()
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\n\nInterrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n✗ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
