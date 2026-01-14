"""Smoke tests to verify project structure and imports."""

import pytest


def test_imports():
    """Test that core modules can be imported."""
    import spec_kit_agent

    assert spec_kit_agent.__version__ == "0.1.0"


def test_cli_imports():
    """Test that CLI module can be imported."""
    from spec_kit_agent.cli import main

    assert main.app is not None


def test_cli_help():
    """Test that CLI help command works."""
    from typer.testing import CliRunner
    from spec_kit_agent.cli.main import app

    runner = CliRunner()
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "spec-kit-agent" in result.stdout


def test_fixtures(test_spec, test_plan, test_task):
    """Test that pytest fixtures work correctly."""
    assert test_spec["id"] == "test-feature"
    assert test_plan["spec_id"] == "test-feature"
    assert test_task["plan_id"] == "test-feature-plan"
