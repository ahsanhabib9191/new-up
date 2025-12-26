"""Structured logging configuration."""
import logging
import sys
import uuid
from contextvars import ContextVar
from typing import Any, Optional

import structlog


request_id_var: ContextVar[Optional[str]] = ContextVar("request_id", default=None)


def get_request_id() -> str:
    """Get current request ID or generate new one."""
    req_id = request_id_var.get()
    if req_id is None:
        req_id = str(uuid.uuid4())[:8]
        request_id_var.set(req_id)
    return req_id


def set_request_id(request_id: str) -> None:
    """Set request ID for current context."""
    request_id_var.set(request_id)


def add_request_id(logger: Any, method_name: str, event_dict: dict) -> dict:
    """Add request ID to log event."""
    event_dict["request_id"] = get_request_id()
    return event_dict


def configure_logging(debug: bool = False) -> None:
    """Configure structured logging."""
    log_level = logging.DEBUG if debug else logging.INFO
    
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            add_request_id,
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(log_level),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )
    
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=log_level,
    )


def get_logger(name: str = __name__) -> structlog.BoundLogger:
    """Get a logger instance."""
    return structlog.get_logger(name)
