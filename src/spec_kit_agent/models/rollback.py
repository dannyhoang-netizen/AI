"""Rollback subsystem data models.

This module defines data structures for the rollback system:
- RollbackType: Soft vs Hard rollback
- RollbackRequest: User request to rollback an artifact
- RollbackPlan: Analysis and approval plan for rollback
- RollbackResult: Execution result with status
- RollbackMetadata: Rollback history and audit trail
"""

from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import uuid4


class RollbackType(str, Enum):
    """Rollback mechanism type."""

    SOFT = "soft"  # Revert to target version, regenerate downstream
    HARD = "hard"  # Revert git commit, auto-regenerate all


class RollbackStatus(str, Enum):
    """Rollback execution status."""

    PENDING = "pending"  # Awaiting approval
    APPROVED = "approved"  # Approved, awaiting execution
    IN_PROGRESS = "in_progress"  # Currently executing
    SUCCESS = "success"  # Completed successfully
    PARTIAL = "partial"  # Completed with warnings
    FAILED = "failed"  # Execution failed
    REVERTED = "reverted"  # Auto-reverted due to verification failure


class ImpactLevel(str, Enum):
    """Rollback impact assessment."""

    LOW = "low"  # <5 files, <2 specs affected
    MEDIUM = "medium"  # 5-20 files, 2-5 specs affected
    HIGH = "high"  # >20 files, >5 specs affected


@dataclass
class RollbackRequest:
    """User request to rollback an artifact."""

    rollback_id: str
    artifact_type: str  # "spec", "plan", "task"
    artifact_id: str
    rollback_type: RollbackType
    reason: str  # User-provided reason for rollback
    created_by: str  # User/system that initiated
    created_at: datetime = field(default_factory=datetime.now)
    target_version: Optional[str] = None  # For soft rollback (git hash)
    git_commit: Optional[str] = None  # Current commit to rollback

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dict."""
        return {
            "rollback_id": self.rollback_id,
            "artifact_type": self.artifact_type,
            "artifact_id": self.artifact_id,
            "rollback_type": self.rollback_type.value,
            "reason": self.reason,
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat(),
            "target_version": self.target_version,
            "git_commit": self.git_commit,
        }


@dataclass
class RollbackPlan:
    """Analysis and approval plan for rollback."""

    plan_id: str
    rollback_request: RollbackRequest
    affected_files: List[str] = field(default_factory=list)
    affected_specs: List[str] = field(default_factory=list)
    affected_code_files: List[str] = field(default_factory=list)
    estimated_impact: ImpactLevel = ImpactLevel.MEDIUM
    reversibility_score: float = 0.8  # 0.0-1.0, higher = more reversible
    required_approvers: List[str] = field(default_factory=list)  # Roles
    within_grace_period: bool = False
    is_deployment_locked: bool = False
    created_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dict."""
        return {
            "plan_id": self.plan_id,
            "rollback_request": self.rollback_request.to_dict(),
            "affected_files": self.affected_files,
            "affected_specs": self.affected_specs,
            "affected_code_files": self.affected_code_files,
            "estimated_impact": self.estimated_impact.value,
            "reversibility_score": self.reversibility_score,
            "required_approvers": self.required_approvers,
            "within_grace_period": self.within_grace_period,
            "is_deployment_locked": self.is_deployment_locked,
            "created_at": self.created_at.isoformat(),
        }


@dataclass
class RollbackResult:
    """Execution result with detailed status."""

    result_id: str
    rollback_plan: RollbackPlan
    status: RollbackStatus = RollbackStatus.PENDING
    executed_steps: List[str] = field(default_factory=list)
    failed_steps: List[str] = field(default_factory=list)
    verification_result: Optional[Dict[str, Any]] = None
    error_details: Optional[str] = None
    auto_reverted: bool = False
    executed_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dict."""
        return {
            "result_id": self.result_id,
            "rollback_plan": self.rollback_plan.to_dict(),
            "status": self.status.value,
            "executed_steps": self.executed_steps,
            "failed_steps": self.failed_steps,
            "verification_result": self.verification_result,
            "error_details": self.error_details,
            "auto_reverted": self.auto_reverted,
            "executed_at": self.executed_at.isoformat() if self.executed_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }


@dataclass
class RollbackMetadata:
    """Rollback history and audit trail entry."""

    metadata_id: str
    artifact_id: str
    previous_version: str  # git commit hash
    new_version: str  # git commit hash after rollback
    rollback_reason: str
    approved_by: List[str] = field(default_factory=list)  # List of approver roles
    created_at: datetime = field(default_factory=datetime.now)
    reversed_at: Optional[datetime] = None  # If rollback was reversed

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dict."""
        return {
            "metadata_id": self.metadata_id,
            "artifact_id": self.artifact_id,
            "previous_version": self.previous_version,
            "new_version": self.new_version,
            "rollback_reason": self.rollback_reason,
            "approved_by": self.approved_by,
            "created_at": self.created_at.isoformat(),
            "reversed_at": self.reversed_at.isoformat() if self.reversed_at else None,
        }


def create_rollback_request(
    artifact_type: str,
    artifact_id: str,
    rollback_type: RollbackType,
    reason: str,
    created_by: str,
    target_version: Optional[str] = None,
    git_commit: Optional[str] = None,
) -> RollbackRequest:
    """Create a rollback request.

    Args:
        artifact_type: "spec", "plan", or "task"
        artifact_id: ID of artifact to rollback
        rollback_type: SOFT or HARD
        reason: User-provided reason
        created_by: User or system initiating
        target_version: Git hash for soft rollback
        git_commit: Current git commit

    Returns:
        RollbackRequest instance
    """
    return RollbackRequest(
        rollback_id=f"rb-{uuid4().hex[:8]}",
        artifact_type=artifact_type,
        artifact_id=artifact_id,
        rollback_type=rollback_type,
        reason=reason,
        created_by=created_by,
        target_version=target_version,
        git_commit=git_commit,
    )


def create_rollback_plan(
    rollback_request: RollbackRequest,
    affected_files: List[str],
    affected_specs: List[str],
    affected_code_files: List[str],
    estimated_impact: ImpactLevel,
    reversibility_score: float,
    required_approvers: List[str],
    within_grace_period: bool = False,
    is_deployment_locked: bool = False,
) -> RollbackPlan:
    """Create a rollback plan from analysis.

    Args:
        rollback_request: The rollback request
        affected_files: List of affected files
        affected_specs: List of affected spec IDs
        affected_code_files: List of affected code files
        estimated_impact: Low/Medium/High
        reversibility_score: 0.0-1.0
        required_approvers: List of approver roles
        within_grace_period: If within 7-day grace period
        is_deployment_locked: If artifact is deployment-locked

    Returns:
        RollbackPlan instance
    """
    return RollbackPlan(
        plan_id=f"rp-{uuid4().hex[:8]}",
        rollback_request=rollback_request,
        affected_files=affected_files,
        affected_specs=affected_specs,
        affected_code_files=affected_code_files,
        estimated_impact=estimated_impact,
        reversibility_score=reversibility_score,
        required_approvers=required_approvers,
        within_grace_period=within_grace_period,
        is_deployment_locked=is_deployment_locked,
    )
