---
name: validate-implementation
description: 'Python / Django agent self-check run BEFORE handing work back / before a human opens a PR. Runs ruff, mypy, the tests for the modules the change touched, an acceptance cross-check against the ticket''s ACs, an architecture-conformance check, bandit, and an artifact drift-check, then iterates until green. Use when asked to "finish", "wrap up", "verify before PR", "run validate-implementation", "is this done", or at the end of any Python implementation task.'
version: 2.0.0
updated: 2026-07-28
---

# Validate Implementation — Python / Django

The **agent-level** gate in the three-layer model (AC9):

> **validate-implementation self-check (this skill) → CI gate → human phase-exit approval**

Each layer is distinct and non-substitutable. This is the first and the only one the agent owns. It never opens a PR, accesses a server, or deploys — those are hard limits (§E). It prepares a clean diff on the local/feature branch.

> **Owned by the Python competence lead.** Tune the commands and checks below as the stack and conventions evolve — this file is meant to be edited gradually.

## Inputs

1. The **ticket** being implemented (Jira key + its Acceptance Criteria). If the ACs are not in context, fetch them first — the acceptance cross-check depends on them.
2. The command set below. A repo MAY override any command via a `## Build & test` section in its `AGENTS.md`; if that section is present, those commands win.

## The seven checks (run in this order)

Run every check. Do **not** stop at the first failure — collect all failures, then fix and re-run.

1. **Lint** — `ruff check .` (or `flake8`). Zero offenses.
2. **Format** — `ruff format --check .`. Formatted (run `ruff format .` if not).
3. **Type-check** — `mypy .`. No type errors.
4. **Tests** — run only the tests for the **modules your change touched**, not the whole suite by default (e.g. `pytest path/to/app/tests/` or `pytest -k <affected>`). Run the full suite only when the change is broad, crosses apps, or you are unsure of the blast radius. Selected tests green; never delete or skip tests to pass.
5. **Acceptance cross-check** — diff the implementation against **each** AC on the ticket. For every AC state: satisfied / not satisfied / out-of-scope, with the file(s) that satisfy it. Any unsatisfied in-scope AC blocks completion.
6. **Architecture + security** — run the `python-reviewer` agent against the diff (no layer/pattern violations) and `bandit -r <changed paths>` (no medium+ findings); confirm nothing matching the `.aiignore` secret patterns was added.

7. **Artifact drift** — run the `drift-check` skill over the artifacts this change **consumed or updated** (DFA, `tokens.json`, schemas, diagrams, the ticket's ACs). A MAJOR-severity stale input blocks; for MINOR/PATCH, judge and say what you concluded. The Impact summary is authored *after* this check passes, so it is out of scope here — `drift-check` is re-run on it once it exists.

## Iterate until green

```text
loop:
  run the checks, capturing output
  if all pass:            report PASS summary, stop
  if any fail:            READ the output, fix the cause (not the symptom), re-run
  if a check cannot run:  report which and why — never mark it PASS
```

Do not report "done" until every check is green or explicitly out-of-scope with a reason.

## Command set

| Check | Command | Pass condition |
| --- | --- | --- |
| **Lint** | `ruff check .` (or `flake8`) | zero offenses (`ruff check --fix .` to autocorrect) |
| **Format** | `ruff format --check .` | formatted; run `ruff format .` if not |
| **Type-check** | `mypy .` | no type errors |
| **Tests (affected only)** | `pytest <paths for the changed modules>` or `pytest -k <expr>` | selected tests pass; full suite only for broad changes |
| **Acceptance cross-check** | manual diff vs the ticket's ACs | every in-scope AC satisfied, with the file that satisfies it |
| **Architecture conformance** | the `python-reviewer` agent on the diff | no layer/pattern violations |
| **Security / secret-scan** | `bandit -r <changed paths>` | no medium+ findings; nothing matching the `.aiignore` secret patterns |
| **Artifact drift** | the `drift-check` skill | no MAJOR `STALE INPUT` on artifacts this change consumed or updated |

Notes: respect PEP 8 and the 120-char line limit (see `AGENTS.md`); do not weaken linter config or delete tests to pass. If a tool isn't installed, add it to the dev dependencies rather than skipping.

## Output

- Per-check: `PASS` / `FAIL` / `SKIPPED (reason)`.
- Acceptance cross-check: one line per AC → satisfied / not / out-of-scope + evidence file.
- Green: `VALIDATE-IMPLEMENTATION: PASS — ready for human review`.
- Blocked: the exact failing checks and what remains. Never open a PR yourself.
