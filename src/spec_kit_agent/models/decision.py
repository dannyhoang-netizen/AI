"""Decision data model for SpecKit Agent.

Records all human decisions: approvals, rejections, deferrals, etc.
All decisions are auditable and traceable back to the human who made them.
"""

from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any, Literal
from pydantic import BaseModel, Field, validator


class Decision(BaseModel):
    """Decision record data model.

    Records a human decision (approval, rejection, deferral, etc.) for
    audit trail and traceability. Every decision is linked to a PHR
    for complete auditability.

    Attributes:
        decision_id: Unique identifier for this decision
        type: Type of decision (approve_spec, approve_changes, rollback, etc.)
        artifact_id: ID of artifact being decided on
        artifact_version: Version of artifact
        approver_role: Role of approver (architect, tech-lead, on-call-sre)
        user_choice: The choice made (approved, rejected, deferred, etc.)
        rationale: User's reasoning for the decision
        timestamp: When decision was made
        approval_status: Overall status (approved, rejected, deferred, escalated)
        phr_created: Whether PHR was created for this decision
        adr_created: Whether ADR was suggested
        partial_approval_record: Optional partial approval tracking
        sequential_approval_status: Multi-approver status tracking
    """

    decision_id: str = Field(..., description="Unique identifier for this decision")
    type: str = Field(
        ...,
        description="Type: approve_spec, approve_changes, rollback, resolve_conflict, etc.",
    )
    artifact_id: str = Field(..., description="ID of artifact being decided on")
    artifact_version: Optional[str] = Field(default=None, description="Version of artifact")
    approver_role: str = Field(
        ...,
        description="Role of approver: architect, tech-lead, on-call-sre, etc.",
    )
    user_choice: str = Field(..., description="The choice: approved, rejected, deferred, etc.")
    rationale: str = Field(..., description="User's reasoning")
    timestamp: datetime = Field(default_factory=datetime.now, description="Decision timestamp")
    approval_status: str = Field(..., description="Status: approved, rejected, deferred, escalated")
    phr_created: bool = Field(default=True, description="Was PHR created")
    adr_created: Optional[bool] = Field(default=None, description="Was ADR created")
    partial_approval_record: Optional[Dict[str, Any]] = Field(
        default=None, description="Partial approval tracking"
    )
    sequential_approval_status: Optional[List[Dict[str, Any]]] = Field(
        default=None, description="Multi-approver status"
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "decision_id": "dec-001",
                "type": "approve_spec",
                "artifact_id": "auth-system",
                "approver_role": "architect",
                "user_choice": "approved",
                "rationale": "Design is sound and meets requirements",
                "approval_status": "approved",
                "phr_created": True,
            }
        }
    }


class ApprovalStep(BaseModel):
    """Single approval step in sequential/parallel flow.

    Attributes:
        approver_role: Role of this approver
        status: 'pending', 'approved', 'rejected', 'deferred', 'escalated'
        approved_at: Timestamp when approved (if approved)
        rationale: Approver's rationale
    """

    approver_role: str = Field(..., description="Role of approver")
    status: Literal["pending", "approved", "rejected", "deferred", "escalated"] = Field(
        default="pending", description="Step status"
    )
    approved_at: Optional[datetime] = Field(default=None, description="Approval timestamp")
    rationale: str = Field(default="", description="Approver's reasoning")

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dict."""
        return {
            "approver_role": self.approver_role,
            "status": self.status,
            "approved_at": self.approved_at.isoformat() if self.approved_at else None,
            "rationale": self.rationale,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ApprovalStep":
        """Deserialize from dict."""
        if data.get("approved_at"):
            data["approved_at"] = datetime.fromisoformat(data["approved_at"])
        return cls(**data)


class ApprovalRequest(BaseModel):
    """Request for multi-approver approval with sequential/parallel support.

    Attributes:
        decision_id: Unique identifier for this approval request
        artifact_id: ID of artifact being approved
        approver_roles: List of approver roles (ordered for sequential)
        approval_type: 'sequential' or 'parallel' approval flow
        context: Additional context for approvers (change_type, affected_specs, etc.)
        created_at: When request was created
        status: 'pending', 'approved', 'rejected', 'escalated'
        rejection_reason: Reason for rejection (if rejected)
        approval_steps: Individual step records
    """

    decision_id: str = Field(..., description="Unique identifier for this request")
    artifact_id: str = Field(..., description="ID of artifact being approved")
    approver_roles: List[str] = Field(..., description="List of approver roles", min_items=1)
    approval_type: Literal["sequential", "parallel"] = Field(
        default="sequential", description="Sequential or parallel approval"
    )
    context: Dict[str, Any] = Field(default_factory=dict, description="Additional context")
    created_at: datetime = Field(default_factory=datetime.now, description="Creation timestamp")
    status: Literal["pending", "approved", "rejected", "escalated", "partial"] = Field(
        default="pending", description="Request status"
    )
    rejection_reason: Optional[str] = Field(default=None, description="Rejection reason")
    approval_steps: List[ApprovalStep] = Field(default_factory=list, description="Individual steps")

    @validator("approver_roles")
    def validate_approver_roles(cls, v):
        """Validate approver roles not empty."""
        if not v:
            raise ValueError("approver_roles cannot be empty")
        return v

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dict."""
        return {
            "decision_id": self.decision_id,
            "artifact_id": self.artifact_id,
            "approver_roles": self.approver_roles,
            "approval_type": self.approval_type,
            "context": self.context,
            "created_at": self.created_at.isoformat(),
            "status": self.status,
            "rejection_reason": self.rejection_reason,
            "approval_steps": [step.to_dict() for step in self.approval_steps],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ApprovalRequest":
        """Deserialize from dict."""
        if data.get("created_at"):
            data["created_at"] = datetime.fromisoformat(data["created_at"])

        steps_data = data.pop("approval_steps", [])
        obj = cls(**data)

        for step_data in steps_data:
            obj.approval_steps.append(ApprovalStep.from_dict(step_data))

        return obj


class DeferralRecord(BaseModel):
    """Record of a deferred approval step.

    Attributes:
        approver_role: Role of approver who deferred
        defer_reason: Reason for deferral
        deferred_at: When deferral was created
        auto_expiry_days: Days until automatic escalation
        expiry_at: When this deferral expires
        escalated: Whether escalation triggered
    """

    approver_role: str = Field(..., description="Role that deferred")
    defer_reason: str = Field(..., description="Reason for deferral")
    deferred_at: datetime = Field(default_factory=datetime.now, description="Deferral timestamp")
    auto_expiry_days: int = Field(default=1, description="Days until expiry")
    expiry_at: datetime = Field(..., description="Expiry timestamp")
    escalated: bool = Field(default=False, description="Whether escalated")
    escalated_to: Optional[str] = Field(default=None, description="Escalated to role")
    escalated_at: Optional[datetime] = Field(default=None, description="Escalation timestamp")

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dict."""
        return {
            "approver_role": self.approver_role,
            "defer_reason": self.defer_reason,
            "deferred_at": self.deferred_at.isoformat(),
            "auto_expiry_days": self.auto_expiry_days,
            "expiry_at": self.expiry_at.isoformat(),
            "escalated": self.escalated,
            "escalated_to": self.escalated_to,
            "escalated_at": self.escalated_at.isoformat() if self.escalated_at else None,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DeferralRecord":
        """Deserialize from dict."""
        if data.get("deferred_at"):
            data["deferred_at"] = datetime.fromisoformat(data["deferred_at"])
        if data.get("expiry_at"):
            data["expiry_at"] = datetime.fromisoformat(data["expiry_at"])
        if data.get("escalated_at"):
            data["escalated_at"] = datetime.fromisoformat(data["escalated_at"])
        return cls(**data)
