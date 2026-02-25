"""Basic unit tests for the DownloadService class."""

import tempfile
from pathlib import Path

import pytest

from app.services.downloader import DownloadService, PDF_MAGIC_BYTES


@pytest.fixture
def temp_download_dir():
    """Create a temporary download directory for testing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir


@pytest.fixture
def download_service(temp_download_dir):
    """Create a DownloadService instance with temporary directory."""
    return DownloadService(
        download_dir=temp_download_dir,
        max_file_size=1_000_000,  # 1MB for testing
        timeout=10
    )


class TestDownloadService:
    """Test suite for DownloadService."""
    
    def test_initialization(self, temp_download_dir):
        """Test that DownloadService initializes correctly."""
        service = DownloadService(
            download_dir=temp_download_dir,
            max_file_size=100_000_000,
            timeout=300
        )
        
        assert service.download_dir == Path(temp_download_dir)
        assert service.max_file_size == 100_000_000
        assert service.timeout == 300
        assert service.download_dir.exists()
    
    def test_download_directory_creation(self):
        """Test that download directory is created if it doesn't exist."""
        with tempfile.TemporaryDirectory() as tmpdir:
            download_path = Path(tmpdir) / "nested" / "download" / "dir"
            
            service = DownloadService(download_dir=str(download_path))
            
            assert download_path.exists()
            assert download_path.is_dir()
    
    def test_generate_unique_filename(self, download_service):
        """Test that unique filenames are generated."""
        filename1 = download_service._generate_unique_filename()
        filename2 = download_service._generate_unique_filename()
        
        assert filename1.endswith(".pdf")
        assert filename2.endswith(".pdf")
        assert filename1 != filename2
    
    def test_verify_pdf_headers_valid(self, download_service, temp_download_dir):
        """Test PDF header verification with valid PDF."""
        test_file = Path(temp_download_dir) / "test.pdf"
        
        # Write valid PDF header
        with open(test_file, "wb") as f:
            f.write(PDF_MAGIC_BYTES)
            f.write(b"1.4\n%\xE2\xE3\xCF\xD3\n")  # PDF version and binary marker
        
        assert download_service._verify_pdf_headers(test_file) is True
    
    def test_verify_pdf_headers_invalid(self, download_service, temp_download_dir):
        """Test PDF header verification with invalid file."""
        test_file = Path(temp_download_dir) / "test.txt"
        
        # Write non-PDF content
        with open(test_file, "wb") as f:
            f.write(b"This is not a PDF file")
        
        assert download_service._verify_pdf_headers(test_file) is False
    
    def test_verify_pdf_headers_empty_file(self, download_service, temp_download_dir):
        """Test PDF header verification with empty file."""
        test_file = Path(temp_download_dir) / "empty.pdf"
        
        # Create empty file
        test_file.touch()
        
        assert download_service._verify_pdf_headers(test_file) is False
