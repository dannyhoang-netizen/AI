"""
Tests for Concurrent Approval Handler with Optimistic Locking

Tests concurrent approval scenarios:
- Optimistic locking with version mismatch detection
- Sequential lock enforcement
- Conflict detection and escalation
- Lock timeout and breaking
- Full audit trail
"""

import pytest
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock

from src.spec_kit_agent.approval.concurrent import (
    ConcurrentApprovalHandler,
    OptimisticLock,
    ConflictingApproval,
    ConflictResolution,
    ApprovalLockStatus,
    ConflictResolutionStatus,
    get_concurrent_approval_handler,
)


# ============================================================================
# FIXTURES
# ============================================================================


@pytest.fixture
def handler():
    """Create fresh ConcurrentApprovalHandler for each test."""
    return ConcurrentApprovalHandler()


@pytest.fixture
def decision_id():
    """Standard decision ID for tests."""
    return "decision_auth_v2"


@pytest.fixture
def approver_id():
    """Standard approver ID for tests."""
    return "architect_alice"


@pytest.fixture
def version_hash():
    """Standard git commit hash for tests."""
    return "abc123def456"


# ============================================================================
# OPTIMI STIC LOCK TESTS
# ============================================================================


class TestOptimisticLock:
    """Tests for OptimisticLock dataclass."""

    def test_lock_creation(self):
        """Test OptimisticLock creation with defaults."""
        lock = OptimisticLock(
            decision_id="dec1",
            version="v1",
            approver_id="user1",
            status=ApprovalLockStatus.LOCKED,
        )

        assert lock.decision_id == "dec1"
        assert lock.version == "v1"
        assert lock.approver_id == "user1"
        assert lock.status == ApprovalLockStatus.LOCKED
        assert lock.is_valid()

    def test_lock_expiration(self):
        """Test lock expiration after 30 minutes."""
        lock = OptimisticLock(
            decision_id="dec1",
            version="v1",
            approver_id="user1",
            status=ApprovalLockStatus.LOCKED,
        )

        # Initially not expired
        assert not lock.is_expired()

        # Set expiration to past
        lock.expires_at = datetime.utcnow() - timedelta(minutes=1)
        assert lock.is_expired()

    def test_lock_validity(self):
        """Test lock validity checks status and expiration."""
        lock = OptimisticLock(
            decision_id="dec1",
            version="v1",
            approver_id="user1",
            status=ApprovalLockStatus.LOCKED,
        )

        # Valid lock
        assert lock.is_valid()

        # Expired lock invalid
        lock.expires_at = datetime.utcnow() - timedelta(minutes=1)
        assert not lock.is_valid()

        # Released lock invalid
        lock.expires_at = datetime.utcnow() + timedelta(minutes=30)
        lock.status = ApprovalLockStatus.FREE
        assert not lock.is_valid()

    def test_lock_serialization(self):
        """Test lock to_dict serialization."""
        lock = OptimisticLock(
            decision_id="dec1",
            version="v1",
            approver_id="user1",
            status=ApprovalLockStatus.LOCKED,
        )

        data = lock.to_dict()

        assert data["decision_id"] == "dec1"
        assert data["version"] == "v1"
        assert data["approver_id"] == "user1"
        assert data["status"] == "locked"
        assert "acquired_at" in data
        assert "expires_at" in data


# ============================================================================
# LOCK ACQUISITION TESTS
# ============================================================================


class TestLockAcquisition:
    """Tests for acquiring approval locks."""

    def test_acquire_new_lock(self, handler, decision_id, approver_id, version_hash):
        """Test acquiring a new lock when none exists."""
        success, lock, error = handler.acquire_lock(decision_id, approver_id, version_hash)

        assert success
        assert lock is not None
        assert error is None
        assert lock.decision_id == decision_id
        assert lock.approver_id == approver_id
        assert lock.version == version_hash
        assert lock.status == ApprovalLockStatus.LOCKED

    def test_acquire_existing_lock_same_approver(
        self, handler, decision_id, approver_id, version_hash
    ):
        """Test same approver can refresh lock."""
        # Acquire initial lock
        success1, lock1, _ = handler.acquire_lock(decision_id, approver_id, version_hash)
        assert success1

        # Same approver refreshes lock
        success2, lock2, error = handler.acquire_lock(decision_id, approver_id, version_hash)

        assert success2
        assert error is None
        assert lock2 is not None
        assert lock2.approver_id == approver_id

    def test_concurrent_approver_conflict(self, handler, decision_id, approver_id, version_hash):
        """Test concurrent approver (different user) gets conflict."""
        # First approver acquires lock
        success1, _, _ = handler.acquire_lock(decision_id, approver_id, version_hash)
        assert success1

        # Different approver tries to acquire
        success2, lock, error = handler.acquire_lock(decision_id, "architect_bob", version_hash)

        assert not success2
        assert lock is None
        assert error is not None
        assert "conflict" in error.lower()
        assert approver_id in error

    def test_version_mismatch_expired_lock(self, handler, decision_id, approver_id, version_hash):
        """Test version mismatch when expired lock detected."""
        # Acquire lock and force expiration
        success1, lock1, _ = handler.acquire_lock(decision_id, approver_id, version_hash)
        lock1.expires_at = datetime.utcnow() - timedelta(minutes=1)

        # Different approver tries with different version
        success2, lock2, error = handler.acquire_lock(decision_id, "architect_bob", "xyz789")

        assert not success2
        assert error is not None
        assert "version mismatch" in error.lower()

    def test_acquire_after_expired_lock_same_version(
        self, handler, decision_id, approver_id, version_hash
    ):
        """Test acquiring expired lock with same version."""
        # Acquire and expire lock
        success1, lock1, _ = handler.acquire_lock(decision_id, approver_id, version_hash)
        lock1.expires_at = datetime.utcnow() - timedelta(minutes=1)

        # Different approver acquires with same version
        success2, lock2, error = handler.acquire_lock(decision_id, "architect_bob", version_hash)

        assert success2
        assert lock2 is not None
        assert lock2.approver_id == "architect_bob"


# ============================================================================
# LOCK RELEASE TESTS
# ============================================================================


class TestLockRelease:
    """Tests for releasing approval locks."""

    def test_release_lock(self, handler, decision_id, approver_id, version_hash):
        """Test releasing an active lock."""
        # Acquire lock
        handler.acquire_lock(decision_id, approver_id, version_hash)

        # Release it
        released = handler.release_lock(decision_id, approver_id)

        assert released
        lock = handler.get_lock(decision_id)
        assert lock.status == ApprovalLockStatus.FREE

    def test_release_nonexistent_lock(self, handler, decision_id, approver_id):
        """Test releasing lock that doesn't exist."""
        released = handler.release_lock(decision_id, approver_id)

        assert not released

    def test_release_lock_wrong_approver(self, handler, decision_id, approver_id, version_hash):
        """Test wrong approver cannot release lock."""
        # Acquire lock
        handler.acquire_lock(decision_id, approver_id, version_hash)

        # Wrong approver tries to release
        released = handler.release_lock(decision_id, "architect_bob")

        assert not released
        lock = handler.get_lock(decision_id)
        assert lock.status == ApprovalLockStatus.LOCKED


# ============================================================================
# SEQUENTIAL APPROVAL TESTS
# ============================================================================


class TestSequentialApproval:
    """Tests for sequential approval enforcement."""

    def test_register_sequential_approvers(self, handler, decision_id):
        """Test registering sequential approvers."""
        approvers = ["architect", "sre", "tech_lead"]
        handler.register_sequential_approvers(decision_id, approvers)

        # Verify registered
        seq = handler._sequential_approvers[decision_id]
        assert seq == approvers

    def test_enforce_sequential_first_approver(self, handler, decision_id):
        """Test first approver in sequence can proceed."""
        approvers = ["architect", "sre", "tech_lead"]
        handler.register_sequential_approvers(decision_id, approvers)

        allowed, reason = handler.enforce_sequential_approval(decision_id, "architect", 0)

        assert allowed
        assert reason is None

    def test_enforce_sequential_wrong_order(self, handler, decision_id):
        """Test second approver blocked if not in order."""
        approvers = ["architect", "sre", "tech_lead"]
        handler.register_sequential_approvers(decision_id, approvers)

        # Try second approver at position 0 (wrong)
        allowed, reason = handler.enforce_sequential_approval(decision_id, "sre", 0)

        assert not allowed
        assert reason is not None

    def test_enforce_sequential_blocking_previous(self, handler, decision_id, version_hash):
        """Test second approver blocked while first approver has lock."""
        approvers = ["architect", "sre", "tech_lead"]
        handler.register_sequential_approvers(decision_id, approvers)

        # First approver acquires lock
        handler.acquire_lock(decision_id, "architect", version_hash)

        # Second approver tries to proceed
        allowed, reason = handler.enforce_sequential_approval(decision_id, "sre", 1)

        assert not allowed
        assert "still approving" in reason.lower()


# ============================================================================
# CONFLICT DETECTION TESTS
# ============================================================================


class TestConflictDetection:
    """Tests for detecting concurrent approval conflicts."""

    def test_detect_conflict_version_mismatch(self, handler, decision_id):
        """Test detecting version mismatch conflict."""
        conflict = handler.detect_conflict(
            decision_id=decision_id,
            approver_id="architect_alice",
            expected_version="v1",
            actual_version="v2",
            action="approve",
        )

        assert conflict is not None
        assert conflict.decision_id == decision_id
        assert conflict.expected_version == "v1"
        assert conflict.actual_version == "v2"

    def test_detect_no_conflict_same_version(self, handler, decision_id):
        """Test no conflict when versions match."""
        conflict = handler.detect_conflict(
            decision_id=decision_id,
            approver_id="architect_alice",
            expected_version="v1",
            actual_version="v1",
            action="approve",
        )

        assert conflict is None

    def test_multiple_conflicts_tracked(self, handler, decision_id):
        """Test tracking multiple conflicts for same decision."""
        # First conflict
        handler.detect_conflict(decision_id, "user1", "v1", "v2", "approve")

        # Second conflict
        handler.detect_conflict(decision_id, "user2", "v1", "v3", "reject")

        conflicts = handler.get_conflicts(decision_id)
        assert len(conflicts) == 2


# ============================================================================
# CONFLICT ESCALATION TESTS
# ============================================================================


class TestConflictEscalation:
    """Tests for escalating conflicts to manager."""

    def test_escalate_conflict(self, handler, decision_id):
        """Test escalating conflict to manager."""
        conflict = handler.detect_conflict(decision_id, "architect_alice", "v1", "v2", "approve")

        resolution = handler.escalate_conflict(conflict, "manager_dave")

        assert resolution.status == ConflictResolutionStatus.ESCALATED
        assert resolution.escalated_to == "manager_dave"
        assert resolution.conflict_approval == conflict

    def test_resolve_conflict_approve(self, handler, decision_id):
        """Test manager resolving conflict with approval."""
        conflict = handler.detect_conflict(decision_id, "architect_alice", "v1", "v2", "approve")

        resolution = handler.escalate_conflict(conflict, "manager_dave")
        updated = handler.resolve_conflict(
            conflict.approval_id,
            "approve",
            "Conflict resolved: new version acceptable",
        )

        assert updated.status == ConflictResolutionStatus.APPROVED
        assert updated.resolution_action == "approve"
        assert "new version" in updated.resolution_rationale

    def test_resolve_conflict_reject(self, handler, decision_id):
        """Test manager resolving conflict with rejection."""
        conflict = handler.detect_conflict(decision_id, "architect_alice", "v1", "v2", "approve")

        resolution = handler.escalate_conflict(conflict, "manager_dave")
        updated = handler.resolve_conflict(
            conflict.approval_id,
            "reject",
            "Conflict rejected: breaking change detected",
        )

        assert updated.status == ConflictResolutionStatus.REJECTED
        assert updated.resolution_action == "reject"


# ============================================================================
# LOCK TIMEOUT TESTS
# ============================================================================


class TestLockTimeout:
    """Tests for lock timeout detection and breaking."""

    def test_check_lock_timeout_active(self, handler, decision_id, approver_id, version_hash):
        """Test lock timeout detection on active lock."""
        handler.acquire_lock(decision_id, approver_id, version_hash)
        lock = handler.get_lock(decision_id)

        # Set to expire in past
        lock.expires_at = datetime.utcnow() - timedelta(minutes=1)

        timed_out, reason = handler.check_lock_timeout(decision_id)

        assert timed_out
        assert reason is not None
        assert ">30 minutes" in reason or "30 minutes" in reason

    def test_check_lock_timeout_none(self, handler, decision_id):
        """Test timeout check on non-existent lock."""
        timed_out, reason = handler.check_lock_timeout(decision_id)

        assert not timed_out
        assert reason is None

    def test_break_lock(self, handler, decision_id, approver_id, version_hash):
        """Test forcibly breaking a lock."""
        handler.acquire_lock(decision_id, approver_id, version_hash)

        broken = handler.break_lock(decision_id)

        assert broken
        lock = handler.get_lock(decision_id)
        assert lock.status == ApprovalLockStatus.BROKEN

    def test_break_nonexistent_lock(self, handler, decision_id):
        """Test breaking lock that doesn't exist."""
        broken = handler.break_lock(decision_id)

        assert not broken


# ============================================================================
# AUDIT TRAIL TESTS
# ============================================================================


class TestAuditTrail:
    """Tests for generating audit trails."""

    def test_audit_trail_empty_decision(self, handler, decision_id):
        """Test audit trail for decision with no activity."""
        trail = handler.audit_trail(decision_id)

        assert trail["decision_id"] == decision_id
        assert trail["current_lock"] is None
        assert len(trail["conflicts"]) == 0
        assert trail["conflict_count"] == 0

    def test_audit_trail_with_lock(self, handler, decision_id, approver_id, version_hash):
        """Test audit trail includes active lock."""
        handler.acquire_lock(decision_id, approver_id, version_hash)

        trail = handler.audit_trail(decision_id)

        assert trail["current_lock"] is not None
        assert trail["current_lock"]["approver_id"] == approver_id

    def test_audit_trail_with_conflicts_and_resolutions(self, handler, decision_id):
        """Test audit trail includes conflicts and resolutions."""
        # Create conflicts
        conflict1 = handler.detect_conflict(decision_id, "user1", "v1", "v2", "approve")
        conflict2 = handler.detect_conflict(decision_id, "user2", "v1", "v3", "reject")

        # Escalate and resolve first conflict
        handler.escalate_conflict(conflict1, "manager")
        handler.resolve_conflict(conflict1.approval_id, "approve", "OK")

        trail = handler.audit_trail(decision_id)

        assert trail["conflict_count"] == 2
        assert trail["resolved_count"] == 1
        assert len(trail["conflicts"]) == 2


# ============================================================================
# SINGLETON PATTERN TESTS
# ============================================================================


class TestSingletonPattern:
    """Tests for ConcurrentApprovalHandler singleton."""

    def test_get_handler_singleton(self):
        """Test get_concurrent_approval_handler returns singleton."""
        handler1 = get_concurrent_approval_handler()
        handler2 = get_concurrent_approval_handler()

        assert handler1 is handler2


# ============================================================================
# INTEGRATION TESTS
# ============================================================================


class TestConcurrentApprovalIntegration:
    """Integration tests for full concurrent approval workflows."""

    def test_workflow_successful_sequential(self, handler, decision_id, version_hash):
        """Test successful sequential approval workflow."""
        approvers = ["architect", "sre", "tech_lead"]
        handler.register_sequential_approvers(decision_id, approvers)

        # Architect approves
        success, lock, _ = handler.acquire_lock(decision_id, "architect_alice", version_hash)
        assert success

        allowed, _ = handler.enforce_sequential_approval(decision_id, "architect", 0)
        assert allowed

        handler.release_lock(decision_id, "architect_alice")

        # SRE approves
        success, lock, _ = handler.acquire_lock(decision_id, "sre_bob", version_hash)
        assert success

        allowed, _ = handler.enforce_sequential_approval(decision_id, "sre", 1)
        assert allowed

    def test_workflow_concurrent_conflict_escalation(self, handler, decision_id):
        """Test concurrent approval conflict escalation."""
        # Approver 1 starts
        conflict = handler.detect_conflict(decision_id, "user1", "v1", "v2", "approve")
        assert conflict is not None

        # Escalate
        resolution = handler.escalate_conflict(conflict, "manager")
        assert resolution.status == ConflictResolutionStatus.ESCALATED

        # Manager resolves
        updated = handler.resolve_conflict(conflict.approval_id, "approve", "Version acceptable")
        assert updated.status == ConflictResolutionStatus.APPROVED

    def test_workflow_lock_timeout_escalation(self, handler, decision_id, version_hash):
        """Test lock timeout escalation."""
        # Acquire lock
        handler.acquire_lock(decision_id, "architect", version_hash)
        lock = handler.get_lock(decision_id)

        # Expire lock
        lock.expires_at = datetime.utcnow() - timedelta(minutes=1)

        # Check timeout
        timed_out, escalation_reason = handler.check_lock_timeout(decision_id)
        assert timed_out
        assert escalation_reason is not None

        # Break lock
        handler.break_lock(decision_id)
        lock = handler.get_lock(decision_id)
        assert lock.status == ApprovalLockStatus.BROKEN


# ============================================================================
# EDGE CASE TESTS
# ============================================================================


class TestEdgeCases:
    """Tests for edge cases and boundary conditions."""

    def test_sequential_approval_no_registration(self, handler, decision_id):
        """Test sequential approval with no registered order."""
        allowed, reason = handler.enforce_sequential_approval(decision_id, "anyone", 0)

        assert allowed
        assert reason is None

    def test_conflict_resolution_not_found(self, handler):
        """Test resolving non-existent conflict."""
        resolution = handler.resolve_conflict("nonexistent_approval_id", "approve")

        assert resolution is None

    def test_multiple_locks_different_decisions(self, handler, version_hash):
        """Test managing locks for multiple decisions independently."""
        # Lock decision 1
        success1, lock1, _ = handler.acquire_lock("decision1", "user1", version_hash)
        assert success1

        # Lock decision 2
        success2, lock2, _ = handler.acquire_lock("decision2", "user2", version_hash)
        assert success2

        # Verify both locks exist
        assert handler.get_lock("decision1") is not None
        assert handler.get_lock("decision2") is not None

    def test_refresh_lock_multiple_times(self, handler, decision_id, approver_id, version_hash):
        """Test refreshing lock multiple times."""
        initial_acquired = datetime.utcnow()

        # Acquire initial
        success1, lock1, _ = handler.acquire_lock(decision_id, approver_id, version_hash)
        assert success1

        # Refresh multiple times
        for _ in range(3):
            success, lock, _ = handler.acquire_lock(decision_id, approver_id, version_hash)
            assert success
            assert lock.acquired_at >= initial_acquired


# ============================================================================
# CONSISTENCY TESTS
# ============================================================================


class TestConsistency:
    """Tests for state consistency and invariants."""

    def test_lock_state_consistency(self, handler, decision_id, approver_id, version_hash):
        """Test lock state remains consistent through operations."""
        # Acquire
        success1, lock1, _ = handler.acquire_lock(decision_id, approver_id, version_hash)
        assert lock1.status == ApprovalLockStatus.LOCKED

        # Release
        handler.release_lock(decision_id, approver_id)
        lock2 = handler.get_lock(decision_id)
        assert lock2.status == ApprovalLockStatus.FREE

        # Acquire again
        success3, lock3, _ = handler.acquire_lock(decision_id, "user2", version_hash)
        assert success3
        assert lock3.status == ApprovalLockStatus.LOCKED

    def test_conflict_uniqueness(self, handler, decision_id):
        """Test each conflict has unique approval ID."""
        conflict1 = handler.detect_conflict(decision_id, "u1", "v1", "v2", "approve")
        conflict2 = handler.detect_conflict(decision_id, "u2", "v1", "v2", "approve")

        assert conflict1.approval_id != conflict2.approval_id
        assert len(handler.get_conflicts(decision_id)) == 2
