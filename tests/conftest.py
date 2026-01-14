"""Pytest configuration and fixtures for SpecKit Agent tests."""

import pytest
import tempfile
from pathlib import Path
from unittest.mock import Mock


@pytest.fixture
def temp_dir():
    """Create a temporary directory for test artifacts."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def test_spec():
    """Sample spec for testing."""
    return {
        "id": "test-feature",
        "title": "Test Feature",
        "version": "1.0.0",
        "summary": "A test feature specification",
        "user_story": "As a user, I want to test features",
        "acceptance_criteria": [
            "Feature works correctly",
            "Tests pass",
        ],
        "constraints": ["Must be backwards compatible"],
        "dependencies": [],
        "status": "draft",
    }


@pytest.fixture
def test_plan():
    """Sample plan for testing."""
    return {
        "id": "test-feature-plan",
        "spec_id": "test-feature",
        "title": "Test Feature Implementation Plan",
        "version": "1.0.0",
        "sections": [
            {
                "title": "Architecture",
                "tasks": ["task-1", "task-2"],
            }
        ],
        "status": "draft",
    }


@pytest.fixture
def test_task():
    """Sample task for testing."""
    return {
        "id": "task-1",
        "plan_id": "test-feature-plan",
        "title": "Implement feature",
        "acceptance_criteria": [
            "Code written",
            "Tests pass",
        ],
        "estimated_effort": "3 days",
        "status": "pending",
    }


@pytest.fixture
def mock_git_store():
    """Mock GitStore for testing."""
    mock = Mock()
    mock.commit = Mock(return_value=True)
    mock.get_history = Mock(return_value=[])
    mock.get_diff = Mock(return_value="")
    mock.load_file = Mock(return_value="")
    mock.save_file = Mock(return_value=True)
    return mock


@pytest.fixture
def mock_filesystem_store():
    """Mock FilesystemStore for testing."""
    mock = Mock()
    mock.read_yaml = Mock(return_value={})
    mock.write_yaml = Mock(return_value=True)
    mock.read_spec = Mock(return_value={})
    mock.write_spec = Mock(return_value=True)
    return mock


@pytest.fixture
def mock_phr_store(temp_dir):
    """Create a real PHRStore with temp directory for testing."""
    from spec_kit_agent.storage import PHRStore

    return PHRStore(temp_dir)


@pytest.fixture
def orchestrator(mock_git_store, mock_filesystem_store, mock_phr_store):
    """Create a SpecKitOrchestrator with mocked stores."""
    from spec_kit_agent.orchestrator import SpecKitOrchestrator
    from spec_kit_agent.subsystems.spec_generation import SpecGenerationWorkflow

    return SpecKitOrchestrator(
        git_store=mock_git_store,
        filesystem_store=mock_filesystem_store,
        phr_store=mock_phr_store,
        spec_generation_workflow=SpecGenerationWorkflow(),
    )
