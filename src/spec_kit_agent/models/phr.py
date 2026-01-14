"""PHR (Prompt History Record) data model for SpecKit Agent.

PHRs record every user prompt and agent response, creating a complete
audit trail of decisions and reasoning.
"""

from typing import List, Optional
from pydantic import BaseModel, Field


class PHR(BaseModel):
    """Prompt History Record data model.

    A PHR records user input and agent output for every significant
    decision or development step. This creates a complete audit trail
    and enables traceability from code changes back to original intent.

    Attributes:
        id: Unique PHR identifier (auto-incremented)
        title: Human-readable title
        stage: Development stage (constitution, spec, plan, tasks, red, green, refactor, misc)
        date_iso: ISO date (YYYY-MM-DD)
        surface: Where this was run (agent, human, cli)
        model: AI model used (if applicable)
        feature: Feature name (e.g., 'speckit-agent') or 'none'
        branch: Git branch
        user: User identifier
        command: The command/prompt run
        labels: Tags for categorization
        links: SPEC, TICKET, ADR, PR URLs
        files_yaml: List of files created/modified
        tests_yaml: List of tests added/run
        prompt_text: Full verbatim user input
        response_text: Key agent output
    """

    id: str = Field(..., description="Unique PHR identifier")
    title: str = Field(..., description="Human-readable title")
    stage: str = Field(
        ...,
        description="Stage: constitution, spec, plan, tasks, red, green, refactor, misc, general",
    )
    date_iso: str = Field(..., description="ISO date YYYY-MM-DD")
    surface: str = Field(default="agent", description="Surface: agent, human, cli")
    model: str = Field(default="Claude Haiku 4.5", description="AI model used")
    feature: str = Field(default="none", description="Feature name or 'none'")
    branch: str = Field(default="main", description="Git branch")
    user: str = Field(default="human", description="User identifier")
    command: str = Field(..., description="Command/prompt run")
    labels: List[str] = Field(default_factory=list, description="Tags for categorization")
    links: Optional[dict] = Field(
        default=None,
        description="Links to SPEC, TICKET, ADR, PR",
    )
    files_yaml: List[str] = Field(default_factory=list, description="Files created/modified")
    tests_yaml: List[str] = Field(default_factory=list, description="Tests added/run")
    prompt_text: Optional[str] = Field(default=None, description="Full user input")
    response_text: Optional[str] = Field(default=None, description="Key agent output")

    model_config = {
        "json_schema_extra": {
            "example": {
                "id": "5",
                "title": "Create Architectural Plan",
                "stage": "plan",
                "date_iso": "2026-01-13",
                "surface": "agent",
                "model": "Claude Haiku 4.5",
                "feature": "speckit-agent",
                "branch": "main",
                "user": "human",
                "command": "/sp.plan",
                "labels": ["architecture", "Python", "Strands"],
                "files_yaml": ["specs/speckit-agent/plan.md"],
                "tests_yaml": [],
            }
        }
    }
