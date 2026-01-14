"""ADR (Architectural Decision Record) models and data structures.

Provides core models for managing architectural decisions:
- ADR: Complete architectural decision record
- ADRSuggestion: Suggestion to create ADR based on significance
- ADRConsequences: Impact analysis of decision
"""

from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import uuid4


class ADRStatus(str, Enum):
    """Status of an ADR."""

    PROPOSED = "proposed"
    ACCEPTED = "accepted"
    DEPRECATED = "deprecated"
    SUPERSEDED = "superseded"


@dataclass
class ADRConsequence:
    """Single consequence of a decision."""

    description: str
    type: str  # "positive" | "negative" | "mitigation"
    severity: str = "medium"  # "low" | "medium" | "high"
    affected_specs: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dict."""
        return {
            "description": self.description,
            "type": self.type,
            "severity": self.severity,
            "affected_specs": self.affected_specs,
        }


@dataclass
class ADRAlternative:
    """Alternative option considered for decision."""

    name: str
    pros: List[str]
    cons: List[str]
    why_rejected: str

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dict."""
        return {
            "name": self.name,
            "pros": self.pros,
            "cons": self.cons,
            "why_rejected": self.why_rejected,
        }


@dataclass
class ADR:
    """Architectural Decision Record.

    Tracks architectural decisions with versioning, impact analysis,
    and PHR linkage.
    """

    adr_id: str  # "ADR-24"
    title: str  # "Async Orchestrator Pattern"
    status: ADRStatus  # Proposed, Accepted, Deprecated, Superseded
    context: str  # Background and constraints
    decision: str  # What was decided and why
    rationale: str  # Reasoning and justification

    consequences: List[ADRConsequence] = field(default_factory=list)
    alternatives: List[ADRAlternative] = field(default_factory=list)

    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    created_by: str = "system"

    affected_specs: List[str] = field(default_factory=list)
    affected_subsystems: List[str] = field(default_factory=list)
    phr_ids: List[str] = field(default_factory=list)  # Linked PHRs
    related_adrs: List[str] = field(default_factory=list)  # Related ADR IDs

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dict."""
        return {
            "adr_id": self.adr_id,
            "title": self.title,
            "status": self.status.value,
            "context": self.context,
            "decision": self.decision,
            "rationale": self.rationale,
            "consequences": [c.to_dict() for c in self.consequences],
            "alternatives": [a.to_dict() for a in self.alternatives],
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "created_by": self.created_by,
            "affected_specs": self.affected_specs,
            "affected_subsystems": self.affected_subsystems,
            "phr_ids": self.phr_ids,
            "related_adrs": self.related_adrs,
        }

    def to_markdown(self) -> str:
        """Generate markdown representation for file storage."""
        md = f"""# ADR {self.adr_id}: {self.title}

**Status**: {self.status.value.capitalize()}

**Date**: {self.created_at.strftime('%Y-%m-%d')}

**Created By**: {self.created_by}

## Context

{self.context}

## Decision

{self.decision}

## Rationale

{self.rationale}

## Consequences

"""
        # Add positive consequences
        positive = [c for c in self.consequences if c.type == "positive"]
        if positive:
            md += "### Positive\n"
            for c in positive:
                md += f"- {c.description}\n"
            md += "\n"

        # Add negative consequences
        negative = [c for c in self.consequences if c.type == "negative"]
        if negative:
            md += "### Negative\n"
            for c in negative:
                md += f"- {c.description}\n"
            md += "\n"

        # Add mitigation
        mitigation = [c for c in self.consequences if c.type == "mitigation"]
        if mitigation:
            md += "### Mitigation\n"
            for c in mitigation:
                md += f"- {c.description}\n"
            md += "\n"

        # Add alternatives
        if self.alternatives:
            md += "## Alternatives Considered\n\n"
            for alt in self.alternatives:
                md += f"### Option: {alt.name}\n"
                md += "**Pros**:\n"
                for pro in alt.pros:
                    md += f"- {pro}\n"
                md += "\n**Cons**:\n"
                for con in alt.cons:
                    md += f"- {con}\n"
                md += f"\n**Why Rejected**: {alt.why_rejected}\n\n"

        # Add affected artifacts
        if self.affected_specs or self.affected_subsystems:
            md += "## Affected Artifacts\n\n"
            if self.affected_specs:
                md += "**Specs**: "
                md += ", ".join(self.affected_specs)
                md += "\n\n"
            if self.affected_subsystems:
                md += "**Subsystems**: "
                md += ", ".join(self.affected_subsystems)
                md += "\n\n"

        # Add related documents
        if self.phr_ids or self.related_adrs:
            md += "## Related Documents\n\n"
            if self.phr_ids:
                md += "**PHRs**: "
                md += ", ".join(self.phr_ids)
                md += "\n\n"
            if self.related_adrs:
                md += "**Related ADRs**: "
                md += ", ".join(self.related_adrs)
                md += "\n\n"

        return md


@dataclass
class ADRSuggestion:
    """Suggestion to create ADR based on change significance.

    Includes reasoning, scoring, and impact analysis.
    """

    significance_score: float  # 0.0-1.0, >0.7 = worth documenting
    reasoning: List[str]  # Why this is significant
    suggested_title: str  # Recommended ADR title
    suggested_context: str  # Background context
    suggested_decision: str  # What should be decided

    affected_count: int  # Number of affected specs
    affected_specs: List[str]  # Which specs affected
    subsystems_affected: List[str]  # Which subsystems impacted

    change_event_id: str  # Reference to change that triggered suggestion
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dict."""
        return {
            "significance_score": self.significance_score,
            "reasoning": self.reasoning,
            "suggested_title": self.suggested_title,
            "suggested_context": self.suggested_context,
            "suggested_decision": self.suggested_decision,
            "affected_count": self.affected_count,
            "affected_specs": self.affected_specs,
            "subsystems_affected": self.subsystems_affected,
            "change_event_id": self.change_event_id,
            "timestamp": self.timestamp.isoformat(),
        }

    @property
    def should_suggest(self) -> bool:
        """Determine if ADR is significant enough to suggest (>0.6 score)."""
        return self.significance_score > 0.6
