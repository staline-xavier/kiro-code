"""Tests for logging and metrics utilities.

This module tests the logging utilities with correlation IDs and privacy filters,
as well as the metrics recording functionality.
"""

import pytest
import logging
from app.utils.logging import (
    get_correlation_id,
    set_correlation_id,
    reset_correlation_id,
    get_logger,
    log_with_context,
    PrivacyFilter,
)
from app.utils.metrics import (
    get_metrics_recorder,
    MetricsRecorder,
    MetricsSummary,
)


class TestLogging:
    """Tests for logging utilities."""
    
    def test_correlation_id_generation(self):
        """Test that correlation IDs are generated and persisted."""
        reset_correlation_id()
        
        # First call generates a new ID
        id1 = get_correlation_id()
        assert id1 is not None
        assert len(id1) > 0
        
        # Second call returns the same ID
        id2 = get_correlation_id()
        assert id1 == id2
    
    def test_correlation_id_setting(self):
        """Test that correlation IDs can be set explicitly."""
        test_id = "test-correlation-id-123"
        set_correlation_id(test_id)
        
        retrieved_id = get_correlation_id()
        assert retrieved_id == test_id
    
    def test_correlation_id_reset(self):
        """Test that correlation IDs can be reset."""
        id1 = get_correlation_id()
        reset_correlation_id()
        id2 = get_correlation_id()
        
        # After reset, a new ID should be generated
        assert id1 != id2
    
    def test_privacy_filter_api_key(self):
        """Test that API keys are redacted."""
        filter_obj = PrivacyFilter()
        
        # Create a log record with API key
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg="API key is api_key=secret123",
            args=(),
            exc_info=None
        )
        
        # Apply filter
        filter_obj.filter(record)
        
        # Check that API key is redacted
        assert "secret123" not in record.msg
        assert "***REDACTED***" in record.msg
    
    def test_privacy_filter_email(self):
        """Test that email addresses are redacted."""
        filter_obj = PrivacyFilter()
        
        # Create a log record with email
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg="User email is user@example.com",
            args=(),
            exc_info=None
        )
        
        # Apply filter
        filter_obj.filter(record)
        
        # Check that email is redacted
        assert "user@example.com" not in record.msg
        assert "***EMAIL***" in record.msg
    
    def test_get_logger_with_filters(self):
        """Test that get_logger returns a logger with filters applied."""
        logger = get_logger("test_logger")
        
        # Check that filters are present
        filter_types = [type(f) for f in logger.filters]
        assert any(f.__name__ == "CorrelationIdFilter" for f in filter_types)
        assert any(f.__name__ == "PrivacyFilter" for f in filter_types)


class TestMetrics:
    """Tests for metrics recording."""
    
    def setup_method(self):
        """Reset metrics before each test."""
        recorder = get_metrics_recorder()
        recorder.reset()
    
    def test_record_search(self):
        """Test recording search metrics."""
        recorder = get_metrics_recorder()
        
        # Record a search
        recorder.record_search(duration=1.5, success=True)
        
        # Get summary
        summary = recorder.get_summary()
        
        assert summary.search_count == 1
        assert summary.search_total_duration == 1.5
        assert summary.search_avg_latency == 1.5
    
    def test_record_multiple_searches(self):
        """Test recording multiple searches."""
        recorder = get_metrics_recorder()
        
        # Record multiple searches
        recorder.record_search(duration=1.0, success=True)
        recorder.record_search(duration=2.0, success=True)
        recorder.record_search(duration=3.0, success=False)
        
        # Get summary
        summary = recorder.get_summary()
        
        assert summary.search_count == 3
        assert summary.search_total_duration == 6.0
        assert summary.search_avg_latency == 2.0
    
    def test_record_validation(self):
        """Test recording validation metrics."""
        recorder = get_metrics_recorder()
        
        # Record validations
        recorder.record_validation(success=True)
        recorder.record_validation(success=True)
        recorder.record_validation(success=False)
        
        # Get summary
        summary = recorder.get_summary()
        
        assert summary.validation_count == 3
        assert summary.validation_success_count == 2
        assert summary.validation_success_rate == 2/3
    
    def test_record_download(self):
        """Test recording download metrics."""
        recorder = get_metrics_recorder()
        
        # Record a download
        recorder.record_download(
            duration=10.0,
            bytes_downloaded=1000000,
            success=True
        )
        
        # Get summary
        summary = recorder.get_summary()
        
        assert summary.download_count == 1
        assert summary.download_success_count == 1
        assert summary.download_total_bytes == 1000000
        assert summary.download_total_duration == 10.0
        assert summary.download_throughput == 100000.0  # bytes/second
    
    def test_active_searches_gauge(self):
        """Test active searches gauge metrics."""
        recorder = get_metrics_recorder()
        
        # Increment active searches
        recorder.increment_active_searches()
        recorder.increment_active_searches()
        
        summary = recorder.get_summary()
        assert summary.active_searches == 2
        
        # Decrement active searches
        recorder.decrement_active_searches()
        
        summary = recorder.get_summary()
        assert summary.active_searches == 1
    
    def test_active_downloads_gauge(self):
        """Test active downloads gauge metrics."""
        recorder = get_metrics_recorder()
        
        # Increment active downloads
        recorder.increment_active_downloads()
        recorder.increment_active_downloads()
        recorder.increment_active_downloads()
        
        summary = recorder.get_summary()
        assert summary.active_downloads == 3
        
        # Decrement active downloads
        recorder.decrement_active_downloads()
        recorder.decrement_active_downloads()
        
        summary = recorder.get_summary()
        assert summary.active_downloads == 1
    
    def test_metrics_reset(self):
        """Test that metrics can be reset."""
        recorder = get_metrics_recorder()
        
        # Record some metrics
        recorder.record_search(duration=1.0, success=True)
        recorder.record_validation(success=True)
        recorder.record_download(duration=5.0, bytes_downloaded=1000, success=True)
        recorder.increment_active_searches()
        recorder.increment_active_downloads()
        
        # Reset
        recorder.reset()
        
        # Get summary
        summary = recorder.get_summary()
        
        assert summary.search_count == 0
        assert summary.validation_count == 0
        assert summary.download_count == 0
        assert summary.active_searches == 0
        assert summary.active_downloads == 0
    
    def test_validation_success_rate_zero_validations(self):
        """Test validation success rate when no validations recorded."""
        recorder = get_metrics_recorder()
        
        summary = recorder.get_summary()
        
        # Should be 0.0 when no validations
        assert summary.validation_success_rate == 0.0
    
    def test_download_throughput_zero_duration(self):
        """Test download throughput when duration is zero."""
        recorder = get_metrics_recorder()
        
        summary = recorder.get_summary()
        
        # Should be 0.0 when no downloads
        assert summary.download_throughput == 0.0
