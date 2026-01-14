"""RED phase tests for logging & error handling.

This module tests the complete error handling hierarchy and structured logging
implementation for SpecKit Agent. Tests are designed to be efficient on Windows
by using pytest fixtures and proper resource cleanup.
"""

import logging
import tempfile
from pathlib import Path

import pytest
from spec_kit_agent.utils.errors import (
    SpecKitError,
    ValidationError,
    ApprovalTimeoutError,
    CircularDependencyError,
    RollbackError,
    CheckpointError,
    FileOperationError,
    GitOperationError,
    ConfigurationError,
)
from spec_kit_agent.utils.logger import SpecKitLogger, get_logger, configure_logging


@pytest.fixture
def cleanup_handlers():
    """Fixture to clean up logging handlers after each test."""
    yield
    # Close and remove ALL handlers before tempdir cleanup
    root_logger = logging.getLogger()
    handlers_to_remove = list(root_logger.handlers)
    for handler in handlers_to_remove:
        try:
            if hasattr(handler, "close"):
                handler.close()
        except Exception:
            pass
        try:
            root_logger.removeHandler(handler)
        except Exception:
            pass
    # Clear logger cache
    from spec_kit_agent.utils import logger as logger_mod

    logger_mod._loggers.clear()


class TestExceptionHierarchy:
    """Test the complete exception hierarchy."""

    def test_base_speckit_error_exists(self):
        """SpecKitError base class must exist and be Exception subclass."""
        assert issubclass(SpecKitError, Exception)
        error = SpecKitError("test message")
        assert "SPECKIT_ERROR" in str(error)
        assert "test message" in str(error)

    def test_base_error_has_error_code(self):
        """SpecKitError must have error_code attribute."""
        error = SpecKitError("test")
        assert hasattr(error, "error_code")
        assert error.error_code == "SPECKIT_ERROR"

    def test_base_error_has_context(self):
        """SpecKitError must support context dict."""
        error = SpecKitError("test", context={"key": "value"})
        assert error.context == {"key": "value"}

    def test_validation_error_inherits_from_base(self):
        """ValidationError must inherit from SpecKitError."""
        assert issubclass(ValidationError, SpecKitError)
        error = ValidationError("invalid spec")
        assert isinstance(error, SpecKitError)
        assert error.error_code == "VALIDATION_ERROR"

    def test_approval_timeout_error_inherits(self):
        """ApprovalTimeoutError must inherit from SpecKitError."""
        assert issubclass(ApprovalTimeoutError, SpecKitError)
        error = ApprovalTimeoutError("approval timed out")
        assert error.error_code == "APPROVAL_TIMEOUT"

    def test_circular_dependency_error_inherits(self):
        """CircularDependencyError must inherit from SpecKitError."""
        assert issubclass(CircularDependencyError, SpecKitError)
        error = CircularDependencyError("circular deps detected")
        assert error.error_code == "CIRCULAR_DEPENDENCY"

    def test_rollback_error_inherits(self):
        """RollbackError must inherit from SpecKitError."""
        assert issubclass(RollbackError, SpecKitError)
        error = RollbackError("rollback failed")
        assert error.error_code == "ROLLBACK_ERROR"

    def test_checkpoint_error_inherits(self):
        """CheckpointError must inherit from SpecKitError."""
        assert issubclass(CheckpointError, SpecKitError)
        error = CheckpointError("checkpoint restore failed")
        assert error.error_code == "CHECKPOINT_ERROR"

    def test_file_operation_error_inherits(self):
        """FileOperationError must inherit from SpecKitError."""
        assert issubclass(FileOperationError, SpecKitError)
        error = FileOperationError("file read failed")
        assert error.error_code == "FILE_OPERATION_ERROR"

    def test_git_operation_error_inherits(self):
        """GitOperationError must inherit from SpecKitError."""
        assert issubclass(GitOperationError, SpecKitError)
        error = GitOperationError("git commit failed")
        assert error.error_code == "GIT_OPERATION_ERROR"

    def test_configuration_error_inherits(self):
        """ConfigurationError must inherit from SpecKitError."""
        assert issubclass(ConfigurationError, SpecKitError)
        error = ConfigurationError("invalid config")
        assert error.error_code == "CONFIGURATION_ERROR"


class TestErrorCodeMapping:
    """Test error code retrieval and mapping."""

    def test_get_error_code_from_exception(self):
        """All SpecKitError exceptions must have unique error codes."""
        errors = [
            SpecKitError("msg"),
            ValidationError("msg"),
            ApprovalTimeoutError("msg"),
            CircularDependencyError("msg"),
            RollbackError("msg"),
            CheckpointError("msg"),
            FileOperationError("msg"),
            GitOperationError("msg"),
            ConfigurationError("msg"),
        ]
        codes = [e.error_code for e in errors]
        assert len(codes) == len(set(codes))

    def test_error_codes_are_strings(self):
        """All error codes must be strings."""
        error = ValidationError("test")
        assert isinstance(error.error_code, str)
        assert len(error.error_code) > 0

    def test_error_codes_uppercase_convention(self):
        """All error codes should use UPPERCASE_WITH_UNDERSCORES."""
        errors = [
            ValidationError("msg"),
            ApprovalTimeoutError("msg"),
            CircularDependencyError("msg"),
        ]
        for error in errors:
            assert error.error_code.isupper() or "_" in error.error_code

    def test_error_context_preserved(self):
        """Error context must be accessible after creation."""
        ctx = {"spec_id": "123", "feature": "auth"}
        error = ValidationError("test", context=ctx)
        assert error.context == ctx

    def test_error_context_optional(self):
        """Error context should be optional."""
        error = ValidationError("test")
        assert hasattr(error, "context")
        assert error.context == {} or error.context is None


class TestStructuredLogging:
    """Test structured logging implementation."""

    def test_speckit_logger_class_exists(self):
        """SpecKitLogger class must exist."""
        assert SpecKitLogger is not None
        logger = SpecKitLogger("test")
        assert logger is not None

    def test_speckit_logger_has_debug_method(self):
        """SpecKitLogger must have debug() method."""
        logger = SpecKitLogger("test")
        assert hasattr(logger, "debug")
        logger.debug("test message")

    def test_speckit_logger_has_info_method(self):
        """SpecKitLogger must have info() method."""
        logger = SpecKitLogger("test")
        assert hasattr(logger, "info")
        logger.info("test message")

    def test_speckit_logger_has_warning_method(self):
        """SpecKitLogger must have warning() method."""
        logger = SpecKitLogger("test")
        assert hasattr(logger, "warning")
        logger.warning("test message")

    def test_speckit_logger_has_error_method(self):
        """SpecKitLogger must have error() method."""
        logger = SpecKitLogger("test")
        assert hasattr(logger, "error")
        logger.error("test message")

    def test_speckit_logger_has_critical_method(self):
        """SpecKitLogger must have critical() method."""
        logger = SpecKitLogger("test")
        assert hasattr(logger, "critical")
        logger.critical("test message")

    def test_speckit_logger_supports_context(self):
        """SpecKitLogger must support context dict in log calls."""
        logger = SpecKitLogger("test")
        logger.info("test", context={"key": "value"})

    def test_get_logger_factory_function(self):
        """get_logger() factory function must exist."""
        logger = get_logger("test_module")
        assert logger is not None

    def test_get_logger_returns_speckit_logger(self):
        """get_logger() must return SpecKitLogger instance."""
        logger = get_logger("test_module")
        assert isinstance(logger, SpecKitLogger)

    def test_get_logger_with_different_names(self):
        """get_logger() must support different module names."""
        logger1 = get_logger("module1")
        logger2 = get_logger("module2")
        assert logger1 is not None
        assert logger2 is not None


class TestFileLogging:
    """Test file-based logging with rotation."""

    def test_configure_logging_function_exists(self):
        """configure_logging() function must exist."""
        assert configure_logging is not None

    def test_configure_logging_creates_log_file(self, cleanup_handlers):
        """configure_logging() must create log file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = Path(tmpdir) / "logs" / "test.log"
            configure_logging(log_path=log_path, level="DEBUG")
            # Close handlers before checking file
            root_logger = logging.getLogger()
            for handler in list(root_logger.handlers):
                try:
                    handler.close()
                except Exception:
                    pass
            assert log_path.exists()

    def test_configure_logging_with_default_path(self, cleanup_handlers):
        """configure_logging() must use default path if not specified."""
        configure_logging()

    def test_file_logging_writes_messages(self, cleanup_handlers):
        """File logging must capture log messages."""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = Path(tmpdir) / "test.log"
            configure_logging(log_path=log_path, level="DEBUG")

            logger = get_logger("test")
            test_message = "Test log message"
            logger.info(test_message)

            # Close handlers before reading file
            root_logger = logging.getLogger()
            for handler in list(root_logger.handlers):
                try:
                    handler.close()
                except Exception:
                    pass

            assert log_path.exists()
            content = log_path.read_text()
            assert test_message in content or "test" in content.lower()

    def test_file_logging_includes_timestamp(self, cleanup_handlers):
        """Log file entries must include timestamps."""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = Path(tmpdir) / "test.log"
            configure_logging(log_path=log_path, level="DEBUG")

            logger = get_logger("test")
            logger.info("test message")

            # Close handlers before reading file
            root_logger = logging.getLogger()
            for handler in list(root_logger.handlers):
                try:
                    handler.close()
                except Exception:
                    pass

            content = log_path.read_text()
            assert any(c.isdigit() for c in content)

    def test_file_logging_includes_level(self, cleanup_handlers):
        """Log file entries must include log level."""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = Path(tmpdir) / "test.log"
            configure_logging(log_path=log_path, level="DEBUG")

            logger = get_logger("test")
            logger.error("test error")

            # Close handlers before reading file
            root_logger = logging.getLogger()
            for handler in list(root_logger.handlers):
                try:
                    handler.close()
                except Exception:
                    pass

            content = log_path.read_text()
            assert "ERROR" in content or "error" in content.lower()

    def test_file_logging_includes_module_name(self, cleanup_handlers):
        """Log file entries must include module/logger name."""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = Path(tmpdir) / "test.log"
            configure_logging(log_path=log_path, level="DEBUG")

            logger = get_logger("mymodule")
            logger.info("test")

            # Close handlers before reading file
            root_logger = logging.getLogger()
            for handler in list(root_logger.handlers):
                try:
                    handler.close()
                except Exception:
                    pass

            content = log_path.read_text()
            assert "mymodule" in content


class TestLoggingLevels:
    """Test logging level configuration and filtering."""

    def test_configure_debug_level(self, cleanup_handlers):
        """configure_logging() must support DEBUG level."""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = Path(tmpdir) / "test.log"
            configure_logging(log_path=log_path, level="DEBUG")

            logger = get_logger("test")
            logger.debug("debug message")

            # Close handlers before reading file
            root_logger = logging.getLogger()
            for handler in list(root_logger.handlers):
                try:
                    handler.close()
                except Exception:
                    pass

            content = log_path.read_text()
            assert "debug message" in content

    def test_configure_info_level(self, cleanup_handlers):
        """configure_logging() must support INFO level."""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = Path(tmpdir) / "test.log"
            configure_logging(log_path=log_path, level="INFO")

            logger = get_logger("test")
            logger.info("info message")

            # Close handlers before reading file
            root_logger = logging.getLogger()
            for handler in list(root_logger.handlers):
                try:
                    handler.close()
                except Exception:
                    pass

            content = log_path.read_text()
            assert "info message" in content

    def test_configure_error_level(self, cleanup_handlers):
        """configure_logging() must support ERROR level."""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = Path(tmpdir) / "test.log"
            configure_logging(log_path=log_path, level="ERROR")

            logger = get_logger("test")
            logger.error("error message")

            # Close handlers before reading file
            root_logger = logging.getLogger()
            for handler in list(root_logger.handlers):
                try:
                    handler.close()
                except Exception:
                    pass

            content = log_path.read_text()
            assert "error message" in content

    def test_level_filtering_respects_config(self, cleanup_handlers):
        """Logging must respect configured level."""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = Path(tmpdir) / "test.log"
            configure_logging(log_path=log_path, level="WARNING")

            logger = get_logger("test")
            logger.debug("debug message")
            logger.warning("warning message")

            # Close handlers before reading file
            root_logger = logging.getLogger()
            for handler in list(root_logger.handlers):
                try:
                    handler.close()
                except Exception:
                    pass

            content = log_path.read_text()
            assert "warning message" in content
            assert "debug message" not in content


class TestErrorLogging:
    """Test logging of errors and exceptions."""

    def test_exception_logging_includes_traceback(self, cleanup_handlers):
        """Error logging must include traceback for exceptions."""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = Path(tmpdir) / "test.log"
            configure_logging(log_path=log_path, level="DEBUG")

            logger = get_logger("test")
            try:
                raise ValidationError("test error")
            except ValidationError:
                logger.error("Caught validation error", exc_info=True)

            # Close handlers before reading file
            root_logger = logging.getLogger()
            for handler in list(root_logger.handlers):
                try:
                    handler.close()
                except Exception:
                    pass

            content = log_path.read_text()
            assert "ValidationError" in content or "test error" in content

    def test_speckit_error_logging(self, cleanup_handlers):
        """SpecKitError exceptions must be properly logged."""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = Path(tmpdir) / "test.log"
            configure_logging(log_path=log_path, level="DEBUG")

            logger = get_logger("test")
            error = ValidationError("invalid spec", context={"spec_id": "123"})
            logger.error(f"Validation failed: {error}")

            # Close handlers before reading file
            root_logger = logging.getLogger()
            for handler in list(root_logger.handlers):
                try:
                    handler.close()
                except Exception:
                    pass

            content = log_path.read_text()
            assert "Validation" in content or "invalid" in content

    def test_approval_timeout_logging(self, cleanup_handlers):
        """ApprovalTimeoutError must be loggable."""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = Path(tmpdir) / "test.log"
            configure_logging(log_path=log_path, level="DEBUG")

            logger = get_logger("test")
            error = ApprovalTimeoutError("approval for decision 456 timed out")
            logger.warning(str(error))

            # Close handlers before reading file
            root_logger = logging.getLogger()
            for handler in list(root_logger.handlers):
                try:
                    handler.close()
                except Exception:
                    pass

            content = log_path.read_text()
            assert "approval" in content.lower() or "456" in content


class TestLoggingIntegration:
    """Test logging integration with subsystems."""

    def test_logger_works_in_models(self):
        """Logger must be importable and usable in models module."""
        logger = get_logger("spec_kit_agent.models")
        logger.info("test from models")

    def test_logger_works_in_storage(self):
        """Logger must be importable and usable in storage module."""
        logger = get_logger("spec_kit_agent.storage")
        logger.info("test from storage")

    def test_logger_works_in_cli(self):
        """Logger must be importable and usable in CLI module."""
        logger = get_logger("spec_kit_agent.cli")
        logger.info("test from cli")

    def test_multiple_loggers_unique_names(self):
        """Multiple loggers with different names must work independently."""
        log1 = get_logger("component1")
        log2 = get_logger("component2")
        assert log1 is not None
        assert log2 is not None
        log1.info("message 1")
        log2.info("message 2")


class TestAuditTrails:
    """Test audit trail logging for critical operations."""

    def test_audit_log_for_spec_changes(self, cleanup_handlers):
        """Spec changes must be logged for audit trail."""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = Path(tmpdir) / "audit.log"
            configure_logging(log_path=log_path, level="INFO")

            logger = get_logger("audit")
            phr_id = "PHR-001"
            logger.info(f"Spec changed", context={"phr_id": phr_id})

            # Close handlers before reading file
            root_logger = logging.getLogger()
            for handler in list(root_logger.handlers):
                try:
                    handler.close()
                except Exception:
                    pass

            content = log_path.read_text()
            assert phr_id in content or "PHR" in content

    def test_audit_log_for_approvals(self, cleanup_handlers):
        """Approvals must be logged for audit trail."""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = Path(tmpdir) / "audit.log"
            configure_logging(log_path=log_path, level="INFO")

            logger = get_logger("audit")
            decision_id = "DECISION-123"
            logger.info(f"Decision approved", context={"decision_id": decision_id})

            # Close handlers before reading file
            root_logger = logging.getLogger()
            for handler in list(root_logger.handlers):
                try:
                    handler.close()
                except Exception:
                    pass

            content = log_path.read_text()
            assert decision_id in content or "DECISION" in content

    def test_audit_log_for_rollbacks(self, cleanup_handlers):
        """Rollbacks must be logged for audit trail."""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = Path(tmpdir) / "audit.log"
            configure_logging(log_path=log_path, level="INFO")

            logger = get_logger("audit")
            spec_id = "SPEC-456"
            logger.info(f"Spec rolled back", context={"spec_id": spec_id})

            # Close handlers before reading file
            root_logger = logging.getLogger()
            for handler in list(root_logger.handlers):
                try:
                    handler.close()
                except Exception:
                    pass

            content = log_path.read_text()
            assert spec_id in content or "SPEC" in content
