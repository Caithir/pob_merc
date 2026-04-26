"""Structured JSON logging configuration for MCP server.

Configures the root logger with JSON output to stderr. Logs include:
- ts: ISO 8601 timestamp
- level: log level name
- logger: logger name
- msg: log message
- extra: any additional structured data (method, duration_ms, etc.)

All logs go to stderr to avoid contaminating the MCP JSON-RPC protocol on stdout.
"""

from __future__ import annotations

import datetime
import json
import logging
import os
import sys
from typing import Any


class JsonFormatter(logging.Formatter):
    """JSON formatter that outputs structured log records to stderr."""

    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON with ISO8601 timestamp."""
        obj: dict[str, Any] = {
            "ts": datetime.datetime.fromtimestamp(record.created, tz=datetime.UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }

        # Include any extra fields from the LogRecord
        # (anything added via logger.info(..., extra={...}))
        extra = {
            k: v
            for k, v in record.__dict__.items()
            if k not in (
                "name",
                "msg",
                "args",
                "created",
                "filename",
                "funcName",
                "levelname",
                "levelno",
                "lineno",
                "module",
                "msecs",
                "message",
                "pathname",
                "process",
                "processName",
                "relativeCreated",
                "thread",
                "threadName",
                "exc_info",
                "exc_text",
                "stack_info",
                "getMessage",
            )
        }
        if extra:
            obj["extra"] = extra

        return json.dumps(obj)


class TextFormatter(logging.Formatter):
    """Plain text formatter for human-readable logs."""

    def format(self, record: logging.LogRecord) -> str:
        """Format log record as plain text."""
        return f"{record.levelname:8} {record.name}: {record.getMessage()}"


_configured = False


def configure_logging(level: str | None = None) -> None:
    """Configure root logger with structured JSON logging to stderr.

    Reads environment variables:
    - POB_LOG_LEVEL: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL). Default: INFO
    - POB_LOG_FORMAT: Format (json, text). Default: json

    Args:
        level: Optional log level override (takes precedence over env var)

    Side effects:
        Configures root logger with a single StreamHandler to stderr.
        Idempotent: calling multiple times doesn't add duplicate handlers.
    """
    global _configured

    root = logging.getLogger()

    # Only configure once
    if _configured:
        return
    _configured = True

    # Remove any existing handlers to start fresh
    for handler in root.handlers[:]:
        root.removeHandler(handler)

    # Get log level from argument, env var, or default
    log_level_str = level or os.environ.get("POB_LOG_LEVEL", "INFO")
    try:
        log_level = getattr(logging, log_level_str.upper())
    except AttributeError:
        log_level = logging.INFO

    # Get format from env var or default
    log_format = os.environ.get("POB_LOG_FORMAT", "json").lower()

    # Create handler that writes to stderr
    handler = logging.StreamHandler(sys.stderr)
    handler.setLevel(log_level)

    # Choose formatter
    formatter = JsonFormatter() if log_format == "json" else TextFormatter()

    handler.setFormatter(formatter)

    # Configure root logger
    root.setLevel(log_level)
    root.addHandler(handler)
