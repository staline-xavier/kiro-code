#!/usr/bin/env python3
"""
Simple test script to validate the project setup.
Run this script to check if all components are properly configured.
"""

import sys
import os
from pathlib import Path

def check_project_structure():
    """Check if all required files and directories exist."""
    required_files = [
        "requirements.txt",
        "app/__init__.py",
        "app/main.py",
        "app/core/__init__.py",
        "app/core/config.py",
        "app/database/__init__.py",
        "app/database/connection.py",
        "app/database/models.py",
        "app/database/indexes.py",
        "docker-compose.yml",
        "Dockerfile",
        ".env",
        ".env.example",
        "alembic.ini",
        "alembic/env.py",
        "alembic/script.py.mako",
        "README.md",
        ".gitignore"
    ]
    
    missing_files = []
    for file_path in required_files:
        if not Path(file_path).exists():
            missing_files.append(file_path)
    
    if missing_files:
        print("❌ Missing files:")
        for file in missing_files:
            print(f"  - {file}")
        return False
    else:
        print("✅ All required files are present")
        return True

def check_python_imports():
    """Check if the Python modules can be imported."""
    try:
        from app.core.config import settings
        print("✅ Configuration module imports successfully")
        
        from app.database.models import Document, DocumentChunk
        print("✅ Database models import successfully")
        
        from app.database.connection import Base, engine
        print("✅ Database connection module imports successfully")
        
        return True
    except ImportError as e:
        print(f"❌ Import error: {e}")
        return False

def main():
    """Run all setup validation checks."""
    print("🔍 Validating RAG Application Setup")
    print("=" * 40)
    
    structure_ok = check_project_structure()
    imports_ok = check_python_imports()
    
    print("\n" + "=" * 40)
    if structure_ok and imports_ok:
        print("🎉 Setup validation completed successfully!")
        print("\nNext steps:")
        print("1. Install dependencies: pip install -r requirements.txt")
        print("2. Start services: docker-compose up -d")
        print("3. Run the application: uvicorn app.main:app --reload")
        return 0
    else:
        print("❌ Setup validation failed. Please fix the issues above.")
        return 1

if __name__ == "__main__":
    sys.exit(main())