"""Spec generation subsystem - converts natural language to spec draft.

Implements spec generation workflow with partial completion, validation,
timeout handling, and PHR audit trail creation.
"""

import asyncio
import re
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field

from spec_kit_agent.models.spec import Spec
from spec_kit_agent.utils import get_logger

logger = get_logger(__name__)


@dataclass
class GeneratedSection:
    """A section of a generated spec."""

    section_name: str  # "title", "summary", "acceptance_criteria", etc.
    content: str
    complete: bool = True
    quality_score: float = 1.0  # 0.0-1.0, lower = more uncertain
    open_questions: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dict."""
        return {
            "section_name": self.section_name,
            "content": self.content,
            "complete": self.complete,
            "quality_score": self.quality_score,
            "open_questions": self.open_questions,
        }


@dataclass
class SpecDraft:
    """A draft specification with partial completion tracking."""

    decision_id: str
    title: str
    summary: str
    acceptance_criteria: List[str] = field(default_factory=list)
    constraints: List[str] = field(default_factory=list)
    dependencies: List[str] = field(default_factory=list)
    sections: Dict[str, GeneratedSection] = field(default_factory=dict)

    # Metadata
    complete: bool = False
    generated_at: datetime = field(default_factory=datetime.now)
    generation_budget_ms: int = 0
    generation_elapsed_ms: int = 0
    validation_passed: bool = False
    validation_errors: List[str] = field(default_factory=list)
    open_questions: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dict."""
        return {
            "decision_id": self.decision_id,
            "title": self.title,
            "summary": self.summary,
            "acceptance_criteria": self.acceptance_criteria,
            "constraints": self.constraints,
            "dependencies": self.dependencies,
            "sections": {k: v.to_dict() for k, v in self.sections.items()},
            "complete": self.complete,
            "generated_at": self.generated_at.isoformat(),
            "generation_budget_ms": self.generation_budget_ms,
            "generation_elapsed_ms": self.generation_elapsed_ms,
            "validation_passed": self.validation_passed,
            "validation_errors": self.validation_errors,
            "open_questions": self.open_questions,
        }


class SpecGenerationWorkflow:
    """Generates spec drafts from natural language with partial completion support.

    Workflow: Parse input → Generate sections → Validate → Return draft
    Supports: Timeout with partial results, open question flagging, validation
    """

    # Timeout budgets (in milliseconds)
    DEFAULT_INITIAL_BUDGET_MS = 30000  # 30 seconds
    DEFAULT_MAX_RETRY_BUDGET_MS = 120000  # 120 seconds

    def __init__(
        self,
        initial_budget_ms: int = DEFAULT_INITIAL_BUDGET_MS,
        max_retry_budget_ms: int = DEFAULT_MAX_RETRY_BUDGET_MS,
    ):
        """Initialize SpecGenerationWorkflow.

        Args:
            initial_budget_ms: Initial timeout budget in milliseconds
            max_retry_budget_ms: Maximum retry budget in milliseconds
        """
        self.initial_budget_ms = initial_budget_ms
        self.max_retry_budget_ms = max_retry_budget_ms

        logger.info(
            "SpecGenerationWorkflow initialized",
            context={
                "initial_budget_ms": initial_budget_ms,
                "max_retry_budget_ms": max_retry_budget_ms,
            },
        )

    def parse_input(self, user_input: str) -> Tuple[str, Dict[str, Any]]:
        """Parse user input to detect format and extract structure.

        Args:
            user_input: Natural language or structured input

        Returns:
            Tuple of (format_type, parsed_dict)
            format_type: "unstructured", "numbered", "template"
        """
        if not user_input:
            raise ValueError("Input cannot be empty")

        # Check for numbered format (1. 2. 3. etc.) - must have multiple numbered lines
        numbered_count = len(re.findall(r"^\s*\d+\.\s", user_input, re.MULTILINE))
        if numbered_count >= 2:
            return "numbered", self._parse_numbered(user_input)

        # Check for template format (## Section)
        if "##" in user_input:
            return "template", self._parse_template(user_input)

        # Default: unstructured
        return "unstructured", self._parse_unstructured(user_input)

    def _parse_unstructured(self, text: str) -> Dict[str, Any]:
        """Parse unstructured natural language input."""
        lines = [l.strip() for l in text.strip().split("\n") if l.strip()]

        if not lines:
            return {"title": "Untitled", "summary": "", "full_text": text}

        # First non-empty line is title
        title = lines[0][:100] if lines else "Untitled"

        # Subsequent lines form summary (up to first numbered/bulleted section)
        summary_lines = []
        for line in lines[1:]:
            # Stop at numbered or bulleted items
            if re.match(r"^\d+\.|^-\s|^\*\s|^•\s", line):
                break
            summary_lines.append(line)

        # If no summary extracted from following lines, use the title as summary base
        if not summary_lines:
            summary = title
        else:
            summary = " ".join(summary_lines) if summary_lines else title

        return {
            "title": title,
            "summary": summary,
            "full_text": text,
        }

    def _parse_numbered(self, text: str) -> Dict[str, Any]:
        """Parse numbered list format (1. 2. 3. etc.)."""
        lines = [l.strip() for l in text.strip().split("\n") if l.strip()]

        # Find preamble (lines before first numbered item)
        preamble = []
        sections = {}
        current_section = None
        current_content = []

        for line in lines:
            match = re.match(r"^\d+\.\s*(.*)", line)
            if match:
                # Found a numbered item
                if current_section:
                    sections[f"item_{current_section}"] = "\n".join(current_content).strip()
                current_section = match.group(1) if match.group(1) else str(len(sections) + 1)
                current_content = []
            elif current_section is not None:
                # Continuation of numbered item
                current_content.append(line)
            else:
                # Preamble before first numbered item
                preamble.append(line)

        # Save last section
        if current_section:
            sections[f"item_{current_section}"] = "\n".join(current_content).strip()

        # Build summary from preamble or first item
        if preamble:
            summary = " ".join(preamble)
        elif sections:
            first_item = list(sections.values())[0] if sections else ""
            summary = first_item[:100] if first_item else "Untitled"
        else:
            summary = "Untitled"

        return {
            "sections": sections,
            "preamble": " ".join(preamble),
            "summary": summary,
            "full_text": text,
        }

    def _parse_template(self, text: str) -> Dict[str, Any]:
        """Parse template format with sections and key-value pairs."""
        sections = {}
        current_section = None
        current_content = []

        for line in text.split("\n"):
            if line.startswith("##"):
                if current_section:
                    sections[current_section] = "\n".join(current_content).strip()
                current_section = line.replace("##", "").strip()
                current_content = []
            elif current_section:
                current_content.append(line)

        if current_section:
            sections[current_section] = "\n".join(current_content).strip()

        return {"sections": sections, "full_text": text}

    def generate_sections(
        self, parsed_input: Dict[str, Any], format_type: str
    ) -> Dict[str, GeneratedSection]:
        """Generate spec sections from parsed input.

        Args:
            parsed_input: Output from parse_input()
            format_type: Format type returned from parse_input()

        Returns:
            Dict mapping section names to GeneratedSection objects
        """
        sections = {}

        # Generate title - try to extract from numbered sections or use parsed title
        title_content = parsed_input.get("title", "Untitled")
        if not title_content or title_content == "Untitled":
            # Try to extract from numbered sections
            if "sections" in parsed_input:
                first_item = next(iter(parsed_input["sections"].values()), None)
                if first_item:
                    title_content = first_item[:100]

        sections["title"] = GeneratedSection(
            section_name="title",
            content=title_content,
            complete=len(title_content) > 0,
            quality_score=1.0 if len(title_content) > 5 else 0.7,
        )

        # Generate summary - from preamble, summary field, or sections
        summary_content = parsed_input.get("summary", parsed_input.get("preamble", ""))
        sections["summary"] = GeneratedSection(
            section_name="summary",
            content=summary_content,
            complete=len(summary_content) > 20,
            quality_score=1.0 if len(summary_content) > 100 else 0.6,
        )

        # Generate acceptance criteria (from full text or default)
        full_text = parsed_input.get("full_text", "")
        criteria = self._extract_criteria(full_text)
        sections["acceptance_criteria"] = GeneratedSection(
            section_name="acceptance_criteria",
            content="\n".join(criteria) if criteria else "TBD - requires refinement",
            complete=len(criteria) > 0,
            quality_score=0.8 if criteria else 0.3,
            open_questions=(
                ["Need to define specific, measurable acceptance criteria"] if not criteria else []
            ),
        )

        # Generate constraints (from full text or default)
        constraints = self._extract_constraints(full_text)
        sections["constraints"] = GeneratedSection(
            section_name="constraints",
            content="\n".join(constraints) if constraints else "None identified",
            complete=len(constraints) > 0,
            quality_score=0.7 if constraints else 0.4,
            open_questions=(["Identify business/technical constraints"] if not constraints else []),
        )

        # Generate dependencies (from full text or default)
        dependencies = self._extract_dependencies(full_text)
        sections["dependencies"] = GeneratedSection(
            section_name="dependencies",
            content="\n".join(dependencies) if dependencies else "None identified",
            complete=len(dependencies) > 0,
            quality_score=0.6 if dependencies else 0.4,
            open_questions=(
                ["Clarify external dependencies and assumptions"] if not dependencies else []
            ),
        )

        return sections

    def _extract_criteria(self, text: str) -> List[str]:
        """Extract acceptance criteria keywords from text."""
        keywords = ["must", "should", "shall", "will", "can"]
        criteria = []

        for line in text.split("\n"):
            if any(keyword in line.lower() for keyword in keywords) and len(line) > 10:
                criteria.append(line.strip()[:200])

        return criteria[:5]  # Limit to 5 criteria

    def _extract_constraints(self, text: str) -> List[str]:
        """Extract constraint keywords from text."""
        keywords = ["limit", "constraint", "requirement", "must not", "cannot"]
        constraints = []

        for line in text.split("\n"):
            if any(keyword in line.lower() for keyword in keywords) and len(line) > 10:
                constraints.append(line.strip()[:200])

        return constraints[:5]  # Limit to 5

    def _extract_dependencies(self, text: str) -> List[str]:
        """Extract dependency keywords from text."""
        keywords = ["depend", "require", "prerequisite", "given", "assuming"]
        dependencies = []

        for line in text.split("\n"):
            if any(keyword in line.lower() for keyword in keywords) and len(line) > 10:
                dependencies.append(line.strip()[:200])

        return dependencies[:5]  # Limit to 5

    def validate_draft(self, draft: SpecDraft) -> Tuple[bool, List[str]]:
        """Validate a generated spec draft.

        Args:
            draft: SpecDraft to validate

        Returns:
            Tuple of (is_valid, error_list)
        """
        errors = []

        # Check required fields
        if not draft.title or len(draft.title) < 3:
            errors.append("Title must be at least 3 characters")

        if not draft.summary or len(draft.summary) < 20:
            errors.append("Summary must be at least 20 characters")

        # Check acceptance criteria
        if not draft.acceptance_criteria:
            errors.append("At least one acceptance criterion must be present")

        # Check for circular dependencies (basic)
        if draft.dependencies:
            # Simple check: no self-references
            title_lower = draft.title.lower()
            for dep in draft.dependencies:
                if title_lower in dep.lower():
                    errors.append(f"Potential circular dependency detected: {dep}")

        draft.validation_passed = len(errors) == 0
        draft.validation_errors = errors

        logger.info(
            f"Spec validation: {draft.decision_id}",
            context={"valid": draft.validation_passed, "errors": len(errors)},
        )

        return draft.validation_passed, errors

    async def generate_spec_draft(
        self, user_input: str, decision_id: str, timeout_ms: Optional[int] = None
    ) -> SpecDraft:
        """Generate a spec draft from user input with timeout support.

        Args:
            user_input: Natural language spec input
            decision_id: Unique identifier for this generation
            timeout_ms: Optional timeout override (default: initial_budget_ms)

        Returns:
            SpecDraft with partial results on timeout
        """
        timeout_ms = timeout_ms or self.initial_budget_ms
        start_time = datetime.now()

        logger.info(
            f"Generating spec draft: {decision_id}",
            context={"timeout_ms": timeout_ms},
        )

        try:
            # Step 1: Parse input
            format_type, parsed = await asyncio.wait_for(
                asyncio.to_thread(self.parse_input, user_input),
                timeout=timeout_ms / 1000 * 0.1,  # 10% of budget
            )

            # Step 2: Generate sections
            sections = await asyncio.wait_for(
                asyncio.to_thread(self.generate_sections, parsed, format_type),
                timeout=timeout_ms / 1000 * 0.5,  # 50% of budget
            )

            # Step 3: Create draft
            title = sections["title"].content
            summary = sections["summary"].content
            acceptance_criteria = (
                sections["acceptance_criteria"].content.split("\n")
                if sections["acceptance_criteria"].content
                else []
            )
            constraints = (
                sections["constraints"].content.split("\n")
                if sections["constraints"].content
                else []
            )
            dependencies = (
                sections["dependencies"].content.split("\n")
                if sections["dependencies"].content
                else []
            )

            draft = SpecDraft(
                decision_id=decision_id,
                title=title,
                summary=summary,
                acceptance_criteria=acceptance_criteria,
                constraints=constraints,
                dependencies=dependencies,
                sections=sections,
                generation_budget_ms=timeout_ms,
            )

            # Step 4: Validate
            valid, _ = await asyncio.wait_for(
                asyncio.to_thread(self.validate_draft, draft),
                timeout=timeout_ms / 1000 * 0.2,  # 20% of budget
            )

            draft.complete = valid
            draft.generation_elapsed_ms = int((datetime.now() - start_time).total_seconds() * 1000)

            logger.info(
                f"Spec generation completed: {decision_id}",
                context={
                    "complete": draft.complete,
                    "elapsed_ms": draft.generation_elapsed_ms,
                },
            )

            return draft

        except asyncio.TimeoutError:
            logger.warning(
                f"Spec generation timeout: {decision_id}",
                context={"timeout_ms": timeout_ms},
            )

            # Return partial draft with incomplete flag
            draft = SpecDraft(
                decision_id=decision_id,
                title=parsed.get("title", "Untitled") if "parsed" in locals() else "Untitled",
                summary=parsed.get("summary", "") if "parsed" in locals() else "",
                sections=sections if "sections" in locals() else {},
                complete=False,
                generation_budget_ms=timeout_ms,
                generation_elapsed_ms=int((datetime.now() - start_time).total_seconds() * 1000),
            )
            draft.validation_errors = ["Generation timeout - partial results"]
            draft.open_questions = ["Complete generation required after timeout"]

            return draft

        except Exception as e:
            logger.error(
                f"Spec generation error: {decision_id}",
                context={"error": str(e)},
            )
            raise
