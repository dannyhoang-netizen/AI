"""Production safeguard checker for rollback operations.

Implements safeguard checks that prevent unsafe rollbacks:
- Deployment lock: Prevent rollback of locked specs
- Grace period: 7-day window after deployment
- Rollback history: Prevent cascading rollbacks
- Sequential approvals: Multi-approver chain
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from spec_kit_agent.utils import get_logger

logger = get_logger("safeguard_checker")


class SafeguardChecker:
    """Checks production safeguards before allowing rollback."""

    # Configuration
    GRACE_PERIOD_DAYS = 7
    MAX_CONSECUTIVE_ROLLBACKS = 2
    STANDARD_APPROVERS = ["architect", "on-call-sre", "tech-lead"]
    LOCKED_APPROVERS = ["architect", "cto"]

    def __init__(self):
        """Initialize safeguard checker."""
        self.logger = get_logger("safeguard_checker")
        self.rollback_history: Dict[str, List[datetime]] = {}

    def check_deployment_lock(self, artifact: Any) -> Tuple[bool, Optional[str]]:
        """Check if artifact is deployment-locked.

        Args:
            artifact: Spec or Plan object with deployment_lock field

        Returns:
            Tuple of (is_locked, reason)
        """
        is_locked = getattr(artifact, "deployment_lock", False)

        if is_locked:
            reason = f"Artifact {artifact.id} is deployment-locked (in production)"
            self.logger.warning(reason)
            return True, reason

        return False, None

    def check_grace_period(self, artifact: Any) -> Tuple[bool, int, str]:
        """Check if within 7-day grace period after deployment.

        Args:
            artifact: Spec or Plan with deployment_date/updated_at timestamp

        Returns:
            Tuple of (within_grace, days_elapsed, reason)
        """
        # Get deployment/update timestamp
        deployed_at = getattr(artifact, "deployment_date", None)
        if deployed_at is None:
            deployed_at = getattr(artifact, "updated_at", None)

        if deployed_at is None:
            # No deployment info, assume outside grace period
            return False, 0, "No deployment date found"

        # Convert to datetime if string
        if isinstance(deployed_at, str):
            deployed_at = datetime.fromisoformat(deployed_at)

        # Calculate days elapsed
        now = datetime.now()
        elapsed = (now - deployed_at).days
        within_grace = elapsed < self.GRACE_PERIOD_DAYS

        reason = (
            f"Artifact deployed {elapsed} days ago "
            f"({'within' if within_grace else 'outside'} grace period)"
        )

        return within_grace, elapsed, reason

    def check_rollback_history(self, artifact_id: str) -> Tuple[bool, Optional[str]]:
        """Check if cascading rollbacks should be prevented.

        Args:
            artifact_id: ID of artifact being rolled back

        Returns:
            Tuple of (allowed, reason)
        """
        if artifact_id not in self.rollback_history:
            return True, None

        # Get recent rollbacks (last 30 days)
        recent_cutoff = datetime.now() - timedelta(days=30)
        recent_rollbacks = [dt for dt in self.rollback_history[artifact_id] if dt > recent_cutoff]

        # Check threshold
        if len(recent_rollbacks) >= self.MAX_CONSECUTIVE_ROLLBACKS:
            reason = (
                f"Artifact {artifact_id} has been rolled back "
                f"{len(recent_rollbacks)} times in 30 days (max: {self.MAX_CONSECUTIVE_ROLLBACKS})"
            )
            self.logger.warning(reason)
            return False, reason

        return True, None

    def get_required_approvers(
        self,
        is_deployment_locked: bool,
        within_grace_period: bool,
        estimated_impact: str = "medium",
    ) -> List[str]:
        """Determine required approver roles based on safeguards.

        Args:
            is_deployment_locked: If artifact is locked
            within_grace_period: If within 7-day grace period
            estimated_impact: "low", "medium", or "high"

        Returns:
            List of required approver roles
        """
        # Start with standard approvers
        approvers = list(self.STANDARD_APPROVERS)

        # Add CTO if locked
        if is_deployment_locked:
            approvers = list(self.LOCKED_APPROVERS)
            self.logger.info(f"Deployment-locked artifact requires CTO approval")

        # Add additional approver for grace period
        if within_grace_period and "tech-lead" in approvers:
            # Already have tech-lead, ensure architect is first
            if approvers[0] != "architect":
                approvers.remove("architect")
                approvers.insert(0, "architect")
            self.logger.info(f"Within grace period, requiring architect approval first")

        # Add extra scrutiny for high-impact
        if estimated_impact == "high" and "cto" not in approvers:
            # May require CTO review, but not mandatory
            self.logger.warning(f"High-impact rollback detected, may need CTO review")

        return approvers

    def record_rollback(self, artifact_id: str) -> None:
        """Record a rollback for history tracking.

        Args:
            artifact_id: ID of rolled-back artifact
        """
        if artifact_id not in self.rollback_history:
            self.rollback_history[artifact_id] = []

        self.rollback_history[artifact_id].append(datetime.now())
        self.logger.info(
            f"Recorded rollback for {artifact_id} "
            f"(total: {len(self.rollback_history[artifact_id])})"
        )

    def clear_old_history(self, days: int = 30) -> None:
        """Clear rollback history older than specified days.

        Args:
            days: Number of days to keep (default 30)
        """
        cutoff = datetime.now() - timedelta(days=days)

        for artifact_id in list(self.rollback_history.keys()):
            recent = [dt for dt in self.rollback_history[artifact_id] if dt > cutoff]

            if recent:
                self.rollback_history[artifact_id] = recent
            else:
                del self.rollback_history[artifact_id]

        self.logger.info(f"Cleared rollback history older than {days} days")

    def validate_all_safeguards(
        self,
        artifact: Any,
        artifact_id: str,
    ) -> Tuple[bool, Dict[str, Any]]:
        """Validate all safeguards for an artifact.

        Args:
            artifact: Spec or Plan object
            artifact_id: ID of artifact

        Returns:
            Tuple of (all_pass, safeguard_report)
        """
        report: Dict[str, Any] = {
            "checks_passed": True,
            "deployment_locked": False,
            "within_grace_period": False,
            "cascading_rollback": False,
            "reasons": [],
        }

        # Check 1: Deployment lock
        is_locked, lock_reason = self.check_deployment_lock(artifact)
        report["deployment_locked"] = is_locked
        if lock_reason:
            report["reasons"].append(lock_reason)

        # Check 2: Grace period
        within_grace, elapsed, grace_reason = self.check_grace_period(artifact)
        report["within_grace_period"] = within_grace
        report["days_since_deployment"] = elapsed
        if within_grace:
            report["reasons"].append(grace_reason)

        # Check 3: Rollback history
        history_ok, history_reason = self.check_rollback_history(artifact_id)
        report["cascading_rollback"] = not history_ok
        if history_reason:
            report["reasons"].append(history_reason)
            report["checks_passed"] = False

        # Summary
        if is_locked or (within_grace and history_reason):
            self.logger.warning(
                f"Safeguard checks for {artifact_id}: "
                f"locked={is_locked}, grace={within_grace}, history_ok={history_ok}"
            )

        return report["checks_passed"], report


# Global instance for simplicity
_checker = SafeguardChecker()


def get_safeguard_checker() -> SafeguardChecker:
    """Get global safeguard checker instance."""
    return _checker
