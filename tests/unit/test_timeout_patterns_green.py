"""GREEN phase tests for Timeout & Async Operation Patterns.

This module contains implementation tests verifying timeout and async patterns work correctly.
"""

import asyncio
import pytest
from datetime import datetime

from spec_kit_agent.utils.timeout import (
    calculate_backoff_ms,
    with_timeout,
    RetryStrategy,
)
from spec_kit_agent.models import AsyncOperation, AsyncStatus


class TestBackoffCalculation:
    """Test exponential backoff calculation."""

    def test_backoff_initial_value(self):
        """First attempt returns initial backoff (100ms default)."""
        backoff = calculate_backoff_ms(1)
        assert backoff == 100

    def test_backoff_doubles_each_attempt(self):
        """Backoff doubles with each attempt."""
        assert calculate_backoff_ms(1) == 100
        assert calculate_backoff_ms(2) == 200
        assert calculate_backoff_ms(3) == 400
        assert calculate_backoff_ms(4) == 800

    def test_backoff_custom_initial(self):
        """Custom initial backoff value."""
        assert calculate_backoff_ms(1, initial_ms=50) == 50
        assert calculate_backoff_ms(2, initial_ms=50) == 100
        assert calculate_backoff_ms(3, initial_ms=50) == 200

    def test_backoff_custom_multiplier(self):
        """Custom multiplier value."""
        assert calculate_backoff_ms(1, multiplier=3.0) == 100
        assert calculate_backoff_ms(2, multiplier=3.0) == 300
        assert calculate_backoff_ms(3, multiplier=3.0) == 900

    def test_backoff_max_cap(self):
        """Backoff capped at maximum."""
        # Default max is 30000ms
        assert calculate_backoff_ms(10) == 30000
        assert calculate_backoff_ms(20) == 30000

        # Custom max cap
        assert calculate_backoff_ms(1, max_ms=150) == 100
        assert calculate_backoff_ms(2, max_ms=150) == 150
        assert calculate_backoff_ms(3, max_ms=150) == 150

    def test_backoff_invalid_attempt(self):
        """Attempt < 1 raises error."""
        with pytest.raises(ValueError):
            calculate_backoff_ms(0)

        with pytest.raises(ValueError):
            calculate_backoff_ms(-1)

    def test_backoff_consistent(self):
        """Backoff calculation deterministic."""
        result1 = calculate_backoff_ms(5, initial_ms=100, multiplier=2.0, max_ms=30000)
        result2 = calculate_backoff_ms(5, initial_ms=100, multiplier=2.0, max_ms=30000)
        assert result1 == result2


class TestWithTimeoutUtility:
    """Test with_timeout() async utility."""

    @pytest.mark.asyncio
    async def test_with_timeout_completes_before_timeout(self):
        """Coroutine completes before timeout."""

        async def quick_task():
            await asyncio.sleep(0.01)
            return "done"

        result = await with_timeout(quick_task(), timeout_ms=1000)

        assert result.status == AsyncStatus.COMPLETE
        assert result.result == {"output": "done"}
        assert result.progress_pct == 100.0
        assert result.elapsed_time_ms > 0
        assert result.budget_ms == 1000

    @pytest.mark.asyncio
    async def test_with_timeout_returns_partial_on_timeout(self):
        """Coroutine times out and returns partial."""

        async def slow_task():
            await asyncio.sleep(5)
            return "done"

        result = await with_timeout(slow_task(), timeout_ms=50)

        assert result.status == AsyncStatus.PARTIAL
        assert result.result is None
        assert result.progress_pct == 0.0
        assert result.elapsed_time_ms >= 50
        assert result.next_action == "escalate"

    @pytest.mark.asyncio
    async def test_with_timeout_tracks_elapsed_ms(self):
        """Elapsed time tracked accurately."""

        async def task():
            await asyncio.sleep(0.05)
            return "result"

        result = await with_timeout(task(), timeout_ms=5000)

        assert result.elapsed_time_ms >= 50
        assert result.elapsed_time_ms < 200  # Should be around 50ms, allow some variance

    @pytest.mark.asyncio
    async def test_with_timeout_on_exception(self):
        """Exception during execution returns error."""

        async def failing_task():
            raise ValueError("Test error")

        result = await with_timeout(failing_task(), timeout_ms=5000)

        assert result.status == AsyncStatus.ERROR
        assert result.result is None
        assert result.next_action == "retry"

    @pytest.mark.asyncio
    async def test_with_timeout_returns_async_operation(self):
        """Result is AsyncOperation instance."""

        async def task():
            return "test"

        result = await with_timeout(task(), timeout_ms=1000)

        assert isinstance(result, AsyncOperation)
        assert hasattr(result, "status")
        assert hasattr(result, "progress_pct")
        assert hasattr(result, "result")
        assert hasattr(result, "elapsed_time_ms")
        assert hasattr(result, "budget_ms")
        assert hasattr(result, "next_action")

    @pytest.mark.asyncio
    async def test_with_timeout_custom_backoff_params(self):
        """Custom backoff parameters accepted."""

        async def task():
            return "done"

        result = await with_timeout(
            task(),
            timeout_ms=1000,
            initial_backoff_ms=50,
            multiplier=3.0,
            max_backoff_ms=10000,
        )

        assert result.status == AsyncStatus.COMPLETE


class TestRetryStrategy:
    """Test RetryStrategy class."""

    def test_retry_strategy_initialization(self):
        """RetryStrategy initializes with defaults."""
        strategy = RetryStrategy()
        assert strategy.max_attempts == 3
        assert strategy.initial_backoff_ms == 100
        assert strategy.multiplier == 2.0
        assert strategy.max_backoff_ms == 30000
        assert strategy.attempts == 0

    def test_retry_strategy_custom_params(self):
        """RetryStrategy accepts custom parameters."""
        strategy = RetryStrategy(
            max_attempts=5,
            initial_backoff_ms=50,
            multiplier=3.0,
            max_backoff_ms=10000,
        )
        assert strategy.max_attempts == 5
        assert strategy.initial_backoff_ms == 50
        assert strategy.multiplier == 3.0
        assert strategy.max_backoff_ms == 10000

    def test_retry_strategy_get_backoff_ms(self):
        """get_backoff_ms() returns correct backoff times."""
        strategy = RetryStrategy()

        backoff1 = strategy.get_backoff_ms()
        assert backoff1 == 100
        assert strategy.attempts == 1

        backoff2 = strategy.get_backoff_ms()
        assert backoff2 == 200
        assert strategy.attempts == 2

        backoff3 = strategy.get_backoff_ms()
        assert backoff3 == 400
        assert strategy.attempts == 3

    def test_retry_strategy_max_attempts_exceeded(self):
        """get_backoff_ms() raises error after max attempts."""
        strategy = RetryStrategy(max_attempts=2)

        strategy.get_backoff_ms()  # 1st
        strategy.get_backoff_ms()  # 2nd

        with pytest.raises(RuntimeError):
            strategy.get_backoff_ms()  # 3rd - exceeds max

    @pytest.mark.asyncio
    async def test_retry_with_backoff_succeeds_immediately(self):
        """retry_with_backoff() succeeds on first attempt."""

        async def task():
            return "success"

        strategy = RetryStrategy()
        success, result, error = await strategy.retry_with_backoff(task)

        assert success is True
        assert result == "success"
        assert error is None
        assert strategy.attempts == 1

    @pytest.mark.asyncio
    async def test_retry_with_backoff_retries_on_failure(self):
        """retry_with_backoff() retries on exception."""
        attempt_count = 0

        async def failing_task():
            nonlocal attempt_count
            attempt_count += 1
            if attempt_count < 3:
                raise ValueError("Try again")
            return "success"

        strategy = RetryStrategy()
        success, result, error = await strategy.retry_with_backoff(failing_task)

        assert success is True
        assert result == "success"
        assert error is None
        assert attempt_count == 3

    @pytest.mark.asyncio
    async def test_retry_with_backoff_exhausts_attempts(self):
        """retry_with_backoff() returns error after max attempts."""

        async def always_failing():
            raise ValueError("Always fails")

        strategy = RetryStrategy(max_attempts=2)
        success, result, error = await strategy.retry_with_backoff(always_failing)

        assert success is False
        assert result is None
        assert "Always fails" in error
        assert strategy.attempts == 2

    @pytest.mark.asyncio
    async def test_retry_with_backoff_respects_backoff_timing(self):
        """retry_with_backoff() applies backoff between attempts."""
        import time

        attempt_times = []

        async def track_attempts():
            attempt_times.append(time.time())
            if len(attempt_times) < 3:
                raise ValueError("Retry")
            return "done"

        strategy = RetryStrategy(max_attempts=3, initial_backoff_ms=50)
        start = time.time()
        success, result, error = await strategy.retry_with_backoff(track_attempts)
        elapsed = time.time() - start

        assert success is True
        # Should have backoff between attempts: 50ms + 100ms = 150ms minimum
        assert elapsed >= 0.1  # At least 100ms (some margin for timing variance)

    @pytest.mark.asyncio
    async def test_retry_with_backoff_tracks_last_error(self):
        """retry_with_backoff() tracks last error."""

        async def failing():
            raise ValueError("Final error")

        strategy = RetryStrategy(max_attempts=2)
        success, result, error = await strategy.retry_with_backoff(failing)

        assert success is False
        assert strategy.last_error == "Final error"


class TestAsyncOperationModel:
    """Test AsyncOperation model."""

    def test_async_operation_creation(self):
        """AsyncOperation model creates correctly."""
        from datetime import datetime
        import uuid

        op_id = str(uuid.uuid4())
        start = datetime.now()
        op = AsyncOperation(
            operation_id=op_id,
            status=AsyncStatus.COMPLETE,
            start_time=start,
            progress_pct=100.0,
            result={"data": "test"},
            elapsed_time_ms=1000,
            budget_ms=5000,
            next_action=None,
        )

        assert op.operation_id == op_id
        assert op.status == AsyncStatus.COMPLETE
        assert op.progress_pct == 100.0
        assert op.result == {"data": "test"}
        assert op.elapsed_time_ms == 1000
        assert op.budget_ms == 5000
        assert op.next_action is None

    def test_async_operation_partial(self):
        """AsyncOperation can represent partial completion."""
        from datetime import datetime
        import uuid

        op = AsyncOperation(
            operation_id=str(uuid.uuid4()),
            status=AsyncStatus.PARTIAL,
            start_time=datetime.now(),
            progress_pct=50.0,
            result=None,
            elapsed_time_ms=2500,
            budget_ms=5000,
            next_action="retry",
        )

        assert op.status == AsyncStatus.PARTIAL
        assert op.progress_pct == 50.0
        assert op.result is None
        assert op.next_action == "retry"

    def test_async_operation_failed(self):
        """AsyncOperation can represent failed state."""
        from datetime import datetime
        import uuid

        op = AsyncOperation(
            operation_id=str(uuid.uuid4()),
            status=AsyncStatus.ERROR,
            start_time=datetime.now(),
            progress_pct=0.0,
            result=None,
            elapsed_time_ms=500,
            budget_ms=5000,
            next_action="escalate",
        )

        assert op.status == AsyncStatus.ERROR
        assert op.next_action == "escalate"

    def test_async_operation_serialization(self):
        """AsyncOperation supports to_dict()."""
        from datetime import datetime
        import uuid

        op = AsyncOperation(
            operation_id=str(uuid.uuid4()),
            status=AsyncStatus.COMPLETE,
            start_time=datetime.now(),
            progress_pct=100.0,
            result={"output": "done"},
            elapsed_time_ms=1000,
            budget_ms=5000,
            next_action=None,
        )

        op_dict = op.model_dump()

        assert op_dict["status"] == AsyncStatus.COMPLETE
        assert op_dict["progress_pct"] == 100.0
        assert op_dict["result"] == {"output": "done"}
        assert op_dict["elapsed_time_ms"] == 1000
        assert op_dict["budget_ms"] == 5000
