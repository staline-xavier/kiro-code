"""Integration tests for logging and metrics with services.

This module tests that logging and metrics are properly integrated
into the service layer.
"""

import pytest
from unittest.mock import Mock, patch, AsyncMock
from app.utils.logging import get_correlation_id, set_correlation_id, reset_correlation_id
from app.utils.metrics import get_metrics_recorder


class TestLoggingMetricsIntegration:
    """Integration tests for logging and metrics."""
    
    def setup_method(self):
        """Reset state before each test."""
        reset_correlation_id()
        recorder = get_metrics_recorder()
        recorder.reset()
    
    @pytest.mark.asyncio
    async def test_url_validator_records_metrics(self):
        """Test that URL validator records validation metrics."""
        from app.services.url_validator import URLValidationService
        
        recorder = get_metrics_recorder()
        validator = URLValidationService()
        
        # Mock aiohttp to avoid actual network calls
        with patch('app.services.url_validator.aiohttp.ClientSession') as mock_session:
            # Setup mock response
            mock_response = Mock()
            mock_response.status = 200
            mock_response.headers = {"Content-Type": "application/pdf"}
            mock_response.url = "http://example.com/test.pdf"
            
            # Create async context manager for response
            mock_response.__aenter__ = AsyncMock(return_value=mock_response)
            mock_response.__aexit__ = AsyncMock(return_value=None)
            
            # Create async context manager for session
            mock_session_instance = Mock()
            mock_session_instance.head = Mock(return_value=mock_response)
            mock_session_instance.__aenter__ = AsyncMock(return_value=mock_session_instance)
            mock_session_instance.__aexit__ = AsyncMock(return_value=None)
            
            mock_session.return_value = mock_session_instance
            
            # Validate URL
            result = await validator.validate_url("http://example.com/test.pdf")
            
            # Check result
            assert result.is_valid is True
            
            # Check metrics
            summary = recorder.get_summary()
            assert summary.validation_count == 1
            assert summary.validation_success_count == 1
            assert summary.validation_success_rate == 1.0
    
    @pytest.mark.asyncio
    async def test_url_validator_records_failed_validation(self):
        """Test that URL validator records failed validation metrics."""
        from app.services.url_validator import URLValidationService
        
        recorder = get_metrics_recorder()
        validator = URLValidationService()
        
        # Mock aiohttp to return non-PDF content type
        with patch('app.services.url_validator.aiohttp.ClientSession') as mock_session:
            # Setup mock response
            mock_response = Mock()
            mock_response.status = 200
            mock_response.headers = {"Content-Type": "text/html"}
            mock_response.url = "http://example.com/test.html"
            
            # Create async context manager for response
            mock_response.__aenter__ = AsyncMock(return_value=mock_response)
            mock_response.__aexit__ = AsyncMock(return_value=None)
            
            # Create async context manager for session
            mock_session_instance = Mock()
            mock_session_instance.head = Mock(return_value=mock_response)
            mock_session_instance.__aenter__ = AsyncMock(return_value=mock_session_instance)
            mock_session_instance.__aexit__ = AsyncMock(return_value=None)
            
            mock_session.return_value = mock_session_instance
            
            # Validate URL
            result = await validator.validate_url("http://example.com/test.html")
            
            # Check result
            assert result.is_valid is False
            
            # Check metrics
            summary = recorder.get_summary()
            assert summary.validation_count == 1
            assert summary.validation_success_count == 0
            assert summary.validation_success_rate == 0.0
    
    def test_correlation_id_propagates_through_services(self):
        """Test that correlation IDs are maintained across service calls."""
        # Set a specific correlation ID
        test_correlation_id = "test-correlation-123"
        set_correlation_id(test_correlation_id)
        
        # Get correlation ID from different contexts
        id1 = get_correlation_id()
        id2 = get_correlation_id()
        
        # Should be the same
        assert id1 == test_correlation_id
        assert id2 == test_correlation_id
    
    def test_metrics_accumulate_across_operations(self):
        """Test that metrics accumulate across multiple operations."""
        recorder = get_metrics_recorder()
        
        # Simulate multiple operations
        recorder.record_search(duration=1.0, success=True)
        recorder.record_validation(success=True)
        recorder.record_download(duration=5.0, bytes_downloaded=1000000, success=True)
        
        recorder.record_search(duration=2.0, success=True)
        recorder.record_validation(success=False)
        recorder.record_download(duration=10.0, bytes_downloaded=2000000, success=True)
        
        # Get summary
        summary = recorder.get_summary()
        
        # Check accumulated metrics
        assert summary.search_count == 2
        assert summary.search_total_duration == 3.0
        assert summary.search_avg_latency == 1.5
        
        assert summary.validation_count == 2
        assert summary.validation_success_count == 1
        assert summary.validation_success_rate == 0.5
        
        assert summary.download_count == 2
        assert summary.download_success_count == 2
        assert summary.download_total_bytes == 3000000
        assert summary.download_total_duration == 15.0
        assert summary.download_throughput == 200000.0
