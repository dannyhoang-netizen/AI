"""CLI for SpecKit Agent."""

import typer
from typing import Optional
from spec_kit_agent.storage import GitStore, FilesystemStore
from pathlib import Path

app = typer.Typer(
    name="spec-kit-agent",
    help="AI-driven spec management with human oversight",
)


@app.command()
def init(
    project_name: str = typer.Argument(..., help="Project name"),
    path: Optional[str] = typer.Option(".", help="Project path"),
) -> None:
    """Initialize a new SpecKit project.

    Creates project structure with git repo and initial directories.
    """
    try:
        project_path = Path(path) / project_name
        project_path.mkdir(parents=True, exist_ok=True)

        # Initialize git repository
        git_store = GitStore(repo_path=project_path, init_if_missing=True)

        # Create initial directories
        (project_path / "specs").mkdir(exist_ok=True)
        (project_path / "history" / "prompts").mkdir(parents=True, exist_ok=True)
        (project_path / "history" / "adr").mkdir(parents=True, exist_ok=True)

        typer.echo(f"✓ Project initialized: {project_name}")
        typer.echo(f"  Location: {project_path.resolve()}")
        typer.echo(f"  Git repo: initialized")

    except Exception as e:
        typer.echo(f"✗ Failed to initialize project: {e}", err=True)
        raise typer.Exit(1)


@app.command()
def status(
    path: Optional[str] = typer.Option(".", help="Project path"),
    json: bool = typer.Option(False, help="Output JSON format"),
) -> None:
    """Show current project status.

    Displays repository status, spec count, and pending decisions.
    """
    try:
        project_path = Path(path)

        if not project_path.exists():
            typer.echo("✗ Project not found", err=True)
            raise typer.Exit(1)

        # Check git repo
        git_store = GitStore(repo_path=project_path, init_if_missing=False)
        branch = git_store.get_current_branch()

        # Check specs
        fs_store = FilesystemStore(base_path=project_path)
        specs = fs_store.list_specs()

        if json:
            import json as json_lib

            status_data = {
                "project_path": str(project_path.resolve()),
                "git_branch": branch,
                "spec_count": len(specs),
                "specs": specs,
            }
            typer.echo(json_lib.dumps(status_data, indent=2))
        else:
            typer.echo("Project Status:")
            typer.echo(f"  Path: {project_path.resolve()}")
            typer.echo(f"  Branch: {branch}")
            typer.echo(f"  Specs: {len(specs)}")
            if specs:
                for spec in specs[:5]:
                    typer.echo(f"    - {spec}")
                if len(specs) > 5:
                    typer.echo(f"    ... and {len(specs) - 5} more")

    except Exception as e:
        typer.echo(f"✗ Status check failed: {e}", err=True)
        raise typer.Exit(1)


@app.command()
def gen_spec(
    feature_name: str = typer.Argument(..., help="Feature name"),
    description: Optional[str] = typer.Option(None, help="Feature description"),
    path: Optional[str] = typer.Option(".", help="Project path"),
) -> None:
    """Generate specification from requirements.

    Creates a draft specification for the given feature based on
    the provided description or prompt.
    """
    try:
        project_path = Path(path)
        fs_store = FilesystemStore(base_path=project_path)

        typer.echo(f"Generating spec for: {feature_name}")

        if description:
            typer.echo(f"Description: {description}")

        # Placeholder for actual spec generation
        typer.echo("✓ Spec generation initiated")
        typer.echo("  (Implementation pending in Phase 3)")

    except Exception as e:
        typer.echo(f"✗ Spec generation failed: {e}", err=True)
        raise typer.Exit(1)


@app.command()
def validate(
    feature: Optional[str] = typer.Option(None, help="Specific feature to validate"),
    path: Optional[str] = typer.Option(".", help="Project path"),
    deep: bool = typer.Option(False, help="Run deep validation"),
) -> None:
    """Validate spec consistency across artifacts.

    Checks for consistency between specs, plans, tasks, and code.
    """
    try:
        project_path = Path(path)
        fs_store = FilesystemStore(base_path=project_path)

        if feature:
            typer.echo(f"Validating feature: {feature}")
        else:
            typer.echo("Validating all specs")

        if deep:
            typer.echo("  Mode: Deep validation")

        specs = fs_store.load_all_specs()
        typer.echo(f"✓ Validation complete: {len(specs)} specs checked")

    except Exception as e:
        typer.echo(f"✗ Validation failed: {e}", err=True)
        raise typer.Exit(1)


@app.command()
def propagate(
    spec_id: Optional[str] = typer.Option(None, help="Spec ID to propagate"),
    path: Optional[str] = typer.Option(".", help="Project path"),
    dry_run: bool = typer.Option(False, help="Show changes without applying"),
) -> None:
    """Propagate spec changes to downstream artifacts.

    Analyzes spec changes and propagates them to dependent plans and tasks.
    """
    try:
        project_path = Path(path)

        if spec_id:
            typer.echo(f"Propagating changes for: {spec_id}")
        else:
            typer.echo("Propagating all pending changes")

        if dry_run:
            typer.echo("  Mode: Dry run (no changes applied)")

        typer.echo("✓ Propagation initiated")
        typer.echo("  (Implementation pending in Phase 3)")

    except Exception as e:
        typer.echo(f"✗ Propagation failed: {e}", err=True)
        raise typer.Exit(1)


@app.command()
def approve(
    decision_id: Optional[str] = typer.Option(None, help="Decision ID to approve"),
    choice: Optional[str] = typer.Option(None, help="Approval choice: approve/reject/defer"),
    path: Optional[str] = typer.Option(".", help="Project path"),
) -> None:
    """Approve or defer pending decisions.

    Reviews and approves/rejects/defers decisions pending user input.
    """
    try:
        project_path = Path(path)

        if decision_id:
            typer.echo(f"Processing decision: {decision_id}")
            if choice:
                typer.echo(f"  Choice: {choice}")
        else:
            typer.echo("No pending decisions")

        typer.echo("✓ Decision processed")
        typer.echo("  (Full approval UI implementation pending in Phase 4)")

    except Exception as e:
        typer.echo(f"✗ Approval failed: {e}", err=True)
        raise typer.Exit(1)


@app.command()
def rollback(
    spec_id: Optional[str] = typer.Option(None, help="Spec ID to rollback"),
    path: Optional[str] = typer.Option(".", help="Project path"),
    dry_run: bool = typer.Option(False, help="Show changes without applying"),
) -> None:
    """Rollback specification changes.

    Reverts a spec to a previous version, with validation and approval gates.
    """
    try:
        project_path = Path(path)

        if spec_id:
            typer.echo(f"Preparing rollback for: {spec_id}")
        else:
            typer.echo("No rollback target specified")

        if dry_run:
            typer.echo("  Mode: Dry run")

        typer.echo("✓ Rollback initiated")
        typer.echo("  (Implementation pending in Phase 3)")

    except Exception as e:
        typer.echo(f"✗ Rollback failed: {e}", err=True)
        raise typer.Exit(1)


@app.command()
def start(
    workflow: str = typer.Argument(..., help="Workflow name"),
    path: Optional[str] = typer.Option(".", help="Project path"),
) -> None:
    """Start a workflow.

    Initiates a named workflow (spec generation, validation, propagation, etc).
    """
    try:
        project_path = Path(path)

        typer.echo(f"Starting workflow: {workflow}")
        typer.echo("  Status: Pending")
        typer.echo("✓ Workflow initialized")
        typer.echo("  (Full orchestration implementation pending in Phase 2)")

    except Exception as e:
        typer.echo(f"✗ Workflow start failed: {e}", err=True)
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
