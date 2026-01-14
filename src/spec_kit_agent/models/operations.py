"""Async operation models for SpecKit Agent.

Models for tracking long-running async operations with timeouts,
partial results, and escalation.
"""

from datetime import datetime
from typing import Optional, Dict, Any
from enum import Enum
from pydantic import BaseModel, Field


class AsyncStatus(str, Enum):
    """Possible statuses for async operations."""

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    PARTIAL = "partial"
    COMPLETE = "complete"
    TIMEOUT = "timeout"
    ERROR = "error"


class AsyncOperation(BaseModel):
    """Async operation tracking model.

    Tracks the state of long-running operations (spec generation,
    validation, propagation, etc.) with support for timeouts,
    partial results, and resumption from checkpoints.

    Attributes:
        operation_id: Unique identifier for this operation
        status: Current status (pending, in_progress, partial, complete, timeout, error)
        start_time: When operation started
        elapsed_time_ms: Milliseconds elapsed
        budget_ms: Time budget in milliseconds
        progress_pct: Progress percentage (0-100)
        result: Partial or complete result dict
        next_action: What happens next (proceed, escalate, defer, etc.)
        approver_escalation: Escalation details if timeout
    """

    operation_id: str = Field(..., description="Unique operation identifier")
    status: AsyncStatus = Field(..., description="Current status")
    start_time: datetime = Field(..., description="When operation started")
    elapsed_time_ms: int = Field(default=0, description="Milliseconds elapsed")
    budget_ms: int = Field(..., description="Time budget in milliseconds")
    progress_pct: float = Field(default=0.0, description="Progress percentage (0-100)")
    result: Optional[Dict[str, Any]] = Field(default=None, description="Partial or complete result")
    next_action: Optional[str] = Field(
        default=None,
        description="Next action: proceed, escalate, defer, retry",
    )
    approver_escalation: Optional[Dict[str, Any]] = Field(
        default=None, description="Escalation details if timeout"
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "operation_id": "op-001",
                "status": "partial",
                "start_time": "2026-01-13T10:00:00Z",
                "elapsed_time_ms": 15000,
                "budget_ms": 30000,
                "progress_pct": 50.0,
                "result": {
                    "completed_steps": ["parse_input", "generate_spec"],
                    "pending_steps": ["validate_spec", "create_phr"],
                },
                "next_action": "user_review",
            }
        }
    }
