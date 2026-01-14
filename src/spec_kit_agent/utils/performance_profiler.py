"""Performance profiling and optimization utilities for error handling.

Provides performance monitoring, caching, and optimization for error recovery system.
Tracks metrics on remediation formatting, strategy lookups, and partial result operations.

Core Components:
- PerformanceMetrics: Tracks operation performance
- CachedRecoveryManager: Cached version of ErrorRecoveryManager
- OperationTimer: Context manager for timing operations
- PerformanceAnalyzer: Analyzes performance data
"""

import time
from dataclasses import dataclass, field
from functools import wraps, lru_cache
from typing import Any, Callable, Dict, List, Optional, TypeVar
from collections import defaultdict

from spec_kit_agent.utils.error_recovery import (
    ErrorRecoveryManager,
    ErrorRecoveryStrategy,
    RemediationSuggestion,
    get_error_recovery_manager,
)

T = TypeVar("T")


@dataclass
class OperationMetrics:
    """Metrics for a single operation."""

    operation_name: str
    call_count: int = 0
    total_time_ms: float = 0.0
    min_time_ms: float = float("inf")
    max_time_ms: float = 0.0
    cache_hits: int = 0
    cache_misses: int = 0

    @property
    def avg_time_ms(self) -> float:
        """Calculate average time in milliseconds."""
        return self.total_time_ms / self.call_count if self.call_count > 0 else 0.0

    @property
    def cache_hit_rate(self) -> float:
        """Calculate cache hit rate (0-1)."""
        total = self.cache_hits + self.cache_misses
        return self.cache_hits / total if total > 0 else 0.0

    def summary(self) -> str:
        """Return human-readable summary."""
        return (
            f"{self.operation_name}: "
            f"{self.call_count} calls, "
            f"avg={self.avg_time_ms:.3f}ms, "
            f"min={self.min_time_ms:.3f}ms, "
            f"max={self.max_time_ms:.3f}ms, "
            f"cache_hits={self.cache_hits} ({self.cache_hit_rate*100:.1f}%)"
        )


@dataclass
class PerformanceMetrics:
    """Aggregated performance metrics."""

    operations: Dict[str, OperationMetrics] = field(default_factory=dict)
    start_time: Optional[float] = None
    end_time: Optional[float] = None

    @property
    def total_time_ms(self) -> float:
        """Calculate total elapsed time in milliseconds."""
        if self.start_time is None or self.end_time is None:
            return 0.0
        return (self.end_time - self.start_time) * 1000

    @property
    def total_calls(self) -> int:
        """Get total number of operations."""
        return sum(m.call_count for m in self.operations.values())

    def record_operation(
        self,
        operation_name: str,
        duration_ms: float,
        cache_hit: bool = False,
    ) -> None:
        """Record an operation execution."""
        if operation_name not in self.operations:
            self.operations[operation_name] = OperationMetrics(operation_name)

        metrics = self.operations[operation_name]
        metrics.call_count += 1
        metrics.total_time_ms += duration_ms
        metrics.min_time_ms = min(metrics.min_time_ms, duration_ms)
        metrics.max_time_ms = max(metrics.max_time_ms, duration_ms)

        if cache_hit:
            metrics.cache_hits += 1
        else:
            metrics.cache_misses += 1

    def get_operation_metrics(self, operation_name: str) -> Optional[OperationMetrics]:
        """Get metrics for a specific operation."""
        return self.operations.get(operation_name)

    def summary(self) -> str:
        """Return human-readable summary of all metrics."""
        lines = [
            f"Performance Metrics Summary",
            f"─" * 60,
            f"Total Time: {self.total_time_ms:.3f}ms",
            f"Total Operations: {self.total_calls}",
            "",
        ]

        for op_name in sorted(self.operations.keys()):
            metrics = self.operations[op_name]
            lines.append(f"  {metrics.summary()}")

        return "\n".join(lines)


class OperationTimer:
    """Context manager for timing operations."""

    def __init__(self, operation_name: str, metrics: PerformanceMetrics):
        """Initialize timer.

        Args:
            operation_name: Name of operation being timed
            metrics: PerformanceMetrics to record to
        """
        self.operation_name = operation_name
        self.metrics = metrics
        self.start_time = None
        self.end_time = None
        self.cache_hit = False

    def __enter__(self) -> "OperationTimer":
        """Start timing."""
        self.start_time = time.perf_counter()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Stop timing and record."""
        self.end_time = time.perf_counter()
        duration_ms = (self.end_time - self.start_time) * 1000
        self.metrics.record_operation(self.operation_name, duration_ms, cache_hit=self.cache_hit)

    def mark_cache_hit(self) -> None:
        """Mark this operation as a cache hit."""
        self.cache_hit = True


class CachedRecoveryManager(ErrorRecoveryManager):
    """Performance-optimized ErrorRecoveryManager with caching.

    Caches remediation steps and formatted output to reduce computation.
    """

    def __init__(self):
        """Initialize with parent class and cache."""
        super().__init__()
        self._remediation_cache: Dict[str, List[RemediationSuggestion]] = {}
        self._formatted_cache: Dict[str, str] = {}
        self.metrics = PerformanceMetrics()
        self.metrics.start_time = time.perf_counter()

    def get_remediation_steps(self, error_code: str) -> List[RemediationSuggestion]:
        """Get remediation steps with caching.

        Args:
            error_code: Error code to get steps for

        Returns:
            List of remediation suggestions from cache or computed
        """
        with OperationTimer("get_remediation_steps", self.metrics) as timer:
            if error_code in self._remediation_cache:
                timer.mark_cache_hit()
                return self._remediation_cache[error_code]

            steps = super().get_remediation_steps(error_code)
            self._remediation_cache[error_code] = steps
            return steps

    def format_remediation(self, error_code: str) -> str:
        """Format remediation with caching.

        Args:
            error_code: Error code to format remediation for

        Returns:
            Formatted remediation string from cache or computed
        """
        with OperationTimer("format_remediation", self.metrics) as timer:
            if error_code in self._formatted_cache:
                timer.mark_cache_hit()
                return self._formatted_cache[error_code]

            formatted = super().format_remediation(error_code)
            self._formatted_cache[error_code] = formatted
            return formatted

    def get_strategy(self, error_code: str) -> Optional[ErrorRecoveryStrategy]:
        """Get strategy with timing.

        Args:
            error_code: Error code to retrieve strategy for

        Returns:
            ErrorRecoveryStrategy or None if not found
        """
        with OperationTimer("get_strategy", self.metrics):
            return super().get_strategy(error_code)

    def clear_cache(self) -> None:
        """Clear all caches."""
        self._remediation_cache.clear()
        self._formatted_cache.clear()

    def get_metrics(self) -> PerformanceMetrics:
        """Get performance metrics.

        Returns:
            PerformanceMetrics with all recorded operations
        """
        self.metrics.end_time = time.perf_counter()
        return self.metrics

    def cache_stats(self) -> Dict[str, Any]:
        """Get cache statistics.

        Returns:
            Dictionary with cache size and hit rates
        """
        return {
            "remediation_cache_size": len(self._remediation_cache),
            "formatted_cache_size": len(self._formatted_cache),
            "total_cache_size": len(self._remediation_cache) + len(self._formatted_cache),
        }


class PerformanceAnalyzer:
    """Analyzes performance data and identifies optimization opportunities."""

    def __init__(self, metrics: PerformanceMetrics):
        """Initialize analyzer with metrics.

        Args:
            metrics: PerformanceMetrics to analyze
        """
        self.metrics = metrics

    def identify_bottlenecks(self, threshold_ms: float = 10.0) -> List[str]:
        """Identify operations exceeding performance threshold.

        Args:
            threshold_ms: Time threshold in milliseconds

        Returns:
            List of bottleneck operations
        """
        bottlenecks = []
        for op_name, op_metrics in self.metrics.operations.items():
            if op_metrics.avg_time_ms > threshold_ms:
                bottlenecks.append(f"{op_name} ({op_metrics.avg_time_ms:.3f}ms)")
        return bottlenecks

    def identify_high_variance(self, threshold: float = 0.5) -> List[str]:
        """Identify operations with high variance (inconsistent timing).

        Args:
            threshold: Variance ratio threshold (max/min)

        Returns:
            List of high-variance operations
        """
        high_variance = []
        for op_name, op_metrics in self.metrics.operations.items():
            if op_metrics.min_time_ms > 0:
                variance = op_metrics.max_time_ms / op_metrics.min_time_ms
                if variance > threshold:
                    high_variance.append(f"{op_name} (variance={variance:.2f}x)")
        return high_variance

    def cache_effectiveness(self) -> Dict[str, float]:
        """Analyze cache hit effectiveness.

        Returns:
            Dictionary with cache effectiveness metrics
        """
        effectiveness = {}
        for op_name, op_metrics in self.metrics.operations.items():
            if op_metrics.cache_hits + op_metrics.cache_misses > 0:
                effectiveness[op_name] = op_metrics.cache_hit_rate
        return effectiveness

    def optimization_report(self) -> str:
        """Generate optimization recommendation report.

        Returns:
            Formatted report with recommendations
        """
        lines = [
            "Performance Optimization Report",
            "=" * 60,
            "",
            "Bottlenecks (>10ms average):",
        ]

        bottlenecks = self.identify_bottlenecks()
        if bottlenecks:
            for bn in bottlenecks:
                lines.append(f"  - {bn}")
        else:
            lines.append("  None detected")

        lines.append("")
        lines.append("High Variance Operations (max/min > 0.5x):")

        high_var = self.identify_high_variance()
        if high_var:
            for hv in high_var:
                lines.append(f"  - {hv}")
        else:
            lines.append("  None detected")

        lines.append("")
        lines.append("Cache Effectiveness:")

        cache_eff = self.cache_effectiveness()
        if cache_eff:
            for op_name, hit_rate in cache_eff.items():
                lines.append(f"  - {op_name}: {hit_rate*100:.1f}% hit rate")
        else:
            lines.append("  No cache operations detected")

        lines.append("")
        lines.append("Recommendations:")
        if bottlenecks:
            lines.append("  - Profile bottleneck operations further")
            lines.append("  - Consider lazy evaluation for expensive operations")
        if high_var:
            lines.append("  - Investigate variance sources (caching, GC)")
        if not cache_eff or all(r < 0.8 for r in cache_eff.values()):
            lines.append("  - Implement caching for frequently-used operations")

        return "\n".join(lines)


def timed_operation(operation_name: str) -> Callable:
    """Decorator for timing function calls.

    Args:
        operation_name: Name of operation to record

    Returns:
        Decorator function
    """

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        manager = get_error_recovery_manager()
        if not isinstance(manager, CachedRecoveryManager):
            return func

        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> T:
            with OperationTimer(operation_name, manager.metrics):
                return func(*args, **kwargs)

        return wrapper

    return decorator


def get_cached_recovery_manager() -> CachedRecoveryManager:
    """Get or create cached recovery manager singleton.

    Returns:
        Cached ErrorRecoveryManager instance
    """
    global _cached_manager
    if _cached_manager is None:
        _cached_manager = CachedRecoveryManager()
    return _cached_manager


# Global cached manager instance
_cached_manager: Optional[CachedRecoveryManager] = None
