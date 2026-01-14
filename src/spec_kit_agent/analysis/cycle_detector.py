"""
Circular Dependency Detection and Resolution (Runbook 10)

Detects cycles in spec dependencies and provides resolution options:
- Split: Create intermediate spec to break cycle
- Consolidate: Merge specs involved in cycle
- Remove reference: Delete one dependency to break cycle
- ADR override: Document intentional cycle with rationale

Cycle detection uses depth-first search (DFS) algorithm.
Visualization uses ASCII graph representation.
All resolutions require architect approval.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, List, Set, Optional, Tuple
from uuid import uuid4
import logging

logger = logging.getLogger(__name__)


class ResolutionType(Enum):
    """Type of cycle resolution."""

    SPLIT = "split"  # Create intermediate spec
    CONSOLIDATE = "consolidate"  # Merge specs
    REMOVE_REFERENCE = "remove_reference"  # Delete one dependency
    ADR_OVERRIDE = "adr_override"  # Document intentional cycle


class CycleResolutionStatus(Enum):
    """Status of cycle resolution."""

    DETECTED = "detected"  # Cycle detected
    ANALYZED = "analyzed"  # Options analyzed
    PROPOSED = "proposed"  # Resolution proposed to architect
    APPROVED = "approved"  # Architect approved
    REJECTED = "rejected"  # Architect rejected
    IMPLEMENTED = "implemented"  # Resolution applied
    VERIFIED = "verified"  # Post-resolution validation complete


@dataclass
class Cycle:
    """Represents a detected circular dependency."""

    cycle_id: str = field(default_factory=lambda: str(uuid4()))
    specs: List[str] = field(default_factory=list)  # Ordered list of specs in cycle
    detected_at: datetime = field(default_factory=datetime.utcnow)

    def __str__(self) -> str:
        """Return cycle as string (e.g., A → B → C → A)."""
        if not self.specs:
            return "Empty cycle"
        cycle_str = " → ".join(self.specs)
        return f"{cycle_str} → {self.specs[0]}"

    def ascii_visualization(self) -> str:
        """Generate ASCII visualization of cycle."""
        if len(self.specs) < 2:
            return "Insufficient specs for visualization"

        lines = []
        lines.append(f"Cycle {self.cycle_id[:8]}:")
        lines.append("")

        # Draw cycle
        for i, spec in enumerate(self.specs):
            indent = "  " * (i % 3)
            if i < len(self.specs) - 1:
                lines.append(f"{indent}┌─ {spec}")
                lines.append(f"{indent}│")
            else:
                lines.append(f"{indent}└─ {spec}")
                lines.append(f"{indent}   │")
                lines.append(f"{indent}   └────┘ (back to {self.specs[0]})")

        return "\n".join(lines)

    def to_dict(self) -> Dict:
        """Serialize cycle to dict."""
        return {
            "cycle_id": self.cycle_id,
            "specs": self.specs,
            "detected_at": self.detected_at.isoformat(),
            "visualization": str(self),
        }


@dataclass
class ResolutionOption:
    """Proposed resolution for a cycle."""

    option_id: str = field(default_factory=lambda: str(uuid4()))
    cycle_id: str = ""
    resolution_type: ResolutionType = ResolutionType.SPLIT
    description: str = ""

    # Type-specific fields
    split_spec_name: str = ""  # For SPLIT: new intermediate spec name
    specs_to_consolidate: List[str] = field(default_factory=list)  # For CONSOLIDATE: specs to merge
    reference_to_remove: Tuple[str, str] = ("", "")  # For REMOVE_REFERENCE: (from_spec, to_spec)
    adr_rationale: str = ""  # For ADR_OVERRIDE: rationale for intentional cycle

    impact_summary: str = ""  # Impact of this resolution
    effort_estimate: str = ""  # Low/Medium/High

    def to_dict(self) -> Dict:
        """Serialize to dict."""
        return {
            "option_id": self.option_id,
            "cycle_id": self.cycle_id,
            "resolution_type": self.resolution_type.value,
            "description": self.description,
            "split_spec_name": self.split_spec_name,
            "specs_to_consolidate": self.specs_to_consolidate,
            "reference_to_remove": list(self.reference_to_remove),
            "adr_rationale": self.adr_rationale,
            "impact_summary": self.impact_summary,
            "effort_estimate": self.effort_estimate,
        }


@dataclass
class CycleResolution:
    """Resolution of a detected cycle."""

    resolution_id: str = field(default_factory=lambda: str(uuid4()))
    cycle: Cycle = field(default_factory=Cycle)
    selected_option: Optional[ResolutionOption] = None
    status: CycleResolutionStatus = CycleResolutionStatus.DETECTED
    approved_by: str = ""  # Architect who approved
    approved_at: Optional[datetime] = None
    implementation_details: str = ""
    post_resolution_validation: str = ""  # Validation result after applying resolution

    def to_dict(self) -> Dict:
        """Serialize to dict."""
        return {
            "resolution_id": self.resolution_id,
            "cycle": self.cycle.to_dict(),
            "selected_option": self.selected_option.to_dict() if self.selected_option else None,
            "status": self.status.value,
            "approved_by": self.approved_by,
            "approved_at": self.approved_at.isoformat() if self.approved_at else None,
            "implementation_details": self.implementation_details,
            "post_resolution_validation": self.post_resolution_validation,
        }


class CycleDetector:
    """Detects circular dependencies in spec dependency graph."""

    def __init__(self):
        """Initialize cycle detector."""
        self._dependency_graph: Dict[str, Set[str]] = {}
        self._cycles: List[Cycle] = []
        logger.info("CycleDetector initialized")

    def add_dependency(self, from_spec: str, to_spec: str) -> None:
        """
        Add a dependency edge to the graph.

        Args:
            from_spec: Spec that has the dependency
            to_spec: Spec that is depended upon
        """
        if from_spec not in self._dependency_graph:
            self._dependency_graph[from_spec] = set()

        self._dependency_graph[from_spec].add(to_spec)

        # Ensure to_spec is in graph (even if it has no outgoing edges)
        if to_spec not in self._dependency_graph:
            self._dependency_graph[to_spec] = set()

        logger.debug(f"Dependency added: {from_spec} → {to_spec}")

    def build_graph(self, dependencies: Dict[str, List[str]]) -> None:
        """
        Build dependency graph from dict.

        Args:
            dependencies: Dict mapping spec_id to list of dependent spec_ids
        """
        self._dependency_graph.clear()

        for spec_id, deps in dependencies.items():
            if spec_id not in self._dependency_graph:
                self._dependency_graph[spec_id] = set()

            for dep_spec_id in deps:
                self.add_dependency(spec_id, dep_spec_id)

        logger.info(f"Dependency graph built with {len(self._dependency_graph)} specs")

    def detect_cycles(self) -> List[Cycle]:
        """
        Detect all cycles in dependency graph using DFS.

        Returns: List of detected Cycle objects
        """
        self._cycles.clear()
        visited: Set[str] = set()
        rec_stack: Set[str] = set()
        path: List[str] = []

        for spec_id in self._dependency_graph:
            if spec_id not in visited:
                self._dfs_cycle_detection(spec_id, visited, rec_stack, path)

        logger.info(f"Detected {len(self._cycles)} cycles")
        return self._cycles

    def _dfs_cycle_detection(
        self,
        node: str,
        visited: Set[str],
        rec_stack: Set[str],
        path: List[str],
    ) -> None:
        """
        Depth-first search for cycle detection.

        Uses recursion stack to detect cycles.
        When node in rec_stack encountered, cycle found.
        """
        visited.add(node)
        rec_stack.add(node)
        path.append(node)

        for neighbor in self._dependency_graph.get(node, set()):
            if neighbor not in visited:
                self._dfs_cycle_detection(neighbor, visited, rec_stack, path)
            elif neighbor in rec_stack:
                # Cycle detected
                cycle_start_index = path.index(neighbor)
                cycle_path = path[cycle_start_index:] + [neighbor]

                cycle = Cycle(specs=cycle_path)

                # Avoid duplicate cycles (same cycle starting from different node)
                if not self._is_duplicate_cycle(cycle):
                    self._cycles.append(cycle)
                    logger.warning(f"Cycle detected: {cycle}")

        path.pop()
        rec_stack.remove(node)

    def _is_duplicate_cycle(self, cycle: Cycle) -> bool:
        """Check if cycle is already detected (rotated version)."""
        if not cycle.specs:
            return False

        for existing_cycle in self._cycles:
            if self._are_same_cycle(cycle.specs, existing_cycle.specs):
                return True

        return False

    def _are_same_cycle(self, cycle1: List[str], cycle2: List[str]) -> bool:
        """Check if two cycles are the same (possibly rotated)."""
        if len(cycle1) != len(cycle2):
            return False

        if len(cycle1) < 2:
            return False

        # Check if cycle2 is a rotation of cycle1
        cycle1_str = "→".join(cycle1[:-1])
        cycle2_str = "→".join(cycle2[:-1])

        return cycle1_str == cycle2_str

    def get_cycles(self) -> List[Cycle]:
        """Get all detected cycles."""
        return self._cycles

    def is_cyclic(self) -> bool:
        """Check if graph has any cycles."""
        return len(self._cycles) > 0

    def get_cycles_containing_spec(self, spec_id: str) -> List[Cycle]:
        """Get all cycles that contain a specific spec."""
        return [c for c in self._cycles if spec_id in c.specs]


class CycleResolutionHandler:
    """Handles resolution of detected cycles."""

    def __init__(self):
        """Initialize resolution handler."""
        self._resolutions: Dict[str, CycleResolution] = {}
        self._cycle_detector = CycleDetector()
        logger.info("CycleResolutionHandler initialized")

    def detect_cycles(self, dependencies: Dict[str, List[str]]) -> List[Cycle]:
        """
        Detect cycles in dependency graph.

        Args:
            dependencies: Dict mapping spec_id to list of dependencies

        Returns: List of detected cycles
        """
        self._cycle_detector.build_graph(dependencies)
        cycles = self._cycle_detector.detect_cycles()

        logger.info(f"Cycle detection complete: {len(cycles)} cycles found")
        return cycles

    def propose_resolutions(self, cycle: Cycle) -> List[ResolutionOption]:
        """
        Propose resolution options for a cycle.

        Returns list of 4 options:
        1. SPLIT: Create intermediate spec
        2. CONSOLIDATE: Merge specs
        3. REMOVE_REFERENCE: Remove one edge
        4. ADR_OVERRIDE: Document intentional
        """
        options = []

        # Option 1: SPLIT
        split_option = ResolutionOption(
            cycle_id=cycle.cycle_id,
            resolution_type=ResolutionType.SPLIT,
            description=f"Create intermediate spec to break cycle {cycle}",
            split_spec_name=f"{cycle.specs[0]}_bridge",
            impact_summary="Medium: Adds new spec, reduces coupling",
            effort_estimate="Medium",
        )
        options.append(split_option)

        # Option 2: CONSOLIDATE
        if len(cycle.specs) >= 2:
            consolidate_option = ResolutionOption(
                cycle_id=cycle.cycle_id,
                resolution_type=ResolutionType.CONSOLIDATE,
                description=f"Merge {len(cycle.specs)} specs involved in cycle",
                specs_to_consolidate=cycle.specs,
                impact_summary="High: Merges specs, increases complexity",
                effort_estimate="High",
            )
            options.append(consolidate_option)

        # Option 3: REMOVE_REFERENCE
        if len(cycle.specs) >= 2:
            remove_option = ResolutionOption(
                cycle_id=cycle.cycle_id,
                resolution_type=ResolutionType.REMOVE_REFERENCE,
                description=f"Remove one dependency to break cycle",
                reference_to_remove=(cycle.specs[-1], cycle.specs[0]),
                impact_summary="Low: Removes edge, may break functionality",
                effort_estimate="Low",
            )
            options.append(remove_option)

        # Option 4: ADR_OVERRIDE
        adr_option = ResolutionOption(
            cycle_id=cycle.cycle_id,
            resolution_type=ResolutionType.ADR_OVERRIDE,
            description="Document cycle as intentional architectural decision",
            adr_rationale="[To be provided by architect]",
            impact_summary="None: Accepts cycle, documents rationale",
            effort_estimate="Low",
        )
        options.append(adr_option)

        logger.info(f"Proposed {len(options)} resolution options for cycle {cycle.cycle_id}")
        return options

    def create_resolution(self, cycle: Cycle) -> CycleResolution:
        """
        Create resolution tracking object for a cycle.

        Returns: CycleResolution object
        """
        resolution = CycleResolution(cycle=cycle)
        self._resolutions[resolution.resolution_id] = resolution

        logger.info(f"Resolution created for cycle: {resolution.resolution_id}")
        return resolution

    def approve_resolution(
        self,
        resolution_id: str,
        selected_option: ResolutionOption,
        architect_id: str,
    ) -> Optional[CycleResolution]:
        """
        Architect approves a resolution option.

        Args:
            resolution_id: ID of resolution
            selected_option: Approved resolution option
            architect_id: ID of approving architect

        Returns: Updated CycleResolution, or None if not found
        """
        resolution = self._resolutions.get(resolution_id)

        if not resolution:
            logger.warning(f"Resolution not found: {resolution_id}")
            return None

        resolution.selected_option = selected_option
        resolution.status = CycleResolutionStatus.APPROVED
        resolution.approved_by = architect_id
        resolution.approved_at = datetime.utcnow()

        logger.info(
            f"Resolution approved by {architect_id}: "
            f"{selected_option.resolution_type.value} for cycle {resolution.cycle.cycle_id}"
        )

        return resolution

    def reject_resolution(self, resolution_id: str) -> Optional[CycleResolution]:
        """
        Architect rejects resolution, requires re-analysis.

        Returns: Updated CycleResolution
        """
        resolution = self._resolutions.get(resolution_id)

        if not resolution:
            return None

        resolution.status = CycleResolutionStatus.REJECTED
        logger.info(f"Resolution rejected: {resolution_id}")

        return resolution

    def mark_implemented(
        self,
        resolution_id: str,
        implementation_details: str,
    ) -> Optional[CycleResolution]:
        """
        Mark resolution as implemented.

        Args:
            resolution_id: ID of resolution
            implementation_details: Details of how resolution was applied

        Returns: Updated CycleResolution
        """
        resolution = self._resolutions.get(resolution_id)

        if not resolution:
            return None

        resolution.status = CycleResolutionStatus.IMPLEMENTED
        resolution.implementation_details = implementation_details

        logger.info(
            f"Resolution implemented: {resolution_id} "
            f"({resolution.selected_option.resolution_type.value if resolution.selected_option else 'N/A'})"
        )

        return resolution

    def mark_verified(
        self,
        resolution_id: str,
        validation_result: str,
    ) -> Optional[CycleResolution]:
        """
        Mark resolution as verified (post-resolution validation passed).

        Args:
            resolution_id: ID of resolution
            validation_result: Result of validation (e.g., "No cycles detected")

        Returns: Updated CycleResolution
        """
        resolution = self._resolutions.get(resolution_id)

        if not resolution:
            return None

        resolution.status = CycleResolutionStatus.VERIFIED
        resolution.post_resolution_validation = validation_result

        logger.info(f"Resolution verified: {resolution_id}")
        return resolution

    def get_resolution(self, resolution_id: str) -> Optional[CycleResolution]:
        """Get resolution by ID."""
        return self._resolutions.get(resolution_id)

    def get_all_resolutions(self) -> List[CycleResolution]:
        """Get all resolutions."""
        return list(self._resolutions.values())


# Global singleton
_handler: Optional[CycleResolutionHandler] = None


def get_cycle_resolution_handler() -> CycleResolutionHandler:
    """Get or create global CycleResolutionHandler instance."""
    global _handler
    if _handler is None:
        _handler = CycleResolutionHandler()
    return _handler
