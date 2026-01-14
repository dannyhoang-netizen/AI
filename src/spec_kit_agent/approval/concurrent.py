"""
Concurrent Approval Handler with Optimistic Locking

Handles simultaneous approval attempts and race conditions using:
- Optimistic locking: git commit hash as version for conflict detection
- Sequential lock enforcement: blocks 2nd approver until 1st completes
- Conflict resolution: escalates to manager with full audit trail
- Lock timeout: breaks lock after 30 minutes with escalation
- Comprehensive audit trail: all concurrent attempts logged

Runbook 9: Concurrent Approval Race Condition Handling
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Optional, Dict, List
from uuid import uuid4
import hashlib
import logging

logger = logging.getLogger(__name__)


class ConflictResolutionStatus(Enum):
    """Status of conflict resolution attempt."""

    WAITING = "waiting"  # Awaiting approver input
    APPROVED = "approved"  # Approved after conflict resolution
    REJECTED = "rejected"  # Rejected due to conflict
    ESCALATED = "escalated"  # Escalated to manager
    RESOLVED = "resolved"  # Conflict resolved without escalation


class ApprovalLockStatus(Enum):
    """Status of approval lock."""

    FREE = "free"  # Lock available
    LOCKED = "locked"  # Lock held by approver
    TIMEOUT = "timeout"  # Lock timeout reached
    BROKEN = "broken"  # Lock forcibly broken


@dataclass
class OptimisticLock:
    """Optimistic lock using git commit hash as version."""

    lock_id: str = field(default_factory=lambda: str(uuid4()))
    decision_id: str = ""
    version: str = ""  # git commit hash
    approver_id: str = ""
    acquired_at: datetime = field(default_factory=datetime.utcnow)
    expires_at: datetime = field(default_factory=lambda: datetime.utcnow() + timedelta(minutes=30))
    status: ApprovalLockStatus = ApprovalLockStatus.FREE

    def is_expired(self) -> bool:
        """Check if lock has expired."""
        return datetime.utcnow() > self.expires_at

    def is_valid(self) -> bool:
        """Check if lock is still valid and not expired."""
        return self.status == ApprovalLockStatus.LOCKED and not self.is_expired()

    def to_dict(self) -> Dict:
        """Serialize lock to dict."""
        return {
            "lock_id": self.lock_id,
            "decision_id": self.decision_id,
            "version": self.version,
            "approver_id": self.approver_id,
            "acquired_at": self.acquired_at.isoformat(),
            "expires_at": self.expires_at.isoformat(),
            "status": self.status.value,
        }


@dataclass
class ConflictingApproval:
    """Record of conflicting concurrent approval attempt."""

    approval_id: str = field(default_factory=lambda: str(uuid4()))
    decision_id: str = ""
    approver_id: str = ""
    attempted_at: datetime = field(default_factory=datetime.utcnow)
    conflicting_with_lock_id: str = ""
    expected_version: str = ""
    actual_version: str = ""
    action: str = ""  # The action attempted (approve/reject/defer)
    rationale: str = ""

    def to_dict(self) -> Dict:
        """Serialize to dict."""
        return {
            "approval_id": self.approval_id,
            "decision_id": self.decision_id,
            "approver_id": self.approver_id,
            "attempted_at": self.attempted_at.isoformat(),
            "conflicting_with_lock_id": self.conflicting_with_lock_id,
            "expected_version": self.expected_version,
            "actual_version": self.actual_version,
            "action": self.action,
            "rationale": self.rationale,
        }


@dataclass
class ConflictResolution:
    """Resolution of concurrent approval conflict."""

    resolution_id: str = field(default_factory=lambda: str(uuid4()))
    conflict_approval: ConflictingApproval = field(default_factory=ConflictingApproval)
    status: ConflictResolutionStatus = ConflictResolutionStatus.WAITING
    escalated_to: str = ""  # Manager role
    resolution_at: Optional[datetime] = None
    resolution_action: str = ""  # Final action taken
    resolution_rationale: str = ""

    def to_dict(self) -> Dict:
        """Serialize to dict."""
        return {
            "resolution_id": self.resolution_id,
            "conflict_approval": self.conflict_approval.to_dict(),
            "status": self.status.value,
            "escalated_to": self.escalated_to,
            "resolution_at": self.resolution_at.isoformat() if self.resolution_at else None,
            "resolution_action": self.resolution_action,
            "resolution_rationale": self.resolution_rationale,
        }


class ConcurrentApprovalHandler:
    """
    Handles concurrent approvals with optimistic locking and conflict detection.

    Implements Runbook 9: Concurrent Approval Race Condition Handling
    """

    def __init__(self):
        """Initialize handler with empty lock and conflict tracking."""
        self._locks: Dict[str, OptimisticLock] = {}  # decision_id -> OptimisticLock
        self._conflicts: Dict[str, List[ConflictingApproval]] = {}  # decision_id -> [conflicts]
        self._resolutions: Dict[str, ConflictResolution] = {}  # approval_id -> resolution
        self._sequential_approvers: Dict[str, List[str]] = {}  # decision_id -> [approver_roles]
        logger.info("ConcurrentApprovalHandler initialized")

    def acquire_lock(
        self,
        decision_id: str,
        approver_id: str,
        current_version: str,
    ) -> tuple[bool, Optional[OptimisticLock], Optional[str]]:
        """
        Acquire lock for approval with optimistic locking.

        Returns: (success, lock, error_reason)
        - success: True if lock acquired
        - lock: OptimisticLock object if acquired
        - error_reason: Human-readable error if failed
        """
        # Check if lock exists
        existing_lock = self._locks.get(decision_id)

        if existing_lock:
            # Lock exists - check if it's valid and by same approver
            if existing_lock.is_valid():
                if existing_lock.approver_id == approver_id:
                    # Same approver can refresh lock
                    logger.info(
                        f"Approval lock refreshed for decision={decision_id}, "
                        f"approver={approver_id}"
                    )
                    existing_lock.acquired_at = datetime.utcnow()
                    existing_lock.expires_at = datetime.utcnow() + timedelta(minutes=30)
                    return (True, existing_lock, None)
                else:
                    # Different approver - conflict detected
                    error = (
                        f"Concurrent approval conflict: {existing_lock.approver_id} "
                        f"is already approving this decision. "
                        f"Lock expires at {existing_lock.expires_at.isoformat()}"
                    )
                    logger.warning(f"Lock conflict for decision={decision_id}: {error}")
                    return (False, None, error)
            else:
                # Lock expired - check version match for optimistic locking
                if existing_lock.version != current_version:
                    error = (
                        f"Optimistic lock version mismatch: "
                        f"expected {existing_lock.version}, got {current_version}. "
                        f"Decision may have been modified."
                    )
                    logger.warning(f"Version mismatch for decision={decision_id}: {error}")
                    return (False, None, error)

                # Lock expired but version matches - acquire new lock
                logger.info(
                    f"Expired lock acquired for decision={decision_id}, " f"approver={approver_id}"
                )
                new_lock = OptimisticLock(
                    decision_id=decision_id,
                    version=current_version,
                    approver_id=approver_id,
                    status=ApprovalLockStatus.LOCKED,
                )
                self._locks[decision_id] = new_lock
                return (True, new_lock, None)
        else:
            # No existing lock - create new one
            new_lock = OptimisticLock(
                decision_id=decision_id,
                version=current_version,
                approver_id=approver_id,
                status=ApprovalLockStatus.LOCKED,
            )
            self._locks[decision_id] = new_lock
            logger.info(
                f"New approval lock acquired for decision={decision_id}, " f"approver={approver_id}"
            )
            return (True, new_lock, None)

    def release_lock(self, decision_id: str, approver_id: str) -> bool:
        """
        Release approval lock.

        Returns: True if lock released, False if no lock or approver mismatch
        """
        lock = self._locks.get(decision_id)

        if not lock:
            logger.warning(f"No lock found to release for decision={decision_id}")
            return False

        if lock.approver_id != approver_id:
            logger.warning(
                f"Approver {approver_id} attempted to release lock held by {lock.approver_id}"
            )
            return False

        lock.status = ApprovalLockStatus.FREE
        logger.info(f"Approval lock released for decision={decision_id}, approver={approver_id}")
        return True

    def register_sequential_approvers(
        self,
        decision_id: str,
        approver_roles: List[str],
    ) -> None:
        """
        Register sequential approval order for decision.

        Ensures 2nd+ approvers are blocked until previous approver completes.
        """
        self._sequential_approvers[decision_id] = approver_roles
        logger.info(f"Sequential approvers registered for decision={decision_id}: {approver_roles}")

    def enforce_sequential_approval(
        self,
        decision_id: str,
        approver_role: str,
        current_approver_index: int,
    ) -> tuple[bool, Optional[str]]:
        """
        Enforce sequential approval constraint.

        Returns: (allowed, reason)
        - allowed: True if approver can proceed
        - reason: Error reason if not allowed
        """
        sequential = self._sequential_approvers.get(decision_id, [])

        if not sequential:
            # No sequential requirement
            return (True, None)

        if approver_role not in sequential:
            reason = f"Approver {approver_role} not in approval chain"
            logger.warning(f"Sequential approval violation: {reason}")
            return (False, reason)

        expected_index = sequential.index(approver_role)

        if expected_index != current_approver_index:
            reason = (
                f"Sequential approval order violated: "
                f"{approver_role} (index {expected_index}) attempted at position {current_approver_index}. "
                f"Expected: {sequential[current_approver_index]}"
            )
            logger.warning(f"Sequential violation for decision={decision_id}: {reason}")
            return (False, reason)

        if current_approver_index > 0:
            # Check that previous approver has completed
            prev_approver = sequential[current_approver_index - 1]
            lock = self._locks.get(decision_id)

            if lock and lock.approver_id == prev_approver and lock.is_valid():
                reason = (
                    f"Cannot proceed: {prev_approver} is still approving. "
                    f"Wait for {prev_approver} to complete."
                )
                logger.warning(f"Sequential blocking for decision={decision_id}: {reason}")
                return (False, reason)

        logger.info(
            f"Sequential approval allowed for decision={decision_id}, "
            f"approver={approver_role} (index={current_approver_index})"
        )
        return (True, None)

    def detect_conflict(
        self,
        decision_id: str,
        approver_id: str,
        expected_version: str,
        actual_version: str,
        action: str,
        rationale: str = "",
    ) -> Optional[ConflictingApproval]:
        """
        Detect and record concurrent approval conflict.

        Returns: ConflictingApproval if conflict detected, None otherwise
        """
        if expected_version == actual_version:
            # No version mismatch - no conflict
            return None

        # Conflict detected - record it
        lock = self._locks.get(decision_id)
        conflicting_lock_id = lock.lock_id if lock else ""

        conflict = ConflictingApproval(
            decision_id=decision_id,
            approver_id=approver_id,
            conflicting_with_lock_id=conflicting_lock_id,
            expected_version=expected_version,
            actual_version=actual_version,
            action=action,
            rationale=rationale,
        )

        if decision_id not in self._conflicts:
            self._conflicts[decision_id] = []

        self._conflicts[decision_id].append(conflict)

        logger.warning(
            f"Concurrent approval conflict detected for decision={decision_id}: "
            f"approver={approver_id}, expected_version={expected_version}, "
            f"actual_version={actual_version}"
        )

        return conflict

    def escalate_conflict(
        self,
        conflict: ConflictingApproval,
        manager_role: str,
    ) -> ConflictResolution:
        """
        Escalate conflict to manager for resolution.

        Returns: ConflictResolution object for tracking
        """
        resolution = ConflictResolution(
            conflict_approval=conflict,
            status=ConflictResolutionStatus.ESCALATED,
            escalated_to=manager_role,
        )

        self._resolutions[conflict.approval_id] = resolution

        logger.error(
            f"Conflict escalated to {manager_role} for decision={conflict.decision_id}, "
            f"approval={conflict.approval_id}"
        )

        return resolution

    def resolve_conflict(
        self,
        approval_id: str,
        resolution_action: str,
        resolution_rationale: str = "",
    ) -> Optional[ConflictResolution]:
        """
        Resolve conflict after manager review.

        Args:
            approval_id: The conflicting approval ID
            resolution_action: "approve", "reject", or "defer"
            resolution_rationale: Manager's reasoning

        Returns: Updated ConflictResolution, or None if not found
        """
        resolution = self._resolutions.get(approval_id)

        if not resolution:
            logger.warning(f"Conflict resolution not found for approval={approval_id}")
            return None

        resolution.resolution_at = datetime.utcnow()
        resolution.resolution_action = resolution_action
        resolution.resolution_rationale = resolution_rationale

        if resolution_action == "approve":
            resolution.status = ConflictResolutionStatus.APPROVED
        elif resolution_action == "reject":
            resolution.status = ConflictResolutionStatus.REJECTED
        else:
            resolution.status = ConflictResolutionStatus.RESOLVED

        logger.info(
            f"Conflict resolved for approval={approval_id}: "
            f"action={resolution_action}, rationale={resolution_rationale}"
        )

        return resolution

    def check_lock_timeout(self, decision_id: str) -> tuple[bool, Optional[str]]:
        """
        Check if lock has timed out (>30 minutes).

        Returns: (timed_out, escalation_reason)
        """
        lock = self._locks.get(decision_id)

        if not lock:
            return (False, None)

        if lock.is_expired():
            escalation_reason = (
                f"Approval lock timeout for decision={decision_id}: "
                f"Approver {lock.approver_id} held lock for >30 minutes. "
                f"Lock broken and escalated to manager."
            )

            lock.status = ApprovalLockStatus.TIMEOUT
            logger.error(f"Lock timeout: {escalation_reason}")

            return (True, escalation_reason)

        return (False, None)

    def break_lock(self, decision_id: str) -> bool:
        """
        Forcibly break approval lock (e.g., after timeout).

        Returns: True if lock broken, False if no lock
        """
        lock = self._locks.get(decision_id)

        if not lock:
            logger.warning(f"No lock to break for decision={decision_id}")
            return False

        lock.status = ApprovalLockStatus.BROKEN
        logger.error(
            f"Approval lock broken for decision={decision_id} " f"(was held by {lock.approver_id})"
        )

        return True

    def get_lock(self, decision_id: str) -> Optional[OptimisticLock]:
        """Get lock for decision."""
        return self._locks.get(decision_id)

    def get_conflicts(self, decision_id: str) -> List[ConflictingApproval]:
        """Get all conflicts for decision."""
        return self._conflicts.get(decision_id, [])

    def get_resolution(self, approval_id: str) -> Optional[ConflictResolution]:
        """Get resolution for conflicting approval."""
        return self._resolutions.get(approval_id)

    def audit_trail(self, decision_id: str) -> Dict:
        """
        Generate full audit trail for decision approvals.

        Returns: Dict with locks, conflicts, and resolutions
        """
        lock = self._locks.get(decision_id)
        conflicts = self._conflicts.get(decision_id, [])

        conflict_resolutions = [
            self._resolutions[c.approval_id].to_dict()
            for c in conflicts
            if c.approval_id in self._resolutions
        ]

        return {
            "decision_id": decision_id,
            "current_lock": lock.to_dict() if lock else None,
            "conflicts": [c.to_dict() for c in conflicts],
            "resolutions": conflict_resolutions,
            "conflict_count": len(conflicts),
            "resolved_count": len([r for r in conflict_resolutions if r["status"] != "waiting"]),
        }


# Global singleton
_handler: Optional[ConcurrentApprovalHandler] = None


def get_concurrent_approval_handler() -> ConcurrentApprovalHandler:
    """Get or create global ConcurrentApprovalHandler instance."""
    global _handler
    if _handler is None:
        _handler = ConcurrentApprovalHandler()
    return _handler
