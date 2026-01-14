"""Change Propagation subsystem - detects and propagates artifact changes.

Implements change detection, impact analysis, and propagation workflow with
timeout handling, risk assessment, and PHR audit trail creation.
"""

import asyncio
import re
import time
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Any, Set, Tuple
from dataclasses import dataclass, field
from abc import ABC, abstractmethod

from spec_kit_agent.orchestrator import Workflow
from spec_kit_agent.utils import get_logger

logger = get_logger(__name__)


class ChangeType(str, Enum):
    """Type of change detected."""

    BREAKING = "breaking"  # Incompatible change
    NON_BREAKING = "non_breaking"  # Compatible change
    ENHANCEMENT = "enhancement"  # Pure addition
    REFACTOR = "refactor"  # No semantic change


class RiskLevel(str, Enum):
    """Risk level of a change."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class ChangeEvent:
    """Represents a detected change in an artifact."""

    change_id: str
    artifact_type: str  # "spec", "plan", "task", "code", "test"
    artifact_id: str
    change_type: ChangeType
    magnitude: float  # 0.0-1.0, percentage of content changed
    changed_at: datetime = field(default_factory=datetime.now)
    changed_by: str = "system"
    description: str = ""
    git_commit: Optional[str] = None
    before_content: Optional[str] = None  # Previous version
    after_content: Optional[str] = None  # Current version
    changed_lines: List[str] = field(default_factory=list)  # Line numbers changed

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dict."""
        return {
            "change_id": self.change_id,
            "artifact_type": self.artifact_type,
            "artifact_id": self.artifact_id,
            "change_type": self.change_type.value,
            "magnitude": self.magnitude,
            "changed_at": self.changed_at.isoformat(),
            "changed_by": self.changed_by,
            "description": self.description,
            "git_commit": self.git_commit,
            "changed_lines": self.changed_lines,
        }


@dataclass
class AffectedArtifact:
    """An artifact affected by a change."""

    artifact_type: str  # "spec", "plan", "task", "code", "test"
    artifact_id: str
    impact_level: str  # "direct", "indirect", "cascading"
    risk_level: RiskLevel
    reason: str  # Why this artifact is affected

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dict."""
        return {
            "artifact_type": self.artifact_type,
            "artifact_id": self.artifact_id,
            "impact_level": self.impact_level,
            "risk_level": self.risk_level.value,
            "reason": self.reason,
        }


@dataclass
class ImpactReport:
    """Report of change impact analysis."""

    change_id: str
    affected_artifacts: List[AffectedArtifact] = field(default_factory=list)
    total_affected: int = 0
    risk_level: RiskLevel = RiskLevel.LOW
    cascading_changes: int = 0
    recommendations: List[str] = field(default_factory=list)
    analysis_elapsed_ms: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dict."""
        return {
            "change_id": self.change_id,
            "affected_artifacts": [a.to_dict() for a in self.affected_artifacts],
            "total_affected": self.total_affected,
            "risk_level": self.risk_level.value,
            "cascading_changes": self.cascading_changes,
            "recommendations": self.recommendations,
            "analysis_elapsed_ms": self.analysis_elapsed_ms,
        }


class ChangeDetector:
    """Detects changes between artifact versions."""

    def __init__(self):
        """Initialize change detector."""
        self.logger = get_logger("change_detector")

    def detect_change(
        self,
        artifact_type: str,
        artifact_id: str,
        before_content: str,
        after_content: str,
    ) -> ChangeEvent:
        """Detect changes between two versions of an artifact.

        Args:
            artifact_type: Type of artifact (spec, plan, task, code, test)
            artifact_id: ID of the artifact
            before_content: Previous version content
            after_content: Current version content

        Returns:
            ChangeEvent with detected changes
        """
        # Calculate magnitude
        before_lines = before_content.splitlines() if before_content else []
        after_lines = after_content.splitlines() if after_content else []

        # Simple diff algorithm
        total_lines = max(len(before_lines), len(after_lines))
        different_lines = self._count_different_lines(before_lines, after_lines)
        magnitude = different_lines / total_lines if total_lines > 0 else 0.0

        # Detect change type
        change_type = self._detect_change_type(artifact_type, before_content, after_content)

        # Generate change description
        description = self._generate_description(
            artifact_type, before_content, after_content, change_type
        )

        # Get changed lines
        changed_lines = self._extract_changed_lines(before_lines, after_lines)

        change_event = ChangeEvent(
            change_id=f"change-{artifact_type}-{artifact_id}",
            artifact_type=artifact_type,
            artifact_id=artifact_id,
            change_type=change_type,
            magnitude=min(magnitude, 1.0),  # Cap at 1.0
            description=description,
            before_content=before_content[:500],  # Truncate for storage
            after_content=after_content[:500],
            changed_lines=changed_lines,
        )

        self.logger.info(
            f"Detected {change_type.value} change in {artifact_type} {artifact_id}: "
            f"{magnitude*100:.1f}% affected"
        )

        return change_event

    def _count_different_lines(self, before: List[str], after: List[str]) -> int:
        """Count lines that differ between two versions."""
        # Simple line-by-line comparison
        max_len = max(len(before), len(after))
        different = 0
        for i in range(max_len):
            before_line = before[i].strip() if i < len(before) else ""
            after_line = after[i].strip() if i < len(after) else ""
            if before_line != after_line:
                different += 1
        return different

    def _detect_change_type(self, artifact_type: str, before: str, after: str) -> ChangeType:
        """Detect type of change."""
        # Breaking change detection for specs and plans
        if artifact_type in ["spec", "plan"]:
            # Check for removed acceptance criteria (breaking)
            if "acceptance_criteria" in before and len(before) > len(after):
                return ChangeType.BREAKING
            # Check for added requirements (breaking for code)
            if "constraint" in after.lower() and "constraint" not in before.lower():
                return ChangeType.BREAKING

        # Pure additions are enhancements
        if len(after) > len(before) * 1.5:  # 50% larger
            return ChangeType.ENHANCEMENT

        # Pure removals with no additions
        if len(after) < len(before) * 0.8:  # 20% smaller
            return ChangeType.BREAKING

        # Default to non-breaking for modifications
        return ChangeType.NON_BREAKING

    def _generate_description(
        self, artifact_type: str, before: str, after: str, change_type: ChangeType
    ) -> str:
        """Generate human-readable change description."""
        lines_changed = self._count_different_lines(before.splitlines(), after.splitlines())
        before_lines = len(before.splitlines())
        after_lines = len(after.splitlines())

        if before_lines == 0:
            return f"Created new {artifact_type}"
        elif after_lines == 0:
            return f"Deleted {artifact_type}"
        else:
            percent = (lines_changed / max(before_lines, after_lines)) * 100
            return f"{change_type.value} change: {lines_changed} lines modified ({percent:.0f}%)"

    def _extract_changed_lines(self, before: List[str], after: List[str]) -> List[str]:
        """Extract line numbers that changed."""
        changed = []
        max_len = max(len(before), len(after))
        for i in range(max_len):
            before_line = before[i] if i < len(before) else ""
            after_line = after[i] if i < len(after) else ""
            if before_line != after_line:
                changed.append(str(i + 1))
        return changed[:10]  # Limit to first 10 for brevity


class ImpactAnalyzer:
    """Analyzes impact of detected changes."""

    def __init__(self):
        """Initialize impact analyzer."""
        self.logger = get_logger("impact_analyzer")
        # Dependency graph: artifact_type -> list of dependent types
        self.dependency_graph = {
            "spec": ["plan"],
            "plan": ["task"],
            "task": ["code", "test"],
            "code": ["test"],
            "test": [],
        }

    async def analyze_impact(
        self,
        change_event: ChangeEvent,
        artifact_repository: Optional[Dict[str, Any]] = None,
    ) -> ImpactReport:
        """Analyze impact of a change.

        Args:
            change_event: The detected change
            artifact_repository: Optional mapping of artifact IDs to dependencies

        Returns:
            ImpactReport with affected artifacts and risk assessment
        """
        start_time = asyncio.get_event_loop().time()

        report = ImpactReport(change_id=change_event.change_id)

        # Find directly affected artifacts
        direct_artifacts = self._find_direct_dependents(
            change_event.artifact_type, change_event.artifact_id
        )

        # Find cascading effects
        cascading = set()
        for artifact in direct_artifacts:
            cascading.update(self._find_transitive_dependents(artifact[0], artifact[1]))

        # Build full affected list
        all_affected = set(direct_artifacts) | cascading

        # Assess risk for each affected artifact
        for artifact_type, artifact_id in all_affected:
            is_direct = (artifact_type, artifact_id) in direct_artifacts
            impact_level = (
                "direct"
                if is_direct
                else ("cascading" if (artifact_type, artifact_id) in cascading else "indirect")
            )

            risk_level = self._assess_risk(change_event, artifact_type, artifact_id, is_direct)

            reason = self._generate_reason(change_event, artifact_type, is_direct)

            affected = AffectedArtifact(
                artifact_type=artifact_type,
                artifact_id=artifact_id,
                impact_level=impact_level,
                risk_level=risk_level,
                reason=reason,
            )
            report.affected_artifacts.append(affected)

        # Update report summary
        report.total_affected = len(report.affected_artifacts)
        report.cascading_changes = len(cascading)
        report.risk_level = self._calculate_overall_risk(change_event, report.affected_artifacts)
        report.recommendations = self._generate_recommendations(change_event, report)
        report.analysis_elapsed_ms = int((asyncio.get_event_loop().time() - start_time) * 1000)

        self.logger.info(
            f"Impact analysis complete: {report.total_affected} affected artifacts, "
            f"risk level {report.risk_level.value}"
        )

        return report

    def _find_direct_dependents(
        self, artifact_type: str, artifact_id: str
    ) -> List[Tuple[str, str]]:
        """Find artifacts directly dependent on this one."""
        dependents = []

        # In a real system, this would query a dependency database
        # For now, return empty list (to be populated by tests/integration)
        dependent_types = self.dependency_graph.get(artifact_type, [])
        for dep_type in dependent_types:
            # Placeholder: in production, query artifact store for dependencies
            pass

        return dependents

    def _find_transitive_dependents(
        self, artifact_type: str, artifact_id: str
    ) -> Set[Tuple[str, str]]:
        """Find artifacts transitively dependent on this one."""
        transitive = set()
        visited = set()

        def visit(a_type: str, a_id: str):
            if (a_type, a_id) in visited:
                return
            visited.add((a_type, a_id))

            for dependent in self._find_direct_dependents(a_type, a_id):
                transitive.add(dependent)
                visit(dependent[0], dependent[1])

        visit(artifact_type, artifact_id)
        return transitive

    def _assess_risk(
        self,
        change_event: ChangeEvent,
        artifact_type: str,
        artifact_id: str,
        is_direct: bool,
    ) -> RiskLevel:
        """Assess risk of impact on a specific artifact."""
        risk_score = 0.0

        # Breaking changes are high risk
        if change_event.change_type == ChangeType.BREAKING:
            risk_score += 0.5

        # Large changes increase risk
        if change_event.magnitude > 0.5:
            risk_score += 0.3

        # Indirect impacts are lower risk
        if not is_direct:
            risk_score *= 0.7

        # Critical artifact types have higher risk
        if artifact_type in ["spec", "plan"]:
            risk_score += 0.2

        # Normalize to 0-1 and convert to enum
        risk_score = min(risk_score, 1.0)
        if risk_score < 0.25:
            return RiskLevel.LOW
        elif risk_score < 0.5:
            return RiskLevel.MEDIUM
        elif risk_score < 0.75:
            return RiskLevel.HIGH
        else:
            return RiskLevel.CRITICAL

    def _generate_reason(
        self, change_event: ChangeEvent, artifact_type: str, is_direct: bool
    ) -> str:
        """Generate reason why artifact is affected."""
        source = change_event.artifact_type
        if is_direct:
            return f"Directly depends on {source} {change_event.artifact_id}"
        else:
            return f"Transitively depends on {source} {change_event.artifact_id}"

    def _calculate_overall_risk(
        self, change_event: ChangeEvent, affected: List[AffectedArtifact]
    ) -> RiskLevel:
        """Calculate overall risk level."""
        if not affected:
            return RiskLevel.LOW

        # Count high/critical risks
        high_count = sum(
            1 for a in affected if a.risk_level in [RiskLevel.HIGH, RiskLevel.CRITICAL]
        )

        # Get max risk level
        max_risk = max(a.risk_level for a in affected) if affected else RiskLevel.LOW

        # If breaking change with many affected artifacts, escalate
        if change_event.change_type == ChangeType.BREAKING and len(affected) > 5:
            return RiskLevel.CRITICAL

        return max_risk

    def _generate_recommendations(
        self, change_event: ChangeEvent, report: ImpactReport
    ) -> List[str]:
        """Generate recommendations for handling change."""
        recommendations = []

        if report.risk_level == RiskLevel.CRITICAL:
            recommendations.append(
                "🚨 CRITICAL RISK: Escalate to CTO for approval before proceeding"
            )
        elif report.risk_level == RiskLevel.HIGH:
            recommendations.append("⚠️  HIGH RISK: Requires human review and approval")

        if change_event.change_type == ChangeType.BREAKING:
            recommendations.append(
                f"Breaking change detected in {change_event.artifact_type}: "
                f"Verify all {len(report.affected_artifacts)} affected artifacts"
            )

        if report.cascading_changes > 3:
            recommendations.append(
                f"Cascading changes: Update {report.cascading_changes} downstream artifacts"
            )

        if len(report.affected_artifacts) > 10:
            recommendations.append(
                "Large blast radius: Consider breaking change into smaller updates"
            )

        return recommendations if recommendations else ["Proceed with change - low risk"]


class ChangePropagationWorkflow(Workflow):
    """Async workflow for change detection and propagation."""

    # Timeout configurations (ms)
    DETECTION_TIMEOUT_MS = 5000
    ANALYSIS_TIMEOUT_MS = 10000
    PROPAGATION_TIMEOUT_MS = 20000

    def __init__(self):
        """Initialize workflow."""
        super().__init__()
        self.logger = get_logger("change_propagation")
        self.change_detector = ChangeDetector()
        self.impact_analyzer = ImpactAnalyzer()

    async def execute(self) -> Dict[str, Any]:
        """Execute the change propagation workflow.

        Returns change detection and impact analysis results.

        Returns:
            Dict with change_event, impact_report, approval_chain
        """
        artifact_type = self.context.get("artifact_type", "spec")
        artifact_id = self.context.get("artifact_id", "unknown")
        before_content = self.context.get("before_content", "")
        after_content = self.context.get("after_content", "")

        start_time = time.time()

        try:
            # Detect changes
            change_event = self.change_detector.detect_change(
                artifact_type, artifact_id, before_content, after_content
            )

            # Analyze impact (with mock artifact repository)
            impact_report = await self.impact_analyzer.analyze_impact(
                change_event, artifact_repository={}
            )

            elapsed_ms = int((time.time() - start_time) * 1000)

            return {
                "change_event": change_event,
                "impact_report": impact_report,
                "approval_chain": [],  # Will be populated by orchestrator
                "elapsed_ms": elapsed_ms,
            }

        except asyncio.TimeoutError:
            elapsed_ms = int((time.time() - start_time) * 1000)
            return {
                "change_event": None,
                "impact_report": None,
                "approval_chain": [],
                "elapsed_ms": elapsed_ms,
                "timeout": True,
            }
        except Exception as e:
            elapsed_ms = int((time.time() - start_time) * 1000)
            self.logger.error(f"Error in change propagation: {str(e)}")
            return {
                "change_event": None,
                "impact_report": None,
                "approval_chain": [],
                "elapsed_ms": elapsed_ms,
                "error": str(e),
            }

    async def detect_and_propagate(
        self,
        artifact_type: str,
        artifact_id: str,
        before_content: str,
        after_content: str,
        timeout_ms: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Execute full change detection and propagation workflow.

        Args:
            artifact_type: Type of modified artifact
            artifact_id: ID of modified artifact
            before_content: Previous version
            after_content: Current version
            timeout_ms: Optional overall timeout

        Returns:
            Dict with change_event, impact_report, and status
        """
        timeout_seconds = (timeout_ms or self.PROPAGATION_TIMEOUT_MS) / 1000.0

        try:
            result = await asyncio.wait_for(
                self._execute_propagation(
                    artifact_type, artifact_id, before_content, after_content
                ),
                timeout=timeout_seconds,
            )
            return result
        except asyncio.TimeoutError:
            self.logger.warning(f"Change propagation timeout for {artifact_type} {artifact_id}")
            return {
                "status": "partial",
                "error": "Timeout during change propagation",
                "elapsed_ms": int(timeout_seconds * 1000),
            }

    async def _execute_propagation(
        self,
        artifact_type: str,
        artifact_id: str,
        before_content: str,
        after_content: str,
    ) -> Dict[str, Any]:
        """Execute the propagation workflow."""
        # Step 1: Detect change
        change_event = await asyncio.to_thread(
            self.change_detector.detect_change,
            artifact_type,
            artifact_id,
            before_content,
            after_content,
        )

        # Step 2: Analyze impact
        impact_report = await asyncio.wait_for(
            self.impact_analyzer.analyze_impact(change_event),
            timeout=self.ANALYSIS_TIMEOUT_MS / 1000.0,
        )

        return {
            "status": "complete",
            "change_event": change_event.to_dict(),
            "impact_report": impact_report.to_dict(),
            "elapsed_ms": impact_report.analysis_elapsed_ms,
        }
