"""Tests for scope_check.core — verifies parity with maestro's check_plan_scope.

Required coverage:
  (1) single-file plan passes
  (2) multi-file plan without per-file verification fails
  (3) multi-file plan with per-file verification passes

Additional coverage: doc exemption, verification keywords, edge cases,
ScopeResult type, files_affected mode.
"""

from __future__ import annotations

from typing import ClassVar

from scope_check import ScopeResult, verify_scope

# ---- (1) Single-file plan passes -------------------------------------------

class TestSingleFilePlanPasses:
    """Requirement: a plan touching one file (or zero) always passes."""

    def test_empty_plan(self) -> None:
        result = verify_scope("")
        assert result.passed is True
        assert result.reason == ""
        assert result.unverified_files == []

    def test_single_file_no_verification(self) -> None:
        plan = "1. Update maestro/agent.py with the new logic"
        result = verify_scope(plan)
        assert result.passed is True

    def test_single_file_via_files_affected(self) -> None:
        plan = "1. Rewrite the whole module"
        result = verify_scope(plan, files_affected=["maestro/agent.py"])
        assert result.passed is True


# ---- (2) Multi-file plan without per-file verification fails ----------------

class TestMultiFileWithoutVerificationFails:
    """Requirement: multi-file plans missing verification language are rejected."""

    def test_no_verification_language(self) -> None:
        plan = (
            "1. Update maestro/planner.py with new gate\n"
            "2. Update maestro/agent.py to call the gate\n"
        )
        result = verify_scope(plan)
        assert result.passed is False
        assert "planner.py" in result.reason
        assert "agent.py" in result.reason
        assert len(result.unverified_files) == 2

    def test_partial_verification(self) -> None:
        """Only one of two files has verification — still fails."""
        plan = (
            "1. Update maestro/planner.py with new gate\n"
            "2. Test maestro/planner.py\n"
            "3. Update maestro/agent.py to call the gate\n"
        )
        result = verify_scope(plan)
        assert result.passed is False
        assert "maestro/agent.py" in result.unverified_files
        assert "maestro/planner.py" not in result.unverified_files

    def test_files_affected_no_verification(self) -> None:
        plan = (
            "1. Implement the change\n"
            "2. Deploy it\n"
        )
        result = verify_scope(
            plan,
            files_affected=["maestro/planner.py", "maestro/agent.py"],
        )
        assert result.passed is False
        assert len(result.unverified_files) == 2


# ---- (3) Multi-file plan with per-file verification passes -----------------

class TestMultiFileWithVerificationPasses:
    """Requirement: multi-file plans with proper verification pass."""

    def test_all_files_verified(self) -> None:
        plan = (
            "1. Modify maestro/planner.py to add the new gate\n"
            "2. Test maestro/planner.py with unit tests\n"
            "3. Update maestro/agent.py to call the gate\n"
            "4. Verify maestro/agent.py integration works\n"
        )
        result = verify_scope(plan)
        assert result.passed is True
        assert result.unverified_files == []

    def test_basename_matching_with_files_affected(self) -> None:
        """Basename matching works when files_affected is provided."""
        plan = (
            "1. Add new logic in maestro/planner.py\n"
            "2. Check planner.py end-to-end\n"
            "3. Edit maestro/agent.py\n"
            "4. Validate agent.py behaviour\n"
        )
        result = verify_scope(
            plan,
            files_affected=["maestro/planner.py", "maestro/agent.py"],
        )
        assert result.passed is True

    def test_files_affected_with_verification(self) -> None:
        plan = (
            "1. Implement feature in planner module\n"
            "2. Test planner.py and verify agent.py\n"
        )
        result = verify_scope(
            plan,
            files_affected=["maestro/planner.py", "maestro/agent.py"],
        )
        assert result.passed is True


# ---- Doc exemption ---------------------------------------------------------

class TestDocExemption:
    """Prose-doc files are exempt from the verification requirement."""

    def test_claude_md_exempt(self) -> None:
        plan = (
            "1. Update maestro/planner.py with new gate\n"
            "2. Test maestro/planner.py thoroughly\n"
            "3. Update CLAUDE.md with the new invariant\n"
        )
        result = verify_scope(plan)
        assert result.passed is True

    def test_readme_exempt(self) -> None:
        plan = (
            "1. Update maestro/agent.py\n"
            "2. Verify maestro/agent.py works\n"
            "3. Update README.md\n"
        )
        result = verify_scope(plan)
        assert result.passed is True

    def test_docs_subdir_exempt(self) -> None:
        plan = (
            "1. Add maestro/new_module.py\n"
            "2. Check maestro/new_module.py works\n"
            "3. Add docs/new-feature.md\n"
        )
        result = verify_scope(plan)
        assert result.passed is True

    def test_only_doc_files_pass(self) -> None:
        plan = (
            "1. Update CLAUDE.md\n"
            "2. Update docs/testing.md\n"
        )
        result = verify_scope(plan)
        assert result.passed is True


# ---- Verification keywords --------------------------------------------------

class TestVerificationKeywords:
    """All supported verification keywords are recognised."""

    _KEYWORDS: ClassVar[list[str]] = [
        "test", "tests", "tested", "testing",
        "verify", "verifies", "verified", "verifying",
        "assert", "asserts", "asserted", "asserting",
        "check", "checks", "checked", "checking",
        "validate", "validates", "validated", "validating", "validation",
        "confirm", "confirms", "confirmed", "confirming",
    ]

    def test_each_keyword(self) -> None:
        for kw in self._KEYWORDS:
            plan = (
                f"1. Update maestro/planner.py — {kw} the output\n"
                f"2. Update maestro/agent.py — {kw} the integration\n"
            )
            result = verify_scope(plan)
            assert result.passed is True, f"Keyword '{kw}' not recognised"


# ---- ScopeResult type -------------------------------------------------------

class TestScopeResultType:
    """ScopeResult is a well-formed frozen dataclass."""

    def test_frozen(self) -> None:
        r = ScopeResult(passed=True)
        try:
            r.passed = False  # type: ignore[misc]
            raise AssertionError("Should be frozen")
        except AttributeError:
            pass

    def test_defaults(self) -> None:
        r = ScopeResult(passed=True)
        assert r.reason == ""
        assert r.unverified_files == []


# ---- Edge cases --------------------------------------------------------------

class TestEdgeCases:
    """Edge cases and false-positive avoidance."""

    def test_dotted_prose_not_file(self) -> None:
        """Tokens like 'e.g.' and '1.2' are not treated as files."""
        plan = (
            "1. Update maestro/planner.py e.g. the scope gate\n"
            "2. Test maestro/planner.py\n"
            "3. Version 1.2 of maestro/agent.py is fine\n"
            "4. Verify maestro/agent.py\n"
        )
        result = verify_scope(plan)
        assert result.passed is True

    def test_eg_not_counted_as_file(self) -> None:
        """'e.g.' is excluded by the >=2-char filename rule."""
        plan = "1. Do e.g. something useful with maestro/planner.py\n"
        result = verify_scope(plan)
        assert result.passed is True

    def test_regex_path_treats_basename_as_separate_file(self) -> None:
        """Without files_affected, 'planner.py' and 'maestro/planner.py'
        are separate entries in the regex fallback path."""
        plan = (
            "1. Add new logic in maestro/planner.py\n"
            "2. Check planner.py end-to-end\n"
            "3. Edit maestro/agent.py\n"
            "4. Validate agent.py behaviour\n"
        )
        result = verify_scope(plan)
        assert result.passed is False
        assert "maestro/planner.py" in result.unverified_files
        assert "maestro/agent.py" in result.unverified_files

    def test_files_affected_whitespace_stripped(self) -> None:
        plan = "1. Test planner.py and validate agent.py\n"
        result = verify_scope(
            plan,
            files_affected=["  maestro/planner.py  ", "  maestro/agent.py  "],
        )
        assert result.passed is True

    def test_files_affected_empty_entries_ignored(self) -> None:
        plan = "1. Test planner.py\n"
        result = verify_scope(
            plan,
            files_affected=["maestro/planner.py", "", "  "],
        )
        assert result.passed is True

    def test_blank_lines_ignored(self) -> None:
        plan = (
            "1. Update maestro/planner.py\n"
            "\n"
            "\n"
            "2. Test maestro/planner.py\n"
        )
        result = verify_scope(plan)
        assert result.passed is True
