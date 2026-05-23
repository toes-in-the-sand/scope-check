"""Command-line interface for scope-check.

Reads a plan from a file path argument or stdin, runs ``verify_scope``,
and prints pass/fail with details.  Exit code 0 on pass, 1 on fail.

Usage::

    scope-check plan.txt
    scope-check plan.txt --files src/app.py src/util.py
    cat plan.txt | scope-check
    cat plan.txt | scope-check --files src/app.py src/util.py
"""

from __future__ import annotations

import argparse
import sys

from scope_check.core import verify_scope


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="scope-check",
        description=(
            "Verify that a multi-file plan includes per-file "
            "verification language (test/verify/assert/check/validate/confirm)."
        ),
    )
    parser.add_argument(
        "plan_file",
        nargs="?",
        default=None,
        help="Path to a plan file. Reads from stdin when omitted.",
    )
    parser.add_argument(
        "--files",
        nargs="+",
        dest="files_affected",
        default=None,
        metavar="FILE",
        help=(
            "Explicit list of files the plan touches. "
            "When provided, enables basename-aware matching instead of "
            "regex extraction from plan text."
        ),
    )
    parser.add_argument(
        "--quiet", "-q",
        action="store_true",
        default=False,
        help="Suppress output on success; only print on failure.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Entry point for the ``scope-check`` CLI.

    Returns 0 on pass, 1 on fail, 2 on usage error.
    """
    parser = _build_parser()
    args = parser.parse_args(argv)

    # Read plan text from file or stdin.
    if args.plan_file is not None:
        try:
            with open(args.plan_file, encoding="utf-8") as f:
                plan_text = f.read()
        except FileNotFoundError:
            print(f"error: file not found: {args.plan_file}", file=sys.stderr)
            return 2
        except OSError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
    else:
        if sys.stdin.isatty():
            print(
                "error: no plan file specified and stdin is a terminal\n"
                "usage: scope-check <plan-file> or pipe plan text via stdin",
                file=sys.stderr,
            )
            return 2
        plan_text = sys.stdin.read()

    result = verify_scope(plan_text, files_affected=args.files_affected)

    if result.passed:
        if not args.quiet:
            print("PASS: plan scope verification passed")
        return 0

    # Failure output.
    print(f"FAIL: {result.reason}")
    if result.unverified_files:
        print("\nUnverified files:")
        for path in result.unverified_files:
            print(f"  - {path}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
