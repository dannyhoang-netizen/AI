"""Git Storage Layer for SpecKit Agent.

Provides git-based repository operations for version control and audit trail.
"""

from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime
from git import Repo, GitCommandError, Actor
import re
import json


class GitStore:
    """Git-based storage layer for specification artifacts.

    Supports:
    - Repository initialization and management
    - Atomic commits with metadata (PHR ID, decision info)
    - Diff and history retrieval
    - Revert and rollback operations
    - Checkpointing and restoration
    - Merge conflict detection
    """

    def __init__(
        self,
        repo_path: Path,
        init_if_missing: bool = False,
        author_name: str = "SpecKit Agent",
        author_email: str = "agent@speckit.local",
    ):
        """Initialize GitStore with repository path.

        Args:
            repo_path: Path to git repository
            init_if_missing: Whether to initialize new repo if missing
            author_name: Default commit author name
            author_email: Default commit author email

        Raises:
            FileNotFoundError: If repo doesn't exist and init_if_missing=False
        """
        self.repo_path = Path(repo_path)
        self.author_name = author_name
        self.author_email = author_email

        # Initialize or verify repository
        if not (self.repo_path / ".git").exists():
            if not init_if_missing:
                raise FileNotFoundError(f"Git repository not found at {self.repo_path}")
            self.repo_path.mkdir(parents=True, exist_ok=True)
            self.repo = Repo.init(self.repo_path)
        else:
            self.repo = Repo(self.repo_path)

    def add_file(self, file_path: str) -> None:
        """Stage file for commit.

        Args:
            file_path: Relative path to file from repo root
        """
        self.repo.index.add([file_path])

    def commit(
        self,
        message: str,
        phr_id: Optional[str] = None,
        decision_id: Optional[str] = None,
        decision_type: Optional[str] = None,
        author_name: Optional[str] = None,
        author_email: Optional[str] = None,
    ) -> Any:
        """Create commit with optional metadata.

        Args:
            message: Commit message
            phr_id: Prompt History Record ID
            decision_id: Decision ID
            decision_type: Decision type
            author_name: Override default author name
            author_email: Override default author email

        Returns:
            Commit object
        """
        # Build commit message with metadata
        commit_msg = message
        if phr_id:
            commit_msg += f"\n\nPHR-{phr_id}"
        if decision_id:
            commit_msg += f"\nDecision-ID: {decision_id}"
        if decision_type:
            commit_msg += f"\nDecision-Type: {decision_type}"

        # Create actor
        actor = Actor(
            author_name or self.author_name,
            author_email or self.author_email,
        )

        # Commit
        commit = self.repo.index.commit(commit_msg, author=actor, committer=actor)
        return commit

    def get_diff(self, from_commit: str, to_commit: str) -> List[str]:
        """Get diff between two commits.

        Args:
            from_commit: Source commit SHA
            to_commit: Target commit SHA

        Returns:
            List of diff lines
        """
        try:
            diffs = self.repo.commit(from_commit).diff(to_commit)
            result = []
            for diff in diffs:
                result.append(f"{diff.a_path} -> {diff.b_path}")
            return result
        except GitCommandError as e:
            raise ValueError(f"Invalid commit SHA: {e}")

    def get_history(self, max_count: int = 50, path: Optional[str] = None) -> List[Any]:
        """Get commit history.

        Args:
            max_count: Maximum number of commits to retrieve
            path: Optional file path to limit history to

        Returns:
            List of commit objects
        """
        commits = list(self.repo.iter_commits(max_count=max_count))
        return commits

    def revert(self, target_commit: str, new_commit: bool = True) -> Optional[Any]:
        """Revert to specific commit.

        Args:
            target_commit: Commit SHA to revert to
            new_commit: Whether to create new commit for revert

        Returns:
            New commit object (if new_commit=True) or None

        Raises:
            ValueError: If invalid commit SHA
        """
        try:
            if new_commit:
                # Create revert commit
                self.repo.head.reset(target_commit, index=True, working_tree=True)
                actor = Actor(self.author_name, self.author_email)
                commit = self.repo.index.commit(
                    f"Revert to {target_commit[:8]}",
                    author=actor,
                    committer=actor,
                )
                return commit
            else:
                # Just reset without new commit
                self.repo.head.reset(target_commit, index=True, working_tree=True)
                return None
        except GitCommandError as e:
            raise ValueError(f"Invalid commit SHA: {target_commit}") from e

    def load_file(
        self,
        file_path: str,
        commit: Optional[str] = None,
    ) -> str:
        """Load file content from repository.

        Args:
            file_path: Path to file in repo
            commit: Optional specific commit SHA (default: HEAD)

        Returns:
            File content as string

        Raises:
            FileNotFoundError: If file doesn't exist
        """
        try:
            if commit:
                blob = self.repo.commit(commit).tree / file_path
                return blob.data_stream.read().decode("utf-8")
            else:
                file_full_path = self.repo_path / file_path
                if not file_full_path.exists():
                    raise FileNotFoundError(f"File not found: {file_path}")
                return file_full_path.read_text()
        except GitCommandError as e:
            raise FileNotFoundError(f"File not found in repository: {file_path}") from e

    def save_file(self, file_path: str, content: str) -> None:
        """Save file to repository.

        Args:
            file_path: Path to file in repo
            content: File content
        """
        full_path = self.repo_path / file_path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_text(content)

    def checkpoint(
        self,
        name: str,
        phr_id: Optional[str] = None,
    ) -> str:
        """Create a checkpoint (tag) at current state.

        Args:
            name: Checkpoint name
            phr_id: Optional PHR ID to include in tag message

        Returns:
            Tag SHA or identifier
        """
        # Format tag name without invalid characters (no colons)
        timestamp = datetime.now().isoformat().replace(":", "-")
        tag_name = f"checkpoint-{name}-{timestamp}"
        message = f"Checkpoint: {name}"
        if phr_id:
            message += f" (PHR-{phr_id})"

        tag = self.repo.create_tag(tag_name, message=message)
        return tag_name

    def restore_checkpoint(self, checkpoint: str) -> None:
        """Restore from checkpoint.

        Args:
            checkpoint: Checkpoint name/tag
        """
        try:
            tag = self.repo.tag(checkpoint)
            self.repo.head.reset(tag.commit.hexsha, index=True, working_tree=True)
        except (GitCommandError, IndexError) as e:
            raise ValueError(f"Invalid checkpoint: {checkpoint}") from e

    def has_conflicts(self) -> bool:
        """Check if repository has merge conflicts.

        Returns:
            True if conflicts exist
        """
        try:
            # Check for conflict markers in uncommitted changes
            for item in self.repo.index.diff("HEAD"):
                if item.a_blob and item.b_blob:
                    content = item.a_blob.data_stream.read().decode("utf-8", errors="ignore")
                    if "<<<<<<< HEAD" in content:
                        return True
            return False
        except GitCommandError:
            # No HEAD yet (empty repo)
            return False

    def get_status(self) -> Dict[str, Any]:
        """Get repository status.

        Returns:
            Dict with staged, unstaged, untracked files
        """
        status = self.repo.git.status(porcelain=True)
        staged = []
        unstaged = []
        untracked = []

        for line in status.split("\n"):
            if not line:
                continue
            code = line[:2]
            path = line[3:]

            if code[0] in ("A", "M", "D", "R"):
                staged.append(path)
            elif code[1] in ("M", "D"):
                unstaged.append(path)
            elif code == "??":
                untracked.append(path)

        return {
            "staged": staged,
            "unstaged": unstaged,
            "untracked": untracked,
        }

    def get_current_branch(self) -> str:
        """Get current branch name.

        Returns:
            Current branch name
        """
        try:
            return self.repo.active_branch.name
        except TypeError:
            # Detached HEAD
            return self.repo.head.commit.hexsha[:8]

    def save_checkpoint(
        self,
        checkpoint: Any,
        workflow_id: str,
        message: str,
    ) -> Optional[str]:
        """Save workflow checkpoint to git.

        Args:
            checkpoint: Checkpoint instance with workflow state
            workflow_id: Unique workflow identifier
            message: Commit message

        Returns:
            Commit SHA hash if successful, None otherwise
        """
        try:
            checkpoint_path = f"checkpoints/{workflow_id}/checkpoint.json"
            checkpoint_dict = checkpoint.to_dict()
            content = json.dumps(checkpoint_dict, indent=2, default=str)

            # Save checkpoint file
            self.save_file(checkpoint_path, content)

            # Stage and commit the checkpoint file
            self.add_file(checkpoint_path)
            commit = self.commit(f"Checkpoint: {workflow_id} - {message}")

            # Get commit SHA
            return commit.hexsha if commit else None

        except Exception as exc:
            return None

    def load_checkpoint(self, workflow_id: str) -> Optional[Any]:
        """Load workflow checkpoint from git.

        Args:
            workflow_id: Unique workflow identifier

        Returns:
            Checkpoint instance if found, None otherwise
        """
        try:
            from spec_kit_agent.orchestrator.checkpoint import Checkpoint

            checkpoint_path = f"checkpoints/{workflow_id}/checkpoint.json"
            content = self.load_file(checkpoint_path)

            if content is None:
                return None

            checkpoint_dict = json.loads(content)
            return Checkpoint.from_dict(checkpoint_dict)

        except Exception:
            return None

    def file_exists_in_git(self, file_path: str) -> bool:
        """Check if file exists in git.

        Args:
            file_path: Path to file in repo

        Returns:
            True if file exists, False otherwise
        """
        try:
            self.repo.odb.stream(self.repo.head.commit.tree[file_path].binsha)
            return True
        except (KeyError, AttributeError):
            return False

    def list_checkpoints(self, workflow_id: str) -> List[Any]:
        """List all checkpoints for a workflow.

        Args:
            workflow_id: Unique workflow identifier

        Returns:
            List of Checkpoint instances
        """
        try:
            from spec_kit_agent.orchestrator.checkpoint import Checkpoint

            checkpoints = []
            checkpoint_dir = f"checkpoints/{workflow_id}"

            # Try to find checkpoint file
            checkpoint_path = f"{checkpoint_dir}/checkpoint.json"
            content = self.load_file(checkpoint_path)

            if content:
                checkpoint_dict = json.loads(content)
                checkpoints.append(Checkpoint.from_dict(checkpoint_dict))

            return checkpoints

        except Exception:
            return []
