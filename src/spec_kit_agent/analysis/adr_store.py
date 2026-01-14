"""ADR (Architectural Decision Record) Store - persistence layer.

Manages storage, retrieval, and lifecycle of Architectural Decision Records.
Provides methods for:
- Creating and updating ADRs
- Generating ADR suggestions
- Linking ADRs to PHRs
- Tracking ADR status changes
- Impact analysis for ADR changes
"""

import json
from pathlib import Path
from typing import Dict, List, Optional, Any, Set
from datetime import datetime
import uuid

from spec_kit_agent.models.adr import ADR, ADRStatus, ADRSuggestion, ADRConsequence
from spec_kit_agent.utils import get_logger

logger = get_logger(__name__)


class ADRStore:
    """Manages ADR persistence and lifecycle."""

    def __init__(self, adr_dir: Path):
        """Initialize ADRStore.

        Args:
            adr_dir: Directory where ADRs are stored (typically history/adr/)
        """
        self.adr_dir = Path(adr_dir)
        self.adr_dir.mkdir(parents=True, exist_ok=True)
        self._adrs: Dict[str, ADR] = {}
        self._index: Dict[str, Set[str]] = {
            "by_status": {},
            "by_subsystem": {},
            "by_spec": {},
        }
        self._load_all()

    def create_adr(
        self,
        title: str,
        context: str,
        decision: str,
        rationale: str,
        created_by: str = "system",
        affected_subsystems: Optional[List[str]] = None,
        affected_specs: Optional[List[str]] = None,
    ) -> ADR:
        """Create a new ADR.

        Args:
            title: ADR title
            context: Context section (markdown)
            decision: Decision section (markdown)
            rationale: Rationale section (markdown)
            created_by: User or system that created ADR
            affected_subsystems: List of affected subsystems
            affected_specs: List of affected specs

        Returns:
            Created ADR
        """
        adr_id = f"ADR-{len(self._adrs) + 1:04d}"
        now = datetime.utcnow()

        adr = ADR(
            adr_id=adr_id,
            title=title,
            status=ADRStatus.PROPOSED,
            context=context,
            decision=decision,
            rationale=rationale,
            created_at=now,
            updated_at=now,
            created_by=created_by,
            affected_subsystems=affected_subsystems or [],
            affected_specs=affected_specs or [],
            consequences=[],
            alternatives=[],
            phr_ids=[],
            related_adrs=[],
        )

        self._adrs[adr_id] = adr
        self._index_adr(adr)
        self._save_adr(adr)

        logger.info(f"Created ADR: {adr_id} ({title})", context={"created_by": created_by})

        return adr

    def get_adr(self, adr_id: str) -> Optional[ADR]:
        """Retrieve ADR by ID.

        Args:
            adr_id: ADR identifier

        Returns:
            ADR if found, None otherwise
        """
        return self._adrs.get(adr_id)

    def list_adrs(
        self,
        status: Optional[ADRStatus] = None,
        subsystem: Optional[str] = None,
        spec: Optional[str] = None,
    ) -> List[ADR]:
        """List ADRs with optional filters.

        Args:
            status: Filter by status
            subsystem: Filter by affected subsystem
            spec: Filter by affected spec

        Returns:
            List of matching ADRs (sorted by ID descending)
        """
        results = set(self._adrs.keys())

        if status:
            status_key = f"{status.value}"
            results &= self._index["by_status"].get(status_key, set())

        if subsystem:
            results &= self._index["by_subsystem"].get(subsystem, set())

        if spec:
            results &= self._index["by_spec"].get(spec, set())

        # Sort by ADR number descending (newest first)
        sorted_ids = sorted(results, key=lambda x: int(x.split("-")[1]), reverse=True)
        return [self._adrs[adr_id] for adr_id in sorted_ids if adr_id in self._adrs]

    def update_adr_status(self, adr_id: str, status: ADRStatus, reason: str = "") -> bool:
        """Update ADR status.

        Args:
            adr_id: ADR identifier
            status: New status
            reason: Reason for status change

        Returns:
            True if updated, False if ADR not found
        """
        adr = self._adrs.get(adr_id)
        if not adr:
            return False

        old_status = adr.status
        adr.status = status
        adr.updated_at = datetime.utcnow()

        # Update index
        old_status_key = f"{old_status.value}"
        new_status_key = f"{status.value}"
        if old_status_key in self._index["by_status"]:
            self._index["by_status"][old_status_key].discard(adr_id)
        self._index["by_status"].setdefault(new_status_key, set()).add(adr_id)

        self._save_adr(adr)

        logger.info(
            f"Updated ADR status: {adr_id} {old_status.value} → {status.value}",
            context={"reason": reason},
        )

        return True

    def link_phr(self, adr_id: str, phr_id: str) -> bool:
        """Link PHR to ADR.

        Args:
            adr_id: ADR identifier
            phr_id: PHR identifier

        Returns:
            True if linked, False if ADR not found
        """
        adr = self._adrs.get(adr_id)
        if not adr:
            return False

        if phr_id not in adr.phr_ids:
            adr.phr_ids.append(phr_id)
            adr.updated_at = datetime.utcnow()
            self._save_adr(adr)
            logger.info(f"Linked PHR to ADR: {adr_id} ← {phr_id}")

        return True

    def link_related_adr(self, adr_id: str, related_adr_id: str) -> bool:
        """Link two ADRs as related.

        Args:
            adr_id: ADR identifier
            related_adr_id: Related ADR identifier

        Returns:
            True if linked, False if either ADR not found
        """
        adr = self._adrs.get(adr_id)
        related_adr = self._adrs.get(related_adr_id)

        if not adr or not related_adr:
            return False

        if related_adr_id not in adr.related_adrs:
            adr.related_adrs.append(related_adr_id)
            adr.updated_at = datetime.utcnow()
            self._save_adr(adr)

        if adr_id not in related_adr.related_adrs:
            related_adr.related_adrs.append(adr_id)
            related_adr.updated_at = datetime.utcnow()
            self._save_adr(related_adr)

        logger.info(f"Linked ADRs: {adr_id} ↔ {related_adr_id}")
        return True

    def add_consequence(
        self,
        adr_id: str,
        description: str,
        consequence_type: str = "positive",
        severity: str = "medium",
        affected_specs: Optional[List[str]] = None,
    ) -> bool:
        """Add consequence to ADR.

        Args:
            adr_id: ADR identifier
            description: Consequence description
            consequence_type: "positive", "negative", or "neutral"
            severity: "low", "medium", or "high"
            affected_specs: Specs affected by this consequence

        Returns:
            True if added, False if ADR not found
        """
        adr = self._adrs.get(adr_id)
        if not adr:
            return False

        consequence = ADRConsequence(
            description=description,
            type=consequence_type,
            severity=severity,
            affected_specs=affected_specs or [],
        )

        adr.consequences.append(consequence)
        adr.updated_at = datetime.utcnow()
        self._save_adr(adr)

        logger.info(
            f"Added consequence to ADR: {adr_id}",
            context={"type": consequence_type, "severity": severity},
        )

        return True

    def get_impact(self, adr_id: str) -> Dict[str, Any]:
        """Analyze impact of ADR across specs.

        Returns dict with:
        - affected_specs: Specs that must be updated
        - affected_subsystems: Subsystems impacted
        - risk_level: low/medium/high/critical
        - downstream_adrs: Related ADRs that may be triggered
        """
        adr = self._adrs.get(adr_id)
        if not adr:
            return {}

        return {
            "adr_id": adr_id,
            "affected_specs": adr.affected_specs,
            "affected_subsystems": adr.affected_subsystems,
            "status": adr.status.value,
            "consequences_count": len(adr.consequences),
            "downstream_adrs": adr.related_adrs,
            "created_by": adr.created_by,
            "created_at": adr.created_at.isoformat(),
        }

    def get_stats(self) -> Dict[str, Any]:
        """Get ADR store statistics."""
        stats = {
            "total_adrs": len(self._adrs),
            "by_status": {},
            "by_subsystem": {},
        }

        for adr in self._adrs.values():
            status_key = adr.status.value
            stats["by_status"][status_key] = stats["by_status"].get(status_key, 0) + 1

            for subsystem in adr.affected_subsystems:
                stats["by_subsystem"][subsystem] = stats["by_subsystem"].get(subsystem, 0) + 1

        return stats

    def _save_adr(self, adr: ADR) -> None:
        """Save ADR to file."""
        adr_file = self.adr_dir / f"{adr.adr_id}.md"

        # Write markdown format with YAML frontmatter
        content = adr.to_markdown()
        adr_file.write_text(content, encoding="utf-8")

        # Also save JSON metadata for indexing
        json_file = self.adr_dir / f"{adr.adr_id}.json"
        json_data = adr.to_dict()
        json_file.write_text(json.dumps(json_data, indent=2, default=str), encoding="utf-8")

    def _load_all(self) -> None:
        """Load all ADRs from directory."""
        for json_file in self.adr_dir.glob("*.json"):
            try:
                data = json.loads(json_file.read_text(encoding="utf-8"))
                adr = self._dict_to_adr(data)
                if adr:
                    self._adrs[adr.adr_id] = adr
                    self._index_adr(adr)
            except Exception as e:
                logger.warning(f"Failed to load ADR from {json_file}: {e}")

    def _index_adr(self, adr: ADR) -> None:
        """Index ADR for efficient lookups."""
        # Index by status
        status_key = f"{adr.status.value}"
        self._index["by_status"].setdefault(status_key, set()).add(adr.adr_id)

        # Index by subsystem
        for subsystem in adr.affected_subsystems:
            self._index["by_subsystem"].setdefault(subsystem, set()).add(adr.adr_id)

        # Index by spec
        for spec in adr.affected_specs:
            self._index["by_spec"].setdefault(spec, set()).add(adr.adr_id)

    def _dict_to_adr(self, data: Dict[str, Any]) -> Optional[ADR]:
        """Reconstruct ADR from dictionary."""
        try:
            return ADR(
                adr_id=data.get("adr_id", ""),
                title=data.get("title", ""),
                status=ADRStatus(data.get("status", "proposed")),
                context=data.get("context", ""),
                decision=data.get("decision", ""),
                rationale=data.get("rationale", ""),
                created_at=datetime.fromisoformat(
                    data.get("created_at", datetime.utcnow().isoformat())
                ),
                updated_at=datetime.fromisoformat(
                    data.get("updated_at", datetime.utcnow().isoformat())
                ),
                created_by=data.get("created_by", "unknown"),
                affected_subsystems=data.get("affected_subsystems", []),
                affected_specs=data.get("affected_specs", []),
                consequences=data.get("consequences", []),
                alternatives=data.get("alternatives", []),
                phr_ids=data.get("phr_ids", []),
                related_adrs=data.get("related_adrs", []),
            )
        except Exception as e:
            logger.error(f"Failed to reconstruct ADR: {e}")
            return None
