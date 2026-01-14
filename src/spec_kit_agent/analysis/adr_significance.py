"""ADR significance detection for architectural decisions.

Analyzes changes and determines if an Architectural Decision Record
should be created based on:
- Long-term impact (affects multiple specs/subsystems)
- Alternatives considered
- Cross-cutting nature
- Reversibility
- Breaking changes
"""

from typing import Dict, List, Optional, Any, Set
from datetime import datetime

from spec_kit_agent.models.adr import ADRSuggestion
from spec_kit_agent.subsystems.change_propagation import (
    ChangeEvent,
    ImpactReport,
    ChangeType,
    RiskLevel,
)
from spec_kit_agent.utils import get_logger

logger = get_logger(__name__)


class ADRSignificanceAnalyzer:
    """Analyzes change significance for ADR creation recommendation."""

    # Significance thresholds
    MIN_SPECS_FOR_LONG_TERM = 3  # Affects >3 specs
    MIN_SUBSYSTEMS_FOR_CROSS_CUTTING = 2  # Affects >1 subsystem
    MIN_ALTERNATIVES_CONSIDERED = 2  # >1 alternative evaluated

    # Score weights (sum = 1.0)
    WEIGHT_LONG_TERM = 0.30
    WEIGHT_ALTERNATIVES = 0.20
    WEIGHT_CROSS_CUTTING = 0.25
    WEIGHT_REVERSIBILITY = 0.10
    WEIGHT_BREAKING = 0.15

    async def analyze(
        self,
        change_event: ChangeEvent,
        impact_report: ImpactReport,
        phr_alternatives: Optional[List[str]] = None,
    ) -> Optional[ADRSuggestion]:
        """Analyze change and generate ADR suggestion if significant.

        Args:
            change_event: Change that triggered analysis
            impact_report: Impact analysis results
            phr_alternatives: Alternative approaches considered

        Returns:
            ADRSuggestion if significant (score >0.7), else None
        """
        reasoning = []
        scores = {}

        # 1. Long-term consequence assessment
        long_term_score = self._assess_long_term_impact(impact_report, reasoning)
        scores["long_term"] = long_term_score

        # 2. Alternatives considered assessment
        alternatives_score = self._assess_alternatives(phr_alternatives, reasoning)
        scores["alternatives"] = alternatives_score

        # 3. Cross-cutting impact assessment
        cross_cutting_score = self._assess_cross_cutting(impact_report, reasoning)
        scores["cross_cutting"] = cross_cutting_score

        # 4. Reversibility assessment
        reversibility_score = self._assess_reversibility(change_event, reasoning)
        scores["reversibility"] = reversibility_score

        # 5. Breaking change assessment
        breaking_score = self._assess_breaking_change(change_event, reasoning)
        scores["breaking"] = breaking_score

        # Calculate weighted significance score
        significance_score = (
            scores["long_term"] * self.WEIGHT_LONG_TERM
            + scores["alternatives"] * self.WEIGHT_ALTERNATIVES
            + scores["cross_cutting"] * self.WEIGHT_CROSS_CUTTING
            + scores["reversibility"] * self.WEIGHT_REVERSIBILITY
            + scores["breaking"] * self.WEIGHT_BREAKING
        )

        logger.info(
            f"ADR significance analysis: score={significance_score:.2f}, "
            f"artifact_id={change_event.artifact_id}, "
            f"long_term={scores['long_term']:.2f}, "
            f"alternatives={scores['alternatives']:.2f}, "
            f"cross_cutting={scores['cross_cutting']:.2f}, "
            f"reversibility={scores['reversibility']:.2f}, "
            f"breaking={scores['breaking']:.2f}",
            context={"scores": scores},
        )

        # Only suggest if threshold met (lowered to 0.60 for more suggestions)
        if significance_score <= 0.60:
            return None

        # Extract affected specs and subsystems
        affected_specs = list({a.artifact_id for a in impact_report.affected_artifacts})
        affected_subsystems = self._extract_subsystems(affected_specs)

        # Generate suggested title
        suggested_title = self._generate_title(change_event, affected_specs)

        # Generate suggested context
        suggested_context = self._generate_context(change_event, impact_report, reasoning)

        # Generate suggested decision
        suggested_decision = self._generate_decision(change_event, impact_report)

        return ADRSuggestion(
            significance_score=significance_score,
            reasoning=reasoning,
            suggested_title=suggested_title,
            suggested_context=suggested_context,
            suggested_decision=suggested_decision,
            affected_count=len(affected_specs),
            affected_specs=affected_specs,
            subsystems_affected=affected_subsystems,
            change_event_id=change_event.change_id,
        )

    def _assess_long_term_impact(self, impact_report: ImpactReport, reasoning: List[str]) -> float:
        """Score long-term impact (affects multiple specs)."""
        affected_count = len(impact_report.affected_artifacts)

        if affected_count >= self.MIN_SPECS_FOR_LONG_TERM:
            reasoning.append(
                f"Long-term impact: Affects {affected_count} downstream specs (threshold: {self.MIN_SPECS_FOR_LONG_TERM})"
            )
            return min(1.0, affected_count / (self.MIN_SPECS_FOR_LONG_TERM * 2))
        elif affected_count >= 2:
            reasoning.append(f"Moderate impact: Affects {affected_count} specs")
            return 0.6
        else:
            return 0.2  # Low score if doesn't affect multiple specs

    def _assess_alternatives(
        self, phr_alternatives: Optional[List[str]], reasoning: List[str]
    ) -> float:
        """Score if alternatives were considered."""
        if not phr_alternatives:
            reasoning.append("Alternatives: Not documented (no PHR alternatives found)")
            return 0.3

        num_alternatives = len(phr_alternatives)
        if num_alternatives >= self.MIN_ALTERNATIVES_CONSIDERED:
            reasoning.append(
                f"Alternatives: {num_alternatives} approaches considered (threshold: {self.MIN_ALTERNATIVES_CONSIDERED})"
            )
            return min(1.0, num_alternatives / 4.0)
        else:
            return 0.5

    def _assess_cross_cutting(self, impact_report: ImpactReport, reasoning: List[str]) -> float:
        """Score cross-cutting impact (multiple subsystems affected)."""
        subsystems = self._extract_subsystems(
            [a.artifact_id for a in impact_report.affected_artifacts]
        )

        if len(subsystems) >= self.MIN_SUBSYSTEMS_FOR_CROSS_CUTTING:
            reasoning.append(
                f"Cross-cutting: Impacts {len(subsystems)} subsystems ({', '.join(subsystems)})"
            )
            return min(1.0, len(subsystems) / 3.0)
        elif len(subsystems) == 1 and len(impact_report.affected_artifacts) >= 2:
            reasoning.append(f"Single subsystem but multiple artifacts affected")
            return 0.4
        else:
            return 0.2

    def _assess_reversibility(self, change_event: ChangeEvent, reasoning: List[str]) -> float:
        """Score reversibility (can decision be undone)."""
        if change_event.change_type == ChangeType.BREAKING:
            reasoning.append(
                "Reversibility: Breaking change (not easily reversible, needs documentation)"
            )
            return 0.2  # Breaking changes are hard to reverse
        elif change_event.change_type == ChangeType.REFACTOR:
            reasoning.append("Reversibility: Refactoring (highly reversible)")
            return 0.8
        else:
            reasoning.append("Reversibility: Moderate reversibility")
            return 0.6

    def _assess_breaking_change(self, change_event: ChangeEvent, reasoning: List[str]) -> float:
        """Score breaking changes (always significant)."""
        if change_event.change_type == ChangeType.BREAKING:
            reasoning.append("Impact: Breaking change (high significance)")
            return 1.0
        else:
            return 0.3

    def _extract_subsystems(self, spec_ids: List[str]) -> List[str]:
        """Extract subsystems from spec IDs.

        In a real implementation, would resolve from metadata.
        For now, uses naming convention: <subsystem>-<feature>
        """
        subsystems = set()
        for spec_id in spec_ids:
            parts = spec_id.split("-")
            if len(parts) > 0:
                subsystems.add(parts[0])  # First part is subsystem
        return sorted(list(subsystems))

    def _generate_title(self, change_event: ChangeEvent, affected_specs: List[str]) -> str:
        """Generate suggested ADR title."""
        impact_word = (
            "Introduction" if change_event.change_type == ChangeType.ENHANCEMENT else "Modification"
        )
        artifact = change_event.artifact_type.capitalize()

        return f"{impact_word} of {artifact}: {change_event.artifact_id}"

    def _generate_context(
        self, change_event: ChangeEvent, impact_report: ImpactReport, reasoning: List[str]
    ) -> str:
        """Generate suggested context section."""
        lines = [
            f"### Overview",
            f"Decision triggered by change to {change_event.artifact_type}: {change_event.artifact_id}",
            f"",
            f"### Scope",
            f"- Change Type: {change_event.change_type.value}",
            f"- Impact Magnitude: {change_event.magnitude:.1%}",
            f"- Affected Specs: {len(impact_report.affected_artifacts)} downstream",
            f"- Risk Level: {impact_report.risk_level.value}",
            f"",
            f"### Reasoning for ADR",
            *reasoning,
        ]
        return "\n".join(lines)

    def _generate_decision(self, change_event: ChangeEvent, impact_report: ImpactReport) -> str:
        """Generate suggested decision section."""
        lines = [
            f"### What Changed",
            f"Modified {change_event.artifact_type}: `{change_event.artifact_id}`",
            f"Magnitude of change: {change_event.magnitude:.1%}",
            f"",
            f"### Change Type",
            f"- Classification: {change_event.change_type.value}",
            f"- Impact Level: {impact_report.risk_level.value}",
            f"",
            f"### Affected Artifacts",
        ]

        for artifact in impact_report.affected_artifacts[:5]:  # First 5
            lines.append(
                f"- {artifact.artifact_type}: {artifact.artifact_id} ({artifact.impact_level})"
            )

        if len(impact_report.affected_artifacts) > 5:
            lines.append(f"- ... and {len(impact_report.affected_artifacts) - 5} more")

        lines.extend(
            [
                f"",
                f"### Decision",
                f"Document this change and its architectural implications.",
                f"Track how downstream specs must adapt.",
            ]
        )

        return "\n".join(lines)
