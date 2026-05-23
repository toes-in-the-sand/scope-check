# scope-check

Standalone plan-scope verification for multi-file plans. Ensures every code
file in a plan has at least one step with verification language
(test / verify / assert / check / validate / confirm).

Extracted from
[maestro's `check_plan_scope`](https://github.com/thomas-sodon/maestro/blob/main/maestro/planner.py)
as a dependency-free, reusable package.

## Rules

- **Single-file plans** always pass.
- **Multi-file plans** pass only when every code file appears in a step
  containing verification language.
- **Doc files** (`CLAUDE.md`, `README*.md`, `docs/**/*.md`) are exempt --
  updating the prose is itself the verification.

## Install

```bash
pip install .
```

For development (includes pytest):

```bash
pip install . --group dev
```

## Usage

### Command line

Pass a plan file:

```bash
scope-check plan.md
```

Or pipe via stdin:

```bash
cat plan.md | scope-check
```

Optionally provide the explicit file list (enables basename-aware matching):

```bash
scope-check plan.md --files src/app.py src/util.py lib/helper.py
```

Use `--quiet` / `-q` to suppress output on success (useful in CI):

```bash
scope-check plan.md --quiet
```

### Exit codes

| Code | Meaning |
|------|---------|
| 0    | Plan passes scope verification |
| 1    | Plan fails -- unverified files found |
| 2    | Usage error (file not found, no input) |

### Example output

A passing plan:

```
$ scope-check plan.md
PASS: plan scope verification passed
```

A failing plan:

```
$ scope-check plan.md
FAIL: Plan-scope gate: multi-file plan lacks per-file verification for: src/app.py, lib/helper.py

Unverified files:
  - src/app.py
  - lib/helper.py
```

### Python API

```python
from scope_check import verify_scope

plan = """\
1. Update src/app.py with the new feature
2. Test src/app.py with unit tests
3. Update lib/helper.py with utilities
4. Verify lib/helper.py works correctly
"""

result = verify_scope(plan)
print(result.passed)           # True
print(result.reason)           # ""
print(result.unverified_files) # []
```

With an explicit file list:

```python
result = verify_scope(
    plan_text,
    files_affected=["src/app.py", "lib/helper.py"],
)
```

## Running tests

```bash
pytest tests/ -v
```

## Origin

This package extracts the plan-scope verification gate from
[maestro](https://github.com/thomas-sodon/maestro), an autonomous AI agent.
The original `check_plan_scope` function in
[`maestro/planner.py`](https://github.com/thomas-sodon/maestro/blob/main/maestro/planner.py)
rejects multi-file evolution plans that lack per-file verification steps,
enforcing that every code change is paired with a check.

scope-check packages that same logic as a standalone, dependency-free tool
so it can be used in any project or CI pipeline.

## License

MIT
