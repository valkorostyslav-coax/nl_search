---
name: coax-code-review
description: Perform a structured COAX code review of a Python/Django/DRF/FastAPI project. Loads the project's recorded tech debt from Observer first, produces a graded analysis report at docs/analysis/<YYYY-MM-DD>_analysis.md using the COAX review template, cross-checks every finding against the tracked debt backlog, and drafts tech-debt tickets for what is not yet tracked. Use when asked to "review code", "audit the project", "do a code review", "create analysis", or similar — for Python projects. Run on the strongest reasoning model available, at high reasoning effort or above.
effort: xhigh
version: 1.4.0
updated: 2026-10-09
---

# COAX Code Review — Python

Structured code review for Python projects (Django, DRF, FastAPI, plain).

## Step 0 — Load the recorded tech debt (do this before anything else)

A review that re-reports debt the team already wrote down wastes everyone's time, and a review that re-raises a finding a developer already dismissed loses the reader. So before reading a line of code, build the **known-debt register** from Observer.

### 0.1 Resolve the Observer project

Read the `observer:` entry in the routing block of the repo-root `AGENTS.md`. The project id is the trailing segment of the URL — `https://<host>/projects/<id>`.

If there is no `observer:` entry, or it reads `none` / `TODO`, **stop and ask the user** for the Observer project link or id. Do not guess. You may offer candidates — `list_projects(query: "<product or repo name>")` — but the user confirms which one; never pick silently. Once confirmed, verify with `list_projects(by_id: <id>)`, then add it to the `AGENTS.md` routing block in the same `observer: <url>` form the neighbouring entries use, and continue.

### 0.2 Fetch the tech-debt tracked scopes

```text
list_tracked_scopes(by_project: <project_id>, by_category: "tech_debt")
```

The Observer field is **`category`**, not "kind"; the enum is `other | tech_debt | support | communication`. Each record carries `jira_key`, `jira_url`, `jira_status`, `name`, `original_estimate_seconds` and `time_spent_seconds`.

Also list the project's scopes **without** the category filter. Teams miscategorise, and a scope named "Refactoring" / "Cleanup" / "Improvements" filed under `other` is still the debt backlog. Treat such scopes as candidates and ask the user to confirm before folding them into the register.

### 0.3 Expand each scope into its tasks

```text
list_project_tasks(by_tracked_scope: <scope_id>, limit: 50, offset: <n>)
```

Page until `offset + records.size >= total`. Descriptions are full Jira bodies and a single scope can hold 150+ tasks, so **delegate this to a subagent** and ask it back for the compact register only — one row per task: Observer task id, title, one-line summary of the description, estimate, time spent.

Two caveats:

- The project-task serializer exposes `id`, `title`, `description`, `priority`, `original_estimate_seconds` and `time_spent_seconds` — but **not `jira_key` and not status**, in either `for_index` or `for_full`. To cite a ticket key, search Jira for the title (`searchJiraIssuesUsingJql`); otherwise reference the Observer task id.
- There is a `by_status` filter, but since status is not serialized you cannot see what it matched, and an unrecognised value returns an empty list rather than an error — so `total: 0` proves nothing. Do not report "no open debt" on the strength of it; confirm open-versus-done through Jira.

Optional context for the executive summary: `get_tech_debt_analytics(by_project: <id>)` returns booked estimate, spent hours, completion and remaining — i.e. how much debt work is already funded.

### 0.4 Handle the empty and broken cases explicitly

- **No `tech_debt` scope, or the scope has no tasks** — say so in the report. An empty register is itself worth a line in the executive summary: the project has no tracked debt backlog, so every finding below is unplanned work.
- **Observer unreachable** (MCP not authorized, request fails) — record the exact error, run the review anyway, and mark the cross-check appendix **not performed**. Never present an un-cross-checked finding list as cross-checked.

### 0.5 Carry forward the previous review's dismissals

List `docs/analysis/`. If an earlier `<date>_analysis.md` exists, read its Appendix A ledger and carry forward every finding the team marked **false positive** or **won't fix**. Those stay dismissed unless you have new evidence — and if you do re-raise one, say what changed.

## Discovery (mandatory before reviewing)

1. Read `.claude/CLAUDE.md` to load project-wide standards.
2. Read every file in `.claude/instructions/`.
3. Identify the project's framework (Django / DRF / FastAPI) and version.
4. Locate `Pipfile` / `pyproject.toml` / `requirements.txt` for dependency review.
5. Establish the scope — full project, or the specific paths the user named. The metrics subagents need it.

## Collect measured metrics (do this before analysing)

Ask **once, upfront**, in a single `AskUserQuestion` so the user decides one time:

> Before starting the review, would you like to collect automated metrics?
>
> 1. **Coverage** — runs the test suite to capture real coverage percentages
> 2. **Pylint** — score, code smells, duplication, complexity (does not run tests)
>
> Both are recommended — without them sections 3 and 6 are estimates rather than measurements.

Options: "Yes to both (Recommended)" / "Coverage only" / "Pylint only" / "Skip both".

Spawn the accepted subagents **in parallel**. They are safe to run concurrently because only the coverage agent runs the suite, and neither edits the project's configuration files:

- Coverage: *"Read `.claude/skills/coax-code-review/agents/coverage_agent.md` and follow every step in it. The review scope is: `<SCOPE>`. Return the data in the output format that file specifies."*
- Pylint: *"Read `.claude/skills/coax-code-review/agents/pylint_agent.md` and follow every step in it. The review scope is: `<SCOPE>`. Return the data in the output format that file specifies."*

Both agents clean up after themselves. Verify `git status` is clean once they finish; report it in the review if it is not.

Interpreting the responses:

- `COVERAGE_DATA` — use the numbers throughout §3, and cross-reference them in §6 (an F-band file at 0% coverage is a different finding from an F-band file that is well tested). The project's test instructions state real targets — Django 92%+, DRF 97%+, custom libs / FastAPI 100% — so always report actual-versus-target deltas against the framework in use.

  **`PROJECT_CONFIG_BASELINE` is context, not a finding.** The project's own coverage configuration is the authoritative figure. It deliberately filters paths the project does not test by policy (migrations, settings, admin, generated clients). A smaller denominator and a higher percentage are the **intended** behaviour of that configuration, not a defect in it.

  So: report the project's configured percentage as the headline number for §3. You may show the unfiltered whole-tree figure alongside it as context — it is useful for spotting untested subsystems — but **do not** raise a finding for the gap between the two, and do not call the configured number "overstated" or "wrong".

  Raise a coverage-configuration finding only where the setup is **broken**, not merely narrow: the suite does not run, coverage output is never produced, or the reported number cannot be reproduced. A missing `fail_under` is still worth a MINOR — no floor lets coverage regress silently.
- `QUALITY_DATA` — drive §6 from it. Honour the agent's `DISCOUNTED_SMELLS` list; presenting discounted noise as signal costs the report credibility. Note that the A–F bands are derived from pylint message density rather than a native rating, and say so in the report.
- `COVERAGE_FAILED` / `QUALITY_FAILED` — fall back to estimation for that section and **state the failure and its reason in the report**. Never present an estimate as a measurement.
- Metrics skipped — say so explicitly under §3 and §6 rather than silently estimating.

Also run whatever static analysis the project already carries (`pylint`, `ruff`, `black --check`, `pip-audit` / `safety`) for §2, §4 and §5. If a tool cannot execute, that is a finding: record the exact error and the workaround you used to get output.

### Prioritise by churn × complexity

Use the quality agent's `CHURN_X_COMPLEXITY_TOP_10` to order every refactoring recommendation. Files that are both complex and frequently changed carry the highest expected cost, so they come first — a B-band file touched 150 times outranks an F-band file nobody has opened in a year. Complexity alone ranks by how bad the code is; churn × complexity ranks by how much that badness is costing.

Present it as a table with churn, complexity and coverage side by side, and name the single worst cell explicitly as the recommended starting point. Where churn data is unusable (shallow clone), rank by complexity and say that churn was unavailable.

## Review Priority Order

1. **Project-Specific Instructions** (`.claude/CLAUDE.md`, `.claude/instructions/*.md`) — highest priority
2. **Architecture Compliance** — patterns documented in the project
3. **General Python/Django Best Practices** (PEP 8, etc.) — lowest priority

## What to Review

### Critical: project rules compliance

- Validate code against the project's specific guidelines (docstring style, import ordering, naming)
- Check testing requirements against the `test` document in `.claude/instructions/`
- Verify usage of recommended libraries from the `libraries` document in `.claude/instructions/`
- Confirm pre-commit and linter (pylint / ruff / black) configuration compliance

### Python / Django specifics

- PEP 8 conformance with documented exceptions (line length 120, docstring length 74)
- Django migration hygiene — no manual schema changes; conflicts resolved properly
- Logging format compliance (`%(levelname)s [%(asctime)s] - [%(name)s:%(funcName)s:%(lineno)s] %(message)s`)
- Pipenv setup; `PIPENV_VENV_IN_PROJECT=1` discipline
- DRF: serializer/viewset/permission patterns, JWT, CORS configuration
- Exception handling — no bare `except Exception`; catch detailed exceptions
- Documentation — Google docstring style, `Args:` / `Returns:` conventions, no docstrings in `__init__`
- Settings discipline — `djangorestframework-camel-case` for JS-consumed APIs, `CORS_ORIGIN_ALLOW_ALL` only in dev
- Static files via DRF `FileUploadParser`
- Single `send_email` task for email
- No magic numbers; constants extracted

### REST API checks

- Correct HTTP methods (GET/POST/PUT/PATCH/DELETE)
- Appropriate status codes
- Validation error shape: `{"id": ["..."]}` for field errors, `{"detail": "..."}` for general

## Process

1. **Load Recorded Debt**: Step 0 — Observer tracked scopes + their tasks + the previous report's dismissals, into the known-debt register
2. **Discover Context**: Read all instruction files in `.claude/instructions/`
3. **Collect Metrics**: coverage / pylint subagents plus the project's own static analysis
4. **Apply Project Rules**: Check code against the project's specific guidelines
5. **Validate Architecture**: Ensure architecture follows principles in `.claude/CLAUDE.md`
6. **General Python/Django Review**: Apply best practices as a secondary check
7. **Ignore external libs**: Skip analysis of generated / vendored / third-party code
8. **Cross-check**: Verdict every finding against the register
9. **Generate Report**: Produce `docs/analysis/<YYYY-MM-DD>_analysis.md` including both appendices
10. **Triage & Propose Tickets**: Present drafts, collect false positives, create only on approval

## Finding IDs

Give every finding a stable ID: `[AREA-NN]`, where `AREA` is the section code and `NN` is sequential within that area, numbered most-severe first.

| Code | Section |
| --- | --- |
| `DOC` | 1. Documentation |
| `LINT` | 2. Linters |
| `TEST` | 3. Tests |
| `LIB` | 4. Libraries & 3rd-party |
| `SEC` | 5. Configuration & Security |
| `ARCH` | 6. Code & Structure Review |
| `INT` | 7. External Integrations & Webhooks |
| `DB` | 8. Database Design |

IDs exist so findings can reference each other instead of being restated. When the same root cause surfaces in two sections, write it up **once** in full and cross-reference it everywhere else. The Validation Checklist and the prioritised recommendations must cite IDs so a reader can jump to the detail, and a later session can track which IDs were fixed.

Number by severity within each area: CRITICAL findings take the lowest numbers, then MAJOR, then MINOR.

## Finding format

**CRITICAL and MAJOR findings get an expanded block** — a one-line table entry is not enough to act on:

````markdown
#### [SEC-01] Secret key committed with a hardcoded fallback

**Files**: `config/settings/base.py:18-21`, `config/settings/prod.py:7`
**Impact**: <what goes wrong, in business terms — who can do what, to which data>
**Details**: <the evidence: the code, what you searched for and did not find, why the existing
guard does not hold, how you confirmed reachability>

**Recommendation**:

```python
# the actual fix, written against this codebase's names and conventions
```
````

Every such block must carry: exact file paths with line numbers, a concrete impact statement, the evidence trail, and a **code-level fix**. Where the codebase already implements the correct pattern somewhere else, point at that file — "apply the shape already used in `orders/services.py:42`" is far more actionable than a generic prescription, and it proves the fix fits the project.

**MINOR findings stay in the compact severity tables** — one row each, with clickable file links. Do not expand them; the tables are what make the report readable at length.

Sort within each section: CRITICAL first, then MAJOR, then MINOR.

## Cross-check findings against the tracked debt

Do this once the findings are final and **before** writing the report — the verdicts change how §10 prioritises.

Give every finding one of four verdicts against the Step 0 register:

| Verdict | Meaning | What it changes |
| --- | --- | --- |
| `TRACKED` | A register ticket already covers this finding | Keep the finding, cite the scope + ticket, draft **no** new ticket |
| `PARTIAL` | A register ticket is related but narrower or broader | Cite it, then draft a delta ticket or propose extending the existing one |
| `NEW` | Nothing in the register covers it | Draft a ticket |
| `DISMISSED` | A previous review marked it false positive / won't fix | Do not re-raise as a finding; record it in the ledger with the earlier reason |

Match on **substance, not title**. A ticket called "Refactor webhooks" is not automatically the same work as `[INT-01] no signature verification on any webhook endpoint` — read the description before calling anything `TRACKED`. When you cannot tell, the verdict is `PARTIAL`, not `TRACKED`; over-claiming coverage hides real work.

Render it as **Appendix A — Tech-debt cross-check**, after §10, with the register's provenance in the first line (Observer project id, scope keys, fetch date):

| Finding | Severity | Verdict | Tracked scope | Ticket | Note |
| --- | --- | --- | --- | --- | --- |
| `[SEC-01]` | CRITICAL | NEW | — | — | Nothing in the register touches this |
| `[ARCH-03]` | MAJOR | PARTIAL | `CXOB-563` | task 68665 | Ticket covers the view layer only |

Then feed the verdicts back into §10. A `TRACKED` P0 and a `NEW` P0 are different organisational problems: the first is a scheduling failure — the team knew and did not schedule it — and the second is a discovery gap. Say which kind dominates; that sentence is usually more actionable than the finding list itself.

Appendix A also carries the **dismissal ledger** — every `DISMISSED` finding, its original ID and date, and the reason it was rejected — so the next review inherits it via Step 0.5.

## Propose tech-debt tickets

After the report is written, turn the `NEW` and `PARTIAL` findings into ticket drafts. This is a **proposal step, not a write step.**

**Never create Jira issues without explicit approval in this conversation.** Drafting is the deliverable; creation is a separate action the user asks for. When they do approve, create the issues under the tech-debt scope's Jira parent (the tracked scope's `jira_key`) so Observer picks them up on its next pull, and set an `original_estimate` — estimate-versus-spent is exactly what `get_tech_debt_analytics` reports, and a ticket with no estimate makes that analytics blind.

**Group by remediation unit, not by finding.** Findings that share one root cause and one fix become one ticket citing every ID it closes. Twelve missing indexes are one ticket, not twelve. Equally, do not collapse the whole report into a single "address code review" epic — a ticket a developer cannot finish in a sprint is not a ticket. Match the title style already used by tickets in the register.

If the project has **no** `tech_debt` tracked scope at all, the first proposed ticket is the scope itself — a parent issue to hold the rest, to be categorised `tech_debt` in Observer.

Draft each ticket in this shape, in **Appendix B — Proposed tech-debt tickets**:

````markdown
### Draft 1 — <title, imperative, matching the register's title style>

**Parent / tracked scope**: `<jira_key>` — <scope name>  (or: *new scope required*)
**Closes findings**: `[SEC-01]`, `[SEC-04]`
**Severity**: CRITICAL · **Estimate**: <middle-developer figure from §10>

**Problem** — <business impact: who can do what, to which data, or what it costs the team>

**Evidence** — `path/to/module.py:12-18`, `path/to/other.py:44`

**Proposed fix**

```python
# the fix from the finding block, in this codebase's conventions
```

**Acceptance criteria**

- [ ] <testable outcome>
- [ ] <test added / lint passes / etc.>

**Risk if not done** — <one line>
````

### Triage pass — the developer decides what is real

Some findings will be wrong, and the developer is the authority on which. After presenting the drafts, ask for a triage in one reply:

> Review the drafts above and tell me which findings to drop — reply with the IDs and a short reason, e.g. `SEC-04 false positive — handled by the nginx rule`, `DB-07 won't fix — table is being retired`. Everything you do not name, I will treat as confirmed.

Wait for the answer. Then:

- Remove dismissed findings from Appendix B and move them into the Appendix A ledger with the developer's reason and today's date, so the next review does not resurrect them.
- If a dismissal invalidates a §10 recommendation or changes the overall grade, update those too — a report whose summary still counts a withdrawn finding is wrong.
- Only after the triage, and only if the user asks, create the surviving drafts in Jira.

## Output

Write the report to `docs/analysis/<YYYY-MM-DD>_analysis.md` strictly following the bundled `assets/analysis-template.md`. The report MUST:

- Include ALL sections from the template (Documentation, Linters, Tests, Libraries & 3rd-party Software, Configuration & Security, Code & Structure Review, External Integrations & Webhooks, Database Design, Validation Checklist, Executive Summary)
- Be a single consolidated file (see existing analyses for examples)
- Give every finding an ID (`[AREA-NN]`) and cross-reference rather than restate
- Expand CRITICAL / MAJOR findings into blocks with a code-level fix; keep MINOR in tables
- List affected files with line numbers for each finding
- Report measured coverage and code-quality metrics where collected, and state explicitly where a metric was estimated, skipped, or failed to collect
- Report coverage against the project's framework target (Django 92%+ / DRF 97%+ / FastAPI 100%)
- Include the churn × complexity table and use it to order refactoring recommendations
- Estimate fix effort per developer level (junior / middle / senior)
- Include pessimistic AI time-saved estimate per level (cap at 40%)
- Provide prioritized, actionable recommendations, citing finding IDs, with code examples
- End with **Appendix A — Tech-debt cross-check** (register provenance, per-finding verdict table, dismissal ledger) and **Appendix B — Proposed tech-debt tickets**. If Observer was unreachable, Appendix A still appears and states that the cross-check was **not performed**, with the error

The ten template sections stay exactly as the template defines them — the appendices are additive and sit after §10, so reports remain comparable across projects and stacks.

Before writing anything, read the template: `read_file .claude/skills/coax-code-review/assets/analysis-template.md`
