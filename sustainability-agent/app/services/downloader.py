"""PDF download service with streaming, verification, and retry logic.

This module provides the DownloadService class for downloading PDF documents
from validated URLs with retry logic, file verification, and storage management.
"""

import asyncio
import logging
import os
import uuid
from pathlib import Path
from typing import Optional
import time

import aiohttp
from pydantic import BaseModel
from ..utils.logging import get_logger, log_with_context, get_correlation_id
from ..utils.metrics import get_metrics_recorder


logger = get_logger(__name__)


# PDF magic bytes (file header signature)
PDF_MAGIC_BYTES = b"%PDF-"


class DownloadResult(BaseModel):
    """Result of a PDF download operation.
    
    Attributes:
        success: Whether the download completed successfully
        file_path: Path to the downloaded file (if successful)
        file_size: Size of the downloaded file in bytes (if successful)
        error_message: Error description (if failed)
    """
    success: bool
    file_path: Optional[str] = None
    file_size: Optional[int] = None
    error_message: Optional[str] = None


class DownloadService:
    """Service for downloading and verifying PDF documents.
    
    This service handles:
    - Streaming PDF downloads to avoid memory exhaustion
    - PDF file header verification (magic bytes)
    - Retry logic with exponential backoff (max 3 retries)
    - Unique filename generation using UUID
    - Automatic download directory creation
    - Storage error handling
    
    Attributes:
        download_dir: Directory path for storing downloaded files
        max_file_size: Maximum allowed file size in bytes
        timeout: Timeout in seconds for download operations
    """
    
    def __init__(
        self,
        download_dir: str,
        max_file_size: int = 100_000_000,
        timeout: int = 300
    ):
        """Initialize the download service.
        
        Args:
            download_dir: Directory path for storing downloaded PDF files
            max_file_size: Maximum file size in bytes (default: 100MB)
            timeout: Timeout in seconds for download operations (default: 300)
        """
        self.download_dir = Path(download_dir)
        self.max_file_size = max_file_size
        self.timeout = timeout
        
        # Create download directory if it doesn't exist
        self._ensure_download_directory()
    
    def _ensure_download_directory(self) -> None:
        """Create the download directory if it doesn't exist.
        
        Raises:
            OSError: If directory creation fails
        """
        try:
            self.download_dir.mkdir(parents=True, exist_ok=True)
            logger.info(f"Download directory ready: {self.download_dir}")
        except OSError as e:
            logger.error(f"Failed to create download directory {self.download_dir}: {e}")
            raise
    
    def _generate_unique_filename(self) -> str:
        """Generate a unique filename using UUID.
        
        Returns:
            str: Unique filename with .pdf extension
        """
        return f"{uuid.uuid4()}.pdf"
    
    def _verify_pdf_headers(self, file_path: Path) -> bool:
        """Verify that a file is a valid PDF by checking magic bytes.
        
        Args:
            file_path: Path to the file to verify
            
        Returns:
            bool: True if file has valid PDF headers, False otherwise
        """
        try:
            with open(file_path, "rb") as f:
                header = f.read(len(PDF_MAGIC_BYTES))
                is_valid = header == PDF_MAGIC_BYTES
                
                if not is_valid:
                    logger.warning(
                        f"Invalid PDF header in {file_path}: "
                        f"expected {PDF_MAGIC_BYTES}, got {header}"
                    )
                
                return is_valid
        except Exception as e:
            logger.error(f"Error verifying PDF headers for {file_path}: {e}")
            return False
    
    async def _download_with_streaming(
        self,
        session: aiohttp.ClientSession,
        url: str,
        file_path: Path
    ) -> tuple[bool, Optional[int], Optional[str]]:
        """Download a file with streaming to avoid memory exhaustion.
        
        Args:
            session: aiohttp client session
            url: URL to download from
            file_path: Path where the file should be saved
            
        Returns:
            tuple: (success, file_size, error_message)
        """
        try:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=self.timeout)) as response:
                if response.status != 200:
                    error_msg = f"HTTP {response.status} when downloading from {url}"
                    logger.warning(error_msg)
                    return False, None, error_msg
                
                # Check content length if available
                content_length = response.headers.get("Content-Length")
                if content_length:
                    content_length = int(content_length)
                    if content_length > self.max_file_size:
                        error_msg = (
                            f"File size {content_length} bytes exceeds "
                            f"maximum {self.max_file_size} bytes"
                        )
                        logger.warning(error_msg)
                        return False, None, error_msg
                
                # Stream download to file
                bytes_downloaded = 0
                try:
                    with open(file_path, "wb") as f:
                        async for chunk in response.content.iter_chunked(8192):
                            bytes_downloaded += len(chunk)
                            
                            # Check file size limit during download
                            if bytes_downloaded > self.max_file_size:
                                error_msg = (
                                    f"Download exceeded maximum file size "
                                    f"{self.max_file_size} bytes"
                                )
                                logger.warning(error_msg)
                                # Clean up partial file
                                if file_path.exists():
                                    file_path.unlink()
                                return False, None, error_msg
                            
                            f.write(chunk)
                    
                    logger.info(f"Downloaded {bytes_downloaded} bytes from {url} to {file_path}")
                    return True, bytes_downloaded, None
                    
                except OSError as e:
                    error_msg = f"Storage error while writing to {file_path}: {e}"
                    logger.error(error_msg)
                    # Clean up partial file
                    if file_path.exists():
                        file_path.unlink()
                    return False, None, error_msg
                    
        except asyncio.TimeoutError:
            error_msg = f"Download timeout after {self.timeout} seconds for {url}"
            logger.warning(error_msg)
            return False, None, error_msg
        except aiohttp.ClientError as e:
            error_msg = f"Network error downloading from {url}: {e}"
            logger.warning(error_msg)
            return False, None, error_msg
        except Exception as e:
            error_msg = f"Unexpected error downloading from {url}: {e}"
            logger.error(error_msg)
            return False, None, error_msg
    
    async def download_pdf(
        self,
        url: str,
        max_retries: int = 3
    ) -> DownloadResult:
        """Download a PDF document with retry logic and verification.
        
        This method:
        1. Generates a unique filename
        2. Downloads the file with streaming
        3. Verifies PDF file headers
        4. Retries up to max_retries times with exponential backoff on failure
        5. Cleans up invalid files
        
        Args:
            url: URL of the PDF document to download
            max_retries: Maximum number of retry attempts (default: 3)
            
        Returns:
            DownloadResult: Result containing success status, file path, size, or error
        """
        filename = self._generate_unique_filename()
        file_path = self.download_dir / filename
        
        correlation_id = get_correlation_id()
        metrics_recorder = get_metrics_recorder()
        
        # Track active downloads
        metrics_recorder.increment_active_downloads()
        start_time = time.time()
        
        log_with_context(
            logger,
            logging.INFO,
            "Starting PDF download",
            correlation_id=correlation_id,
            url=url,
            file_path=str(file_path),
            max_retries=max_retries
        )
        
        async with aiohttp.ClientSession() as session:
            for attempt in range(max_retries):
                if attempt > 0:
                    # Exponential backoff: 1s, 2s, 4s
                    backoff_delay = 2 ** (attempt - 1)
                    logger.info(
                        f"Retry attempt {attempt + 1}/{max_retries} for {url} "
                        f"after {backoff_delay}s delay"
                    )
                    await asyncio.sleep(backoff_delay)
                
                # Attempt download
                success, file_size, error_message = await self._download_with_streaming(
                    session, url, file_path
                )
                
                if not success:
                    # Continue to next retry
                    continue
                
                # Verify PDF headers
                if not self._verify_pdf_headers(file_path):
                    error_message = "Downloaded file is not a valid PDF (invalid magic bytes)"
                    logger.warning(f"{error_message}: {file_path}")
                    
                    # Clean up invalid file
                    if file_path.exists():
                        file_path.unlink()
                    
                    # Continue to next retry
                    continue
                
                # Success!
                duration = time.time() - start_time
                
                log_with_context(
                    logger,
                    logging.INFO,
                    "Successfully downloaded and verified PDF",
                    correlation_id=correlation_id,
                    url=url,
                    file_path=str(file_path),
                    file_size=file_size
                )
                
                # Record metrics
                metrics_recorder.record_download(
                    duration=duration,
                    bytes_downloaded=file_size,
                    success=True
                )
                metrics_recorder.decrement_active_downloads()
                
                return DownloadResult(
                    success=True,
                    file_path=str(file_path),
                    file_size=file_size
                )
            
            # All retries exhausted
            duration = time.time() - start_time
            final_error = error_message or f"Failed after {max_retries} attempts"
            
            log_with_context(
                logger,
                logging.ERROR,
                "Download failed after all retries",
                correlation_id=correlation_id,
                url=url,
                max_retries=max_retries,
                error=final_error
            )
            
            # Record metrics
            metrics_recorder.record_download(
                duration=duration,
                bytes_downloaded=0,
                success=False
            )
            metrics_recorder.decrement_active_downloads()
            
            return DownloadResult(
                success=False,
                error_message=final_error
            )
