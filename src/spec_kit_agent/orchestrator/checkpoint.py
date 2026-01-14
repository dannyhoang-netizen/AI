"""Checkpoint model for workflow state persistence."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class Checkpoint(BaseModel):
    """Represents a saved workflow checkpoint.

    Captures complete workflow state for persistence to git and resumption.
    """

    workflow_id: str = Field(description="Unique workflow identifier")
    status: str = Field(
        description="Workflow status: pending, in_progress, partial, complete, failed"
    )
    start_time: datetime = Field(description="When workflow started")
    elapsed_ms: int = Field(default=0, description="Milliseconds elapsed since start")
    completed_steps: List[Any] = Field(default_factory=list, description="Completed task step data")
    pending_steps: List[Any] = Field(default_factory=list, description="Pending task step data")
    context: Dict[str, Any] = Field(default_factory=dict, description="Workflow context data")
    results: Dict[str, Any] = Field(default_factory=dict, description="Step results")
    created_at: datetime = Field(
        default_factory=datetime.now, description="When checkpoint was created"
    )

    class Config:
        """Pydantic config."""

        from_attributes = True

    def to_dict(self) -> Dict[str, Any]:
        """Convert checkpoint to serializable dict."""
        return {
            "workflow_id": self.workflow_id,
            "status": self.status,
            "start_time": self.start_time.isoformat(),
            "elapsed_ms": self.elapsed_ms,
            "completed_steps": self.completed_steps,
            "pending_steps": self.pending_steps,
            "context": self.context,
            "results": self.results,
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Checkpoint":
        """Create checkpoint from dict."""
        # Parse ISO datetime strings
        if isinstance(data.get("start_time"), str):
            data["start_time"] = datetime.fromisoformat(data["start_time"])
        if isinstance(data.get("created_at"), str):
            data["created_at"] = datetime.fromisoformat(data["created_at"])
        return cls(**data)
