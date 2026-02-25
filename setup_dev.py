#!/usr/bin/env python3
"""
Development setup script for the RAG Application.
This script helps set up the development environment.
"""

import subprocess
import sys
import os
from pathlib import Path

def run_command(command, description):
    """Run a shell command and handle errors."""
    print(f"Running {description}...")
    try:
        result = subprocess.run(command, shell=True, check=True, capture_output=True, text=True)
        print(f"SUCCESS: {description} completed")
        if result.stdout.strip():
            print(f"   Output: {result.stdout.strip()}")
        return True
    except subprocess.CalledProcessError as e:
        print(f"ERROR: {description} failed: {e}")
        if e.stdout:
            print(f"   stdout: {e.stdout}")
        if e.stderr:
            print(f"   stderr: {e.stderr}")
        print(f"   Command: {command}")
        return False

def setup_virtual_environment():
    """Set up Python virtual environment."""
    if Path("venv").exists():
        print("SUCCESS: Virtual environment already exists")
        return True
    
    return run_command("python -m venv venv", "Creating virtual environment")

def install_dependencies():
    """Install Python dependencies."""
    if os.name == 'nt':  # Windows
        pip_command = "venv\\Scripts\\pip install -r requirements.txt"
    else:  # Unix/Linux/macOS
        pip_command = "venv/bin/pip install -r requirements.txt"
    
    return run_command(pip_command, "Installing Python dependencies")

def start_database():
    """Check PostgreSQL database connection (assumes local installation)."""
    print("INFO: Using existing PostgreSQL installation")
    print("   Make sure PostgreSQL is running and pgvector extension is available")
    print("   Update DATABASE_URL in .env file with your connection details")
    return True

def reset_database():
    """Reset database by dropping existing tables."""
    if os.name == 'nt':  # Windows
        reset_command = "venv\\Scripts\\python reset_db.py"
    else:  # Unix/Linux/macOS
        reset_command = "venv/bin/python reset_db.py"
    
    return run_command(reset_command, "Resetting database")

def run_migrations():
    """Run database migrations."""
    if os.name == 'nt':  # Windows
        alembic_command = "venv\\Scripts\\alembic upgrade head"
    else:  # Unix/Linux/macOS
        alembic_command = "venv/bin/alembic upgrade head"
    
    return run_command(alembic_command, "Running database migrations")

def main():
    """Main setup function."""
    print("Setting up RAG Application Development Environment")
    print("=" * 50)
    
    steps = [
        ("Virtual Environment", setup_virtual_environment),
        ("Dependencies", install_dependencies),
        ("Database", start_database),
        ("Reset Database", reset_database),
        ("Migrations", run_migrations),
    ]
    
    for step_name, step_function in steps:
        if not step_function():
            print(f"\nERROR: Setup failed at step: {step_name}")
            print("Please fix the error and run the script again.")
            return 1
        print()
    
    print("SUCCESS: Development environment setup completed!")
    print("\nTo start the application:")
    if os.name == 'nt':  # Windows
        print("  venv\\Scripts\\uvicorn app.main:app --reload")
    else:  # Unix/Linux/macOS
        print("  venv/bin/uvicorn app.main:app --reload")
    
    print("\nThe application will be available at:")
    print("  - API: http://localhost:8000")
    print("  - Documentation: http://localhost:8000/docs")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())