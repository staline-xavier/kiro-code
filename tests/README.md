# Test Organization

This directory contains all tests for the RAG application, organized by purpose and scope.

## Directory Structure

```
tests/
├── __init__.py                 # Main test package
├── README.md                   # This file
├── test_embeddings.py          # Unit tests for embedding functionality
├── test_vector_store.py        # Unit tests for vector store operations
├── api/                        # API-specific tests
│   ├── __init__.py
│   └── test_api_basic.py       # Basic API model tests
├── integration/                # Integration tests
│   ├── __init__.py
│   ├── test_core_pipeline.py           # Core pipeline integration tests
│   ├── test_core_pipeline_safe.py      # Safe core pipeline tests
│   └── test_search_engine_structure.py # Search engine integration tests
└── validation/                 # Validation and checkpoint tests
    ├── __init__.py
    ├── test_backend_api_checkpoint.py  # Comprehensive backend validation
    ├── test_basic_embedding.py         # Basic embedding validation
    ├── test_setup.py                   # Project setup validation
    └── test_syntax_only.py             # Syntax validation tests
```

## Test Categories

### Unit Tests (Root Level)
- **`test_embeddings.py`**: Comprehensive tests for embedding generation functionality
- **`test_vector_store.py`**: Tests for vector storage and retrieval operations

### API Tests (`api/`)
- **`test_api_basic.py`**: Tests for API models, request/response validation

### Integration Tests (`integration/`)
- **`test_core_pipeline.py`**: End-to-end pipeline integration tests
- **`test_core_pipeline_safe.py`**: Safe integration tests without external dependencies
- **`test_search_engine_structure.py`**: Search engine component integration tests

### Validation Tests (`validation/`)
- **`test_backend_api_checkpoint.py`**: Comprehensive backend API validation
- **`test_basic_embedding.py`**: Basic embedding functionality validation
- **`test_setup.py`**: Project setup and configuration validation
- **`test_syntax_only.py`**: Code syntax and structure validation

## Running Tests

### Run All Tests
```bash
# Activate virtual environment first
venv\Scripts\activate

# Run all tests
python -m pytest tests/ -v
```

### Run Specific Test Categories
```bash
# Unit tests only
python -m pytest tests/test_*.py -v

# API tests only
python -m pytest tests/api/ -v

# Integration tests only
python -m pytest tests/integration/ -v

# Validation tests only
python -m pytest tests/validation/ -v
```

### Run Individual Test Files
```bash
# Specific test file
python -m pytest tests/test_embeddings.py -v

# Specific test in validation
python -m pytest tests/validation/test_backend_api_checkpoint.py -v
```

## Test Coverage

- **Unit Tests**: 22 tests covering core functionality
- **API Tests**: 3 tests covering API models and validation
- **Integration Tests**: 7 tests covering component integration
- **Validation Tests**: 14 tests covering system validation and checkpoints

**Total**: 46 tests with 43 passing, 3 skipped

## Notes

- All tests use the virtual environment (`venv`)
- Tests are designed to work without external dependencies where possible
- Integration tests may require database setup for full functionality
- Validation tests are used for development checkpoints and system verification