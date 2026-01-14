"""Plan data model for SpecKit Agent.

A Plan is derived from a Spec and breaks down the spec into sections
that guide implementation.
"""

from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class Plan(BaseModel):
    """Plan data model.

    A plan breaks down a spec into sections and tasks. Plans are derived
    from specs and should not be modified directly; changes to specs
    flow downstream to plans.

    Attributes:
        id: Unique identifier for the plan
        spec_id: ID of the parent spec
        title: Human-readable title (default: same as spec)
        version: Semantic version
        created_at: Timestamp when plan was created
        modified_at: Timestamp of last modification
        sections: List of plan sections with tasks
        tasks: List of task IDs in this plan
        status: Current status (draft, approved, deprecated)
        phr_id: Link to decision PHR
    """

    id: str = Field(..., description="Unique identifier for the plan")
    spec_id: str = Field(..., description="ID of the parent spec")
    title: str = Field(default="", description="Human-readable title")
    version: str = Field(default="1.0.0", description="Semantic version")
    created_at: datetime = Field(default_factory=datetime.now, description="Creation timestamp")
    modified_at: datetime = Field(
        default_factory=datetime.now, description="Modification timestamp"
    )
    sections: List[Dict[str, Any]] = Field(default_factory=list, description="Plan sections")
    tasks: List[str] = Field(default_factory=list, description="Task IDs in this plan")
    status: str = Field(default="draft", description="Status: draft, approved, deprecated")
    phr_id: Optional[str] = Field(default=None, description="Link to decision PHR")

    model_config = {
        "json_schema_extra": {
            "example": {
                "id": "auth-plan",
                "spec_id": "auth-system",
                "title": "Authentication Implementation Plan",
                "version": "1.0.0",
                "sections": [
                    {
                        "title": "Architecture",
                        "description": "System design and components",
                    }
                ],
                "tasks": ["task-1", "task-2"],
                "status": "approved",
            }
        }
    }
