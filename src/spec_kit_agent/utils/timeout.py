"""Timeout and async operation utility functions.

This module provides reusable patterns for:
- Timeout enforcement with partial result support
- Exponential backoff calculation for retries
- Escalation pattern for unmet timeouts
- Async operation result tracking
"""

import asyncio
import time
import uuid
from datetime import datetime
from typing import Any, Optional, Coroutine, Dict

from spec_kit_agent.models import AsyncOperation, AsyncStatus
from spec_kit_agent.utils import get_logger


logger = get_logger(__name__)


def calculate_backoff_ms(
    attempt: int,
    initial_ms: int = 100,
    multiplier: float = 2.0,
    max_ms: int = 30000,
) -> int:
    """Calculate exponential backoff time for retry.

    Args:
        attempt: Retry attempt number (1-based)
        initial_ms: Initial backoff time in milliseconds (default 100)
        multiplier: Backoff multiplier per attempt (default 2.0)
        max_ms: Maximum backoff cap in milliseconds (default 30000 = 30s)

    Returns:
        Backoff time in milliseconds, capped at max_ms

    Example:
        >>> calculate_backoff_ms(1)  # First retry
        100
        >>> calculate_backoff_ms(2)  # Second retry
        200
        >>> calculate_backoff_ms(3)  # Third retry
        400
    """
    if attempt < 1:
        raise ValueError("Attempt must be >= 1")

    # Calculate exponential backoff: initial_ms * (multiplier ^ (attempt - 1))
    backoff_ms = int(initial_ms * (multiplier ** (attempt - 1)))

    # Cap at maximum
    return min(backoff_ms, max_ms)


async def with_timeout(
    coro: Coroutine[Any, Any, Any],
    timeout_ms: int,
    initial_backoff_ms: int = 100,
    multiplier: float = 2.0,
    max_backoff_ms: int = 30000,
) -> AsyncOperation:
    """Execute coroutine with timeout support.

    Returns AsyncOperationResult with status, progress, and partial results on timeout.

    Args:
        coro: Async coroutine to execute
        timeout_ms: Timeout in milliseconds
        initial_backoff_ms: Initial backoff for retries
        multiplier: Backoff multiplier
        max_backoff_ms: Maximum backoff cap

    Returns:
        AsyncOperation with status, result, elapsed_ms, budget_ms, next_action

    Example:
        >>> async def slow_task():
        ...     await asyncio.sleep(10)
        ...     return "done"
        >>> result = await with_timeout(slow_task(), 1000)
        >>> result.status  # AsyncStatus.PARTIAL if timeout
        >>> result.elapsed_time_ms  # Approx 1000
    """
    operation_id = str(uuid.uuid4())
    start_time = datetime.now()
    start_ms = time.time() * 1000
    budget_ms = timeout_ms

    try:
        # Execute coroutine with timeout
        result = await asyncio.wait_for(coro, timeout=timeout_ms / 1000.0)
        elapsed_ms = int(time.time() * 1000 - start_ms)

        operation = AsyncOperation(
            operation_id=operation_id,
            status=AsyncStatus.COMPLETE,
            start_time=start_time,
            elapsed_time_ms=elapsed_ms,
            budget_ms=budget_ms,
            progress_pct=100.0,
            result={"output": result},
            next_action=None,
        )

        logger.info(
            "Async operation completed",
            context={
                "operation_id": operation_id,
                "elapsed_ms": elapsed_ms,
                "budget_ms": budget_ms,
            },
        )

        return operation

    except asyncio.TimeoutError:
        elapsed_ms = int(time.time() * 1000 - start_ms)

        # Return partial result with escalation details
        operation = AsyncOperation(
            operation_id=operation_id,
            status=AsyncStatus.PARTIAL,
            start_time=start_time,
            elapsed_time_ms=elapsed_ms,
            budget_ms=budget_ms,
            progress_pct=0.0,
            result=None,
            next_action="escalate",
        )

        logger.warning(
            "Async operation timeout",
            context={
                "operation_id": operation_id,
                "elapsed_ms": elapsed_ms,
                "budget_ms": budget_ms,
                "next_action": "escalate",
            },
        )

        return operation

    except Exception as exc:
        elapsed_ms = int(time.time() * 1000 - start_ms)

        operation = AsyncOperation(
            operation_id=operation_id,
            status=AsyncStatus.ERROR,
            start_time=start_time,
            elapsed_time_ms=elapsed_ms,
            budget_ms=budget_ms,
            progress_pct=0.0,
            result=None,
            next_action="retry",
        )

        logger.error(
            "Async operation failed",
            context={
                "operation_id": operation_id,
                "error": str(exc),
                "elapsed_ms": elapsed_ms,
                "budget_ms": budget_ms,
            },
        )

        return operation


class RetryStrategy:
    """Exponential backoff retry strategy."""

    def __init__(
        self,
        max_attempts: int = 3,
        initial_backoff_ms: int = 100,
        multiplier: float = 2.0,
        max_backoff_ms: int = 30000,
    ):
        """Initialize retry strategy.

        Args:
            max_attempts: Maximum retry attempts (default 3)
            initial_backoff_ms: Initial backoff in milliseconds
            multiplier: Backoff multiplier per attempt
            max_backoff_ms: Maximum backoff cap
        """
        self.max_attempts = max_attempts
        self.initial_backoff_ms = initial_backoff_ms
        self.multiplier = multiplier
        self.max_backoff_ms = max_backoff_ms
        self.attempts = 0
        self.last_error = None

    def get_backoff_ms(self) -> int:
        """Get backoff time for next retry.

        Returns:
            Backoff time in milliseconds
        """
        if self.attempts >= self.max_attempts:
            raise RuntimeError(
                f"Max attempts ({self.max_attempts}) reached. " f"Last error: {self.last_error}"
            )

        self.attempts += 1
        return calculate_backoff_ms(
            self.attempts,
            self.initial_backoff_ms,
            self.multiplier,
            self.max_backoff_ms,
        )

    async def retry_with_backoff(
        self, coro_func, *args, **kwargs
    ) -> tuple[bool, Any, Optional[str]]:
        """Retry a coroutine with exponential backoff.

        Args:
            coro_func: Async function to retry
            *args: Function arguments
            **kwargs: Function keyword arguments

        Returns:
            Tuple of (success, result_or_error, error_message)
        """
        last_error = None

        for attempt in range(1, self.max_attempts + 1):
            self.attempts = attempt  # Track current attempt
            try:
                result = await coro_func(*args, **kwargs)
                logger.info(f"Retry succeeded on attempt {attempt}")
                return True, result, None

            except Exception as exc:
                last_error = str(exc)
                self.last_error = last_error

                if attempt < self.max_attempts:
                    backoff_ms = calculate_backoff_ms(
                        attempt,
                        self.initial_backoff_ms,
                        self.multiplier,
                        self.max_backoff_ms,
                    )

                    logger.warning(
                        f"Retry attempt {attempt} failed, backoff {backoff_ms}ms",
                        context={
                            "attempt": attempt,
                            "error": last_error,
                            "backoff_ms": backoff_ms,
                        },
                    )

                    await asyncio.sleep(backoff_ms / 1000.0)

        logger.error(
            f"All {self.max_attempts} retry attempts failed",
            context={"last_error": last_error},
        )

        return False, None, last_error
