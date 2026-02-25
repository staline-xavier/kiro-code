"""Metrics recording utilities for monitoring agent performance.

This module provides utilities for recording and tracking metrics including:
- Search latency
- Validation success rate
- Download throughput
- Active operations (gauge metrics)
"""

import time
import logging
from typing import Dict, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime
from threading import Lock


logger = logging.getLogger(__name__)


@dataclass
class MetricsSummary:
    """Summary of recorded metrics.
    
    Attributes:
        search_count: Total number of searches performed
        search_total_duration: Total duration of all searches in seconds
        search_avg_latency: Average search latency in seconds
        validation_count: Total number of validations performed
        validation_success_count: Number of successful validations
        validation_success_rate: Validation success rate (0.0 to 1.0)
        download_count: Total number of downloads performed
        download_success_count: Number of successful downloads
        download_total_bytes: Total bytes downloaded
        download_total_duration: Total duration of all downloads in seconds
        download_throughput: Average download throughput in bytes/second
        active_searches: Current number of active searches
        active_downloads: Current number of active downloads
    """
    search_count: int = 0
    search_total_duration: float = 0.0
    search_avg_latency: float = 0.0
    
    validation_count: int = 0
    validation_success_count: int = 0
    validation_success_rate: float = 0.0
    
    download_count: int = 0
    download_success_count: int = 0
    download_total_bytes: int = 0
    download_total_duration: float = 0.0
    download_throughput: float = 0.0
    
    active_searches: int = 0
    active_downloads: int = 0


class MetricsRecorder:
    """Thread-safe metrics recorder for tracking agent performance.
    
    This class provides methods to record various metrics and maintains
    counters and gauges for monitoring agent operations.
    """
    
    def __init__(self):
        """Initialize the metrics recorder."""
        self._lock = Lock()
        
        # Search metrics
        self._search_count = 0
        self._search_total_duration = 0.0
        self._active_searches = 0
        
        # Validation metrics
        self._validation_count = 0
        self._validation_success_count = 0
        
        # Download metrics
        self._download_count = 0
        self._download_success_count = 0
        self._download_total_bytes = 0
        self._download_total_duration = 0.0
        self._active_downloads = 0
        
        logger.info("Metrics recorder initialized")
    
    def record_search(self, duration: float, success: bool = True) -> None:
        """Record a search operation.
        
        Args:
            duration: Duration of the search in seconds
            success: Whether the search was successful
        """
        with self._lock:
            self._search_count += 1
            self._search_total_duration += duration
            
        logger.debug(
            f"Recorded search metric: duration={duration:.3f}s, "
            f"success={success}, total_searches={self._search_count}"
        )
    
    def record_validation(self, success: bool) -> None:
        """Record a URL validation operation.
        
        Args:
            success: Whether the validation was successful
        """
        with self._lock:
            self._validation_count += 1
            if success:
                self._validation_success_count += 1
        
        logger.debug(
            f"Recorded validation metric: success={success}, "
            f"total_validations={self._validation_count}, "
            f"success_count={self._validation_success_count}"
        )
    
    def record_download(
        self,
        duration: float,
        bytes_downloaded: int,
        success: bool
    ) -> None:
        """Record a download operation.
        
        Args:
            duration: Duration of the download in seconds
            bytes_downloaded: Number of bytes downloaded
            success: Whether the download was successful
        """
        with self._lock:
            self._download_count += 1
            if success:
                self._download_success_count += 1
                self._download_total_bytes += bytes_downloaded
                self._download_total_duration += duration
        
        throughput = bytes_downloaded / duration if duration > 0 else 0
        logger.debug(
            f"Recorded download metric: duration={duration:.3f}s, "
            f"bytes={bytes_downloaded}, throughput={throughput:.0f} B/s, "
            f"success={success}, total_downloads={self._download_count}"
        )
    
    def increment_active_searches(self) -> None:
        """Increment the active searches gauge."""
        with self._lock:
            self._active_searches += 1
        logger.debug(f"Active searches: {self._active_searches}")
    
    def decrement_active_searches(self) -> None:
        """Decrement the active searches gauge."""
        with self._lock:
            self._active_searches = max(0, self._active_searches - 1)
        logger.debug(f"Active searches: {self._active_searches}")
    
    def increment_active_downloads(self) -> None:
        """Increment the active downloads gauge."""
        with self._lock:
            self._active_downloads += 1
        logger.debug(f"Active downloads: {self._active_downloads}")
    
    def decrement_active_downloads(self) -> None:
        """Decrement the active downloads gauge."""
        with self._lock:
            self._active_downloads = max(0, self._active_downloads - 1)
        logger.debug(f"Active downloads: {self._active_downloads}")
    
    def get_summary(self) -> MetricsSummary:
        """Get a summary of all recorded metrics.
        
        Returns:
            MetricsSummary: Summary of all metrics
        """
        with self._lock:
            # Calculate derived metrics
            search_avg_latency = (
                self._search_total_duration / self._search_count
                if self._search_count > 0 else 0.0
            )
            
            validation_success_rate = (
                self._validation_success_count / self._validation_count
                if self._validation_count > 0 else 0.0
            )
            
            download_throughput = (
                self._download_total_bytes / self._download_total_duration
                if self._download_total_duration > 0 else 0.0
            )
            
            return MetricsSummary(
                search_count=self._search_count,
                search_total_duration=self._search_total_duration,
                search_avg_latency=search_avg_latency,
                validation_count=self._validation_count,
                validation_success_count=self._validation_success_count,
                validation_success_rate=validation_success_rate,
                download_count=self._download_count,
                download_success_count=self._download_success_count,
                download_total_bytes=self._download_total_bytes,
                download_total_duration=self._download_total_duration,
                download_throughput=download_throughput,
                active_searches=self._active_searches,
                active_downloads=self._active_downloads,
            )
    
    def reset(self) -> None:
        """Reset all metrics to zero."""
        with self._lock:
            self._search_count = 0
            self._search_total_duration = 0.0
            self._active_searches = 0
            
            self._validation_count = 0
            self._validation_success_count = 0
            
            self._download_count = 0
            self._download_success_count = 0
            self._download_total_bytes = 0
            self._download_total_duration = 0.0
            self._active_downloads = 0
        
        logger.info("Metrics recorder reset")


# Global metrics recorder instance
_metrics_recorder: Optional[MetricsRecorder] = None


def get_metrics_recorder() -> MetricsRecorder:
    """Get the global metrics recorder instance.
    
    Returns:
        MetricsRecorder: Global metrics recorder
    """
    global _metrics_recorder
    if _metrics_recorder is None:
        _metrics_recorder = MetricsRecorder()
    return _metrics_recorder


class MetricsContext:
    """Context manager for tracking operation metrics.
    
    This context manager automatically records operation duration and
    updates gauge metrics for active operations.
    
    Example:
        with MetricsContext('search'):
            # Perform search operation
            results = await search_service.search(query)
    """
    
    def __init__(self, operation_type: str):
        """Initialize metrics context.
        
        Args:
            operation_type: Type of operation ('search', 'validation', 'download')
        """
        self.operation_type = operation_type
        self.start_time = None
        self.recorder = get_metrics_recorder()
    
    def __enter__(self):
        """Enter the context and start timing."""
        self.start_time = time.time()
        
        if self.operation_type == 'search':
            self.recorder.increment_active_searches()
        elif self.operation_type == 'download':
            self.recorder.increment_active_downloads()
        
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Exit the context and record metrics."""
        duration = time.time() - self.start_time
        success = exc_type is None
        
        if self.operation_type == 'search':
            self.recorder.record_search(duration, success)
            self.recorder.decrement_active_searches()
        elif self.operation_type == 'download':
            # Note: bytes_downloaded should be set via record_download_result
            self.recorder.decrement_active_downloads()
        
        return False  # Don't suppress exceptions
