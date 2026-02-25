"""
Monitoring and metrics API endpoints.
"""
import logging
from datetime import datetime
from typing import Dict, Any, List

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.core.monitoring import metrics_collector, health_checker
from app.core.audit_logging import audit_logger, AuditEventType

logger = logging.getLogger(__name__)

# Create monitoring router
monitoring_router = APIRouter(prefix="/monitoring", tags=["Monitoring"])


class MetricsResponse(BaseModel):
    """Response model for metrics endpoint."""
    timestamp: datetime
    counters: Dict[str, int]
    gauges: Dict[str, float]
    histograms: Dict[str, Dict[str, float]]
    timers: Dict[str, Dict[str, float]]


class HealthResponse(BaseModel):
    """Response model for health endpoint."""
    overall: str
    timestamp: str
    issues: List[str]
    system: Dict[str, Any]
    database: Dict[str, Any]
    application: Dict[str, Any]


@monitoring_router.get("/metrics", response_model=MetricsResponse)
async def get_metrics() -> MetricsResponse:
    """Get current application metrics."""
    try:
        # Get counter values
        counters = {
            "http_requests_total": metrics_collector.get_counter("http_requests_total"),
            "http_requests_success": metrics_collector.get_counter("http_requests_success"),
            "http_requests_error": metrics_collector.get_counter("http_requests_error"),
            "documents_processed": metrics_collector.get_counter("documents_processed"),
            "search_queries": metrics_collector.get_counter("search_queries"),
            "document_uploads": metrics_collector.get_counter("document_uploads"),
            "document_deletions": metrics_collector.get_counter("document_deletions")
        }
        
        # Get gauge values
        gauges = {
            "active_uploads": metrics_collector.get_gauge("active_uploads"),
            "active_searches": metrics_collector.get_gauge("active_searches"),
            "system_cpu_usage_percent": metrics_collector.get_gauge("system_cpu_usage_percent"),
            "system_memory_usage_percent": metrics_collector.get_gauge("system_memory_usage_percent"),
            "database_total_documents": metrics_collector.get_gauge("database_total_documents"),
            "database_total_chunks": metrics_collector.get_gauge("database_total_chunks"),
            "database_size_mb": metrics_collector.get_gauge("database_size_mb")
        }
        
        # Get histogram statistics
        histograms = {
            "document_processing_time_ms": metrics_collector.get_histogram_stats("document_processing_time_ms"),
            "search_processing_time_ms": metrics_collector.get_histogram_stats("search_processing_time_ms"),
            "embedding_generation_time_ms": metrics_collector.get_histogram_stats("embedding_generation_time_ms")
        }
        
        # Get timer statistics
        timers = {
            "http_request_duration_ms": metrics_collector.get_timer_stats("http_request_duration_ms"),
            "database_query_duration_ms": metrics_collector.get_timer_stats("database_query_duration_ms")
        }
        
        return MetricsResponse(
            timestamp=datetime.now(),
            counters=counters,
            gauges=gauges,
            histograms=histograms,
            timers=timers
        )
        
    except Exception as e:
        logger.error(f"Error retrieving metrics: {e}")
        raise


@monitoring_router.get("/health", response_model=HealthResponse)
async def get_health_status() -> HealthResponse:
    """Get comprehensive health status."""
    try:
        health_status = await health_checker.get_health_status()
        
        return HealthResponse(
            overall=health_status["overall"],
            timestamp=health_status["timestamp"],
            issues=health_status.get("issues", []),
            system=health_status.get("system", {}),
            database=health_status.get("database", {}),
            application=health_status.get("application", {})
        )
        
    except Exception as e:
        logger.error(f"Error retrieving health status: {e}")
        raise


@monitoring_router.get("/metrics/recent")
async def get_recent_metrics(
    metric_name: str = Query(..., description="Name of the metric to retrieve"),
    minutes: int = Query(5, ge=1, le=60, description="Number of minutes of history to retrieve")
) -> Dict[str, Any]:
    """Get recent values for a specific metric."""
    try:
        recent_values = metrics_collector.get_recent_metrics(metric_name, minutes)
        
        return {
            "metric_name": metric_name,
            "time_range_minutes": minutes,
            "values": [
                {
                    "value": v.value,
                    "timestamp": v.timestamp.isoformat(),
                    "labels": v.labels
                }
                for v in recent_values
            ],
            "count": len(recent_values)
        }
        
    except Exception as e:
        logger.error(f"Error retrieving recent metrics for {metric_name}: {e}")
        raise


@monitoring_router.get("/system")
async def get_system_metrics() -> Dict[str, Any]:
    """Get detailed system metrics."""
    try:
        system_metrics = health_checker.system_monitor.collect_system_metrics()
        
        return {
            "cpu_usage_percent": system_metrics.cpu_usage_percent,
            "memory_usage_percent": system_metrics.memory_usage_percent,
            "memory_used_mb": system_metrics.memory_used_mb,
            "memory_available_mb": system_metrics.memory_available_mb,
            "disk_usage_percent": system_metrics.disk_usage_percent,
            "disk_free_gb": system_metrics.disk_free_gb,
            "active_connections": system_metrics.active_connections,
            "timestamp": system_metrics.timestamp.isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error retrieving system metrics: {e}")
        raise


@monitoring_router.get("/database")
async def get_database_metrics() -> Dict[str, Any]:
    """Get detailed database metrics."""
    try:
        db_metrics = await health_checker.database_monitor.collect_database_metrics()
        
        return {
            "total_documents": db_metrics.total_documents,
            "total_chunks": db_metrics.total_chunks,
            "database_size_mb": db_metrics.database_size_mb,
            "active_connections": db_metrics.active_connections,
            "connection_pool_size": db_metrics.connection_pool_size,
            "connection_pool_available": db_metrics.connection_pool_available,
            "average_query_time_ms": db_metrics.average_query_time_ms,
            "slow_queries_count": db_metrics.slow_queries_count,
            "timestamp": db_metrics.timestamp.isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error retrieving database metrics: {e}")
        raise


@monitoring_router.get("/application")
async def get_application_metrics() -> Dict[str, Any]:
    """Get detailed application metrics."""
    try:
        app_metrics = health_checker.application_monitor.collect_application_metrics()
        
        return {
            "total_requests": app_metrics.total_requests,
            "successful_requests": app_metrics.successful_requests,
            "failed_requests": app_metrics.failed_requests,
            "average_response_time_ms": app_metrics.average_response_time_ms,
            "active_uploads": app_metrics.active_uploads,
            "active_searches": app_metrics.active_searches,
            "documents_processed": app_metrics.documents_processed,
            "search_queries_processed": app_metrics.search_queries_processed,
            "error_rate_percent": app_metrics.error_rate_percent,
            "timestamp": app_metrics.timestamp.isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error retrieving application metrics: {e}")
        raise