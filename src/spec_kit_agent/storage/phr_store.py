"""PHR (Prompt History Record) storage and management.

Stores, retrieves, and manages all PHR records for audit trail and decision tracking.
PHRs are created automatically for all decisions (approvals, specs, rollbacks).
"""

from datetime import datetime
from pathlib import Path
from typing import List, Optional, Dict, Any
import yaml
import re

from spec_kit_agent.models.phr import PHR
from spec_kit_agent.utils import get_logger

logger = get_logger(__name__)


class PHRStore:
    """Manages Prompt History Records (PHRs) for decision tracking and audit trail.

    PHRs are automatically created for every decision in the system (approvals,
    spec changes, rollbacks, etc.). They provide a complete audit trail and
    rationale for all actions.
    """

    def __init__(self, history_root: Path):
        """Initialize PHRStore.

        Args:
            history_root: Root directory for history (typically: repo_root/history)
        """
        self.history_root = Path(history_root)
        self.prompts_root = self.history_root / "prompts"
        self.prompts_root.mkdir(parents=True, exist_ok=True)

        logger.info(
            "PHRStore initialized",
            context={
                "history_root": str(self.history_root),
                "prompts_root": str(self.prompts_root),
            },
        )

    def create_phr(
        self,
        title: str,
        stage: str,
        feature: Optional[str] = None,
        user_input: str = "",
        response: str = "",
        files_changed: Optional[List[str]] = None,
        tests_added: Optional[List[str]] = None,
        labels: Optional[List[str]] = None,
        command: Optional[str] = None,
        user: str = "human",
    ) -> PHR:
        """Create a new PHR record.

        Args:
            title: Brief title (3-7 words)
            stage: Stage (constitution, spec, plan, tasks, red, green, refactor, misc, general)
            feature: Feature name (if feature-specific, else None for general)
            user_input: Full user input (verbatim)
            response: Assistant response (concise summary)
            files_changed: List of files created/modified
            tests_added: List of tests created
            labels: List of topic labels
            command: Command/prompt that triggered this PHR
            user: User identifier (default: "human")

        Returns:
            Created PHR object
        """
        # Generate ID (auto-increment)
        next_id = self._get_next_id()

        # Create slug from title
        slug = self._title_to_slug(title)

        # Get current date in ISO format
        date_iso = datetime.now().date().isoformat()

        # Create PHR object with required fields
        phr = PHR(
            id=str(next_id),
            title=title,
            stage=stage,
            date_iso=date_iso,
            feature=feature or "none",
            command=command or f"phr create: {title}",
            user=user,
            labels=labels or [],
        )

        # Save to disk
        file_path = self._get_phr_path(next_id, slug, stage, feature)
        file_path.parent.mkdir(parents=True, exist_ok=True)

        phr_dict = self._phr_to_dict(
            phr, user_input, response, files_changed or [], tests_added or []
        )
        with open(file_path, "w") as f:
            yaml.dump(phr_dict, f, default_flow_style=False)

        logger.info(
            f"PHR created: {phr.id} - {phr.title}",
            context={"stage": stage, "feature": feature, "file_path": str(file_path)},
        )

        return phr

    def get_phr(self, phr_id: str) -> Optional[PHR]:
        """Retrieve a PHR by ID.

        Args:
            phr_id: PHR ID (e.g., "5")

        Returns:
            PHR object or None if not found
        """
        # Search for PHR file with this ID
        for phr_file in self.prompts_root.rglob("*.prompt.md"):
            if self._extract_id_from_filename(phr_file.name) == phr_id:
                return self._load_phr_from_file(phr_file)

        logger.warning(f"PHR not found: {phr_id}")
        return None

    def list_phrs(self, feature: Optional[str] = None, stage: Optional[str] = None) -> List[PHR]:
        """List all PHRs with optional filtering.

        Args:
            feature: Filter by feature name (None = all)
            stage: Filter by stage (None = all)

        Returns:
            List of PHR objects
        """
        phrs = []

        for phr_file in self.prompts_root.rglob("*.prompt.md"):
            phr = self._load_phr_from_file(phr_file)
            if phr is None:
                continue

            # Filter by feature if specified
            if feature and phr.feature != feature:
                continue

            # Filter by stage if specified
            if stage and phr.stage != stage:
                continue

            phrs.append(phr)

        # Sort by ID (latest first)
        phrs.sort(key=lambda p: int(p.id), reverse=True)

        logger.info(
            f"Listed PHRs: {len(phrs)} records",
            context={"feature": feature, "stage": stage},
        )

        return phrs

    def delete_phr(self, phr_id: str) -> bool:
        """Delete a PHR by ID.

        Args:
            phr_id: PHR ID to delete

        Returns:
            True if deleted, False if not found
        """
        for phr_file in self.prompts_root.rglob("*.prompt.md"):
            if self._extract_id_from_filename(phr_file.name) == phr_id:
                phr_file.unlink()
                logger.info(f"PHR deleted: {phr_id}")
                return True

        logger.warning(f"PHR not found for deletion: {phr_id}")
        return False

    def _get_next_id(self) -> int:
        """Get next PHR ID (auto-increment).

        Returns:
            Next ID to use
        """
        max_id = 0
        for phr_file in self.prompts_root.rglob("*.prompt.md"):
            phr_id = self._extract_id_from_filename(phr_file.name)
            if phr_id and int(phr_id) > max_id:
                max_id = int(phr_id)

        return max_id + 1

    def _title_to_slug(self, title: str) -> str:
        """Convert title to slug.

        Args:
            title: Title string

        Returns:
            Slugified title (lowercase, hyphens)
        """
        # Lowercase and replace spaces with hyphens
        slug = title.lower().replace(" ", "-")
        # Remove non-alphanumeric except hyphens
        slug = re.sub(r"[^a-z0-9-]", "", slug)
        # Remove multiple consecutive hyphens
        slug = re.sub(r"-+", "-", slug)
        # Strip leading/trailing hyphens
        slug = slug.strip("-")
        return slug

    def _get_phr_path(self, phr_id: int, slug: str, stage: str, feature: Optional[str]) -> Path:
        """Generate file path for PHR.

        Args:
            phr_id: PHR ID
            slug: Title slug
            stage: Stage name
            feature: Feature name (or None)

        Returns:
            File path for PHR
        """
        # Route: history/prompts/<feature>/ or history/prompts/general/
        if feature and feature != "none":
            route_dir = self.prompts_root / feature
        elif stage == "constitution":
            route_dir = self.prompts_root / "constitution"
        else:
            route_dir = self.prompts_root / "general"

        # Filename: <ID>-<slug>.<stage>.prompt.md
        filename = f"{phr_id}-{slug}.{stage}.prompt.md"
        return route_dir / filename

    def _extract_id_from_filename(self, filename: str) -> Optional[str]:
        """Extract PHR ID from filename.

        Args:
            filename: Filename (e.g., "5-create-plan.plan.prompt.md")

        Returns:
            ID string or None
        """
        match = re.match(r"^(\d+)-", filename)
        return match.group(1) if match else None

    def _load_phr_from_file(self, phr_file: Path) -> Optional[PHR]:
        """Load PHR from YAML file.

        Args:
            phr_file: Path to PHR file

        Returns:
            PHR object or None if invalid
        """
        try:
            with open(phr_file, "r") as f:
                data = yaml.safe_load(f) or {}

            # Convert to PHR object (only use fields defined in PHR model)
            phr = PHR(
                id=data.get("id", ""),
                title=data.get("title", ""),
                stage=data.get("stage", ""),
                date_iso=data.get("date_iso", datetime.now().date().isoformat()),
                feature=data.get("feature", "none"),
                command=data.get("command", ""),
            )

            return phr
        except Exception as e:
            logger.warning(f"Failed to load PHR from {phr_file}: {e}")
            return None

    def _phr_to_dict(
        self,
        phr: PHR,
        user_input: str = "",
        response: str = "",
        files_changed: Optional[List[str]] = None,
        tests_added: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Convert PHR to dictionary for serialization.

        Args:
            phr: PHR object
            user_input: User input text
            response: Response text
            files_changed: Files changed list
            tests_added: Tests added list

        Returns:
            Dictionary representation
        """
        return {
            "id": phr.id,
            "title": phr.title,
            "stage": phr.stage,
            "date_iso": phr.date_iso,
            "feature": phr.feature,
            "command": phr.command,
            "user": phr.user,
            "labels": phr.labels,
            "user_input": user_input,
            "response": response,
            "files_yaml": files_changed or [],
            "tests_yaml": tests_added or [],
        }
