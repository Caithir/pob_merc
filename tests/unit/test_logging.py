"""Unit tests for structured JSON logging configuration."""

from __future__ import annotations

import json
import logging

import pytest

from pob_mcp.logging_setup import configure_logging


def reset_logging() -> None:
    """Reset logging state between tests."""
    root = logging.getLogger()
    for handler in root.handlers[:]:
        root.removeHandler(handler)
    # Reset the module-level _configured flag
    import pob_mcp.logging_setup as logging_module
    logging_module._configured = False


@pytest.fixture
def clean_logging(monkeypatch: pytest.MonkeyPatch) -> None:
    """Reset logging and env vars before each test."""
    reset_logging()
    # Clean up env vars that configure_logging reads
    monkeypatch.delenv("POB_LOG_LEVEL", raising=False)
    monkeypatch.delenv("POB_LOG_FORMAT", raising=False)
    yield
    reset_logging()


def test_configure_logging_outputs_to_stderr(
    clean_logging: None, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify logs go to stderr, not stdout."""
    configure_logging()
    logger = logging.getLogger("test.logger")
    logger.info("test message")

    captured = capsys.readouterr()
    # Stdout must be clean (except for any other code writing to it)
    assert "test message" not in captured.out
    # Stderr should contain the log
    assert "test message" in captured.err


def test_configure_logging_json_format(
    clean_logging: None, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify JSON format output contains required fields."""
    configure_logging()
    logger = logging.getLogger("my.module")
    logger.info("hello world")

    captured = capsys.readouterr()
    lines = [line for line in captured.err.strip().split("\n") if line]
    assert len(lines) >= 1

    log_obj = json.loads(lines[0])
    assert log_obj["msg"] == "hello world"
    assert log_obj["level"] == "INFO"
    assert log_obj["logger"] == "my.module"
    assert "ts" in log_obj
    # ts should be ISO 8601 format with timezone
    assert "T" in log_obj["ts"]
    assert "+" in log_obj["ts"] or "Z" in log_obj["ts"]


def test_configure_logging_json_with_extra_fields(
    clean_logging: None, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify extra fields are included in JSON output."""
    configure_logging()
    logger = logging.getLogger("test")
    logger.info(
        "rpc call",
        extra={
            "method": "ping",
            "duration_ms": 42.5,
            "ok": True,
        },
    )

    captured = capsys.readouterr()
    lines = [line for line in captured.err.strip().split("\n") if line]
    log_obj = json.loads(lines[0])

    assert log_obj["msg"] == "rpc call"
    assert "extra" in log_obj
    assert log_obj["extra"]["method"] == "ping"
    assert log_obj["extra"]["duration_ms"] == 42.5
    assert log_obj["extra"]["ok"] is True


def test_configure_logging_text_format(
    clean_logging: None, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify plain text format when POB_LOG_FORMAT=text."""
    monkeypatch.setenv("POB_LOG_FORMAT", "text")
    configure_logging()
    logger = logging.getLogger("test.logger")
    logger.warning("warning message")

    captured = capsys.readouterr()
    assert "WARNING" in captured.err
    assert "test.logger" in captured.err
    assert "warning message" in captured.err
    # Should NOT be JSON
    assert "{" not in captured.err or captured.err.count("{") == 0


def test_configure_logging_log_level_from_env(
    clean_logging: None, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify POB_LOG_LEVEL env var controls log level."""
    monkeypatch.setenv("POB_LOG_LEVEL", "DEBUG")
    configure_logging()
    logger = logging.getLogger("test")
    logger.debug("debug message")
    logger.info("info message")

    captured = capsys.readouterr()
    assert "debug message" in captured.err
    assert "info message" in captured.err


def test_configure_logging_log_level_filters(
    clean_logging: None, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify log level filters correctly."""
    monkeypatch.setenv("POB_LOG_LEVEL", "WARNING")
    configure_logging()
    logger = logging.getLogger("test")
    logger.debug("debug message")
    logger.info("info message")
    logger.warning("warning message")

    captured = capsys.readouterr()
    assert "debug message" not in captured.err
    assert "info message" not in captured.err
    assert "warning message" in captured.err


def test_configure_logging_idempotent(
    clean_logging: None, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify calling configure_logging twice doesn't duplicate handlers."""
    configure_logging()
    root = logging.getLogger()
    handler_count_1 = len(root.handlers)

    configure_logging()
    handler_count_2 = len(root.handlers)

    # Should be the same (no duplicate handlers)
    assert handler_count_2 == handler_count_1
    assert handler_count_1 == 1

    # And logging should still work, with only one output
    logger = logging.getLogger("test")
    logger.info("test message")
    captured = capsys.readouterr()
    lines = [line for line in captured.err.strip().split("\n") if line]
    # Should be exactly one log line, not duplicated
    assert len(lines) == 1


def test_configure_logging_level_parameter_overrides_env(
    clean_logging: None, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify level parameter takes precedence over env var."""
    monkeypatch.setenv("POB_LOG_LEVEL", "WARNING")
    configure_logging(level="DEBUG")
    logger = logging.getLogger("test")
    logger.debug("debug message")

    captured = capsys.readouterr()
    assert "debug message" in captured.err


def test_configure_logging_default_level_info(
    clean_logging: None, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify default log level is INFO."""
    configure_logging()
    logger = logging.getLogger("test")
    logger.debug("debug message")
    logger.info("info message")

    captured = capsys.readouterr()
    assert "debug message" not in captured.err
    assert "info message" in captured.err


def test_configure_logging_invalid_level_defaults_to_info(
    clean_logging: None, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify invalid log level falls back to INFO."""
    monkeypatch.setenv("POB_LOG_LEVEL", "INVALID")
    configure_logging()
    logger = logging.getLogger("test")
    logger.debug("debug message")
    logger.info("info message")

    captured = capsys.readouterr()
    assert "debug message" not in captured.err
    assert "info message" in captured.err


def test_json_timestamp_format(
    clean_logging: None, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify JSON timestamp is ISO 8601 format with timezone."""
    configure_logging()
    logger = logging.getLogger("test")
    logger.info("message")

    captured = capsys.readouterr()
    lines = [line for line in captured.err.strip().split("\n") if line]
    log_obj = json.loads(lines[0])

    ts = log_obj["ts"]
    # ISO 8601 format with timezone (either Z or +00:00)
    assert "T" in ts
    assert "+" in ts or "Z" in ts
    # Should be parseable as ISO format
    from datetime import datetime
    dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    assert dt is not None


def test_multiple_loggers_with_different_levels(
    clean_logging: None, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify multiple loggers work correctly."""
    configure_logging()
    logger1 = logging.getLogger("app.module1")
    logger2 = logging.getLogger("app.module2")

    logger1.info("message from module1")
    logger2.info("message from module2")

    captured = capsys.readouterr()
    obj1 = json.loads(captured.err.strip().split("\n")[0])
    obj2 = json.loads(captured.err.strip().split("\n")[1])

    assert obj1["logger"] == "app.module1"
    assert obj2["logger"] == "app.module2"
