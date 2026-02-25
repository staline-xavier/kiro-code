"""
Audit logging and monitoring system for the RAG application.
"""
import json
import logging
import time
from datetime import datetime, timezone
from typing import Dict, Any, Optional, List
from enum import Enum
from dataclasses import dataclass, asdict
from functools import wraps
import hashlib
import uuid

from fastapi import Request


class AuditEventType(Enum):
    """Types of audit events."""
    DOCUMENT_UPLOAD = "document_upload"
    DOCUMENT_DELETE = "document_delete"
    DOCUMENT_VIEW = "document_view"
    SEARCH_QUERY = "search_query"
    CONTEXT_REQUEST = "context_request"
    HEALTH_CHECK = "health_check"
    ERROR_OCCURRED = "error_occurred"
    SYSTEM_STARTUP = "system_startup"
    SYSTEM_SHUTDOWN = "system_shutdown"


class AuditLevel(Enum):
    """Audit log levels."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class AuditEvent:
    """Structured audit event."""
    event_id: str
    event_type: AuditEventType
    timestamp: datetime
    correlation_id: str
    user_context: Dict[str, Any]
    resource_info: Dict[str, Any]
    operation_details: Dict[str, Any]
    outcome: str  # success, failure, partial
    processing_time_ms: Optional[float] = None
    error_details: Optional[Dict[str, Any]] = None
    privacy_level: str = "standard"  # standard, sensitive, public
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        data = asdict(self)
        data['timestamp'] = self.timestamp.isoformat()
        data['event_type'] = self.event_type.value
        return data
    
    def to_json(self) -> str:
        """Convert to JSON string."""
        return json.dumps(self.to_dict(), default=str)


class PrivacyFilter:
    """Filter sensitive information from audit logs."""
    
    SENSITIVE_FIELDS = {
        'password', 'token', 'secret', 'key', 'auth', 'credential',
        'email', 'phone', 'ssn', 'credit_card', 'personal_id'
    }
    
    CONTENT_HASH_THRESHOLD = 1000  # Characters
    
    @classmethod
    def sanitize_data(cls, data: Dict[str, Any]) -> Dict[str, Any]:
        """Remove or hash sensitive information."""
        if not isinstance(data, dict):
            return data
        
        sanitized = {}
        for key, value in data.items():
            key_lower = key.lower()
            
            # Check if field is sensitive
            if any(sensitive in key_lower for sensitive in cls.SENSITIVE_FIELDS):
                sanitized[key] = "[REDACTED]"
            elif key_lower == 'content' and isinstance(value, str) and len(value) > cls.CONTENT_HASH_THRESHOLD:
                # Hash long content for privacy
                content_hash = hashlib.sha256(value.encode()).hexdigest()[:16]
                sanitized[key] = f"[CONTENT_HASH:{content_hash}]"
                sanitized[f"{key}_length"] = len(value)
            elif isinstance(value, dict):
                sanitized[key] = cls.sanitize_data(value)
            elif isinstance(value, list):
                sanitized[key] = [cls.sanitize_data(item) if isinstance(item, dict) else item for item in value]
            else:
                sanitized[key] = value
        
        return sanitized
    
    @classmethod
    def extract_user_context(cls, request: Request) -> Dict[str, Any]:
        """Extract user context from request while protecting privacy."""
        context = {
            "client_ip": cls._hash_ip(request.client.host) if request.client else None,
            "user_agent_hash": cls._hash_user_agent(request.headers.get("user-agent")),
            "request_method": request.method,
            "endpoint": str(request.url.path),
            "query_params_count": len(request.query_params) if request.query_params else 0
        }
        
        # Add session info if available (without exposing actual session data)
        if hasattr(request.state, 'user_id'):
            context["user_id_hash"] = cls._hash_user_id(request.state.user_id)
        
        return context
    
    @staticmethod
    def _hash_ip(ip: str) -> str:
        """Hash IP address for privacy."""
        if not ip:
            return None
        return hashlib.sha256(ip.encode()).hexdigest()[:16]
    
    @staticmethod
    def _hash_user_agent(user_agent: str) -> str:
        """Hash user agent for privacy."""
        if not user_agent:
            return None
        return hashlib.sha256(user_agent.encode()).hexdigest()[:16]
    
    @staticmethod
    def _hash_user_id(user_id: str) -> str:
        """Hash user ID for privacy."""
        if not user_id:
            return None
        return hashlib.sha256(user_id.encode()).hexdigest()[:16]


class AuditLogger:
    """Centralized audit logging system."""
    
    def __init__(self, logger_name: str = "audit"):
        self.logger = logging.getLogger(logger_name)
        self._setup_logger()
    
    def _setup_logger(self):
        """Configure audit logger with JSON formatting."""
        # Create custom formatter for audit logs
        class AuditFormatter(logging.Formatter):
            def format(self, record):
                # Create structured log entry
                log_entry = {
                    "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
                    "level": record.levelname,
                    "logger": record.name,
                    "message": record.getMessage(),
                }
                
                # Add audit event data if present
                if hasattr(record, 'audit_event'):
                    log_entry["audit_event"] = record.audit_event.to_dict()
                
                # Add extra fields
                for key, value in record.__dict__.items():
                    if key not in ['name', 'msg', 'args', 'levelname', 'levelno', 'pathname', 
                                  'filename', 'module', 'lineno', 'funcName', 'created', 
                                  'msecs', 'relativeCreated', 'thread', 'threadName', 
                                  'processName', 'process', 'audit_event']:
                        log_entry[key] = value
                
                return json.dumps(log_entry, default=str)
        
        # Set formatter
        for handler in self.logger.handlers:
            handler.setFormatter(AuditFormatter())
        
        # If no handlers, add console handler
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(AuditFormatter())
            self.logger.addHandler(handler)
        
        self.logger.setLevel(logging.INFO)
    
    def log_event(self, event: AuditEvent, level: AuditLevel = AuditLevel.INFO):
        """Log an audit event."""
        log_level = getattr(logging, level.value.upper())
        
        self.logger.log(
            log_level,
            f"Audit Event: {event.event_type.value}",
            extra={"audit_event": event}
        )
    
    def log_document_upload(
        self,
        correlation_id: str,
        user_context: Dict[str, Any],
        filename: str,
        file_size: int,
        file_type: str,
        document_id: str,
        outcome: str,
        processing_time_ms: float,
        error_details: Optional[Dict[str, Any]] = None
    ):
        """Log document upload event."""
        event = AuditEvent(
            event_id=str(uuid.uuid4()),
            event_type=AuditEventType.DOCUMENT_UPLOAD,
            timestamp=datetime.now(timezone.utc),
            correlation_id=correlation_id,
            user_context=PrivacyFilter.sanitize_data(user_context),
            resource_info={
                "document_id": document_id,
                "filename": filename,
                "file_size": file_size,
                "file_type": file_type
            },
            operation_details={
                "operation": "upload_and_process",
                "processing_time_ms": processing_time_ms
            },
            outcome=outcome,
            processing_time_ms=processing_time_ms,
            error_details=PrivacyFilter.sanitize_data(error_details) if error_details else None
        )
        
        level = AuditLevel.ERROR if outcome == "failure" else AuditLevel.INFO
        self.log_event(event, level)
    
    def log_document_delete(
        self,
        correlation_id: str,
        user_context: Dict[str, Any],
        document_id: str,
        outcome: str,
        processing_time_ms: float,
        error_details: Optional[Dict[str, Any]] = None
    ):
        """Log document deletion event."""
        event = AuditEvent(
            event_id=str(uuid.uuid4()),
            event_type=AuditEventType.DOCUMENT_DELETE,
            timestamp=datetime.now(timezone.utc),
            correlation_id=correlation_id,
            user_context=PrivacyFilter.sanitize_data(user_context),
            resource_info={
                "document_id": document_id
            },
            operation_details={
                "operation": "delete_document_and_chunks"
            },
            outcome=outcome,
            processing_time_ms=processing_time_ms,
            error_details=PrivacyFilter.sanitize_data(error_details) if error_details else None
        )
        
        level = AuditLevel.ERROR if outcome == "failure" else AuditLevel.INFO
        self.log_event(event, level)
    
    def log_search_query(
        self,
        correlation_id: str,
        user_context: Dict[str, Any],
        query: str,
        result_count: int,
        processing_time_ms: float,
        search_params: Dict[str, Any],
        outcome: str,
        error_details: Optional[Dict[str, Any]] = None
    ):
        """Log search query event."""
        # Hash query for privacy if it's long
        query_info = {
            "query_hash": hashlib.sha256(query.encode()).hexdigest()[:16],
            "query_length": len(query),
            "result_count": result_count
        }
        
        # Include actual query if it's short and doesn't contain sensitive info
        if len(query) < 100 and not any(word in query.lower() for word in ['password', 'secret', 'token']):
            query_info["query_text"] = query
        
        event = AuditEvent(
            event_id=str(uuid.uuid4()),
            event_type=AuditEventType.SEARCH_QUERY,
            timestamp=datetime.now(timezone.utc),
            correlation_id=correlation_id,
            user_context=PrivacyFilter.sanitize_data(user_context),
            resource_info=query_info,
            operation_details={
                "operation": "semantic_search",
                "search_params": PrivacyFilter.sanitize_data(search_params),
                "processing_time_ms": processing_time_ms
            },
            outcome=outcome,
            processing_time_ms=processing_time_ms,
            error_details=PrivacyFilter.sanitize_data(error_details) if error_details else None
        )
        
        level = AuditLevel.ERROR if outcome == "failure" else AuditLevel.INFO
        self.log_event(event, level)
    
    def log_error(
        self,
        correlation_id: str,
        error_type: str,
        error_message: str,
        user_context: Dict[str, Any],
        error_details: Dict[str, Any]
    ):
        """Log error event."""
        event = AuditEvent(
            event_id=str(uuid.uuid4()),
            event_type=AuditEventType.ERROR_OCCURRED,
            timestamp=datetime.now(timezone.utc),
            correlation_id=correlation_id,
            user_context=PrivacyFilter.sanitize_data(user_context),
            resource_info={
                "error_type": error_type,
                "error_message": error_message
            },
            operation_details={
                "operation": "error_handling"
            },
            outcome="failure",
            error_details=PrivacyFilter.sanitize_data(error_details)
        )
        
        self.log_event(event, AuditLevel.ERROR)


def audit_operation(event_type: AuditEventType, include_timing: bool = True):
    """Decorator to automatically audit operations."""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            start_time = time.time()
            correlation_id = str(uuid.uuid4())
            outcome = "success"
            error_details = None
            
            # Extract request context if available
            request = None
            for arg in args:
                if isinstance(arg, Request):
                    request = arg
                    correlation_id = getattr(arg.state, 'correlation_id', correlation_id)
                    break
            
            try:
                result = await func(*args, **kwargs)
                return result
            except Exception as e:
                outcome = "failure"
                error_details = {
                    "exception_type": type(e).__name__,
                    "exception_message": str(e)
                }
                raise
            finally:
                if include_timing:
                    processing_time = (time.time() - start_time) * 1000  # Convert to milliseconds
                    
                    # Log the operation
                    audit_logger = AuditLogger()
                    user_context = PrivacyFilter.extract_user_context(request) if request else {}
                    
                    event = AuditEvent(
                        event_id=str(uuid.uuid4()),
                        event_type=event_type,
                        timestamp=datetime.now(timezone.utc),
                        correlation_id=correlation_id,
                        user_context=user_context,
                        resource_info={
                            "function": func.__name__,
                            "module": func.__module__
                        },
                        operation_details={
                            "operation": func.__name__,
                            "processing_time_ms": processing_time
                        },
                        outcome=outcome,
                        processing_time_ms=processing_time,
                        error_details=error_details
                    )
                    
                    level = AuditLevel.ERROR if outcome == "failure" else AuditLevel.INFO
                    audit_logger.log_event(event, level)
        
        return wrapper
    return decorator


# Global audit logger instance
audit_logger = AuditLogger()