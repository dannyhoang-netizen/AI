"""Structured logging for SpecKit Agent.

This module provides structured logging with audit trails, context support,
and file-based log rotation for all subsystems.

Key Features:
- Structured logging with context dict support
- Timestamp, level, module name in all entries
- File-based logging with automatic rotation
- DEBUG/INFO/WARNING/ERROR/CRITICAL level support
- Integration with Python's logging module
- Audit trail logging for critical operations

Usage:
    logger = get_logger("spec_kit_agent.models")
    logger.info("Spec loaded", context={"spec_id": "123"})

    try:
        validate_spec(spec)
    except ValidationError as e:
        logger.error(f"Validation failed: {e}", context=e.context)

Configuration:
    configure_logging(
        log_path=Path("logs/agent.log"),
        level="DEBUG",
        max_bytes=10485760,  # 10MB
        backup_count=5
    )
"""

import logging
import logging.handlers
from pathlib import Path
from typing import Any, Optional

__all__ = ["SpecKitLogger", "get_logger", "configure_logging"]

# Global logger instances cache
_loggers: dict[str, "SpecKitLogger"] = {}

# Format string for structured logging
LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"


class SpecKitLogger:
    """Structured logger for SpecKit Agent subsystems.

    Provides structured logging with context support and integration
    with Python's logging module.

    Attributes:
        name: Logger identifier (usually module name)
        _logger: Python logging.Logger instance
    """

    def __init__(self, name: str) -> None:
        """Initialize SpecKitLogger.

        Args:
            name: Logger name (typically __name__ from module)
        """
        self.name = name
        self._logger = logging.getLogger(name)

    def debug(self, message: str, context: Optional[dict[str, Any]] = None) -> None:
        """Log debug message with optional context.

        Args:
            message: Debug message
            context: Optional dict with contextual data
        """
        msg = self._format_message(message, context)
        self._logger.debug(msg)

    def info(self, message: str, context: Optional[dict[str, Any]] = None) -> None:
        """Log info message with optional context.

        Args:
            message: Info message
            context: Optional dict with contextual data
        """
        msg = self._format_message(message, context)
        self._logger.info(msg)

    def warning(self, message: str, context: Optional[dict[str, Any]] = None) -> None:
        """Log warning message with optional context.

        Args:
            message: Warning message
            context: Optional dict with contextual data
        """
        msg = self._format_message(message, context)
        self._logger.warning(msg)

    def error(
        self,
        message: str,
        context: Optional[dict[str, Any]] = None,
        exc_info: bool = False,
    ) -> None:
        """Log error message with optional context and exception info.

        Args:
            message: Error message
            context: Optional dict with contextual data
            exc_info: If True, include traceback from current exception
        """
        msg = self._format_message(message, context)
        self._logger.error(msg, exc_info=exc_info)

    def critical(
        self,
        message: str,
        context: Optional[dict[str, Any]] = None,
        exc_info: bool = False,
    ) -> None:
        """Log critical message with optional context and exception info.

        Args:
            message: Critical message
            context: Optional dict with contextual data
            exc_info: If True, include traceback from current exception
        """
        msg = self._format_message(message, context)
        self._logger.critical(msg, exc_info=exc_info)

    def _format_message(self, message: str, context: Optional[dict[str, Any]] = None) -> str:
        """Format message with optional context.

        Args:
            message: Base message
            context: Optional context dict

        Returns:
            Formatted message with context if provided
        """
        if context:
            context_str = " | ".join(f"{k}={v}" for k, v in context.items())
            return f"{message} | {context_str}"
        return message


def get_logger(name: str) -> SpecKitLogger:
    """Get or create logger for module.

    Returns cached logger instance if already created, otherwise
    creates new SpecKitLogger and caches it.

    Args:
        name: Logger name (typically __name__)

    Returns:
        SpecKitLogger instance for the module

    Example:
        logger = get_logger("spec_kit_agent.models")
        logger.info("Model loaded")
    """
    if name not in _loggers:
        _loggers[name] = SpecKitLogger(name)
    return _loggers[name]


def configure_logging(
    log_path: Optional[Path] = None,
    level: str = "INFO",
    max_bytes: int = 10485760,  # 10MB
    backup_count: int = 5,
) -> None:
    """Configure structured logging for all SpecKit Agent subsystems.

    Sets up file-based logging with rotation and consistent format.

    Args:
        log_path: Path to log file (default: logs/agent.log)
        level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        max_bytes: Maximum log file size before rotation (default: 10MB)
        backup_count: Number of backup files to keep (default: 5)

    Example:
        configure_logging(
            log_path=Path("logs/agent.log"),
            level="DEBUG",
            max_bytes=10485760,
            backup_count=5
        )
    """
    # Default log path
    if log_path is None:
        log_path = Path("logs") / "agent.log"

    # Create logs directory if needed
    log_path.parent.mkdir(parents=True, exist_ok=True)

    # Parse level
    log_level = getattr(logging, level.upper(), logging.INFO)

    # Get root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)

    # Remove existing handlers to avoid duplication
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)

    # Create rotating file handler
    file_handler = logging.handlers.RotatingFileHandler(
        log_path,
        maxBytes=max_bytes,
        backupCount=backup_count,
    )
    file_handler.setLevel(log_level)

    # Create formatter
    formatter = logging.Formatter(LOG_FORMAT)
    file_handler.setFormatter(formatter)

    # Add handler to root logger
    root_logger.addHandler(file_handler)

    # Also add console handler for development
    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)
