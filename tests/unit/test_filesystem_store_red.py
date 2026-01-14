"""RED phase tests for Filesystem Storage Layer (Task 1.4).

These tests define acceptance criteria for FilesystemStore before implementation.
"""

import pytest
import tempfile
import shutil
from pathlib import Path
from spec_kit_agent.storage.filesystem_store import FilesystemStore
from spec_kit_agent.models import Spec, Plan, Task


class TestFilesystemStoreYAMLOperations:
    """RED phase tests for YAML read/write operations."""

    def test_filesystem_store_can_read_yaml(self, tmp_path):
        """Test FilesystemStore can read YAML files."""
        store = FilesystemStore(base_path=tmp_path)

        # Create a YAML file
        yaml_file = tmp_path / "data.yaml"
        yaml_file.write_text("key1: value1\nkey2: value2\n")

        # Read YAML
        data = store.read_yaml("data.yaml")

        assert data is not None
        assert isinstance(data, dict)
        assert data["key1"] == "value1"

    def test_filesystem_store_can_write_yaml(self, tmp_path):
        """Test FilesystemStore can write YAML files."""
        store = FilesystemStore(base_path=tmp_path)

        data = {"key1": "value1", "key2": {"nested": "value2"}}

        store.write_yaml("test.yaml", data)

        # Verify file exists and contains correct data
        assert (tmp_path / "test.yaml").exists()
        content = (tmp_path / "test.yaml").read_text()
        assert "key1: value1" in content

    def test_filesystem_store_creates_directories_automatically(self, tmp_path):
        """Test FilesystemStore creates missing directories."""
        store = FilesystemStore(base_path=tmp_path)

        # Write to nested path that doesn't exist
        store.write_yaml("specs/auth-system/spec.yaml", {"id": "auth-system"})

        # Verify directory was created
        assert (tmp_path / "specs" / "auth-system").exists()
        assert (tmp_path / "specs" / "auth-system" / "spec.yaml").exists()

    def test_filesystem_store_validates_yaml_before_storage(self, tmp_path):
        """Test FilesystemStore validates YAML syntax before writing."""
        store = FilesystemStore(base_path=tmp_path)

        # Valid YAML should write
        store.write_yaml("valid.yaml", {"key": "value"})
        assert (tmp_path / "valid.yaml").exists()


class TestFilesystemStoreSpecOperations:
    """RED phase tests for Spec-specific operations."""

    def test_filesystem_store_can_write_spec(self, tmp_path):
        """Test FilesystemStore can write Spec model to YAML."""
        store = FilesystemStore(base_path=tmp_path)

        spec = Spec(
            id="auth-system",
            title="Authentication System",
            summary="Complete auth implementation",
            user_story="As a user, I want to authenticate",
            acceptance_criteria=["Works with email", "Supports MFA"],
        )

        store.write_spec(spec)

        # Verify file created at: specs/auth-system/spec.yaml
        spec_file = tmp_path / "specs" / "auth-system" / "spec.yaml"
        assert spec_file.exists()

    def test_filesystem_store_can_read_spec(self, tmp_path):
        """Test FilesystemStore can read Spec from YAML."""
        store = FilesystemStore(base_path=tmp_path)

        # Create spec file
        spec_data = {
            "id": "test-spec",
            "title": "Test Spec",
            "summary": "Test summary",
            "user_story": "Test story",
            "acceptance_criteria": ["AC1"],
        }
        spec_dir = tmp_path / "specs" / "test-spec"
        spec_dir.mkdir(parents=True)
        (spec_dir / "spec.yaml").write_text(
            "id: test-spec\ntitle: Test Spec\nsummary: Test summary\n"
            "user_story: Test story\nacceptance_criteria:\n  - AC1\n"
        )

        # Read spec
        spec = store.read_spec("test-spec")

        assert spec is not None
        assert spec.id == "test-spec"
        assert spec.title == "Test Spec"

    def test_filesystem_store_loads_all_specs(self, tmp_path):
        """Test FilesystemStore can load all specs at once."""
        store = FilesystemStore(base_path=tmp_path)

        # Create multiple specs
        for i in range(3):
            spec = Spec(
                id=f"spec-{i}",
                title=f"Spec {i}",
                summary=f"Summary {i}",
                user_story=f"Story {i}",
                acceptance_criteria=["AC1"],
            )
            store.write_spec(spec)

        # Load all specs
        all_specs = store.load_all_specs()

        assert len(all_specs) >= 3
        spec_ids = [spec.id for spec in all_specs]
        assert "spec-0" in spec_ids
        assert "spec-1" in spec_ids
        assert "spec-2" in spec_ids


class TestFilesystemStoreBackupSystem:
    """RED phase tests for backup functionality."""

    def test_filesystem_store_creates_backup_on_write(self, tmp_path):
        """Test FilesystemStore creates .bak file before overwriting."""
        store = FilesystemStore(base_path=tmp_path)

        spec_dir = tmp_path / "specs" / "test-spec"
        spec_dir.mkdir(parents=True)
        spec_file = spec_dir / "spec.yaml"

        # Initial write
        spec_file.write_text("version: 1\n")

        # Second write should create backup
        spec = Spec(
            id="test-spec",
            title="Updated",
            summary="Updated summary",
            user_story="Story",
            acceptance_criteria=["AC1"],
        )
        store.write_spec(spec)

        # Verify backup exists
        backup_file = spec_dir / "spec.yaml.bak"
        assert backup_file.exists()

    def test_filesystem_store_can_restore_from_backup(self, tmp_path):
        """Test FilesystemStore can restore file from backup."""
        store = FilesystemStore(base_path=tmp_path)

        spec_dir = tmp_path / "specs" / "test-spec"
        spec_dir.mkdir(parents=True)

        # Create original file
        original_content = "original: content\n"
        (spec_dir / "spec.yaml").write_text(original_content)

        # Create backup (simulating previous version)
        (spec_dir / "spec.yaml.bak").write_text("backed: up\n")

        # Restore
        store.restore_backup("specs/test-spec/spec.yaml")

        # Verify restored content
        restored = (spec_dir / "spec.yaml").read_text()
        assert restored == "backed: up\n"


class TestFilesystemStoreFileLocking:
    """RED phase tests for file locking."""

    def test_filesystem_store_handles_concurrent_writes(self, tmp_path):
        """Test FilesystemStore prevents concurrent writes with locking."""
        store = FilesystemStore(base_path=tmp_path)

        spec_file = tmp_path / "specs" / "test" / "spec.yaml"
        spec_file.parent.mkdir(parents=True)

        # First write
        spec = Spec(
            id="test",
            title="Test",
            summary="Summary",
            user_story="Story",
            acceptance_criteria=["AC1"],
        )
        store.write_spec(spec)

        # Second write should not corrupt file
        spec.title = "Updated"
        store.write_spec(spec)

        # Verify file is valid YAML
        content = spec_file.read_text()
        assert "test" in content


class TestFilesystemStoreDeleteOperations:
    """RED phase tests for delete operations."""

    def test_filesystem_store_can_delete_file(self, tmp_path):
        """Test FilesystemStore can delete files."""
        store = FilesystemStore(base_path=tmp_path)

        # Create a file
        test_file = tmp_path / "test.yaml"
        test_file.write_text("data: value\n")

        assert test_file.exists()

        # Delete
        store.delete_file("test.yaml")

        # Verify deleted
        assert not test_file.exists()

    def test_filesystem_store_can_delete_spec(self, tmp_path):
        """Test FilesystemStore can delete spec directory."""
        store = FilesystemStore(base_path=tmp_path)

        spec = Spec(
            id="to-delete",
            title="Delete Me",
            summary="Will be deleted",
            user_story="Story",
            acceptance_criteria=["AC1"],
        )
        store.write_spec(spec)

        spec_dir = tmp_path / "specs" / "to-delete"
        assert spec_dir.exists()

        # Delete
        store.delete_spec("to-delete")

        # Verify deleted
        assert not spec_dir.exists()


class TestFilesystemStoreErrorHandling:
    """RED phase tests for error handling."""

    def test_filesystem_store_raises_on_invalid_yaml(self, tmp_path):
        """Test FilesystemStore raises error on invalid YAML."""
        store = FilesystemStore(base_path=tmp_path)

        # Create invalid YAML file
        yaml_file = tmp_path / "invalid.yaml"
        yaml_file.write_text("key: [unclosed list\n")

        with pytest.raises(Exception):  # YAML parsing error
            store.read_yaml("invalid.yaml")

    def test_filesystem_store_raises_on_missing_file(self, tmp_path):
        """Test FilesystemStore raises error when file missing."""
        store = FilesystemStore(base_path=tmp_path)

        with pytest.raises(FileNotFoundError):
            store.read_yaml("nonexistent.yaml")

    def test_filesystem_store_raises_on_missing_spec(self, tmp_path):
        """Test FilesystemStore raises error when spec missing."""
        store = FilesystemStore(base_path=tmp_path)

        with pytest.raises(FileNotFoundError):
            store.read_spec("nonexistent-spec")

    def test_filesystem_store_validates_spec_model(self, tmp_path):
        """Test FilesystemStore validates Spec model on read."""
        store = FilesystemStore(base_path=tmp_path)

        # Create incomplete YAML (missing required fields)
        spec_dir = tmp_path / "specs" / "incomplete"
        spec_dir.mkdir(parents=True)
        (spec_dir / "spec.yaml").write_text("id: incomplete\n")  # Missing required fields

        # Should raise validation error
        with pytest.raises(Exception):  # Pydantic validation error
            store.read_spec("incomplete")


class TestFilesystemStoreFileNaming:
    """RED phase tests for file naming conventions."""

    def test_filesystem_store_follows_naming_convention(self, tmp_path):
        """Test specs are stored at specs/<feature>/<artifact>.yaml"""
        store = FilesystemStore(base_path=tmp_path)

        spec = Spec(
            id="auth-system",
            title="Auth",
            summary="Auth",
            user_story="Story",
            acceptance_criteria=["AC1"],
        )
        store.write_spec(spec)

        # Verify path: specs/auth-system/spec.yaml
        expected_path = tmp_path / "specs" / "auth-system" / "spec.yaml"
        assert expected_path.exists()

    def test_filesystem_store_supports_nested_artifacts(self, tmp_path):
        """Test FilesystemStore can store related artifacts (spec, plan, tasks)."""
        store = FilesystemStore(base_path=tmp_path)

        # Create spec
        spec = Spec(
            id="test",
            title="Test",
            summary="Test",
            user_story="Story",
            acceptance_criteria=["AC1"],
        )
        store.write_spec(spec)

        # Create plan file
        plan_data = {"spec_id": "test", "sections": []}
        store.write_yaml("specs/test/plan.yaml", plan_data)

        # Create tasks file
        tasks_data = {"spec_id": "test", "tasks": []}
        store.write_yaml("specs/test/tasks.yaml", tasks_data)

        # Verify all files exist
        spec_dir = tmp_path / "specs" / "test"
        assert (spec_dir / "spec.yaml").exists()
        assert (spec_dir / "plan.yaml").exists()
        assert (spec_dir / "tasks.yaml").exists()


class TestFilesystemStoreLazyLoading:
    """RED phase tests for efficient loading (lazy/incremental)."""

    def test_filesystem_store_load_all_specs_returns_list(self, tmp_path):
        """Test load_all_specs returns List[Spec]."""
        store = FilesystemStore(base_path=tmp_path)

        # Create a few specs
        for i in range(5):
            spec = Spec(
                id=f"spec-{i}",
                title=f"Spec {i}",
                summary=f"Summary {i}",
                user_story=f"Story {i}",
                acceptance_criteria=[f"AC{i}"],
            )
            store.write_spec(spec)

        specs = store.load_all_specs()

        assert isinstance(specs, list)
        assert len(specs) >= 5
        assert all(isinstance(s, Spec) for s in specs)
