"""Tests for PHRStore (Prompt History Record Store)."""

import pytest
from pathlib import Path
from spec_kit_agent.storage.phr_store import PHRStore
from spec_kit_agent.models.phr import PHR


class TestPHRStoreCreation:
    """Test PHRStore creation and initialization."""

    def test_phr_store_initialization(self, temp_dir):
        """PHRStore initializes with history root."""
        store = PHRStore(temp_dir)
        assert store.history_root == temp_dir
        assert store.prompts_root.exists()

    def test_phr_store_creates_prompts_directory(self, temp_dir):
        """PHRStore creates prompts directory if missing."""
        store = PHRStore(temp_dir)
        assert (temp_dir / "prompts").exists()


class TestPHRCreation:
    """Test creating new PHRs."""

    def test_create_phr_with_minimal_fields(self, temp_dir):
        """Create PHR with required fields only."""
        store = PHRStore(temp_dir)
        phr = store.create_phr(
            title="Test Feature",
            stage="spec",
        )

        assert phr.id == "1"
        assert phr.title == "Test Feature"
        assert phr.stage == "spec"
        assert phr.feature == "none"

    def test_create_phr_with_feature(self, temp_dir):
        """Create feature-specific PHR."""
        store = PHRStore(temp_dir)
        phr = store.create_phr(
            title="Authentication Plan",
            stage="plan",
            feature="authentication",
        )

        assert phr.feature == "authentication"

    def test_create_phr_with_content(self, temp_dir):
        """Create PHR with user input and response."""
        store = PHRStore(temp_dir)
        phr = store.create_phr(
            title="Test Spec",
            stage="spec",
            user_input="Create a new specification",
            response="Specification created successfully",
            files_changed=["src/module.py"],
            tests_added=["tests/test_module.py"],
            labels=["feature", "important"],
        )

        # PHR object has model fields verified
        assert phr.title == "Test Spec"
        assert phr.stage == "spec"
        assert "feature" in phr.labels
        assert "important" in phr.labels

        # Verify metadata persisted by retrieving the file
        retrieved = store.get_phr(phr.id)
        assert retrieved.title == "Test Spec"
        assert retrieved.stage == "spec"

    def test_create_multiple_phrs_increments_id(self, temp_dir):
        """Creating multiple PHRs increments ID."""
        store = PHRStore(temp_dir)
        phr1 = store.create_phr(title="First", stage="spec")
        phr2 = store.create_phr(title="Second", stage="plan")

        assert phr1.id == "1"
        assert phr2.id == "2"

    def test_phr_file_created_in_correct_location(self, temp_dir):
        """PHR file saved to correct directory."""
        store = PHRStore(temp_dir)
        phr = store.create_phr(
            title="Test Plan",
            stage="plan",
            feature="auth",
        )

        # Feature PHRs go to history/prompts/<feature>/
        expected_dir = temp_dir / "prompts" / "auth"
        assert expected_dir.exists()
        assert len(list(expected_dir.glob("*.prompt.md"))) == 1

    def test_phr_file_naming_convention(self, temp_dir):
        """PHR file follows naming convention: ID-slug.stage.prompt.md."""
        store = PHRStore(temp_dir)
        phr = store.create_phr(
            title="Create Authentication System",
            stage="spec",
        )

        # File should be named: 1-create-authentication-system.spec.prompt.md
        phr_files = list((temp_dir / "prompts" / "general").glob("*.prompt.md"))
        assert len(phr_files) == 1
        filename = phr_files[0].name
        assert filename.startswith("1-")
        assert ".spec.prompt.md" in filename


class TestPHRRetrieval:
    """Test retrieving PHRs."""

    def test_get_phr_by_id(self, temp_dir):
        """Retrieve PHR by ID."""
        store = PHRStore(temp_dir)
        created = store.create_phr(title="Test", stage="spec")

        retrieved = store.get_phr("1")
        assert retrieved is not None
        assert retrieved.id == "1"
        assert retrieved.title == "Test"

    def test_get_phr_not_found(self, temp_dir):
        """Get returns None for nonexistent PHR."""
        store = PHRStore(temp_dir)
        retrieved = store.get_phr("999")
        assert retrieved is None

    def test_list_phrs_all(self, temp_dir):
        """List all PHRs."""
        store = PHRStore(temp_dir)
        store.create_phr(title="First", stage="spec")
        store.create_phr(title="Second", stage="plan")
        store.create_phr(title="Third", stage="tasks")

        all_phrs = store.list_phrs()
        assert len(all_phrs) == 3

    def test_list_phrs_by_feature(self, temp_dir):
        """List PHRs filtered by feature."""
        store = PHRStore(temp_dir)
        store.create_phr(title="Auth Spec", stage="spec", feature="auth")
        store.create_phr(title="API Spec", stage="spec", feature="api")
        store.create_phr(title="General", stage="spec")

        auth_phrs = store.list_phrs(feature="auth")
        assert len(auth_phrs) == 1
        assert auth_phrs[0].feature == "auth"

    def test_list_phrs_by_stage(self, temp_dir):
        """List PHRs filtered by stage."""
        store = PHRStore(temp_dir)
        store.create_phr(title="Spec 1", stage="spec")
        store.create_phr(title="Spec 2", stage="spec")
        store.create_phr(title="Plan 1", stage="plan")

        spec_phrs = store.list_phrs(stage="spec")
        assert len(spec_phrs) == 2
        assert all(p.stage == "spec" for p in spec_phrs)

    def test_list_phrs_sorted_by_id_descending(self, temp_dir):
        """List PHRs sorted by ID (latest first)."""
        store = PHRStore(temp_dir)
        store.create_phr(title="First", stage="spec")
        store.create_phr(title="Second", stage="spec")
        store.create_phr(title="Third", stage="spec")

        all_phrs = store.list_phrs()
        ids = [int(p.id) for p in all_phrs]
        assert ids == sorted(ids, reverse=True)


class TestPHRDeletion:
    """Test deleting PHRs."""

    def test_delete_phr(self, temp_dir):
        """Delete PHR by ID."""
        store = PHRStore(temp_dir)
        store.create_phr(title="To Delete", stage="spec")

        success = store.delete_phr("1")
        assert success is True

        # Verify it's gone
        retrieved = store.get_phr("1")
        assert retrieved is None

    def test_delete_nonexistent_phr(self, temp_dir):
        """Delete nonexistent PHR returns False."""
        store = PHRStore(temp_dir)
        success = store.delete_phr("999")
        assert success is False


class TestPHRRouting:
    """Test PHR file path routing."""

    def test_constitution_phrs_routed_to_constitution_dir(self, temp_dir):
        """Constitution PHRs go to history/prompts/constitution/."""
        store = PHRStore(temp_dir)
        store.create_phr(title="Project Constitution", stage="constitution")

        const_dir = temp_dir / "prompts" / "constitution"
        assert const_dir.exists()
        assert len(list(const_dir.glob("*.prompt.md"))) == 1

    def test_feature_phrs_routed_to_feature_dir(self, temp_dir):
        """Feature PHRs go to history/prompts/<feature>/."""
        store = PHRStore(temp_dir)
        store.create_phr(title="Auth Implementation", stage="spec", feature="authentication")

        feature_dir = temp_dir / "prompts" / "authentication"
        assert feature_dir.exists()
        assert len(list(feature_dir.glob("*.prompt.md"))) == 1

    def test_general_phrs_routed_to_general_dir(self, temp_dir):
        """General PHRs go to history/prompts/general/."""
        store = PHRStore(temp_dir)
        store.create_phr(title="General Note", stage="misc")

        general_dir = temp_dir / "prompts" / "general"
        assert general_dir.exists()
        assert len(list(general_dir.glob("*.prompt.md"))) == 1
