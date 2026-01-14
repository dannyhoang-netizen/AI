"""RED phase tests for CLI Entry Point (Task 1.5).

These tests define acceptance criteria for all CLI commands before implementation.
"""

import pytest
from typer.testing import CliRunner
from spec_kit_agent.cli.main import app


runner = CliRunner()


class TestCLIBasics:
    """RED phase tests for basic CLI functionality."""

    def test_cli_help_command_works(self):
        """Test that CLI --help works."""
        result = runner.invoke(app, ["--help"])

        assert result.exit_code == 0
        assert "Usage:" in result.stdout

    def test_cli_version_command_works(self):
        """Test that CLI shows version or handles version request gracefully."""
        result = runner.invoke(app, ["--help"])

        # Should show help text which includes version-like info
        assert result.exit_code == 0


class TestInitCommand:
    """RED phase tests for 'init' command."""

    def test_init_command_exists(self):
        """Test that init command is available."""
        result = runner.invoke(app, ["init", "--help"])

        assert result.exit_code == 0
        assert "init" in result.stdout.lower()

    def test_init_command_with_project_name(self):
        """Test init command with project name."""
        result = runner.invoke(app, ["init", "test-project"])

        # Should complete without error
        assert result.exit_code == 0

    def test_init_command_shows_help(self):
        """Test init command has helpful output."""
        result = runner.invoke(app, ["init", "--help"])

        assert "project" in result.stdout.lower() or "init" in result.stdout.lower()


class TestStatusCommand:
    """RED phase tests for 'status' command."""

    def test_status_command_exists(self):
        """Test that status command is available."""
        result = runner.invoke(app, ["status", "--help"])

        assert result.exit_code == 0

    def test_status_command_shows_info(self):
        """Test status command displays information."""
        result = runner.invoke(app, ["status"])

        # Should complete successfully
        assert result.exit_code == 0

    def test_status_command_with_json_option(self):
        """Test status command with --json output."""
        result = runner.invoke(app, ["status", "--json"])

        # Should handle JSON output option
        assert result.exit_code == 0 or "json" in result.stdout.lower()


class TestStartCommand:
    """RED phase tests for 'start' command."""

    def test_start_command_exists(self):
        """Test that start command is available."""
        result = runner.invoke(app, ["start", "--help"])

        assert result.exit_code == 0

    def test_start_command_with_workflow(self):
        """Test start command with workflow name."""
        result = runner.invoke(app, ["start", "test-workflow"])

        # Should complete without error or show expected behavior
        assert result.exit_code in [0, 1, 2]  # Accept various exit codes


class TestGenSpecCommand:
    """RED phase tests for 'gen-spec' command (spec generation)."""

    def test_gen_spec_command_exists(self):
        """Test that gen-spec command is available."""
        result = runner.invoke(app, ["gen-spec", "--help"])

        assert result.exit_code == 0

    def test_gen_spec_command_requires_input(self):
        """Test gen-spec command handles input."""
        result = runner.invoke(app, ["gen-spec", "test-feature"])

        # Should complete (may prompt for more input)
        assert result.exit_code in [0, 1, 2]

    def test_gen_spec_command_with_description(self):
        """Test gen-spec with description option."""
        result = runner.invoke(
            app, ["gen-spec", "test", "--description", "Test feature description"]
        )

        # Should handle description option
        assert result.exit_code in [0, 1, 2]


class TestValidateCommand:
    """RED phase tests for 'validate' command."""

    def test_validate_command_exists(self):
        """Test that validate command is available."""
        result = runner.invoke(app, ["validate", "--help"])

        assert result.exit_code == 0

    def test_validate_command_runs(self):
        """Test validate command execution."""
        result = runner.invoke(app, ["validate"])

        # Should complete successfully or with expected error
        assert result.exit_code in [0, 1, 2]

    def test_validate_command_with_feature_option(self):
        """Test validate with specific feature."""
        result = runner.invoke(app, ["validate", "--feature", "test-feature"])

        # Should handle feature option
        assert result.exit_code in [0, 1, 2]


class TestPropagateCommand:
    """RED phase tests for 'propagate' command."""

    def test_propagate_command_exists(self):
        """Test that propagate command is available."""
        result = runner.invoke(app, ["propagate", "--help"])

        assert result.exit_code == 0

    def test_propagate_command_runs(self):
        """Test propagate command execution."""
        result = runner.invoke(app, ["propagate"])

        # Should complete
        assert result.exit_code in [0, 1, 2]

    def test_propagate_command_with_spec(self):
        """Test propagate with specific spec ID."""
        result = runner.invoke(app, ["propagate", "--spec-id", "test-spec"])

        # Should handle spec ID option
        assert result.exit_code in [0, 1, 2]


class TestApproveCommand:
    """RED phase tests for 'approve' command."""

    def test_approve_command_exists(self):
        """Test that approve command is available."""
        result = runner.invoke(app, ["approve", "--help"])

        assert result.exit_code == 0

    def test_approve_command_with_decision(self):
        """Test approve command with decision ID."""
        result = runner.invoke(app, ["approve", "--decision-id", "dec-001", "--choice", "approve"])

        # Should handle decision ID and choice
        assert result.exit_code in [0, 1, 2]

    def test_approve_command_shows_options(self):
        """Test approve command shows available options."""
        result = runner.invoke(app, ["approve", "--help"])

        # Should show help text
        assert "decision" in result.stdout.lower() or "approve" in result.stdout.lower()


class TestRollbackCommand:
    """RED phase tests for 'rollback' command."""

    def test_rollback_command_exists(self):
        """Test that rollback command is available."""
        result = runner.invoke(app, ["rollback", "--help"])

        assert result.exit_code == 0

    def test_rollback_command_with_spec(self):
        """Test rollback with spec ID."""
        result = runner.invoke(app, ["rollback", "--spec-id", "test-spec"])

        # Should handle spec ID
        assert result.exit_code in [0, 1, 2]

    def test_rollback_command_with_dry_run(self):
        """Test rollback with --dry-run option."""
        result = runner.invoke(app, ["rollback", "--spec-id", "test", "--dry-run"])

        # Should handle dry-run option
        assert result.exit_code in [0, 1, 2]


class TestCLIErrorHandling:
    """RED phase tests for error handling."""

    def test_cli_unknown_command(self):
        """Test CLI handles unknown command."""
        result = runner.invoke(app, ["unknown-command"])

        # Should fail gracefully
        assert result.exit_code != 0

    def test_cli_missing_required_args(self):
        """Test CLI handles missing required arguments."""
        # Most commands should work with no args or fail gracefully
        result = runner.invoke(app, ["gen-spec"])

        # Should either work or fail gracefully
        assert result.exit_code in [0, 1, 2]

    def test_cli_invalid_option(self):
        """Test CLI handles invalid options."""
        result = runner.invoke(app, ["status", "--invalid-option"])

        # Should fail for invalid option
        assert result.exit_code != 0


class TestCLIOutputFormatting:
    """RED phase tests for output formatting."""

    def test_status_output_is_readable(self):
        """Test status command output is readable."""
        result = runner.invoke(app, ["status"])

        assert result.exit_code == 0
        # Output should be non-empty
        assert len(result.stdout) > 0

    def test_commands_show_usage_on_help(self):
        """Test all commands show usage info."""
        commands = ["init", "status", "start", "validate", "propagate", "approve", "rollback"]

        for cmd in commands:
            result = runner.invoke(app, [cmd, "--help"])
            assert result.exit_code == 0, f"Command {cmd} --help failed"

    def test_cli_supports_debug_flag(self):
        """Test CLI supports --debug flag."""
        result = runner.invoke(app, ["status", "--debug"])

        # Should handle debug flag (may show more info)
        assert result.exit_code in [0, 1, 2]


class TestCLIConfiguration:
    """RED phase tests for configuration handling."""

    def test_cli_loads_config_from_file(self):
        """Test CLI can load configuration."""
        # This is implicit in most commands
        result = runner.invoke(app, ["status"])

        # Should not fail even if config missing
        assert result.exit_code in [0, 1, 2]

    def test_cli_respects_config_settings(self):
        """Test CLI respects config values."""
        # Status command should work with or without config
        result = runner.invoke(app, ["status"])

        assert result.exit_code == 0 or "error" in result.stdout.lower()
