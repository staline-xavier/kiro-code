"""
Monitoring and metrics collection system for the RAG application.
"""
import time
import asyncio
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from collections import defaultdict, deque
import threading
import psutil
import logging

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text

from app.database.connection import AsyncSessionLocal

logger = logging.getLogger(__name__)


@dataclass
class MetricValue:
    """Individual metric value with timestamp."""
    value: float
    timestamp: datetime
    labels: Dict[str, str] = field(default_factory=dict)


@dataclass
class SystemMetrics:
    """System-level metrics."""
    cpu_usage_percent: float
    memory_usage_percent: float
    memory_used_mb: float
    memory_available_mb: float
    disk_usage_percent: float
    disk_free_gb: float
    active_connections: int
    timestamp: datetime


@dataclass
class ApplicationMetrics:
    """Application-level metrics."""
    total_requests: int
    successful_requests: int
    failed_requests: int
    average_response_time_ms: float
    active_uploads: int
    active_searches: int
    documents_processed: int
    search_queries_processed: int
    error_rate_percent: float
    timestamp: datetime


@dataclass
class DatabaseMetrics:
    """Database-level metrics."""
    total_documents: int
    total_chunks: int
    database_size_mb: float
    active_connections: int
    connection_pool_size: int
    connection_pool_available: int
    average_query_time_ms: float
    slow_queries_count: int
    timestamp: datetime


class MetricsCollector:
    """Collects and stores application metrics."""
    
    def __init__(self, retention_hours: int = 24):
        self.retention_hours = retention_hours
        self.metrics: Dict[str, deque] = defaultdict(lambda: deque(maxlen=1000))
        self.counters: Dict[str, int] = defaultdict(int)
        self.gauges: Dict[str, float] = defaultdict(float)
        self.histograms: Dict[str, List[float]] = defaultdict(list)
        self.timers: Dict[str, List[float]] = defaultdict(list)
        self._lock = threading.Lock()
        
        # Start background cleanup task
        self._cleanup_task = None
        self._start_cleanup_task()
    
    def _start_cleanup_task(self):
        """Start background task to clean up old metrics."""
        async def cleanup_old_metrics():
            while True:
                try:
                    await asyncio.sleep(3600)  # Run every hour
                    self._cleanup_old_metrics()
                except Exception as e:
                    logger.error(f"Error in metrics cleanup task: {e}")
        
        # Schedule the cleanup task
        try:
            loop = asyncio.get_event_loop()
            self._cleanup_task = loop.create_task(cleanup_old_metrics())
        except RuntimeError:
            # No event loop running, cleanup will be manual
            pass
    
    def _cleanup_old_metrics(self):
        """Remove metrics older than retention period."""
        cutoff_time = datetime.now() - timedelta(hours=self.retention_hours)
        
        with self._lock:
            for metric_name, values in self.metrics.items():
                # Remove old values
                while values and values[0].timestamp < cutoff_time:
                    values.popleft()
            
            # Clear old histogram and timer data
            for histogram in self.histograms.values():
                histogram.clear()
            
            for timer in self.timers.values():
                timer.clear()
    
    def increment_counter(self, name: str, value: int = 1, labels: Optional[Dict[str, str]] = None):
        """Increment a counter metric."""
        with self._lock:
            self.counters[name] += value
            self.metrics[name].append(MetricValue(
                value=self.counters[name],
                timestamp=datetime.now(),
                labels=labels or {}
            ))
    
    def set_gauge(self, name: str, value: float, labels: Optional[Dict[str, str]] = None):
        """Set a gauge metric value."""
        with self._lock:
            self.gauges[name] = value
            self.metrics[name].append(MetricValue(
                value=value,
                timestamp=datetime.now(),
                labels=labels or {}
            ))
    
    def record_histogram(self, name: str, value: float, labels: Optional[Dict[str, str]] = None):
        """Record a value in a histogram."""
        with self._lock:
            self.histograms[name].append(value)
            self.metrics[name].append(MetricValue(
                value=value,
                timestamp=datetime.now(),
                labels=labels or {}
            ))
    
    def record_timer(self, name: str, duration_ms: float, labels: Optional[Dict[str, str]] = None):
        """Record a timing measurement."""
        with self._lock:
            self.timers[name].append(duration_ms)
            self.metrics[name].append(MetricValue(
                value=duration_ms,
                timestamp=datetime.now(),
                labels=labels or {}
            ))
    
    def get_counter(self, name: str) -> int:
        """Get current counter value."""
        return self.counters.get(name, 0)
    
    def get_gauge(self, name: str) -> float:
        """Get current gauge value."""
        return self.gauges.get(name, 0.0)
    
    def get_histogram_stats(self, name: str) -> Dict[str, float]:
        """Get histogram statistics."""
        values = self.histograms.get(name, [])
        if not values:
            return {"count": 0, "min": 0, "max": 0, "avg": 0, "p50": 0, "p95": 0, "p99": 0}
        
        sorted_values = sorted(values)
        count = len(sorted_values)
        
        return {
            "count": count,
            "min": min(sorted_values),
            "max": max(sorted_values),
            "avg": sum(sorted_values) / count,
            "p50": sorted_values[int(count * 0.5)],
            "p95": sorted_values[int(count * 0.95)] if count > 1 else sorted_values[0],
            "p99": sorted_values[int(count * 0.99)] if count > 1 else sorted_values[0]
        }
    
    def get_timer_stats(self, name: str) -> Dict[str, float]:
        """Get timer statistics."""
        return self.get_histogram_stats(name)
    
    def get_recent_metrics(self, name: str, minutes: int = 5) -> List[MetricValue]:
        """Get metrics from the last N minutes."""
        cutoff_time = datetime.now() - timedelta(minutes=minutes)
        
        with self._lock:
            values = self.metrics.get(name, deque())
            return [v for v in values if v.timestamp >= cutoff_time]


class SystemMonitor:
    """Monitors system-level metrics."""
    
    def __init__(self, metrics_collector: MetricsCollector):
        self.metrics_collector = metrics_collector
    
    def collect_system_metrics(self) -> SystemMetrics:
        """Collect current system metrics."""
        try:
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=1)
            
            # Memory usage
            memory = psutil.virtual_memory()
            memory_percent = memory.percent
            memory_used_mb = memory.used / (1024 * 1024)
            memory_available_mb = memory.available / (1024 * 1024)
            
            # Disk usage
            disk = psutil.disk_usage('/')
            disk_percent = (disk.used / disk.total) * 100
            disk_free_gb = disk.free / (1024 * 1024 * 1024)
            
            # Network connections (approximate)
            connections = len(psutil.net_connections())
            
            # Record metrics
            self.metrics_collector.set_gauge("system_cpu_usage_percent", cpu_percent)
            self.metrics_collector.set_gauge("system_memory_usage_percent", memory_percent)
            self.metrics_collector.set_gauge("system_memory_used_mb", memory_used_mb)
            self.metrics_collector.set_gauge("system_disk_usage_percent", disk_percent)
            self.metrics_collector.set_gauge("system_active_connections", connections)
            
            return SystemMetrics(
                cpu_usage_percent=cpu_percent,
                memory_usage_percent=memory_percent,
                memory_used_mb=memory_used_mb,
                memory_available_mb=memory_available_mb,
                disk_usage_percent=disk_percent,
                disk_free_gb=disk_free_gb,
                active_connections=connections,
                timestamp=datetime.now()
            )
            
        except Exception as e:
            logger.error(f"Error collecting system metrics: {e}")
            return SystemMetrics(
                cpu_usage_percent=0,
                memory_usage_percent=0,
                memory_used_mb=0,
                memory_available_mb=0,
                disk_usage_percent=0,
                disk_free_gb=0,
                active_connections=0,
                timestamp=datetime.now()
            )


class DatabaseMonitor:
    """Monitors database-level metrics."""
    
    def __init__(self, metrics_collector: MetricsCollector):
        self.metrics_collector = metrics_collector
    
    async def collect_database_metrics(self) -> DatabaseMetrics:
        """Collect current database metrics."""
        try:
            async with AsyncSessionLocal() as db:
                # Get document and chunk counts
                doc_count_result = await db.execute(text("SELECT COUNT(*) FROM documents"))
                total_documents = doc_count_result.scalar() or 0
                
                chunk_count_result = await db.execute(text("SELECT COUNT(*) FROM document_chunks"))
                total_chunks = chunk_count_result.scalar() or 0
                
                # Get database size
                size_result = await db.execute(text(
                    "SELECT pg_size_pretty(pg_database_size(current_database())) as size, "
                    "pg_database_size(current_database()) as size_bytes"
                ))
                size_row = size_result.fetchone()
                database_size_mb = (size_row.size_bytes / (1024 * 1024)) if size_row else 0
                
                # Get connection info
                conn_result = await db.execute(text(
                    "SELECT count(*) as active_connections FROM pg_stat_activity "
                    "WHERE state = 'active'"
                ))
                active_connections = conn_result.scalar() or 0
                
                # Record metrics
                self.metrics_collector.set_gauge("database_total_documents", total_documents)
                self.metrics_collector.set_gauge("database_total_chunks", total_chunks)
                self.metrics_collector.set_gauge("database_size_mb", database_size_mb)
                self.metrics_collector.set_gauge("database_active_connections", active_connections)
                
                return DatabaseMetrics(
                    total_documents=total_documents,
                    total_chunks=total_chunks,
                    database_size_mb=database_size_mb,
                    active_connections=active_connections,
                    connection_pool_size=10,  # Default pool size
                    connection_pool_available=10 - active_connections,
                    average_query_time_ms=0,  # Would need query logging to calculate
                    slow_queries_count=0,     # Would need query logging to calculate
                    timestamp=datetime.now()
                )
                
        except Exception as e:
            logger.error(f"Error collecting database metrics: {e}")
            return DatabaseMetrics(
                total_documents=0,
                total_chunks=0,
                database_size_mb=0,
                active_connections=0,
                connection_pool_size=0,
                connection_pool_available=0,
                average_query_time_ms=0,
                slow_queries_count=0,
                timestamp=datetime.now()
            )


class ApplicationMonitor:
    """Monitors application-level metrics."""
    
    def __init__(self, metrics_collector: MetricsCollector):
        self.metrics_collector = metrics_collector
    
    def collect_application_metrics(self) -> ApplicationMetrics:
        """Collect current application metrics."""
        try:
            # Get request metrics
            total_requests = self.metrics_collector.get_counter("http_requests_total")
            successful_requests = self.metrics_collector.get_counter("http_requests_success")
            failed_requests = self.metrics_collector.get_counter("http_requests_error")
            
            # Calculate error rate
            error_rate = (failed_requests / total_requests * 100) if total_requests > 0 else 0
            
            # Get timing metrics
            response_time_stats = self.metrics_collector.get_timer_stats("http_request_duration_ms")
            avg_response_time = response_time_stats.get("avg", 0)
            
            # Get operation metrics
            documents_processed = self.metrics_collector.get_counter("documents_processed")
            search_queries = self.metrics_collector.get_counter("search_queries")
            
            # Get current active operations
            active_uploads = self.metrics_collector.get_gauge("active_uploads")
            active_searches = self.metrics_collector.get_gauge("active_searches")
            
            return ApplicationMetrics(
                total_requests=total_requests,
                successful_requests=successful_requests,
                failed_requests=failed_requests,
                average_response_time_ms=avg_response_time,
                active_uploads=int(active_uploads),
                active_searches=int(active_searches),
                documents_processed=documents_processed,
                search_queries_processed=search_queries,
                error_rate_percent=error_rate,
                timestamp=datetime.now()
            )
            
        except Exception as e:
            logger.error(f"Error collecting application metrics: {e}")
            return ApplicationMetrics(
                total_requests=0,
                successful_requests=0,
                failed_requests=0,
                average_response_time_ms=0,
                active_uploads=0,
                active_searches=0,
                documents_processed=0,
                search_queries_processed=0,
                error_rate_percent=0,
                timestamp=datetime.now()
            )


class HealthChecker:
    """Comprehensive health checking system."""
    
    def __init__(self, metrics_collector: MetricsCollector):
        self.metrics_collector = metrics_collector
        self.system_monitor = SystemMonitor(metrics_collector)
        self.database_monitor = DatabaseMonitor(metrics_collector)
        self.application_monitor = ApplicationMonitor(metrics_collector)
    
    async def get_health_status(self) -> Dict[str, Any]:
        """Get comprehensive health status."""
        try:
            # Collect all metrics
            system_metrics = self.system_monitor.collect_system_metrics()
            database_metrics = await self.database_monitor.collect_database_metrics()
            app_metrics = self.application_monitor.collect_application_metrics()
            
            # Determine overall health
            health_issues = []
            
            # Check system health
            if system_metrics.cpu_usage_percent > 90:
                health_issues.append("High CPU usage")
            if system_metrics.memory_usage_percent > 90:
                health_issues.append("High memory usage")
            if system_metrics.disk_usage_percent > 90:
                health_issues.append("High disk usage")
            
            # Check application health
            if app_metrics.error_rate_percent > 10:
                health_issues.append("High error rate")
            if app_metrics.average_response_time_ms > 5000:
                health_issues.append("Slow response times")
            
            # Check database health
            if database_metrics.active_connections > 50:
                health_issues.append("High database connection count")
            
            # Determine overall status
            if not health_issues:
                overall_status = "healthy"
            elif len(health_issues) <= 2:
                overall_status = "degraded"
            else:
                overall_status = "unhealthy"
            
            return {
                "overall": overall_status,
                "timestamp": datetime.now().isoformat(),
                "issues": health_issues,
                "system": {
                    "cpu_usage_percent": system_metrics.cpu_usage_percent,
                    "memory_usage_percent": system_metrics.memory_usage_percent,
                    "disk_usage_percent": system_metrics.disk_usage_percent,
                    "active_connections": system_metrics.active_connections
                },
                "database": {
                    "total_documents": database_metrics.total_documents,
                    "total_chunks": database_metrics.total_chunks,
                    "size_mb": database_metrics.database_size_mb,
                    "active_connections": database_metrics.active_connections
                },
                "application": {
                    "total_requests": app_metrics.total_requests,
                    "error_rate_percent": app_metrics.error_rate_percent,
                    "average_response_time_ms": app_metrics.average_response_time_ms,
                    "documents_processed": app_metrics.documents_processed,
                    "search_queries_processed": app_metrics.search_queries_processed
                }
            }
            
        except Exception as e:
            logger.error(f"Error getting health status: {e}")
            return {
                "overall": "unhealthy",
                "timestamp": datetime.now().isoformat(),
                "issues": [f"Health check failed: {str(e)}"],
                "error": str(e)
            }


# Global instances
metrics_collector = MetricsCollector()
health_checker = HealthChecker(metrics_collector)