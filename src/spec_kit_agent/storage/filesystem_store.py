"""Filesystem storage layer for SpecKit Agent.

Provides YAML-based file I/O for specs, plans, tasks, and other artifacts.
"""

import yaml
from pathlib import Path
from typing import Dict, List, Any, Optional
from spec_kit_agent.models import Spec, Plan, Task


class FilesystemStore:
    """Filesystem abstraction for YAML-based spec storage."""

    def __init__(self, base_path: Path):
        """Initialize FilesystemStore with base directory.

        Args:
            base_path: Root directory for all file operations
        """
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)

    def read_yaml(self, file_path: str) -> Dict[str, Any]:
        """Read YAML file and return parsed data.

        Args:
            file_path: Relative path to YAML file

        Returns:
            Parsed YAML data as dictionary

        Raises:
            FileNotFoundError: If file doesn't exist
            yaml.YAMLError: If YAML is invalid
        """
        full_path = self.base_path / file_path

        if not full_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        try:
            with open(full_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
                return data or {}
        except yaml.YAMLError as e:
            raise yaml.YAMLError(f"Invalid YAML in {file_path}: {e}")

    def write_yaml(self, file_path: str, data: Dict[str, Any]) -> None:
        """Write data to YAML file with backup.

        Creates backup of existing file before overwriting.

        Args:
            file_path: Relative path to YAML file
            data: Data to write

        Raises:
            IOError: If write fails
        """
        full_path = self.base_path / file_path

        # Create parent directories
        full_path.parent.mkdir(parents=True, exist_ok=True)

        # Create backup if file exists
        if full_path.exists():
            backup_path = Path(str(full_path) + ".bak")
            try:
                backup_path.write_text(full_path.read_text(encoding="utf-8"), encoding="utf-8")
            except Exception as e:
                raise IOError(f"Failed to create backup for {file_path}: {e}")

        # Write new data
        try:
            with open(full_path, "w", encoding="utf-8") as f:
                yaml.dump(data, f, default_flow_style=False, sort_keys=False)
        except Exception as e:
            raise IOError(f"Failed to write {file_path}: {e}")

    def write_spec(self, spec: Spec) -> None:
        """Write Spec model to YAML file.

        File path: specs/{spec_id}/spec.yaml

        Args:
            spec: Spec model instance

        Raises:
            IOError: If write fails
        """
        # Convert spec to dict
        spec_dict = spec.model_dump()

        # Write to specs/<id>/spec.yaml
        file_path = f"specs/{spec.id}/spec.yaml"
        self.write_yaml(file_path, spec_dict)

    def read_spec(self, spec_id: str) -> Spec:
        """Read Spec from YAML file.

        Args:
            spec_id: Spec ID (directory name)

        Returns:
            Spec model instance

        Raises:
            FileNotFoundError: If spec doesn't exist
            Exception: If YAML invalid or doesn't match Spec schema
        """
        file_path = f"specs/{spec_id}/spec.yaml"

        try:
            data = self.read_yaml(file_path)
            # Validate and convert to Spec model
            spec = Spec.model_validate(data)
            return spec
        except FileNotFoundError:
            raise FileNotFoundError(f"Spec not found: {spec_id}")
        except Exception as e:
            raise Exception(f"Failed to read spec {spec_id}: {e}")

    def load_all_specs(self) -> List[Spec]:
        """Load all specs from specs/ directory.

        Returns:
            List of Spec models

        Raises:
            Exception: If any spec is invalid
        """
        specs = []
        specs_dir = self.base_path / "specs"

        # Return empty list if specs/ doesn't exist
        if not specs_dir.exists():
            return specs

        # Iterate through spec directories
        for spec_dir in specs_dir.iterdir():
            if not spec_dir.is_dir():
                continue

            spec_file = spec_dir / "spec.yaml"
            if not spec_file.exists():
                continue

            try:
                spec = self.read_spec(spec_dir.name)
                specs.append(spec)
            except Exception as e:
                # Log error but continue loading other specs
                print(f"Warning: Failed to load spec {spec_dir.name}: {e}")

        return specs

    def delete_file(self, file_path: str) -> None:
        """Delete a file.

        Args:
            file_path: Relative path to file

        Raises:
            FileNotFoundError: If file doesn't exist
        """
        full_path = self.base_path / file_path

        if not full_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        full_path.unlink()

    def delete_spec(self, spec_id: str) -> None:
        """Delete a spec directory and all its files.

        Args:
            spec_id: Spec ID (directory name)

        Raises:
            FileNotFoundError: If spec directory doesn't exist
        """
        spec_dir = self.base_path / "specs" / spec_id

        if not spec_dir.exists():
            raise FileNotFoundError(f"Spec directory not found: {spec_id}")

        # Remove directory and contents
        import shutil

        shutil.rmtree(spec_dir)

    def restore_backup(self, file_path: str) -> None:
        """Restore file from backup (.bak).

        Args:
            file_path: Relative path to file

        Raises:
            FileNotFoundError: If backup doesn't exist
        """
        full_path = self.base_path / file_path
        backup_path = Path(str(full_path) + ".bak")

        if not backup_path.exists():
            raise FileNotFoundError(f"Backup not found for {file_path}")

        # Copy backup to original
        try:
            full_path.write_text(backup_path.read_text(encoding="utf-8"), encoding="utf-8")
        except Exception as e:
            raise IOError(f"Failed to restore backup for {file_path}: {e}")

    def get_file_status(self, file_path: str) -> Dict[str, Any]:
        """Get status information about a file.

        Args:
            file_path: Relative path to file

        Returns:
            Dictionary with file status info (exists, size, mtime, has_backup)
        """
        full_path = self.base_path / file_path
        backup_path = Path(str(full_path) + ".bak")

        return {
            "exists": full_path.exists(),
            "size": full_path.stat().st_size if full_path.exists() else 0,
            "mtime": full_path.stat().st_mtime if full_path.exists() else None,
            "has_backup": backup_path.exists(),
        }

    def list_specs(self) -> List[str]:
        """List all spec IDs in the repository.

        Returns:
            List of spec IDs (directory names in specs/)
        """
        specs_dir = self.base_path / "specs"

        if not specs_dir.exists():
            return []

        return [d.name for d in specs_dir.iterdir() if d.is_dir()]
