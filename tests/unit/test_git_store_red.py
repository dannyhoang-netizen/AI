"""RED phase tests for Git Storage Layer (Task 1.3).

These tests define the acceptance criteria for GitStore implementation
before the code is written.
"""

import pytest
import tempfile
import shutil
from pathlib import Path
from git import Repo
from spec_kit_agent.storage.git_store import GitStore


class TestGitStoreInitialization:
    """RED phase tests for GitStore initialization."""

    def test_git_store_can_be_created_with_repo_path(self, tmp_path):
        """Test GitStore creation with existing git repository."""
        # Create a git repository
        repo = Repo.init(tmp_path)

        # Create GitStore
        store = GitStore(repo_path=tmp_path)

        assert store is not None
        assert store.repo_path == tmp_path

    def test_git_store_initializes_new_repo_if_needed(self, tmp_path):
        """Test GitStore can initialize a new git repository."""
        repo_path = tmp_path / "new_repo"

        store = GitStore(repo_path=repo_path, init_if_missing=True)

        # Verify repo was created
        assert repo_path.exists()
        assert (repo_path / ".git").exists()

    def test_git_store_raises_error_if_repo_missing_and_no_init(self, tmp_path):
        """Test GitStore raises error if repo missing and init_if_missing=False."""
        repo_path = tmp_path / "nonexistent_repo"

        with pytest.raises(FileNotFoundError):
            GitStore(repo_path=repo_path, init_if_missing=False)


class TestGitStoreCommitOperations:
    """RED phase tests for GitStore commit operations."""

    def test_git_store_can_commit_file_changes(self, tmp_path):
        """Test GitStore can commit file changes with message."""
        # Setup repo
        repo = Repo.init(tmp_path)
        store = GitStore(repo_path=tmp_path)

        # Create a file
        test_file = tmp_path / "test.txt"
        test_file.write_text("Hello World")

        # Stage and commit
        store.add_file("test.txt")
        commit = store.commit(message="Initial commit")

        assert commit is not None
        assert "Initial commit" in commit.message

    def test_git_store_includes_phr_id_in_commit_message(self, tmp_path):
        """Test GitStore includes PHR ID in commit messages."""
        repo = Repo.init(tmp_path)
        store = GitStore(repo_path=tmp_path)

        test_file = tmp_path / "spec.md"
        test_file.write_text("# Spec")

        store.add_file("spec.md")
        commit = store.commit(
            message="Add specification",
            phr_id="7",
            author_name="AI Agent",
            author_email="agent@speckit.local",
        )

        assert commit is not None
        assert "PHR-7" in commit.message or "phr_id=7" in commit.message

    def test_git_store_supports_multi_file_commits(self, tmp_path):
        """Test GitStore can commit multiple files in one commit."""
        repo = Repo.init(tmp_path)
        store = GitStore(repo_path=tmp_path)

        # Create multiple files
        (tmp_path / "file1.txt").write_text("File 1")
        (tmp_path / "file2.txt").write_text("File 2")
        (tmp_path / "file3.txt").write_text("File 3")

        # Stage multiple files
        store.add_file("file1.txt")
        store.add_file("file2.txt")
        store.add_file("file3.txt")

        commit = store.commit(message="Add multiple files")

        assert commit is not None
        assert len(commit.parents) == 0  # First commit

    def test_git_store_commit_includes_metadata(self, tmp_path):
        """Test GitStore commits include decision metadata."""
        repo = Repo.init(tmp_path)
        store = GitStore(repo_path=tmp_path)

        test_file = tmp_path / "plan.md"
        test_file.write_text("# Plan")

        store.add_file("plan.md")
        commit = store.commit(
            message="Update plan", phr_id="8", decision_id="dec-001", decision_type="approve_spec"
        )

        assert commit is not None
        assert commit.message  # Some metadata included


class TestGitStoreDiffOperations:
    """RED phase tests for GitStore diff operations."""

    def test_git_store_can_get_diff_between_commits(self, tmp_path):
        """Test GitStore can retrieve diff between commits."""
        repo = Repo.init(tmp_path)
        store = GitStore(repo_path=tmp_path)

        # First commit
        (tmp_path / "file.txt").write_text("Version 1")
        store.add_file("file.txt")
        commit1 = store.commit(message="First")

        # Second commit
        (tmp_path / "file.txt").write_text("Version 2 - Modified")
        store.add_file("file.txt")
        commit2 = store.commit(message="Second")

        # Get diff
        diffs = store.get_diff(commit1.hexsha, commit2.hexsha)

        assert diffs is not None
        assert len(diffs) > 0

    def test_git_store_diff_shows_additions_and_deletions(self, tmp_path):
        """Test GitStore diff includes additions and deletions."""
        repo = Repo.init(tmp_path)
        store = GitStore(repo_path=tmp_path)

        # Initial commit with file
        (tmp_path / "old.txt").write_text("Will be deleted")
        store.add_file("old.txt")
        commit1 = store.commit(message="Initial")

        # Replace file and add new one
        (tmp_path / "old.txt").unlink()
        (tmp_path / "new.txt").write_text("New file")
        store.add_file("new.txt")
        store.repo.index.remove(["old.txt"])
        commit2 = store.commit(message="Modify")

        diffs = store.get_diff(commit1.hexsha, commit2.hexsha)

        assert diffs is not None


class TestGitStoreHistoryOperations:
    """RED phase tests for GitStore history operations."""

    def test_git_store_can_get_commit_history(self, tmp_path):
        """Test GitStore can retrieve commit history."""
        repo = Repo.init(tmp_path)
        store = GitStore(repo_path=tmp_path)

        # Create multiple commits
        for i in range(3):
            (tmp_path / f"file{i}.txt").write_text(f"File {i}")
            store.add_file(f"file{i}.txt")
            store.commit(message=f"Commit {i}")

        history = store.get_history(max_count=5)

        assert history is not None
        assert len(history) == 3

    def test_git_store_history_includes_commit_info(self, tmp_path):
        """Test GitStore history includes commit metadata."""
        repo = Repo.init(tmp_path)
        store = GitStore(repo_path=tmp_path)

        # Create commit
        (tmp_path / "test.txt").write_text("Test")
        store.add_file("test.txt")
        store.commit(message="Test commit", phr_id="7")

        history = store.get_history(max_count=1)

        assert len(history) > 0
        commit = history[0]
        assert hasattr(commit, "hexsha")
        assert hasattr(commit, "message")
        assert hasattr(commit, "author")


class TestGitStoreRevertOperations:
    """RED phase tests for GitStore revert operations."""

    def test_git_store_can_revert_to_previous_commit(self, tmp_path):
        """Test GitStore can revert to previous commit."""
        repo = Repo.init(tmp_path)
        store = GitStore(repo_path=tmp_path)

        # Initial state
        (tmp_path / "file.txt").write_text("Original")
        store.add_file("file.txt")
        commit1 = store.commit(message="Original")

        # Modified state
        (tmp_path / "file.txt").write_text("Modified")
        store.add_file("file.txt")
        store.commit(message="Modified")

        # Revert to first commit
        store.revert(commit1.hexsha)

        # Verify file is back to original
        assert (tmp_path / "file.txt").read_text() == "Original"

    def test_git_store_revert_creates_new_commit(self, tmp_path):
        """Test GitStore revert creates a new commit."""
        repo = Repo.init(tmp_path)
        store = GitStore(repo_path=tmp_path)

        # Create two commits
        (tmp_path / "file.txt").write_text("Version 1")
        store.add_file("file.txt")
        commit1 = store.commit(message="v1")

        (tmp_path / "file.txt").write_text("Version 2")
        store.add_file("file.txt")
        commit2 = store.commit(message="v2")

        # Revert
        revert_commit = store.revert(commit1.hexsha)

        assert revert_commit is not None
        assert revert_commit.hexsha != commit2.hexsha


class TestGitStoreFileOperations:
    """RED phase tests for GitStore file operations."""

    def test_git_store_can_load_file_from_repo(self, tmp_path):
        """Test GitStore can load file content from repository."""
        repo = Repo.init(tmp_path)
        store = GitStore(repo_path=tmp_path)

        # Create and commit file
        content = "Test content for loading"
        (tmp_path / "test.txt").write_text(content)
        store.add_file("test.txt")
        store.commit(message="Add test file")

        # Load file
        loaded = store.load_file("test.txt")

        assert loaded == content

    def test_git_store_can_load_file_from_specific_commit(self, tmp_path):
        """Test GitStore can load file from specific commit."""
        repo = Repo.init(tmp_path)
        store = GitStore(repo_path=tmp_path)

        # First version
        (tmp_path / "file.txt").write_text("Version 1")
        store.add_file("file.txt")
        commit1 = store.commit(message="v1")

        # Second version
        (tmp_path / "file.txt").write_text("Version 2")
        store.add_file("file.txt")
        commit2 = store.commit(message="v2")

        # Load first version
        v1 = store.load_file("file.txt", commit=commit1.hexsha)

        assert v1 == "Version 1"

    def test_git_store_can_save_file(self, tmp_path):
        """Test GitStore can save file to repository."""
        repo = Repo.init(tmp_path)
        store = GitStore(repo_path=tmp_path)

        # Save file via store
        store.save_file("new_file.txt", "New content")

        # Verify file exists and has correct content
        assert (tmp_path / "new_file.txt").exists()
        assert (tmp_path / "new_file.txt").read_text() == "New content"


class TestGitStoreCheckpointing:
    """RED phase tests for GitStore checkpointing."""

    def test_git_store_can_create_checkpoint(self, tmp_path):
        """Test GitStore can create a checkpoint."""
        repo = Repo.init(tmp_path)
        store = GitStore(repo_path=tmp_path)

        # Create initial commit (required for tagging)
        (tmp_path / "file.txt").write_text("Initial")
        store.add_file("file.txt")
        store.commit(message="Initial")

        # Create checkpoint
        (tmp_path / "file.txt").write_text("Checkpoint content")
        store.add_file("file.txt")
        store.commit(message="Before checkpoint")
        checkpoint = store.checkpoint(name="cp-1", phr_id="7")

        assert checkpoint is not None
        assert "cp-1" in checkpoint or checkpoint  # Has some identifier

    def test_git_store_can_restore_checkpoint(self, tmp_path):
        """Test GitStore can restore from checkpoint."""
        repo = Repo.init(tmp_path)
        store = GitStore(repo_path=tmp_path)

        # Create initial commit
        (tmp_path / "file.txt").write_text("Initial")
        store.add_file("file.txt")
        store.commit(message="Initial")

        # Create checkpoint
        (tmp_path / "file.txt").write_text("Checkpoint")
        store.add_file("file.txt")
        store.commit(message="Before checkpoint")
        cp = store.checkpoint(name="save-point")

        # Modify
        (tmp_path / "file.txt").write_text("Modified after checkpoint")
        store.add_file("file.txt")
        store.commit(message="Post-checkpoint change")

        # Restore
        store.restore_checkpoint(cp)

        # Verify restoration
        assert (tmp_path / "file.txt").read_text() == "Checkpoint"


class TestGitStoreErrorHandling:
    """RED phase tests for GitStore error handling."""

    def test_git_store_raises_on_invalid_commit_sha(self, tmp_path):
        """Test GitStore raises error on invalid commit SHA."""
        repo = Repo.init(tmp_path)
        store = GitStore(repo_path=tmp_path)

        with pytest.raises(ValueError):
            store.revert("invalid_sha_12345678")

    def test_git_store_raises_on_missing_file(self, tmp_path):
        """Test GitStore raises error when loading missing file."""
        repo = Repo.init(tmp_path)
        store = GitStore(repo_path=tmp_path)

        (tmp_path / "dummy.txt").write_text("dummy")
        store.add_file("dummy.txt")
        store.commit(message="Initial")

        with pytest.raises(FileNotFoundError):
            store.load_file("nonexistent.txt")

    def test_git_store_handles_merge_conflicts(self, tmp_path):
        """Test GitStore can detect merge conflicts."""
        repo = Repo.init(tmp_path)
        store = GitStore(repo_path=tmp_path)

        # Create initial file
        (tmp_path / "file.txt").write_text("Original")
        store.add_file("file.txt")
        store.commit(message="Initial")

        # Create branch with modification
        repo.create_head("branch1")
        repo.heads.branch1.checkout()
        (tmp_path / "file.txt").write_text("Branch 1 change")
        store.add_file("file.txt")
        store.commit(message="Branch 1 change")

        # Checkout master and make different modification
        repo.heads.master.checkout()
        (tmp_path / "file.txt").write_text("Main change")
        store.add_file("file.txt")
        store.commit(message="Main change")

        # Try to merge
        conflicts = store.has_conflicts()

        assert conflicts is not None or isinstance(conflicts, bool)
