"""Plan-scope verification for multi-file plans.

Extracted from maestro's ``check_plan_scope`` (maestro/planner.py).
Dependency-free — uses only the Python standard library.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# Result type
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ScopeResult:
    """Outcome of a plan-scope verification.

    Attributes:
        passed: ``True`` when the plan satisfies the scope gate.
        reason: Human-readable explanation when ``passed`` is ``False``;
                empty string on success.
        unverified_files: File paths that lack per-file verification language.
                          Empty when the plan passes.
    """

    passed: bool
    reason: str = ""
    unverified_files: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Internal constants
# ---------------------------------------------------------------------------

# Curated allow-list of source / doc extensions used in the bare-filename
# fallback (no directory separator present).
_FILE_EXT_ALLOW_LIST = "py|md|toml|json|yaml|yml|js|ts|sh|html|css|txt"

# Matches common file-path patterns inside plan text.
#
# To avoid false positives on dotted prose tokens (``e.g.``, ``1.2``,
# ``github.com``) we require EITHER an embedded ``/`` (path-like form)
# OR an extension from the curated allow-list.  The base filename must
# be at least two characters, which excludes ``e.g`` and ``i.e``.
_FILE_PATH_RE = re.compile(
    rf"""
    (?:^|[\s`"'(])                          # boundary: start, ws, or quote/paren
    (
        (?:[a-zA-Z0-9_.-]+/)+               # one or more directory segments
        [a-zA-Z0-9_-]{{2,}}                 # >=2-char base filename
        \.[a-zA-Z0-9]{{1,10}}               # .extension (any when path-form)
        |
        [a-zA-Z0-9_-]{{2,}}                 # >=2-char base filename
        \.(?:{_FILE_EXT_ALLOW_LIST})\b      # extension from allow-list
    )
    """,
    re.VERBOSE,
)

# Matches verification language in step / plan descriptions.
_VERIFICATION_RE = re.compile(
    r"\b(?:tests?|tested|testing|verif(?:y|ies|ied|ying)|asserts?|asserted|asserting|"
    r"checks?|checked|checking|validates?|validated|validating|validation|"
    r"confirms?|confirmed|confirming)\b",
    re.IGNORECASE,
)

# Prose-doc files where writing the prose IS the verification — exempt
# from the verification-language requirement.
_DOC_FILE_RES: tuple[re.Pattern[str], ...] = (
    re.compile(r"^CLAUDE\.md$"),
    re.compile(r"^README(?:\.[^/]+)?\.md$"),
    re.compile(r"^docs/.*\.md$"),
)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _is_doc_only_file(path: str) -> bool:
    """Return ``True`` for prose-doc files exempt from the scope-gate
    verification requirement (CLAUDE.md, README*.md, docs/**/*.md)."""
    return any(rx.match(path) for rx in _DOC_FILE_RES)


def _file_referenced_in(description: str, file_path: str) -> bool:
    """Return ``True`` when *description* references *file_path* either by
    full path or by basename, both boundary-anchored."""
    if not file_path:
        return False
    _BOUNDARY = r"""(?:^|[\s`"'(/])"""
    if re.search(rf"{_BOUNDARY}{re.escape(file_path)}\b", description):
        return True
    base = file_path.rsplit("/", 1)[-1]
    if not base:
        return False
    return re.search(rf"{_BOUNDARY}{re.escape(base)}\b", description) is not None


def _find_unverified_code_files(
    steps: list[str],
    files_affected: list[str] | None = None,
) -> list[str]:
    """Identify code files lacking per-file verification language.

    *steps* is a list of step description strings.
    *files_affected* is the optional canonical file list.

    Returns file paths for every non-doc file whose mentioning steps
    lack verification keywords.
    """
    file_to_step_indices: dict[str, list[int]] = {}

    if files_affected:
        canonical = [f.strip() for f in files_affected if f and f.strip()]
        for path in canonical:
            file_to_step_indices.setdefault(path, [])
        for idx, step in enumerate(steps):
            for path in canonical:
                if _file_referenced_in(step, path):
                    file_to_step_indices[path].append(idx)
    else:
        for idx, step in enumerate(steps):
            for m in _FILE_PATH_RE.finditer(step):
                path = m.group(1)
                file_to_step_indices.setdefault(path, []).append(idx)

    gaps: list[str] = []
    for path, step_indices in sorted(file_to_step_indices.items()):
        if _is_doc_only_file(path):
            continue
        has_verification = any(
            _VERIFICATION_RE.search(steps[i]) for i in step_indices
        )
        if not has_verification:
            gaps.append(path)

    return gaps


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def verify_scope(
    plan_text: str,
    *,
    files_affected: list[str] | None = None,
) -> ScopeResult:
    """Check whether a multi-file plan includes per-file verification language.

    This is a standalone, dependency-free extraction of maestro's
    ``check_plan_scope`` gate.  It enforces the rule:

    - **Single-file (or zero-file) plans always pass.**
    - **Multi-file plans** pass only when every touched code file appears
      in at least one step whose description contains verification
      language (test / verify / assert / check / validate / confirm).
    - **Prose-doc files** (``CLAUDE.md``, ``README*.md``, ``docs/**/*.md``)
      are exempt — updating the prose is itself the verification.

    Parameters
    ----------
    plan_text:
        The full plan text.  Each line (or paragraph) is treated as a
        separate step.  Blank lines are ignored.
    files_affected:
        Optional explicit list of files the plan touches.  When provided,
        step descriptions are scanned only to attribute verification
        language to each canonical file by full-path or basename match.
        When ``None``, file paths are extracted from the plan text via
        regex (legacy fallback).

    Returns
    -------
    ScopeResult
        ``.passed`` is ``True`` when the plan satisfies the gate.
        ``.reason`` is a human-readable rejection message (empty on pass).
        ``.unverified_files`` lists the files missing verification language.
    """
    # Split plan text into steps (non-blank lines).
    steps = [line.strip() for line in plan_text.splitlines() if line.strip()]

    if not steps:
        return ScopeResult(passed=True)

    # Determine total distinct files (including docs) for the single-file
    # exemption — must happen before filtering out doc files.
    file_to_step_indices: dict[str, list[int]] = {}
    if files_affected:
        canonical = [f.strip() for f in files_affected if f and f.strip()]
        for path in canonical:
            file_to_step_indices.setdefault(path, [])
        for idx, step in enumerate(steps):
            for path in canonical:
                if _file_referenced_in(step, path):
                    file_to_step_indices[path].append(idx)
    else:
        for idx, step in enumerate(steps):
            for m in _FILE_PATH_RE.finditer(step):
                path = m.group(1)
                file_to_step_indices.setdefault(path, []).append(idx)

    if len(file_to_step_indices) <= 1:
        return ScopeResult(passed=True)

    unverified = _find_unverified_code_files(steps, files_affected)

    if not unverified:
        return ScopeResult(passed=True)

    return ScopeResult(
        passed=False,
        reason=(
            f"Plan-scope gate: multi-file plan lacks per-file verification "
            f"for: {', '.join(unverified)}"
        ),
        unverified_files=unverified,
    )
