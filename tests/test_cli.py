"""Tests for scope_check.cli — CLI entry point.

Covers direct ``main()`` calls and subprocess invocation.
"""

from __future__ import annotations

import io
import os
import subprocess
import sys
import tempfile
from unittest import mock

import pytest
from scope_check.cli import main

# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _write_tmp(content: str) -> str:
    """Write content to a named temporary file and return its path."""
    fd, path = tempfile.mkstemp(suffix=".txt", prefix="scope_check_test_")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(content)
    return path


# ---------------------------------------------------------------------------
# Direct main() calls — file input
# ---------------------------------------------------------------------------

class TestFileInput:
    """CLI reads plan from a file path argument."""

    def test_passing_plan(self, tmp_path: object) -> None:
        plan_file = _write_tmp(
            "1. Update maestro/planner.py with new gate\n"
            "2. Test maestro/planner.py with unit tests\n"
            "3. Update maestro/agent.py to call the gate\n"
            "4. Verify maestro/agent.py integration works\n"
        )
        try:
            assert main([plan_file]) == 0
        finally:
            os.unlink(plan_file)

    def test_failing_plan(self) -> None:
        plan_file = _write_tmp(
            "1. Update maestro/planner.py with new gate\n"
            "2. Update maestro/agent.py to call the gate\n"
        )
        try:
            assert main([plan_file]) == 1
        finally:
            os.unlink(plan_file)

    def test_file_not_found(self) -> None:
        assert main(["/nonexistent/plan.txt"]) == 2

    def test_quiet_suppresses_pass_output(self, capsys: pytest.CaptureFixture[str]) -> None:
        plan_file = _write_tmp(
            "1. Update maestro/planner.py — test it\n"
            "2. Update maestro/agent.py — verify it\n"
        )
        try:
            assert main(["--quiet", plan_file]) == 0
            captured = capsys.readouterr()
            assert captured.out == ""
        finally:
            os.unlink(plan_file)

    def test_quiet_fail_still_prints(self, capsys: pytest.CaptureFixture[str]) -> None:
        plan_file = _write_tmp(
            "1. Update maestro/planner.py with new gate\n"
            "2. Update maestro/agent.py to call the gate\n"
        )
        try:
            assert main(["--quiet", plan_file]) == 1
            captured = capsys.readouterr()
            assert "FAIL" in captured.out
        finally:
            os.unlink(plan_file)


# ---------------------------------------------------------------------------
# Direct main() calls — stdin input
# ---------------------------------------------------------------------------

class TestStdinInput:
    """CLI reads plan from stdin when no file argument is given."""

    def test_stdin_passing_plan(self) -> None:
        plan = (
            "1. Update maestro/planner.py — test the output\n"
            "2. Update maestro/agent.py — verify the integration\n"
        )
        with mock.patch("sys.stdin", new=io.StringIO(plan)), mock.patch(
            "sys.stdin.isatty", return_value=False,
        ):
            assert main([]) == 0

    def test_stdin_failing_plan(self) -> None:
        plan = (
            "1. Update maestro/planner.py\n"
            "2. Update maestro/agent.py\n"
        )
        with mock.patch("sys.stdin", new=io.StringIO(plan)), mock.patch(
            "sys.stdin.isatty", return_value=False,
        ):
            assert main([]) == 1

    def test_stdin_tty_error(self) -> None:
        """If stdin is a terminal and no file given, exit with usage error."""
        stdin_mock = io.StringIO()
        stdin_mock.isatty = lambda: True  # type: ignore[assignment]
        with mock.patch("sys.stdin", new=stdin_mock):
            assert main([]) == 2


# ---------------------------------------------------------------------------
# --files flag
# ---------------------------------------------------------------------------

class TestFilesAffectedFlag:
    """The --files flag provides an explicit file list."""

    def test_files_flag_pass(self) -> None:
        plan_file = _write_tmp(
            "1. Implement the feature\n"
            "2. Test planner.py and verify agent.py\n"
        )
        try:
            assert main([
                plan_file,
                "--files", "maestro/planner.py", "maestro/agent.py",
            ]) == 0
        finally:
            os.unlink(plan_file)

    def test_files_flag_fail(self) -> None:
        plan_file = _write_tmp(
            "1. Implement the feature\n"
            "2. Deploy it\n"
        )
        try:
            assert main([
                plan_file,
                "--files", "maestro/planner.py", "maestro/agent.py",
            ]) == 1
        finally:
            os.unlink(plan_file)

    def test_files_flag_with_stdin(self) -> None:
        plan = "1. Test planner.py and verify agent.py\n"
        with mock.patch("sys.stdin", new=io.StringIO(plan)), mock.patch(
            "sys.stdin.isatty", return_value=False,
        ):
            assert main([
                "--files", "maestro/planner.py", "maestro/agent.py",
            ]) == 0


# ---------------------------------------------------------------------------
# Output format
# ---------------------------------------------------------------------------

class TestOutputFormat:
    """Verify the stdout / stderr messages."""

    def test_pass_message(self, capsys: pytest.CaptureFixture[str]) -> None:
        plan_file = _write_tmp("1. Only one file.py here\n")
        try:
            assert main([plan_file]) == 0
            captured = capsys.readouterr()
            assert "PASS" in captured.out
        finally:
            os.unlink(plan_file)

    def test_fail_message_lists_files(self, capsys: pytest.CaptureFixture[str]) -> None:
        plan_file = _write_tmp(
            "1. Update maestro/planner.py with new gate\n"
            "2. Update maestro/agent.py to call the gate\n"
        )
        try:
            assert main([plan_file]) == 1
            captured = capsys.readouterr()
            assert "FAIL" in captured.out
            assert "planner.py" in captured.out
            assert "agent.py" in captured.out
            assert "Unverified files:" in captured.out
        finally:
            os.unlink(plan_file)

    def test_empty_plan(self, capsys: pytest.CaptureFixture[str]) -> None:
        plan_file = _write_tmp("")
        try:
            assert main([plan_file]) == 0
            captured = capsys.readouterr()
            assert "PASS" in captured.out
        finally:
            os.unlink(plan_file)

    def test_main_returns_int(self) -> None:
        plan_file = _write_tmp("1. Single file.py only\n")
        try:
            rc = main([plan_file])
            assert isinstance(rc, int)
        finally:
            os.unlink(plan_file)


# ---------------------------------------------------------------------------
# Subprocess invocation — exercises the real CLI entry point end-to-end
# ---------------------------------------------------------------------------

class TestSubprocess:
    """Run the CLI as a subprocess to verify the entry point integration."""

    def test_subprocess_pass(self) -> None:
        plan_file = _write_tmp(
            "1. Update maestro/planner.py with new gate\n"
            "2. Test maestro/planner.py with unit tests\n"
            "3. Update maestro/agent.py to call the gate\n"
            "4. Verify maestro/agent.py integration works\n"
        )
        try:
            result = subprocess.run(
                [sys.executable, "-m", "scope_check.cli", plan_file],
                capture_output=True,
                text=True,
                timeout=10,
            )
            assert result.returncode == 0
            assert "PASS" in result.stdout
        finally:
            os.unlink(plan_file)

    def test_subprocess_fail(self) -> None:
        plan_file = _write_tmp(
            "1. Update maestro/planner.py with new gate\n"
            "2. Update maestro/agent.py to call the gate\n"
        )
        try:
            result = subprocess.run(
                [sys.executable, "-m", "scope_check.cli", plan_file],
                capture_output=True,
                text=True,
                timeout=10,
            )
            assert result.returncode == 1
            assert "FAIL" in result.stdout
            assert "planner.py" in result.stdout
            assert "agent.py" in result.stdout
        finally:
            os.unlink(plan_file)

    def test_subprocess_stdin(self) -> None:
        plan = (
            "1. Update maestro/planner.py — test the output\n"
            "2. Update maestro/agent.py — verify the integration\n"
        )
        result = subprocess.run(
            [sys.executable, "-m", "scope_check.cli"],
            input=plan,
            capture_output=True,
            text=True,
            timeout=10,
        )
        assert result.returncode == 0
        assert "PASS" in result.stdout

    def test_subprocess_file_not_found(self) -> None:
        result = subprocess.run(
            [sys.executable, "-m", "scope_check.cli", "/nonexistent/plan.txt"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        assert result.returncode == 2
        assert "error" in result.stderr

    def test_subprocess_quiet(self) -> None:
        plan_file = _write_tmp(
            "1. Update maestro/planner.py — test it\n"
            "2. Update maestro/agent.py — verify it\n"
        )
        try:
            result = subprocess.run(
                [sys.executable, "-m", "scope_check.cli", "--quiet", plan_file],
                capture_output=True,
                text=True,
                timeout=10,
            )
            assert result.returncode == 0
            assert result.stdout == ""
        finally:
            os.unlink(plan_file)

    def test_subprocess_files_flag(self) -> None:
        plan_file = _write_tmp(
            "1. Implement the feature\n"
            "2. Test planner.py and verify agent.py\n"
        )
        try:
            result = subprocess.run(
                [
                    sys.executable, "-m", "scope_check.cli",
                    plan_file,
                    "--files", "maestro/planner.py", "maestro/agent.py",
                ],
                capture_output=True,
                text=True,
                timeout=10,
            )
            assert result.returncode == 0
        finally:
            os.unlink(plan_file)
