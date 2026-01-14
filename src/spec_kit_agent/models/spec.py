"""Spec data model for SpecKit Agent.

The Spec is the source of truth for all requirements and specifications.
Plans and tasks are derived from specs.
"""

from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class Spec(BaseModel):
    """Specification data model.

    A spec represents a requirement or feature that needs to be implemented.
    It contains the business requirements, acceptance criteria, constraints,
    and dependencies on other specs.

    Attributes:
        id: Unique identifier for the spec (e.g., 'auth-system')
        title: Human-readable title
        version: Semantic version (default: '1.0.0')
        created_at: Timestamp when spec was created
        modified_at: Timestamp of last modification
        summary: Brief description of the spec
        user_story: User story format description
        acceptance_criteria: List of acceptance criteria
        constraints: List of constraints or limitations
        dependencies: List of spec IDs this spec depends on
        status: Current status (draft, approved, deprecated)
        phr_id: Link to decision PHR
        deployment_lock: Lock applied after deployment (optional)
    """

    id: str = Field(..., description="Unique identifier for the spec")
    title: str = Field(..., description="Human-readable title")
    version: str = Field(default="1.0.0", description="Semantic version")
    created_at: datetime = Field(default_factory=datetime.now, description="Creation timestamp")
    modified_at: datetime = Field(
        default_factory=datetime.now, description="Modification timestamp"
    )
    summary: str = Field(..., description="Brief description")
    user_story: str = Field(..., description="User story format")
    acceptance_criteria: List[str] = Field(..., description="List of acceptance criteria")
    constraints: List[str] = Field(default_factory=list, description="List of constraints")
    dependencies: List[str] = Field(default_factory=list, description="IDs of dependent specs")
    status: str = Field(default="draft", description="Status: draft, approved, deprecated")
    phr_id: Optional[str] = Field(default=None, description="Link to decision PHR")
    deployment_lock: Optional[Dict[str, Any]] = Field(
        default=None, description="Deployment lock info"
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "id": "auth-system",
                "title": "User Authentication System",
                "version": "1.0.0",
                "summary": "Complete authentication with MFA",
                "user_story": "As a user, I want to authenticate securely",
                "acceptance_criteria": [
                    "Support email/password login",
                    "Support MFA",
                ],
                "constraints": ["Must be backwards compatible"],
                "dependencies": [],
                "status": "approved",
            }
        }
    }
