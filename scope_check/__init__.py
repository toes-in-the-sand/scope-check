"""scope-check: standalone plan-scope verification for multi-file plans.

Extracted from maestro's ``check_plan_scope`` (maestro/planner.py).
Dependency-free — uses only the Python standard library.

Usage::

    from scope_check import verify_scope

    result = verify_scope(plan_text)
    if not result.passed:
        print(result.reason)
        print("Unverified files:", result.unverified_files)
"""

from scope_check.core import ScopeResult, verify_scope

__all__ = ["ScopeResult", "verify_scope"]
__version__ = "0.1.0"
