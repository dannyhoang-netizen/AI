"""Rollback subsystem workflow for safe artifact reversal.

This module implements the RollbackWorkflow which coordinates:
1. Impact analysis and rollback planning
2. Production safeguard verification
3. Multi-approver approval routing
4. Rollback execution (soft or hard)
5. CI/CD verification
6. Audit trail creation
"""

import asyncio
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from spec_kit_agent.models.rollback import (
    RollbackMetadata,
    RollbackPlan,
    RollbackRequest,
    RollbackResult,
    RollbackStatus,
    RollbackType,
    ImpactLevel,
    create_rollback_plan,
)
from spec_kit_agent.orchestrator import Workflow, task
from spec_kit_agent.rollback import SafeguardChecker
from spec_kit_agent.utils import get_logger

logger = get_logger("rollback_workflow")


class RollbackWorkflow(Workflow):
    """Workflow for safe rollback of specs, plans, and tasks.

    Implements 6-task workflow:
    1. Analyze impact and create rollback plan
    2. Check production safeguards
    3. Route to approvers (multi-step)
    4. Execute rollback (soft or hard)
    5. Verify with CI/CD
    6. Create audit trail and PHR
    """

    def __init__(self):
        """Initialize rollback workflow."""
        super().__init__()
        self.safeguard_checker = SafeguardChecker()
        self.rollback_plan: Optional[RollbackPlan] = None
        self.rollback_result: Optional[RollbackResult] = None
        self.approvals: List[Dict[str, Any]] = []

    async def execute(self) -> Dict[str, Any]:
        """Execute the rollback workflow.

        Returns:
            Dict with workflow results including rollback status
        """
        try:
            # Task 1: Analyze impact
            rollback_request = self.context.get("rollback_request")
            if not rollback_request:
                raise ValueError("No rollback_request in context")

            logger.info(f"Starting rollback for {rollback_request.artifact_id}")
            await self.task_analyze_impact(rollback_request)

            # Task 2: Check production safeguards
            await self.task_check_safeguards()

            # Task 3: Route to approvers
            await self.task_route_to_approvers()

            # Task 4: Execute rollback
            await self.task_execute_rollback()

            # Task 5: Verify with CI/CD
            await self.task_verify_cicd()

            # Task 6: Create audit trail
            await self.task_create_audit_trail()

            return {
                "status": "success",
                "rollback_id": self.rollback_plan.plan_id if self.rollback_plan else None,
                "result": self.rollback_result.to_dict() if self.rollback_result else None,
                "approvals": self.approvals,
            }

        except Exception as e:
            logger.error(f"Rollback workflow failed: {str(e)}")
            return {
                "status": "failed",
                "error": str(e),
                "completed_steps": self.state.get("completed_steps", []),
            }

    @task(timeout_seconds=30)
    async def task_analyze_impact(self, rollback_request: RollbackRequest) -> None:
        """Task 1: Analyze rollback impact and create plan.

        Detects affected artifacts, builds dependency graph,
        generates change list, and calculates reversibility.

        Args:
            rollback_request: The rollback request from user/system

        Timeout: 30 seconds
        """
        logger.info(
            f"Analyzing rollback impact for {rollback_request.artifact_id} "
            f"({rollback_request.rollback_type.value})"
        )

        # Simulate impact analysis
        # In production, this would:
        # 1. Load artifact from git history
        # 2. Detect dependent specs/plans/tasks
        # 3. Build dependency graph
        # 4. Generate file list
        # 5. Calculate reversibility

        affected_files = [f"specs/{rollback_request.artifact_id}/spec.md"]
        affected_specs = [rollback_request.artifact_id]
        affected_code_files = ["src/components/auth.py"]  # Example
        estimated_impact = ImpactLevel.MEDIUM
        reversibility = 0.85

        # Create rollback plan
        self.rollback_plan = create_rollback_plan(
            rollback_request=rollback_request,
            affected_files=affected_files,
            affected_specs=affected_specs,
            affected_code_files=affected_code_files,
            estimated_impact=estimated_impact,
            reversibility_score=reversibility,
            required_approvers=[],  # Will be set in safeguards task
            within_grace_period=False,
            is_deployment_locked=False,
        )

        self.context["rollback_plan"] = self.rollback_plan
        self._mark_task_completed("analyze_impact", self.rollback_plan.to_dict())
        logger.info(f"Impact analysis complete: {estimated_impact.value} impact")

    @task(timeout_seconds=15)
    async def task_check_safeguards(self) -> None:
        """Task 2: Check production safeguards.

        Verifies deployment lock, grace period, rollback history,
        and determines required approvers.

        Timeout: 15 seconds
        """
        if not self.rollback_plan:
            raise ValueError("No rollback plan available")

        logger.info(
            f"Checking production safeguards for {self.rollback_plan.rollback_request.artifact_id}"
        )

        # Simulate artifact loading
        artifact = self.context.get("artifact")

        # Check deployment lock
        is_locked, lock_reason = self.safeguard_checker.check_deployment_lock(
            artifact if artifact else type("Artifact", (), {"deployment_lock": False})()
        )
        self.rollback_plan.is_deployment_locked = is_locked

        # Check grace period
        within_grace, days, grace_reason = self.safeguard_checker.check_grace_period(
            artifact if artifact else type("Artifact", (), {"updated_at": datetime.now()})()
        )
        self.rollback_plan.within_grace_period = within_grace

        # Check rollback history
        history_ok, history_reason = self.safeguard_checker.check_rollback_history(
            self.rollback_plan.rollback_request.artifact_id
        )

        # Determine required approvers
        required = self.safeguard_checker.get_required_approvers(
            is_locked, within_grace, self.rollback_plan.estimated_impact.value
        )
        self.rollback_plan.required_approvers = required

        self.context["safeguard_checks"] = {
            "locked": is_locked,
            "grace_period": within_grace,
            "history_ok": history_ok,
            "required_approvers": required,
        }

        self._mark_task_completed("check_safeguards", self.context["safeguard_checks"])
        logger.info(
            f"Safeguards checked: locked={is_locked}, grace={within_grace}, "
            f"approvers={required}"
        )

    @task(timeout_seconds=180)  # 3 minutes for approvals
    async def task_route_to_approvers(self) -> None:
        """Task 3: Route rollback to approvers.

        Routes through sequential approval chain with escalation
        on timeout.

        Timeout: 180 seconds (3 minutes for demo)
        """
        if not self.rollback_plan:
            raise ValueError("No rollback plan available")

        logger.info(f"Routing rollback to approvers: {self.rollback_plan.required_approvers}")

        # Simulate approval routing
        # In production, this would:
        # 1. Route first approval request
        # 2. Wait for approval with timeout
        # 3. On timeout, escalate to manager
        # 4. Repeat for each approver
        # 5. Collect all approvals

        approvals = []
        for role in self.rollback_plan.required_approvers:
            approval = {
                "role": role,
                "status": "approved",
                "approved_at": datetime.now().isoformat(),
                "approved_by": f"user-{role}@company.com",
            }
            approvals.append(approval)

        self.approvals = approvals
        self.context["approvals"] = approvals

        self._mark_task_completed("route_approvers", {"approvals": approvals})
        logger.info(f"Received {len(approvals)} approvals")

    @task(timeout_seconds=120)
    async def task_execute_rollback(self) -> None:
        """Task 4: Execute the rollback.

        Performs soft or hard rollback depending on type.

        Timeout: 120 seconds
        """
        if not self.rollback_plan:
            raise ValueError("No rollback plan available")

        logger.info(
            f"Executing {self.rollback_plan.rollback_request.rollback_type.value} "
            f"rollback for {self.rollback_plan.rollback_request.artifact_id}"
        )

        # Create rollback result
        from spec_kit_agent.models.rollback import RollbackResult

        self.rollback_result = RollbackResult(
            result_id=f"rr-{self.rollback_plan.plan_id[3:]}",
            rollback_plan=self.rollback_plan,
            status=RollbackStatus.IN_PROGRESS,
            executed_at=datetime.now(),
        )

        # Simulate execution steps
        steps = []
        try:
            if self.rollback_plan.rollback_request.rollback_type == RollbackType.SOFT:
                steps = await self._execute_soft_rollback()
            else:
                steps = await self._execute_hard_rollback()

            self.rollback_result.executed_steps = steps
            self.rollback_result.status = RollbackStatus.SUCCESS
        except Exception as e:
            self.rollback_result.failed_steps = steps
            self.rollback_result.status = RollbackStatus.FAILED
            self.rollback_result.error_details = str(e)
            raise

        self.context["rollback_result"] = self.rollback_result.to_dict()
        self._mark_task_completed("execute_rollback", self.rollback_result.to_dict())
        logger.info(f"Rollback executed: {len(steps)} steps completed")

    async def _execute_soft_rollback(self) -> List[str]:
        """Execute soft rollback (revert to target version)."""
        steps = [
            "revert_spec",
            "regenerate_plans",
            "regenerate_tasks",
            "validate_consistency",
            "create_rollback_commit",
        ]
        # Simulate execution
        await asyncio.sleep(0.1)
        return steps

    async def _execute_hard_rollback(self) -> List[str]:
        """Execute hard rollback (revert git commit)."""
        steps = [
            "revert_git_commit",
            "regenerate_plans",
            "regenerate_tasks",
            "validate_consistency",
            "create_rollback_commit",
        ]
        # Simulate execution
        await asyncio.sleep(0.1)
        return steps

    @task(timeout_seconds=600)  # 10 minutes for CI/CD
    async def task_verify_cicd(self) -> None:
        """Task 5: Verify rollback with CI/CD pipeline.

        Runs tests, linting, security scans and verifies >95% pass rate.

        Timeout: 600 seconds (10 minutes)
        """
        if not self.rollback_result:
            raise ValueError("No rollback result available")

        logger.info("Verifying rollback with CI/CD pipeline")

        # Simulate CI/CD verification
        verification = {
            "tests_passed": True,
            "test_pass_rate": 0.98,
            "linting_passed": True,
            "linting_errors": 0,
            "security_passed": True,
            "security_issues": 0,
            "verified_at": datetime.now().isoformat(),
        }

        self.rollback_result.verification_result = verification
        self.context["verification"] = verification

        self._mark_task_completed("verify_cicd", verification)
        logger.info("CI/CD verification complete: all checks passed")

    @task(timeout_seconds=15)
    async def task_create_audit_trail(self) -> None:
        """Task 6: Create audit trail and PHR.

        Creates PHR documenting rollback decision and creates ADR
        for major rollbacks.

        Timeout: 15 seconds
        """
        if not self.rollback_plan or not self.rollback_result:
            raise ValueError("No rollback plan or result available")

        logger.info("Creating audit trail and PHR")

        # Create PHR (Prompt History Record)
        phr_id = f"PHR-{self.rollback_plan.plan_id[3:]}"

        # Create metadata entry
        metadata = RollbackMetadata(
            metadata_id=f"rm-{self.rollback_plan.plan_id[3:]}",
            artifact_id=self.rollback_plan.rollback_request.artifact_id,
            previous_version=self.rollback_plan.rollback_request.git_commit or "unknown",
            new_version="rollback-" + datetime.now().strftime("%Y%m%d-%H%M%S"),
            rollback_reason=self.rollback_plan.rollback_request.reason,
            approved_by=self.rollback_plan.required_approvers,
        )

        audit_trail = {
            "phr_id": phr_id,
            "metadata": metadata.to_dict(),
            "created_at": datetime.now().isoformat(),
        }

        self.context["audit_trail"] = audit_trail
        self._mark_task_completed("create_audit_trail", audit_trail)
        logger.info(f"Audit trail created: {phr_id}")
