"""
Tests for Cycle Detection and Resolution (Runbook 10)

Tests circular dependency scenarios:
- Cycle detection (DFS algorithm)
- Various cycle patterns (simple, nested, complex)
- Resolution options (split, consolidate, remove, ADR)
- Architect approval workflow
- Post-resolution validation
"""

import pytest
from datetime import datetime
from unittest.mock import patch, MagicMock

from src.spec_kit_agent.analysis.cycle_detector import (
    CycleDetector,
    CycleResolutionHandler,
    Cycle,
    ResolutionOption,
    CycleResolution,
    ResolutionType,
    CycleResolutionStatus,
    get_cycle_resolution_handler,
)


# ============================================================================
# FIXTURES
# ============================================================================


@pytest.fixture
def detector():
    """Create fresh CycleDetector for each test."""
    return CycleDetector()


@pytest.fixture
def handler():
    """Create fresh CycleResolutionHandler for each test."""
    return CycleResolutionHandler()


@pytest.fixture
def simple_cycle_dependencies():
    """Simple 2-spec cycle: A → B → A."""
    return {
        "A": ["B"],
        "B": ["A"],
    }


@pytest.fixture
def three_spec_cycle_dependencies():
    """Three-spec cycle: A → B → C → A."""
    return {
        "A": ["B"],
        "B": ["C"],
        "C": ["A"],
    }


@pytest.fixture
def complex_dependencies():
    """Complex graph with cycle and non-cycle specs."""
    return {
        "A": ["B", "D"],
        "B": ["C"],
        "C": ["A"],  # Cycle: A → B → C → A
        "D": ["E"],  # No cycle
        "E": [],
        "F": ["A"],  # Connects to cycle
    }


# ============================================================================
# CYCLE DATACLASS TESTS
# ============================================================================


class TestCycle:
    """Tests for Cycle dataclass."""

    def test_cycle_creation(self):
        """Test Cycle creation."""
        cycle = Cycle(specs=["A", "B", "A"])

        assert cycle.specs == ["A", "B", "A"]
        assert cycle.cycle_id is not None
        assert cycle.detected_at is not None

    def test_cycle_string_representation(self):
        """Test cycle string representation."""
        cycle = Cycle(specs=["A", "B", "C", "A"])

        cycle_str = str(cycle)
        assert "A → B → C → A" in cycle_str

    def test_cycle_ascii_visualization(self):
        """Test ASCII visualization generation."""
        cycle = Cycle(specs=["A", "B", "C"])

        viz = cycle.ascii_visualization()

        assert "A" in viz
        assert "B" in viz
        assert "C" in viz
        assert "→" in viz or "┌" in viz  # ASCII symbols

    def test_cycle_serialization(self):
        """Test cycle to_dict serialization."""
        cycle = Cycle(specs=["A", "B", "A"])

        data = cycle.to_dict()

        assert data["specs"] == ["A", "B", "A"]
        assert "cycle_id" in data
        assert "detected_at" in data
        assert "visualization" in data


# ============================================================================
# CYCLE DETECTION TESTS
# ============================================================================


class TestCycleDetection:
    """Tests for cycle detection algorithm."""

    def test_detect_simple_cycle(self, detector, simple_cycle_dependencies):
        """Test detecting simple 2-spec cycle (A ↔ B)."""
        detector.build_graph(simple_cycle_dependencies)
        cycles = detector.detect_cycles()

        assert len(cycles) > 0
        assert detector.is_cyclic()

        # Check cycle contains both specs
        cycle = cycles[0]
        assert "A" in cycle.specs
        assert "B" in cycle.specs

    def test_detect_three_spec_cycle(self, detector, three_spec_cycle_dependencies):
        """Test detecting 3-spec cycle (A → B → C → A)."""
        detector.build_graph(three_spec_cycle_dependencies)
        cycles = detector.detect_cycles()

        assert len(cycles) > 0
        cycle = cycles[0]

        # Verify cycle contains all 3 specs
        assert len(cycle.specs) >= 3
        assert "A" in cycle.specs
        assert "B" in cycle.specs
        assert "C" in cycle.specs

    def test_detect_no_cycle_acyclic_graph(self, detector):
        """Test acyclic graph (no cycles)."""
        dependencies = {
            "A": ["B"],
            "B": ["C"],
            "C": [],
        }

        detector.build_graph(dependencies)
        cycles = detector.detect_cycles()

        assert len(cycles) == 0
        assert not detector.is_cyclic()

    def test_detect_complex_graph_with_cycle(self, detector, complex_dependencies):
        """Test complex graph with cycle and non-cycle specs."""
        detector.build_graph(complex_dependencies)
        cycles = detector.detect_cycles()

        # Should detect the A → B → C → A cycle
        assert len(cycles) > 0

        cycle = cycles[0]
        assert "A" in cycle.specs
        assert "B" in cycle.specs
        assert "C" in cycle.specs

    def test_detect_self_loop(self, detector):
        """Test self-loop (A → A)."""
        dependencies = {"A": ["A"]}

        detector.build_graph(dependencies)
        cycles = detector.detect_cycles()

        assert len(cycles) > 0

    def test_get_cycles_containing_spec(self, detector, three_spec_cycle_dependencies):
        """Test finding cycles containing specific spec."""
        detector.build_graph(three_spec_cycle_dependencies)
        cycles = detector.detect_cycles()

        cycles_with_b = detector.get_cycles_containing_spec("B")

        assert len(cycles_with_b) > 0
        assert all("B" in c.specs for c in cycles_with_b)

    def test_no_duplicate_cycles(self, detector):
        """Test that duplicate cycles (rotations) not reported."""
        dependencies = {
            "A": ["B"],
            "B": ["C"],
            "C": ["A"],
        }

        detector.build_graph(dependencies)
        cycles = detector.detect_cycles()

        # Should report exactly 1 cycle (not 3 rotations)
        assert len(cycles) == 1


# ============================================================================
# RESOLUTION OPTION TESTS
# ============================================================================


class TestResolutionOptions:
    """Tests for cycle resolution options."""

    def test_create_split_option(self):
        """Test creating SPLIT resolution option."""
        cycle = Cycle(specs=["A", "B", "C"])
        option = ResolutionOption(
            cycle_id=cycle.cycle_id,
            resolution_type=ResolutionType.SPLIT,
            description="Create bridge spec",
            split_spec_name="bridge_spec",
        )

        assert option.resolution_type == ResolutionType.SPLIT
        assert option.split_spec_name == "bridge_spec"

    def test_create_consolidate_option(self):
        """Test creating CONSOLIDATE option."""
        cycle = Cycle(specs=["A", "B", "C"])
        option = ResolutionOption(
            cycle_id=cycle.cycle_id,
            resolution_type=ResolutionType.CONSOLIDATE,
            specs_to_consolidate=["A", "B", "C"],
        )

        assert option.resolution_type == ResolutionType.CONSOLIDATE
        assert len(option.specs_to_consolidate) == 3

    def test_create_remove_reference_option(self):
        """Test creating REMOVE_REFERENCE option."""
        cycle = Cycle(specs=["A", "B", "A"])
        option = ResolutionOption(
            cycle_id=cycle.cycle_id,
            resolution_type=ResolutionType.REMOVE_REFERENCE,
            reference_to_remove=("B", "A"),
        )

        assert option.resolution_type == ResolutionType.REMOVE_REFERENCE
        assert option.reference_to_remove == ("B", "A")

    def test_create_adr_override_option(self):
        """Test creating ADR_OVERRIDE option."""
        cycle = Cycle(specs=["A", "B"])
        option = ResolutionOption(
            cycle_id=cycle.cycle_id,
            resolution_type=ResolutionType.ADR_OVERRIDE,
            adr_rationale="Intentional bidirectional dependency",
        )

        assert option.resolution_type == ResolutionType.ADR_OVERRIDE
        assert "bidirectional" in option.adr_rationale

    def test_option_serialization(self):
        """Test option to_dict serialization."""
        option = ResolutionOption(
            cycle_id="cycle1",
            resolution_type=ResolutionType.SPLIT,
            split_spec_name="bridge",
        )

        data = option.to_dict()

        assert data["resolution_type"] == "split"
        assert data["split_spec_name"] == "bridge"


# ============================================================================
# CYCLE RESOLUTION HANDLER TESTS
# ============================================================================


class TestCycleResolutionHandler:
    """Tests for resolution handler."""

    def test_handler_detects_cycles(self, handler, simple_cycle_dependencies):
        """Test handler detects cycles."""
        cycles = handler.detect_cycles(simple_cycle_dependencies)

        assert len(cycles) > 0

    def test_handler_proposes_resolutions(self, handler):
        """Test handler proposes 4 resolution options."""
        cycle = Cycle(specs=["A", "B", "C"])
        options = handler.propose_resolutions(cycle)

        assert len(options) == 4
        types = {o.resolution_type for o in options}

        assert ResolutionType.SPLIT in types
        assert ResolutionType.CONSOLIDATE in types
        assert ResolutionType.REMOVE_REFERENCE in types
        assert ResolutionType.ADR_OVERRIDE in types

    def test_handler_creates_resolution(self, handler):
        """Test creating resolution tracking object."""
        cycle = Cycle(specs=["A", "B"])
        resolution = handler.create_resolution(cycle)

        assert resolution.resolution_id is not None
        assert resolution.status == CycleResolutionStatus.DETECTED
        assert resolution.cycle == cycle

    def test_handler_approves_resolution(self, handler):
        """Test architect approving resolution."""
        cycle = Cycle(specs=["A", "B"])
        resolution = handler.create_resolution(cycle)

        options = handler.propose_resolutions(cycle)
        split_option = next(o for o in options if o.resolution_type == ResolutionType.SPLIT)

        updated = handler.approve_resolution(
            resolution.resolution_id,
            split_option,
            "architect_alice",
        )

        assert updated.status == CycleResolutionStatus.APPROVED
        assert updated.approved_by == "architect_alice"
        assert updated.selected_option == split_option

    def test_handler_rejects_resolution(self, handler):
        """Test architect rejecting resolution."""
        cycle = Cycle(specs=["A", "B"])
        resolution = handler.create_resolution(cycle)

        updated = handler.reject_resolution(resolution.resolution_id)

        assert updated.status == CycleResolutionStatus.REJECTED

    def test_handler_marks_implemented(self, handler):
        """Test marking resolution as implemented."""
        cycle = Cycle(specs=["A", "B"])
        resolution = handler.create_resolution(cycle)

        updated = handler.mark_implemented(
            resolution.resolution_id,
            "Created bridge_spec, updated dependencies",
        )

        assert updated.status == CycleResolutionStatus.IMPLEMENTED
        assert "bridge_spec" in updated.implementation_details

    def test_handler_marks_verified(self, handler):
        """Test marking resolution as verified."""
        cycle = Cycle(specs=["A", "B"])
        resolution = handler.create_resolution(cycle)

        updated = handler.mark_verified(
            resolution.resolution_id,
            "Validation passed: no cycles detected",
        )

        assert updated.status == CycleResolutionStatus.VERIFIED
        assert "no cycles" in updated.post_resolution_validation

    def test_get_resolution(self, handler):
        """Test retrieving resolution."""
        cycle = Cycle(specs=["A", "B"])
        resolution = handler.create_resolution(cycle)

        retrieved = handler.get_resolution(resolution.resolution_id)

        assert retrieved == resolution

    def test_get_all_resolutions(self, handler):
        """Test retrieving all resolutions."""
        cycle1 = Cycle(specs=["A", "B"])
        cycle2 = Cycle(specs=["C", "D"])

        handler.create_resolution(cycle1)
        handler.create_resolution(cycle2)

        all_resolutions = handler.get_all_resolutions()

        assert len(all_resolutions) == 2


# ============================================================================
# INTEGRATION TESTS
# ============================================================================


class TestCycleResolutionIntegration:
    """Integration tests for full cycle resolution workflow."""

    def test_workflow_simple_cycle_split_resolution(self, handler):
        """Test full workflow: detect → propose → approve → implement → verify."""
        # Detect
        dependencies = {"A": ["B"], "B": ["A"]}
        cycles = handler.detect_cycles(dependencies)
        assert len(cycles) > 0

        cycle = cycles[0]

        # Create resolution
        resolution = handler.create_resolution(cycle)

        # Propose options
        options = handler.propose_resolutions(cycle)
        split_option = next(o for o in options if o.resolution_type == ResolutionType.SPLIT)

        # Architect approves
        updated = handler.approve_resolution(
            resolution.resolution_id,
            split_option,
            "architect",
        )
        assert updated.status == CycleResolutionStatus.APPROVED

        # Mark implemented
        updated = handler.mark_implemented(
            resolution.resolution_id,
            "Created bridge_spec",
        )
        assert updated.status == CycleResolutionStatus.IMPLEMENTED

        # Post-validation marks verified
        updated = handler.mark_verified(
            resolution.resolution_id,
            "No cycles remaining",
        )
        assert updated.status == CycleResolutionStatus.VERIFIED

    def test_workflow_complex_cycle_consolidate(self, handler):
        """Test consolidation resolution."""
        dependencies = {
            "A": ["B", "C"],
            "B": ["C"],
            "C": ["A"],  # Cycle
        }

        cycles = handler.detect_cycles(dependencies)
        cycle = cycles[0]

        resolution = handler.create_resolution(cycle)
        options = handler.propose_resolutions(cycle)

        consolidate_option = next(
            o for o in options if o.resolution_type == ResolutionType.CONSOLIDATE
        )

        updated = handler.approve_resolution(
            resolution.resolution_id,
            consolidate_option,
            "architect",
        )

        assert updated.selected_option.resolution_type == ResolutionType.CONSOLIDATE

    def test_workflow_adr_override_resolution(self, handler):
        """Test ADR override resolution."""
        cycle = Cycle(specs=["A", "B"])
        resolution = handler.create_resolution(cycle)

        options = handler.propose_resolutions(cycle)
        adr_option = next(o for o in options if o.resolution_type == ResolutionType.ADR_OVERRIDE)

        # Architect approves ADR override
        updated = handler.approve_resolution(
            resolution.resolution_id,
            adr_option,
            "architect",
        )

        assert updated.selected_option.resolution_type == ResolutionType.ADR_OVERRIDE


# ============================================================================
# SINGLETON PATTERN TESTS
# ============================================================================


class TestSingletonPattern:
    """Tests for singleton pattern."""

    def test_get_handler_singleton(self):
        """Test get_cycle_resolution_handler returns singleton."""
        handler1 = get_cycle_resolution_handler()
        handler2 = get_cycle_resolution_handler()

        assert handler1 is handler2


# ============================================================================
# EDGE CASE TESTS
# ============================================================================


class TestEdgeCases:
    """Tests for edge cases and boundary conditions."""

    def test_empty_graph(self, detector):
        """Test cycle detection on empty graph."""
        detector.build_graph({})
        cycles = detector.detect_cycles()

        assert len(cycles) == 0

    def test_single_spec_no_dependencies(self, detector):
        """Test single spec with no dependencies."""
        detector.build_graph({"A": []})
        cycles = detector.detect_cycles()

        assert len(cycles) == 0

    def test_long_cycle(self, detector):
        """Test detecting long cycle (10 specs)."""
        dependencies = {}
        n = 10
        for i in range(n):
            dependencies[f"spec_{i}"] = [f"spec_{(i+1)%n}"]

        detector.build_graph(dependencies)
        cycles = detector.detect_cycles()

        assert len(cycles) > 0
        cycle = cycles[0]
        assert len(cycle.specs) >= n

    def test_multiple_separate_cycles(self, detector):
        """Test detecting multiple separate cycles."""
        dependencies = {
            # Cycle 1: A ↔ B
            "A": ["B"],
            "B": ["A"],
            # Cycle 2: C ↔ D
            "C": ["D"],
            "D": ["C"],
            # No cycle: E → F
            "E": ["F"],
            "F": [],
        }

        detector.build_graph(dependencies)
        cycles = detector.detect_cycles()

        # Should find 2 cycles
        assert len(cycles) >= 2

    def test_resolution_not_found(self, handler):
        """Test retrieving non-existent resolution."""
        result = handler.get_resolution("nonexistent")

        assert result is None

    def test_approve_nonexistent_resolution(self, handler):
        """Test approving non-existent resolution."""
        option = ResolutionOption(
            cycle_id="cycle1",
            resolution_type=ResolutionType.SPLIT,
        )

        result = handler.approve_resolution("nonexistent", option, "architect")

        assert result is None


# ============================================================================
# CYCLE STRING REPRESENTATION TESTS
# ============================================================================


class TestCycleStringRepresentation:
    """Tests for cycle string/visualization."""

    def test_cycle_string_format(self):
        """Test cycle string format (A → B → C → A)."""
        cycle = Cycle(specs=["A", "B", "C", "A"])
        cycle_str = str(cycle)

        assert "A → B → C → A" in cycle_str

    def test_visualization_contains_specs(self):
        """Test visualization contains all specs."""
        cycle = Cycle(specs=["AuthService", "UserService", "AuthService"])
        viz = cycle.ascii_visualization()

        assert "AuthService" in viz
        assert "UserService" in viz

    def test_empty_cycle_visualization(self):
        """Test visualization of empty cycle."""
        cycle = Cycle(specs=[])
        viz = cycle.ascii_visualization()

        assert viz is not None


# ============================================================================
# RESOLUTION OPTION DETAILS TESTS
# ============================================================================


class TestResolutionOptionDetails:
    """Tests for resolution option details."""

    def test_split_option_details(self):
        """Test SPLIT option has appropriate details."""
        option = ResolutionOption(
            resolution_type=ResolutionType.SPLIT,
            split_spec_name="bridge_auth",
            effort_estimate="Medium",
        )

        assert option.split_spec_name == "bridge_auth"
        assert option.effort_estimate == "Medium"

    def test_consolidate_option_effort(self):
        """Test CONSOLIDATE has high effort."""
        option = ResolutionOption(
            resolution_type=ResolutionType.CONSOLIDATE,
            specs_to_consolidate=["A", "B", "C"],
            effort_estimate="High",
        )

        assert option.effort_estimate == "High"
        assert len(option.specs_to_consolidate) == 3

    def test_remove_reference_low_effort(self):
        """Test REMOVE_REFERENCE has low effort."""
        option = ResolutionOption(
            resolution_type=ResolutionType.REMOVE_REFERENCE,
            reference_to_remove=("A", "B"),
            effort_estimate="Low",
        )

        assert option.effort_estimate == "Low"


# ============================================================================
# STATUS TRANSITION TESTS
# ============================================================================


class TestResolutionStatusTransitions:
    """Tests for resolution status state machine."""

    def test_status_detected_to_approved(self, handler):
        """Test status transition: DETECTED → APPROVED."""
        cycle = Cycle(specs=["A", "B"])
        resolution = handler.create_resolution(cycle)

        assert resolution.status == CycleResolutionStatus.DETECTED

        option = ResolutionOption(
            cycle_id=cycle.cycle_id,
            resolution_type=ResolutionType.SPLIT,
        )

        updated = handler.approve_resolution(
            resolution.resolution_id,
            option,
            "architect",
        )

        assert updated.status == CycleResolutionStatus.APPROVED

    def test_status_approved_to_implemented(self, handler):
        """Test status transition: APPROVED → IMPLEMENTED."""
        cycle = Cycle(specs=["A", "B"])
        resolution = handler.create_resolution(cycle)

        option = ResolutionOption(
            cycle_id=cycle.cycle_id,
            resolution_type=ResolutionType.SPLIT,
        )

        handler.approve_resolution(
            resolution.resolution_id,
            option,
            "architect",
        )

        updated = handler.mark_implemented(
            resolution.resolution_id,
            "Implementation complete",
        )

        assert updated.status == CycleResolutionStatus.IMPLEMENTED

    def test_status_implemented_to_verified(self, handler):
        """Test status transition: IMPLEMENTED → VERIFIED."""
        cycle = Cycle(specs=["A", "B"])
        resolution = handler.create_resolution(cycle)

        handler.mark_implemented(resolution.resolution_id, "Done")

        updated = handler.mark_verified(
            resolution.resolution_id,
            "Validation passed",
        )

        assert updated.status == CycleResolutionStatus.VERIFIED
