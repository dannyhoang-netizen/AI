"""Performance benchmarking tests for Phase 5.2.

Tests performance characteristics of error handling system:
- Operation timing (strategy lookup, remediation formatting)
- Cache effectiveness
- Memory usage
- Throughput under load
- Bottleneck identification
"""

import pytest
import time
from spec_kit_agent.utils.error_recovery import (
    ErrorRecoveryManager,
    PartialResult,
    RemediationSuggestion,
)
from spec_kit_agent.utils.performance_profiler import (
    CachedRecoveryManager,
    OperationTimer,
    PerformanceMetrics,
    PerformanceAnalyzer,
    get_cached_recovery_manager,
)


class TestOperationTiming:
    """Test operation timing and metrics recording."""

    def test_operation_timer_basic(self):
        """Test basic operation timing."""
        metrics = PerformanceMetrics()
        with OperationTimer("test_op", metrics) as timer:
            time.sleep(0.001)

        assert "test_op" in metrics.operations
        assert metrics.operations["test_op"].call_count == 1
        assert metrics.operations["test_op"].total_time_ms >= 1.0

    def test_operation_timer_multiple_calls(self):
        """Test timing multiple calls to same operation."""
        metrics = PerformanceMetrics()

        for _ in range(5):
            with OperationTimer("op", metrics):
                time.sleep(0.001)

        assert metrics.operations["op"].call_count == 5
        assert metrics.total_calls == 5

    def test_operation_timer_cache_hit_tracking(self):
        """Test cache hit/miss tracking."""
        metrics = PerformanceMetrics()

        with OperationTimer("op", metrics) as timer:
            timer.mark_cache_hit()

        assert metrics.operations["op"].cache_hits == 1
        assert metrics.operations["op"].cache_misses == 0
        assert metrics.operations["op"].cache_hit_rate == 1.0

    def test_operation_metrics_summary(self):
        """Test metrics summary generation."""
        metrics = PerformanceMetrics()

        with OperationTimer("test_op", metrics):
            time.sleep(0.001)

        op_metrics = metrics.operations["test_op"]
        summary = op_metrics.summary()
        assert "test_op" in summary
        assert "calls" in summary
        assert "avg=" in summary


class TestCachedRecoveryManager:
    """Test cached recovery manager performance."""

    def test_cached_manager_creation(self):
        """Test creating cached manager."""
        manager = CachedRecoveryManager()
        assert manager is not None
        assert manager.cache_stats()["remediation_cache_size"] == 0

    def test_get_strategy_timing(self):
        """Test strategy lookup timing."""
        manager = CachedRecoveryManager()
        strategy = manager.get_strategy("VALIDATION_ERROR")

        assert strategy is not None
        assert "get_strategy" in manager.metrics.operations
        assert manager.metrics.operations["get_strategy"].call_count > 0

    def test_get_remediation_steps_cache_miss(self):
        """Test remediation steps cache miss."""
        manager = CachedRecoveryManager()
        steps = manager.get_remediation_steps("VALIDATION_ERROR")

        assert len(steps) > 0
        metrics = manager.metrics.operations["get_remediation_steps"]
        assert metrics.cache_misses == 1
        assert metrics.cache_hits == 0

    def test_get_remediation_steps_cache_hit(self):
        """Test remediation steps cache hit."""
        manager = CachedRecoveryManager()

        # First call - cache miss
        steps1 = manager.get_remediation_steps("VALIDATION_ERROR")
        # Second call - cache hit
        steps2 = manager.get_remediation_steps("VALIDATION_ERROR")

        assert steps1 == steps2
        metrics = manager.metrics.operations["get_remediation_steps"]
        assert metrics.cache_hits == 1
        assert metrics.cache_misses == 1

    def test_format_remediation_caching(self):
        """Test remediation formatting cache."""
        manager = CachedRecoveryManager()

        # Multiple calls
        for _ in range(3):
            manager.format_remediation("VALIDATION_ERROR")

        metrics = manager.metrics.operations["format_remediation"]
        assert metrics.call_count == 3
        assert metrics.cache_hits >= 2

    def test_cache_stats(self):
        """Test cache statistics."""
        manager = CachedRecoveryManager()

        # Pre-populate cache
        manager.get_remediation_steps("VALIDATION_ERROR")
        manager.format_remediation("FILE_OPERATION_ERROR")

        stats = manager.cache_stats()
        assert stats["remediation_cache_size"] >= 1
        assert stats["formatted_cache_size"] >= 1
        assert stats["total_cache_size"] >= 2

    def test_clear_cache(self):
        """Test cache clearing."""
        manager = CachedRecoveryManager()
        manager.get_remediation_steps("VALIDATION_ERROR")

        stats_before = manager.cache_stats()
        manager.clear_cache()
        stats_after = manager.cache_stats()

        assert stats_before["total_cache_size"] > 0
        assert stats_after["total_cache_size"] == 0

    def test_get_metrics(self):
        """Test metrics retrieval."""
        manager = CachedRecoveryManager()
        manager.get_strategy("VALIDATION_ERROR")

        metrics = manager.get_metrics()
        assert metrics.total_calls > 0
        assert metrics.end_time is not None


class TestPerformanceAnalyzer:
    """Test performance analysis and reporting."""

    def test_bottleneck_detection(self):
        """Test identifying bottleneck operations."""
        metrics = PerformanceMetrics()

        # Record slow operation
        with OperationTimer("slow_op", metrics):
            time.sleep(0.015)

        # Record fast operation
        with OperationTimer("fast_op", metrics):
            time.sleep(0.001)

        analyzer = PerformanceAnalyzer(metrics)
        bottlenecks = analyzer.identify_bottlenecks(threshold_ms=10.0)

        assert "slow_op" in str(bottlenecks)

    def test_high_variance_detection(self):
        """Test identifying high-variance operations."""
        metrics = PerformanceMetrics()

        # Variable timing operation
        for duration in [0.001, 0.001, 0.020]:
            with OperationTimer("variable_op", metrics):
                time.sleep(duration)

        analyzer = PerformanceAnalyzer(metrics)
        high_variance = analyzer.identify_high_variance(threshold=1.5)

        # Should detect high variance (max/min ratio)
        assert len(high_variance) > 0

    def test_cache_effectiveness_analysis(self):
        """Test cache effectiveness analysis."""
        metrics = PerformanceMetrics()

        with OperationTimer("op1", metrics) as timer:
            timer.mark_cache_hit()

        with OperationTimer("op1", metrics) as timer:
            timer.mark_cache_hit()

        with OperationTimer("op2", metrics) as timer:
            pass  # Cache miss

        analyzer = PerformanceAnalyzer(metrics)
        effectiveness = analyzer.cache_effectiveness()

        assert "op1" in effectiveness
        assert effectiveness["op1"] == 1.0

    def test_optimization_report(self):
        """Test optimization report generation."""
        metrics = PerformanceMetrics()

        with OperationTimer("op", metrics):
            pass

        analyzer = PerformanceAnalyzer(metrics)
        report = analyzer.optimization_report()

        assert "Performance Optimization Report" in report
        assert "Bottlenecks" in report
        assert "Recommendations" in report


class TestPartialResultPerformance:
    """Test PartialResult performance characteristics."""

    def test_partial_result_creation_time(self):
        """Test PartialResult creation timing."""
        metrics = PerformanceMetrics()

        with OperationTimer("create_partial_result", metrics):
            result = PartialResult(success=False, completed_count=10)

        # Should be very fast (< 1ms)
        assert metrics.operations["create_partial_result"].avg_time_ms < 1.0

    def test_partial_result_error_accumulation(self):
        """Test adding many errors to PartialResult."""
        metrics = PerformanceMetrics()
        result = PartialResult(success=False)

        with OperationTimer("add_errors", metrics):
            for i in range(100):
                result.add_error(f"ERROR_{i}", f"Error message {i}")

        assert result.failed_count == 100
        # Should be fast even with 100 errors
        assert metrics.operations["add_errors"].avg_time_ms < 10.0

    def test_partial_result_summary_generation(self):
        """Test summary generation performance."""
        metrics = PerformanceMetrics()
        result = PartialResult(success=True, completed_count=50)
        result.failed_count = 10
        result.add_error("ERROR", "Test error")

        with OperationTimer("summary", metrics):
            summary = result.summary()

        assert "Partial success" in summary
        # Summary generation should be fast
        assert metrics.operations["summary"].avg_time_ms < 5.0


class TestBatchOperations:
    """Test performance with batch operations."""

    def test_batch_strategy_lookup(self):
        """Test looking up many strategies."""
        manager = CachedRecoveryManager()
        error_codes = [
            "VALIDATION_ERROR",
            "FILE_OPERATION_ERROR",
            "GIT_OPERATION_ERROR",
            "APPROVAL_TIMEOUT",
        ]

        with OperationTimer("batch_lookup", manager.metrics):
            for code in error_codes:
                manager.get_strategy(code)

        metrics = manager.metrics.operations["batch_lookup"]
        # First pass should complete in reasonable time
        assert metrics.avg_time_ms < 50.0

    def test_batch_remediation_formatting(self):
        """Test formatting many remediations."""
        manager = CachedRecoveryManager()
        error_codes = [
            "VALIDATION_ERROR",
            "FILE_OPERATION_ERROR",
            "GIT_OPERATION_ERROR",
            "APPROVAL_TIMEOUT",
        ] * 10

        with OperationTimer("batch_format", manager.metrics):
            for code in error_codes:
                manager.format_remediation(code)

        metrics = manager.metrics.operations["batch_format"]
        # With caching, should be fast
        assert metrics.avg_time_ms < 1.0

    def test_batch_partial_results(self):
        """Test creating many partial results."""
        metrics = PerformanceMetrics()

        with OperationTimer("batch_create", metrics):
            results = [PartialResult(success=i % 2 == 0, completed_count=i) for i in range(100)]

        assert len(results) == 100
        # Should create 100 results quickly
        assert metrics.operations["batch_create"].avg_time_ms < 10.0


class TestCacheWarmup:
    """Test cache warmup scenarios."""

    def test_cache_warmup_all_error_types(self):
        """Test warming up cache with all error types."""
        manager = CachedRecoveryManager()
        error_codes = [
            "VALIDATION_ERROR",
            "CIRCULAR_DEPENDENCY",
            "APPROVAL_TIMEOUT",
            "ROLLBACK_ERROR",
            "FILE_OPERATION_ERROR",
            "GIT_OPERATION_ERROR",
            "CHECKPOINT_ERROR",
            "CONFIGURATION_ERROR",
        ]

        with OperationTimer("warmup", manager.metrics):
            for code in error_codes:
                manager.get_remediation_steps(code)
                manager.format_remediation(code)

        # After warmup, subsequent calls should hit cache
        with OperationTimer("after_warmup", manager.metrics):
            for code in error_codes:
                manager.get_remediation_steps(code)

        metrics_warmup = manager.metrics.operations.get("warmup")
        metrics_after = manager.metrics.operations.get("after_warmup")

        # Second batch should be faster (cached)
        if metrics_after and metrics_warmup:
            assert metrics_after.avg_time_ms < metrics_warmup.avg_time_ms

    def test_cache_hit_rate_improvement(self):
        """Test cache hit rate improvement over time."""
        manager = CachedRecoveryManager()

        # First pass - all misses
        manager.get_remediation_steps("VALIDATION_ERROR")
        metrics_1 = manager.metrics.operations["get_remediation_steps"]
        hit_rate_1 = metrics_1.cache_hit_rate

        # Subsequent passes - increasing hits
        for _ in range(10):
            manager.get_remediation_steps("VALIDATION_ERROR")

        metrics_10 = manager.metrics.operations["get_remediation_steps"]
        hit_rate_10 = metrics_10.cache_hit_rate

        # Hit rate should improve
        assert hit_rate_10 > hit_rate_1


class TestPerformanceRegression:
    """Test for performance regressions."""

    def test_strategy_lookup_performance_baseline(self):
        """Test that strategy lookup meets performance baseline."""
        manager = ErrorRecoveryManager()

        start = time.perf_counter()
        for _ in range(100):
            manager.get_strategy("VALIDATION_ERROR")
        elapsed_ms = (time.perf_counter() - start) * 1000

        # 100 lookups should complete in < 100ms
        assert elapsed_ms < 100.0

    def test_remediation_formatting_performance_baseline(self):
        """Test that remediation formatting meets performance baseline."""
        manager = ErrorRecoveryManager()

        start = time.perf_counter()
        for _ in range(50):
            manager.format_remediation("VALIDATION_ERROR")
        elapsed_ms = (time.perf_counter() - start) * 1000

        # 50 format calls should complete in < 100ms
        assert elapsed_ms < 100.0

    def test_partial_result_bulk_operations(self):
        """Test bulk operations on PartialResult don't regress."""
        result = PartialResult(success=False)

        start = time.perf_counter()
        for i in range(1000):
            result.add_error(f"ERROR_{i}", f"Error {i}")
        elapsed_ms = (time.perf_counter() - start) * 1000

        # 1000 error additions should complete in < 50ms
        assert elapsed_ms < 50.0


class TestMetricsSummary:
    """Test metrics summary and reporting."""

    def test_metrics_summary_output(self):
        """Test metrics summary formatting."""
        metrics = PerformanceMetrics()

        with OperationTimer("op1", metrics):
            pass

        with OperationTimer("op2", metrics):
            pass

        summary = metrics.summary()
        assert "Performance Metrics Summary" in summary
        assert "op1" in summary
        assert "op2" in summary
        assert "Total Operations: 2" in summary

    def test_performance_analyzer_report(self):
        """Test complete performance report generation."""
        manager = CachedRecoveryManager()

        # Generate some activity
        for _ in range(10):
            manager.get_strategy("VALIDATION_ERROR")
            manager.format_remediation("FILE_OPERATION_ERROR")

        analyzer = PerformanceAnalyzer(manager.metrics)
        report = analyzer.optimization_report()

        assert "Performance Optimization Report" in report
        assert "Recommendations" in report


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
