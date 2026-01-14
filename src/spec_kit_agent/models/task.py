"""Task data model for SpecKit Agent.

Tasks are derived from Plans and represent concrete implementation work.
Code changes are traced back to tasks via commit messages.
"""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class Task(BaseModel):
    """Task data model.

    A task is a concrete piece of implementation work derived from a plan.
    Each task has acceptance criteria and is linked to code via commit
    messages (e.g., "Fixes TASK-123").

    Attributes:
        id: Unique identifier for the task
        plan_id: ID of the parent plan
        title: Human-readable title
        acceptance_criteria: List of acceptance criteria
        estimated_effort: Estimated effort (e.g., '3 days', '8 story points')
        status: Current status (pending, in_progress, completed, blocked)
        created_at: Timestamp when task was created
        modified_at: Timestamp of last modification
        code_reference: Path/ref to related code
        phr_id: Link to decision PHR
    """

    id: str = Field(..., description="Unique identifier for the task")
    plan_id: str = Field(..., description="ID of the parent plan")
    title: str = Field(..., description="Human-readable title")
    acceptance_criteria: List[str] = Field(..., description="List of acceptance criteria")
    estimated_effort: str = Field(..., description="Estimated effort")
    status: str = Field(
        default="pending",
        description="Status: pending, in_progress, completed, blocked",
    )
    created_at: datetime = Field(default_factory=datetime.now, description="Creation timestamp")
    modified_at: datetime = Field(
        default_factory=datetime.now, description="Modification timestamp"
    )
    code_reference: Optional[str] = Field(
        default=None, description="Path/reference to related code"
    )
    phr_id: Optional[str] = Field(default=None, description="Link to decision PHR")

    model_config = {
        "json_schema_extra": {
            "example": {
                "id": "task-1",
                "plan_id": "auth-plan",
                "title": "Implement email/password authentication",
                "acceptance_criteria": [
                    "User can register with email",
                    "User can login with email/password",
                    "Password is hashed securely",
                    "Tests pass with >80% coverage",
                ],
                "estimated_effort": "3 days",
                "status": "pending",
                "code_reference": "src/auth/login.py",
            }
        }
    }
