"""Orchestrator base classes and task decorator.

This module provides the core orchestration framework for Spec-Driven Development:
- SpecKitOrchestrator: Main orchestration engine for running workflows
- Workflow: Base class for all Strands workflows
- @task: Decorator for workflow tasks with timeout support

The orchestrator manages workflow execution, timeout enforcement, checkpoint saving,
and error recovery. All workflows are async-based with timeout support.
"""

import asyncio
import json
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
from functools import wraps
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple, TYPE_CHECKING
from uuid import uuid4

from spec_kit_agent.storage import GitStore, FilesystemStore
from spec_kit_agent.utils.errors import SpecKitError
from spec_kit_agent.utils import get_logger

# Type checking only imports to avoid circular dependencies
if TYPE_CHECKING:
    from spec_kit_agent.analysis import ADRStore, ADRSignificanceAnalyzer


logger = get_logger("orchestrator")


class WorkflowStatus(str, Enum):
    """Workflow execution status."""

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    PARTIAL = "partial"
    COMPLETE = "complete"
    FAILED = "failed"


@dataclass
class Checkpoint:
    """Workflow checkpoint for state persistence."""

    workflow_id: str
    status: WorkflowStatus
    timestamp: str
    state: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dict."""
        return {
            "workflow_id": self.workflow_id,
            "status": self.status.value,
            "timestamp": self.timestamp,
            "state": self.state,
        }


def task(timeout_seconds: Optional[int] = None) -> Callable:
    """Decorator for workflow tasks with timeout support.

    Args:
        timeout_seconds: Optional timeout in seconds for this task.

    Returns:
        Decorated async function with task metadata.

    Example:
        @task(timeout_seconds=30)
        async def my_task(self):
            return "result"
    """

    def decorator(func: Callable) -> Callable:
        """Task decorator."""

        @wraps(func)
        async def wrapper(*args, **kwargs):
            """Task wrapper."""
            return await func(*args, **kwargs)

        # Mark function as a task
        wrapper._is_task = True
        wrapper._task_name = func.__name__
        wrapper._timeout_ms = int(timeout_seconds * 1000) if timeout_seconds else None

        return wrapper

    return decorator


class Workflow(ABC):
    """Base class for all Spec-Driven Development workflows.

    Workflows are async-based and support timeout enforcement, checkpoint saving,
    and error recovery.

    Attributes:
        workflow_id: Unique identifier for this workflow instance.
        state: State dict containing status, steps, timing info.
        context: Shared context dict for passing data between tasks.
    """

    def __init__(self):
        """Initialize workflow with unique ID and empty state/context."""
        self.workflow_id = f"workflow-{uuid4().hex[:8]}"
        self.state: Dict[str, Any] = {
            "workflow_id": self.workflow_id,
            "status": WorkflowStatus.PENDING.value,
            "start_time": None,
            "elapsed_ms": 0,
            "completed_steps": [],
            "pending_steps": [],
        }
        self.context: Dict[str, Any] = {}

    @abstractmethod
    async def execute(self) -> Dict[str, Any]:
        """Execute the workflow.

        Subclasses must implement this method to define workflow logic.

        Returns:
            Dict with workflow results.

        Raises:
            SpecKitError: On workflow errors.
        """
        pass

    def get_status(self) -> Dict[str, Any]:
        """Get workflow status.

        Returns:
            Dict with workflow_id, status, progress_pct, step counts, elapsed_ms.
        """
        completed_count = len(self.state.get("completed_steps", []))
        pending_count = len(self.state.get("pending_steps", []))
        total = completed_count + pending_count
        progress_pct = (completed_count / total * 100) if total > 0 else 0

        return {
            "workflow_id": self.workflow_id,
            "status": self.state.get("status", "pending"),
            "progress_pct": progress_pct,
            "completed_steps": completed_count,
            "pending_steps": pending_count,
            "elapsed_ms": self.state.get("elapsed_ms", 0),
        }

    def _mark_task_completed(self, task_name: str, result: Any) -> None:
        """Mark a task as completed.

        Args:
            task_name: Name of the completed task.
            result: Task result value.
        """
        if task_name in self.state.get("pending_steps", []):
            self.state["pending_steps"].remove(task_name)

        # Add to completed steps with timestamp
        completed_step = {
            "task_name": task_name,
            "result": result,
            "timestamp": datetime.now().isoformat(),
        }
        if "completed_steps" not in self.state:
            self.state["completed_steps"] = []
        self.state["completed_steps"].append(completed_step)


class SpecKitOrchestrator:
    """Main orchestration engine for Spec-Driven Development.

    The orchestrator manages workflow execution, timeout enforcement, checkpoint
    saving, and error recovery. Workflows are registered and can be resumed.

    Attributes:
        git_store: GitStore for checkpoint persistence.
        fs_store: Optional FilesystemStore for artifact storage.
        adr_store: ADRStore for architectural decision tracking.
        config: Configuration dict with timeouts and settings.
        workflows: Registry of workflows by ID.
    """

    def __init__(
        self,
        git_store: GitStore,
        fs_store: Optional[FilesystemStore] = None,
        adr_store: Optional[Any] = None,
        config: Optional[Dict[str, Any]] = None,
    ):
        """Initialize orchestrator.

        Args:
            git_store: GitStore instance for checkpoints.
            fs_store: Optional FilesystemStore for artifacts.
            adr_store: Optional ADRStore for ADR tracking.
            config: Optional configuration dict.
        """
        self.git_store = git_store
        self.fs_store = fs_store
        self.adr_store = adr_store
        self.config = config or {}
        self.workflows: Dict[str, Workflow] = {}
        self.logger = get_logger("orchestrator")

        # Initialize ADR analyzer lazily if needed
        self.adr_analyzer = None

    def _get_adr_analyzer(self):
        """Get or initialize ADR analyzer lazily to avoid circular imports.

        Returns:
            ADRSignificanceAnalyzer instance.
        """
        if self.adr_analyzer is None:
            from spec_kit_agent.analysis import ADRSignificanceAnalyzer

            self.adr_analyzer = ADRSignificanceAnalyzer()
        return self.adr_analyzer

    async def run_workflow(
        self,
        workflow: Workflow,
        timeout_ms: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Execute a workflow to completion or timeout.

        The workflow is registered, executed with optional timeout enforcement,
        and checkpoints are saved. Returns comprehensive result dict.

        Args:
            workflow: Workflow instance to execute.
            timeout_ms: Optional timeout in milliseconds.

        Returns:
            Dict with workflow_id, status, results, elapsed_ms, issues list.

        Raises:
            SpecKitError: On critical errors.
        """
        workflow_id = workflow.workflow_id
        self.workflows[workflow_id] = workflow

        # Mark start time
        workflow.state["status"] = WorkflowStatus.IN_PROGRESS.value
        workflow.state["start_time"] = datetime.now().isoformat()
        start_time = time.time()

        self.logger.info(f"Running workflow: {workflow_id}")

        try:
            # Execute with optional timeout
            if timeout_ms:
                timeout_seconds = timeout_ms / 1000.0
                try:
                    result = await asyncio.wait_for(workflow.execute(), timeout=timeout_seconds)
                    workflow.state["status"] = WorkflowStatus.COMPLETE.value
                except asyncio.TimeoutError:
                    self.logger.warning(f"Workflow {workflow_id} timed out")
                    workflow.state["status"] = WorkflowStatus.PARTIAL.value
                    result = {"timeout": True, "partial": True}
            else:
                result = await workflow.execute()
                workflow.state["status"] = WorkflowStatus.COMPLETE.value

            # Calculate elapsed time
            elapsed_ms = int((time.time() - start_time) * 1000)
            workflow.state["elapsed_ms"] = elapsed_ms

            # Save checkpoint
            self._save_checkpoint(workflow)

            # Build and return result
            return self._build_result(workflow, result, None)

        except Exception as e:
            self.logger.error(f"Workflow {workflow_id} failed: {str(e)}")
            workflow.state["status"] = WorkflowStatus.FAILED.value
            elapsed_ms = int((time.time() - start_time) * 1000)
            workflow.state["elapsed_ms"] = elapsed_ms
            self._save_checkpoint(workflow)
            return self._build_result(workflow, None, str(e))

    async def resume_workflow(
        self,
        workflow_id: str,
        timeout_ms: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Resume a partial workflow.

        Args:
            workflow_id: ID of workflow to resume.
            timeout_ms: Optional timeout in milliseconds.

        Returns:
            Updated result dict.

        Raises:
            FileNotFoundError: If workflow not found.
        """
        if workflow_id not in self.workflows:
            raise FileNotFoundError(f"Workflow not found: {workflow_id}")

        workflow = self.workflows[workflow_id]
        self.logger.info(f"Resuming workflow: {workflow_id}")

        # Continue execution
        return await self.run_workflow(workflow, timeout_ms)

    def get_workflow_status(self, workflow_id: str) -> Dict[str, Any]:
        """Get workflow status.

        Args:
            workflow_id: ID of workflow to query.

        Returns:
            Dict with workflow status and progress.

        Raises:
            FileNotFoundError: If workflow not found.
        """
        if workflow_id not in self.workflows:
            raise FileNotFoundError(f"Workflow not found: {workflow_id}")

        workflow = self.workflows[workflow_id]
        return workflow.get_status()

    def _save_checkpoint(self, workflow: Workflow) -> None:
        """Save workflow checkpoint to git.

        Args:
            workflow: Workflow to checkpoint.
        """
        checkpoint = Checkpoint(
            workflow_id=workflow.workflow_id,
            status=WorkflowStatus(workflow.state.get("status", "pending")),
            timestamp=datetime.now().isoformat(),
            state=workflow.state.copy(),
        )

        try:
            checkpoint_path = f"checkpoints/{workflow.workflow_id}.json"
            checkpoint_json = json.dumps(checkpoint.to_dict(), indent=2, default=str)

            self.git_store.write_file(checkpoint_path, checkpoint_json)
            self.logger.info(f"Checkpoint saved for {workflow.workflow_id}")
        except Exception as e:
            self.logger.error(f"Failed to save checkpoint: {str(e)}")

    async def validate(
        self,
        spec_ids: Optional[List[str]] = None,
        mode: str = "shallow",
        timeout_ms: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Execute consistency validation workflow.

        Validates consistency across specs, plans, tasks, code, and tests.
        Supports shallow (structure, IDs) and deep (AST, coverage) modes.

        Args:
            spec_ids: Optional list of spec IDs to validate (all if None).
            mode: "shallow" (5s) or "deep" (30s) validation mode.
            timeout_ms: Optional timeout in milliseconds.

        Returns:
            Dict with validation_id, status, issues, bypasses_used,
            escalations, elapsed_ms, and phr_id.

        Example:
            result = await orchestrator.validate(
                spec_ids=["auth-system"],
                mode="deep",
                timeout_ms=60000,
            )
            # Returns: {
            #     "validation_id": "val-...",
            #     "status": "complete",
            #     "issues": [...],
            #     "phr_id": "23",
            #     ...
            # }
        """
        from spec_kit_agent.subsystems import ConsistencyValidationWorkflow

        # Use default timeout if not provided
        if timeout_ms is None:
            timeout_ms = 60000 if mode == "deep" else 10000

        # Create and configure validation workflow
        workflow = ConsistencyValidationWorkflow()
        workflow.context["spec_ids"] = spec_ids
        workflow.context["mode"] = mode

        # Execute workflow through orchestrator
        result = await self.run_workflow(workflow, timeout_ms=timeout_ms)

        # Extract validation results
        validation_result = {
            "validation_id": result["workflow_id"],
            "status": result["status"],
            "issues": result["result"].get("issues", []),
            "bypasses_used": result["result"].get("bypasses_used", 0),
            "escalations": result["result"].get("escalations", []),
            "elapsed_ms": result["elapsed_ms"],
            "phr_id": result["result"].get("phr_id", None),
            "adr_suggestion": None,
        }

        # Analyze for ADR suggestion if validation found significant issues
        if self.adr_store and result["result"].get("issues"):
            try:
                # Create synthetic change event and impact report for validation
                from spec_kit_agent.subsystems.change_propagation import (
                    ChangeEvent,
                    ImpactReport,
                    RiskLevel,
                    ChangeType,
                )

                # Build impact report from validation issues
                total_issues = len(result["result"].get("issues", []))
                high_severity_issues = len(
                    [
                        issue
                        for issue in result["result"].get("issues", [])
                        if issue.get("severity", "low") == "high"
                    ]
                )

                change_event = ChangeEvent(
                    change_id=result["workflow_id"],
                    artifact_type="validation",
                    artifact_id="validation-process",
                    change_type=(
                        ChangeType.BUGFIX if high_severity_issues > 0 else ChangeType.ENHANCEMENT
                    ),
                    magnitude=min(float(total_issues) / 10, 1.0),
                    description=f"Validation found {total_issues} issues ({high_severity_issues} high severity)",
                )

                impact_report = ImpactReport(
                    change_id=change_event.change_id,
                    total_affected=total_issues,
                    risk_level=RiskLevel.HIGH if high_severity_issues > 3 else RiskLevel.MEDIUM,
                )

                # Analyze for ADR significance
                adr_analyzer = self._get_adr_analyzer()
                adr_suggestion = await adr_analyzer.analyze(
                    change_event=change_event,
                    impact_report=impact_report,
                    phr_alternatives=[],
                )

                if adr_suggestion and adr_suggestion.should_suggest:
                    validation_result["adr_suggestion"] = adr_suggestion.to_dict()
                    self.logger.info(
                        f"ADR suggestion generated for validation: {adr_suggestion.suggested_title}"
                    )

                    # Create ADR if store available
                    if self.adr_store:
                        adr = self.adr_store.create_adr(
                            title=adr_suggestion.suggested_title,
                            context=adr_suggestion.suggested_context,
                            decision=adr_suggestion.suggested_decision,
                            rationale=", ".join(adr_suggestion.reasoning),
                            created_by="system",
                            affected_subsystems=[],
                            affected_specs=adr_suggestion.affected_specs,
                        )
                        validation_result["adr_id"] = adr.adr_id
                        self.logger.info(f"ADR created for validation: {adr.adr_id}")
            except Exception as e:
                self.logger.warning(f"Failed to analyze for ADR suggestion: {str(e)}")

        self.logger.info(f"Validation completed: {validation_result['validation_id']}")
        return validation_result

    async def propagate(
        self,
        artifact_type: str,
        artifact_id: str,
        before_content: str,
        after_content: str,
        timeout_ms: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Execute change propagation workflow.

        Detects changes between artifact versions and analyzes cascading
        impact on dependent artifacts. Routes to appropriate approvers
        based on risk level.

        Args:
            artifact_type: "spec" | "plan" | "task" | "code" | "test".
            artifact_id: ID of artifact being changed.
            before_content: Previous version content.
            after_content: New version content.
            timeout_ms: Optional timeout in milliseconds.

        Returns:
            Dict with propagation_id, status, change_event, impact_report,
            approval_chain, elapsed_ms, and phr_id.

        Example:
            result = await orchestrator.propagate(
                artifact_type="spec",
                artifact_id="auth-system",
                before_content=old_spec,
                after_content=new_spec,
                timeout_ms=120000,
            )
            # Returns: {
            #     "propagation_id": "prop-...",
            #     "status": "complete",
            #     "change_event": {...},
            #     "impact_report": {...},
            #     "approval_chain": [...],
            #     "phr_id": "24",
            #     ...
            # }
        """
        from spec_kit_agent.subsystems import ChangePropagationWorkflow

        # Use default timeout if not provided
        if timeout_ms is None:
            timeout_ms = 120000

        # Create and configure propagation workflow
        workflow = ChangePropagationWorkflow()
        workflow.context["artifact_type"] = artifact_type
        workflow.context["artifact_id"] = artifact_id
        workflow.context["before_content"] = before_content
        workflow.context["after_content"] = after_content

        # Execute workflow through orchestrator
        result = await self.run_workflow(workflow, timeout_ms=timeout_ms)

        # Extract propagation results
        propagation_result = {
            "propagation_id": result["workflow_id"],
            "status": result["status"],
            "change_event": result["result"].get("change_event"),
            "impact_report": result["result"].get("impact_report"),
            "approval_chain": result["result"].get("approval_chain", []),
            "elapsed_ms": result["elapsed_ms"],
            "phr_id": result["result"].get("phr_id", None),
            "adr_suggestion": None,
        }

        # Analyze for ADR suggestion if propagation detected significant changes
        if (
            self.adr_store
            and result["result"].get("change_event")
            and result["result"].get("impact_report")
        ):
            try:
                change_event = result["result"].get("change_event")
                impact_report = result["result"].get("impact_report")

                # Analyze for ADR significance
                adr_analyzer = self._get_adr_analyzer()
                adr_suggestion = await adr_analyzer.analyze(
                    change_event=change_event,
                    impact_report=impact_report,
                    phr_alternatives=[],
                )

                if adr_suggestion and adr_suggestion.should_suggest:
                    propagation_result["adr_suggestion"] = adr_suggestion.to_dict()
                    self.logger.info(
                        f"ADR suggestion generated for propagation: {adr_suggestion.suggested_title}"
                    )

                    # Create ADR if store available
                    if self.adr_store:
                        # Extract affected subsystems from artifact ID (e.g., "auth-system" -> "auth")
                        subsystems = [artifact_type] if artifact_type else []
                        if artifact_id and "-" in artifact_id:
                            subsystems.append(artifact_id.split("-")[0])

                        adr = self.adr_store.create_adr(
                            title=adr_suggestion.suggested_title,
                            context=adr_suggestion.suggested_context,
                            decision=adr_suggestion.suggested_decision,
                            rationale=", ".join(adr_suggestion.reasoning),
                            created_by="system",
                            affected_subsystems=list(set(subsystems)),
                            affected_specs=adr_suggestion.affected_specs,
                        )
                        propagation_result["adr_id"] = adr.adr_id
                        self.logger.info(f"ADR created for propagation: {adr.adr_id}")
            except Exception as e:
                self.logger.warning(f"Failed to analyze for ADR suggestion: {str(e)}")

        self.logger.info(f"Propagation completed: {propagation_result['propagation_id']}")
        return propagation_result

    def _build_result(
        self,
        workflow: Workflow,
        result: Optional[Dict[str, Any]],
        error: Optional[str],
    ) -> Dict[str, Any]:
        """Build comprehensive result dict.

        Args:
            workflow: Executed workflow.
            result: Workflow result if successful.
            error: Error message if failed.

        Returns:
            Dict with workflow_id, status, result, error, elapsed_ms.
        """
        return {
            "workflow_id": workflow.workflow_id,
            "status": workflow.state.get("status", "unknown"),
            "result": result or {},
            "error": error,
            "elapsed_ms": workflow.state.get("elapsed_ms", 0),
            "context": workflow.context,
            "issues": workflow.state.get("issues", []),
        }
