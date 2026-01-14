"""Tests for SpecGenerationWorkflow (spec generation subsystem)."""

import pytest
import asyncio
from spec_kit_agent.subsystems.spec_generation import (
    SpecGenerationWorkflow,
    SpecDraft,
    GeneratedSection,
)


class TestInputParsing:
    """Test input parsing - detect format and extract structure."""

    def test_parse_unstructured_input(self):
        """parse_input detects unstructured natural language."""
        workflow = SpecGenerationWorkflow()
        user_input = "We need a system that manages users and their profiles securely."

        format_type, parsed = workflow.parse_input(user_input)

        assert format_type == "unstructured"
        assert "title" in parsed
        assert "summary" in parsed

    def test_parse_numbered_input(self):
        """parse_input detects numbered list format."""
        workflow = SpecGenerationWorkflow()
        user_input = """
1. User authentication with OAuth2
2. Profile management with avatar upload
3. Notification system for account events
"""

        format_type, parsed = workflow.parse_input(user_input)

        assert format_type == "numbered"
        assert "sections" in parsed

    def test_parse_template_input(self):
        """parse_input detects template format with ## sections."""
        workflow = SpecGenerationWorkflow()
        user_input = """
## Objective
Build a real-time collaboration platform

## Requirements
- Support 100+ concurrent users
- Sub-second latency for updates
"""

        format_type, parsed = workflow.parse_input(user_input)

        assert format_type == "template"
        assert "sections" in parsed

    def test_parse_input_rejects_empty(self):
        """parse_input rejects empty input."""
        workflow = SpecGenerationWorkflow()
        with pytest.raises(ValueError):
            workflow.parse_input("")


class TestSectionGeneration:
    """Test spec section generation."""

    def test_generate_sections_creates_all_sections(self):
        """generate_sections creates all required sections."""
        workflow = SpecGenerationWorkflow()
        parsed = {
            "title": "User Authentication System",
            "summary": "Implement OAuth2-based authentication",
            "full_text": "Must support multiple providers. Should prevent brute force attacks.",
        }

        sections = workflow.generate_sections(parsed, "unstructured")

        assert "title" in sections
        assert "summary" in sections
        assert "acceptance_criteria" in sections
        assert "constraints" in sections
        assert "dependencies" in sections

    def test_generated_sections_have_metadata(self):
        """Generated sections include complete, quality_score, open_questions."""
        workflow = SpecGenerationWorkflow()
        parsed = {
            "title": "Short Title",
            "summary": "This is a summary that is long enough to be meaningful",
            "full_text": "Must be secure. Should be fast.",
        }

        sections = workflow.generate_sections(parsed, "unstructured")

        for section in sections.values():
            assert hasattr(section, "complete")
            assert hasattr(section, "quality_score")
            assert hasattr(section, "open_questions")
            assert 0.0 <= section.quality_score <= 1.0

    def test_extract_criteria_from_text(self):
        """_extract_criteria finds requirement keywords."""
        workflow = SpecGenerationWorkflow()
        text = "The system must support 1000 users. It should be scalable. Shall enforce 2FA."

        criteria = workflow._extract_criteria(text)

        assert len(criteria) > 0
        assert any("must" in c.lower() for c in criteria)

    def test_extract_constraints_from_text(self):
        """_extract_constraints finds constraint keywords."""
        workflow = SpecGenerationWorkflow()
        text = "Limited to 100GB storage. Cannot exceed 100ms latency."

        constraints = workflow._extract_constraints(text)

        assert len(constraints) > 0

    def test_extract_dependencies_from_text(self):
        """_extract_dependencies finds dependency keywords."""
        workflow = SpecGenerationWorkflow()
        text = "Depends on PostgreSQL 14+. Requires Redis for caching."

        dependencies = workflow._extract_dependencies(text)

        assert len(dependencies) > 0


class TestSpecValidation:
    """Test spec draft validation."""

    def test_validate_draft_passes_valid_spec(self):
        """validate_draft accepts complete, valid specs."""
        workflow = SpecGenerationWorkflow()
        draft = SpecDraft(
            decision_id="test-1",
            title="Authentication System",
            summary="Implement OAuth2 authentication for user accounts",
            acceptance_criteria=["Support multiple OAuth providers", "Prevent brute force"],
            constraints=["Max 5s login time", "Support 10k concurrent sessions"],
            dependencies=["PostgreSQL 14+", "Redis"],
        )

        valid, errors = workflow.validate_draft(draft)

        assert valid
        assert len(errors) == 0
        assert draft.validation_passed

    def test_validate_draft_rejects_missing_title(self):
        """validate_draft rejects spec without title."""
        workflow = SpecGenerationWorkflow()
        draft = SpecDraft(
            decision_id="test-2",
            title="",
            summary="A summary",
        )

        valid, errors = workflow.validate_draft(draft)

        assert not valid
        assert any("Title" in e for e in errors)

    def test_validate_draft_rejects_short_summary(self):
        """validate_draft rejects spec with short summary."""
        workflow = SpecGenerationWorkflow()
        draft = SpecDraft(
            decision_id="test-3",
            title="Title",
            summary="Too short",
        )

        valid, errors = workflow.validate_draft(draft)

        assert not valid
        assert any("Summary" in e for e in errors)

    def test_validate_draft_rejects_no_criteria(self):
        """validate_draft rejects spec without acceptance criteria."""
        workflow = SpecGenerationWorkflow()
        draft = SpecDraft(
            decision_id="test-4",
            title="Title Here",
            summary="A reasonable summary that is long enough",
            acceptance_criteria=[],
        )

        valid, errors = workflow.validate_draft(draft)

        assert not valid
        assert any("acceptance" in e.lower() for e in errors)

    def test_validate_draft_detects_circular_dependency(self):
        """validate_draft detects circular dependencies."""
        workflow = SpecGenerationWorkflow()
        draft = SpecDraft(
            decision_id="test-5",
            title="Auth System",
            summary="A reasonable summary that is long enough",
            acceptance_criteria=["Test"],
            dependencies=["Auth System Gateway"],  # Self-reference
        )

        valid, errors = workflow.validate_draft(draft)

        assert not valid
        assert any("circular" in e.lower() for e in errors)


class TestSpecDraftMetadata:
    """Test SpecDraft metadata handling."""

    def test_spec_draft_serializes_to_dict(self):
        """SpecDraft.to_dict() includes all fields."""
        draft = SpecDraft(
            decision_id="test-6",
            title="Test Spec",
            summary="A test specification",
            acceptance_criteria=["Test passes"],
            complete=True,
            validation_passed=True,
        )

        draft_dict = draft.to_dict()

        assert draft_dict["decision_id"] == "test-6"
        assert draft_dict["title"] == "Test Spec"
        assert draft_dict["complete"]
        assert draft_dict["validation_passed"]

    def test_spec_draft_tracks_generation_time(self):
        """SpecDraft tracks generation budget and elapsed time."""
        draft = SpecDraft(
            decision_id="test-7",
            title="Test",
            summary="Test summary with enough length",
            generation_budget_ms=30000,
            generation_elapsed_ms=5000,
        )

        assert draft.generation_budget_ms == 30000
        assert draft.generation_elapsed_ms == 5000

    def test_spec_draft_tracks_validation_errors(self):
        """SpecDraft stores validation errors."""
        draft = SpecDraft(
            decision_id="test-8",
            title="Test",
            summary="Test summary",
            validation_passed=False,
            validation_errors=["Missing acceptance criteria"],
        )

        assert not draft.validation_passed
        assert len(draft.validation_errors) == 1


class TestGeneratedSection:
    """Test GeneratedSection dataclass."""

    def test_generated_section_serializes_to_dict(self):
        """GeneratedSection.to_dict() includes all fields."""
        section = GeneratedSection(
            section_name="title",
            content="Test Title",
            complete=True,
            quality_score=0.95,
            open_questions=["Is the title specific enough?"],
        )

        section_dict = section.to_dict()

        assert section_dict["section_name"] == "title"
        assert section_dict["content"] == "Test Title"
        assert section_dict["complete"]
        assert section_dict["quality_score"] == 0.95
        assert len(section_dict["open_questions"]) == 1


class TestSpecGenerationIntegration:
    """Integration tests for full spec generation workflow."""

    @pytest.mark.asyncio
    async def test_generate_spec_draft_complete_flow(self):
        """generate_spec_draft completes full flow: parse → generate → validate."""
        workflow = SpecGenerationWorkflow(initial_budget_ms=5000)
        user_input = """
Build a task management system with the following features:
1. Users must be able to create tasks
2. Tasks should have due dates and priorities
3. System must prevent overdue task accumulation
4. Depends on PostgreSQL for data storage
        """

        draft = await workflow.generate_spec_draft(user_input, "test-9")

        assert draft.title
        assert draft.summary
        assert len(draft.acceptance_criteria) > 0
        assert draft.generation_elapsed_ms > 0
        assert draft.generation_budget_ms > 0

    @pytest.mark.asyncio
    async def test_generate_spec_draft_handles_timeout(self):
        """generate_spec_draft returns partial results on timeout."""
        workflow = SpecGenerationWorkflow(initial_budget_ms=1)  # Very short timeout
        user_input = "Build a comprehensive system with many features..."

        draft = await workflow.generate_spec_draft(user_input, "test-10")

        # Should still return a draft, just possibly incomplete
        assert draft is not None
        assert draft.decision_id == "test-10"
        # Likely incomplete due to timeout
        assert draft.generation_elapsed_ms >= 0

    @pytest.mark.asyncio
    async def test_generate_spec_draft_unstructured_input(self):
        """generate_spec_draft works with unstructured input."""
        workflow = SpecGenerationWorkflow()
        user_input = "Create a collaborative document editor like Google Docs but with better offline support."

        draft = await workflow.generate_spec_draft(user_input, "test-11")

        assert draft.title
        assert "document" in draft.title.lower() or "editor" in draft.title.lower()
        assert len(draft.summary) > 0

    @pytest.mark.asyncio
    async def test_generate_spec_draft_numbered_input(self):
        """generate_spec_draft works with numbered list input."""
        workflow = SpecGenerationWorkflow()
        user_input = """
1. Payment processing system
2. Support credit cards and digital wallets
3. Must be PCI-DSS compliant
4. 99.9% uptime SLA required
        """

        draft = await workflow.generate_spec_draft(user_input, "test-12")

        assert draft is not None
        assert draft.decision_id == "test-12"


class TestWorkflowInitialization:
    """Test workflow initialization and configuration."""

    def test_workflow_initializes_with_defaults(self):
        """SpecGenerationWorkflow uses default timeout budgets."""
        workflow = SpecGenerationWorkflow()

        assert workflow.initial_budget_ms == 30000
        assert workflow.max_retry_budget_ms == 120000

    def test_workflow_accepts_custom_budgets(self):
        """SpecGenerationWorkflow accepts custom timeout budgets."""
        workflow = SpecGenerationWorkflow(initial_budget_ms=10000, max_retry_budget_ms=60000)

        assert workflow.initial_budget_ms == 10000
        assert workflow.max_retry_budget_ms == 60000
