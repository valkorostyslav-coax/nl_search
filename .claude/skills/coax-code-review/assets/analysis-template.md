## Review Template

**Technology-agnostic.** It defines the shape of the report — sections, finding format, grades, required tables — and nothing about the stack. Ruby, Python, Node, React, Go, PHP, mobile: the same ten sections, the same IDs, the same tables.

The invoking skill supplies everything stack-specific: which tools collect the metrics, which architecture is audited, which conventions count as violations. **Do not adapt the template to the stack — adapt the skill.**

Keep every section, in order, even when it does not apply: mark it `**N/A** — <one-line reason>` rather than dropping it, so reports across projects stay comparable and a reader can tell "not applicable" from "not reviewed". A frontend-only project still gets a §8; it just says there is no database.

### Finding IDs and formats

Every finding carries a stable ID — `[DOC-NN]`, `[LINT-NN]`, `[TEST-NN]`, `[LIB-NN]`, `[SEC-NN]`, `[ARCH-NN]`, `[INT-NN]`, `[DB-NN]` — numbered most-severe first within its area. Describe each root cause once; cross-reference it elsewhere by ID.

A skill may rename `ARCH` when the architecture under audit has a proper name worth using (e.g. `ABDI`). Every other code is fixed.

**CRITICAL / MAJOR** findings use the expanded block form:

````markdown
#### [SEC-01] Short imperative title

**Files**: `path/to/file:5-7`, `path/to/other:12`
**Impact**: <who can do what, to which data — business terms, not code terms>
**Details**: <evidence: the code, what you searched for and did not find, why the existing guard
does not hold, how reachability was confirmed>

**Recommendation**:

```<the project's language>
// the fix, in this codebase's names and conventions
```
````

Where the codebase already implements the correct pattern elsewhere, point at that file — "apply the shape already used in `<path>:<line>`" is far more actionable than a generic prescription, and it proves the fix fits the project.

**MINOR** findings stay in the compact `| Severity | Finding |` tables, one row each, with clickable file links and line numbers.

### Grades description

- **CRITICAL**: Immediate improvements required! Further use of application is risky for customers or business owner.
- **POOR**: Major issues present. Application is not safe for continued development.
- **DECENT**: No direct risks, but improvements needed to continue development.
- **GOOD**: No critical issues, but refactoring and improvements recommended.
- **GREAT**: Application is running without issues and has safety, performance, and maintainability margin.

If most of the code follows the rules but there are some deviations, treat them as technical debt and do not reduce the grade significantly. Count a small number of deviations as mistakes only if they are critical, like security issues.

### 1. Documentation

Readme, development setup, deployment instructions:

- README includes project overview, structure, setup and deployment instructions.
- Clarity, completeness, up-to-date information.
- Referenced files, scripts and links actually exist.

### 2. Linters

Configuration & results:

- Linters and formatters present and properly configured.
- Project code style follows the linter rules and project standards.
- The tools can actually execute on the project's current runtime version — a linter that aborts on startup is a finding, not a clean result.
- CI enforces them.

### 3. Tests

Coverage percentage, quality of tests:

- Automated tests present.
- Quality, reliability and relevance of tests.
- Critical paths and edge cases covered.
- Measured against the project's own testing policy, which may prescribe *which* code must be tested rather than a percentage.

#### 3.1 Measured coverage

Name the tool and state the collection method — **`<tool>` `<version>` (measured)**, **estimated**, or **collection failed: `<reason>`** — before any number. Never present an estimate as a measurement.

When measured, report:

| Layer / directory | Files touched | Line coverage | Function-body coverage | Status |
| --- | --- | --- | --- | --- |
| `<entry-point layer>` | X / Y | XX.X% | XX.X% | vs target |
| `<domain / business layer>` | | | | |
| `<data / persistence layer>` | | | | |
| `<shared / infrastructure layer>` | | | | |

Plain line coverage credits declaration lines executed at load or import time, so a directory of thin declarative files — serializers, schemas, config objects, type definitions, constant tables — can read 100% with no tested behaviour. Report **function-body coverage** (lines inside function/method bodies) alongside it and treat that as the honest signal. Where the tooling cannot separate the two, say so.

Also report: overall line / branch / function-body coverage; actual-versus-target deltas where the project's test instructions state targets; the lowest-coverage files (>0%, ≥10 relevant lines); and the largest zero-coverage files by LOC — the highest-value targets.

**On which number is authoritative.** Where the project's own coverage configuration produces a different figure from a whole-tree measurement, state both and say which leads. A configuration that deliberately excludes directories the project's testing policy says are not tested is **working as intended**: report its figure as the headline number and use the unfiltered figure only as context for spotting untested subsystems. Do not raise a finding for the gap, and do not call the configured number overstated.

Raise a coverage-configuration finding only where the setup is **broken rather than deliberately narrow** — the suite does not run, coverage output is never produced, the reported number cannot be reproduced, or there is no minimum threshold to stop silent regression.

### 4. Libraries & 3rd-party Software

Versions up to date, recommended libs, unused libs:

- Dependencies up to date and maintained.
- Run the ecosystem's audit tool; report known vulnerabilities with severity.
- Identify unused, deprecated or end-of-life libraries.
- Lockfile in sync with the manifest.
- Recommend best-in-class libraries where applicable.
- Where an upgrade is blocked by a transitive constraint, name the blocking packages — a blocked upgrade is a different ticket from a deferred one.

### 5. Configuration & Security

Default configurations, ENV variables, secrets, tokens, credentials:

- Configuration files follow security best practices.
- Secrets, tokens and sensitive data are not exposed or committed.
- Proper use of environment variables and secure defaults.
- Authentication, authorization and tenant-isolation boundaries actually hold on **every** entry point, not just the primary one. A second entry point (API, CLI, agent protocol, admin panel, background consumer) bypassing the primary one's checks is a common and serious gap.
- Transport security, rate limiting and security response headers.

### 6. Code & Structure Review

Design patterns, code smells, structure, maintainability, internal standards:

- Adherence to the project's declared architecture and project-specific patterns.
- Code smells, anti-patterns, maintainability issues.
- Use of design patterns and internal standards.

#### 6.1 Measured code quality

Name the tool and state the collection method — **`<tool>` `<version>` (measured)**, **estimated**, or **collection failed: `<reason>`**.

When measured, report the overall score, the rating distribution, and ratings per architectural layer.

Call out the **layer shape**. Every layered architecture predicts an ordering: layers holding only entry/exit concerns ought to be *simpler* than layers holding domain logic and shared utilities. An entry-point layer rating worse than the domain and shared layers is the quantitative fingerprint of logic leaking outward into the wrong layer — tie it to the specific violations found below. When the ordering matches the architecture, say so; that is evidence the structure is real rather than nominal.

List every worst-rated file (bottom two rating bands) with cost, complexity, smells and churn.

Honour the collecting agent's discount list:

- A smell that **contradicts an explicit project rule** is noise, not debt — e.g. a "missing top-level documentation comment" check in a project whose standards require self-explanatory code without comments. Discount it and say why; presenting discounted noise as signal costs the report credibility.
- A smell that **maps onto a rule the project already has** is the cheapest possible worklist, because the team already agreed to it — e.g. repeated identical calls mapping onto a mandatory-memoization rule, or shared-mutable-state warnings mapping onto a "pass data explicitly into templates/components" rule. Name the worst offenders for those.

#### 6.2 Refactoring priority — churn × complexity

Order every refactoring recommendation by churn × complexity, not by rating. Complexity alone ranks how bad the code is; churn × complexity ranks how much that badness is costing. A middling file touched 150 times outranks a terrible file nobody has opened in a year.

| File | Churn | Complexity | Churn × Complexity | Rating | Coverage |
| --- | --- | --- | --- | --- | --- |
| | | | | | |

Name the single worst cell explicitly as the recommended starting point — highest product, lowest coverage. If churn was unavailable (shallow clone), rank by complexity and say so.

### 7. External Integrations & Webhooks

Quality, reliability, data integrity, logging, retries:

- Integration points reliable and data-integrity safe.
- Inbound callbacks authenticate the caller (signature, shared secret, mTLS). An endpoint accepting unauthenticated writes is a security finding, not just an integration one.
- Proper logging, error handling, timeouts, retry and idempotency mechanisms.
- Raw data from webhooks and external integrations stored as per instructions.
- Long-running and callback-triggered work processed asynchronously.

### 8. Database Design

Normal forms, column names, table names, data separation, data integrity, data duplication, indexes:

- Schema validated against the normal forms and the project's naming conventions.
- Data separation, integrity constraints, avoidance of duplication.
- Column types match the meaning the names advertise.
- Indexes and performance considerations reviewed.

Mark **N/A** if the project has no persistent datastore.

### 9. Validation Checklist: summarized checklist of rules compliance

One group per rule area the project defines. Cite the finding ID for every failed rule so the reader can jump to the detail. ❌ violated · ⚠️ partial or qualified pass · ✅ pass.

_Example_

- [x] **Architecture**
  - [ ] ❌ Rule AX — `[ARCH-01]`
  - [x] ✅ Rule AY
  - [x] ✅ Rule AR

- [x] **Database Design per Instructions**
  - [ ] ⚠️ Rule DA - **MAJOR** (missing indexes) — `[DB-03]`
  - [x] ✅ Rule DB
  - [x] ✅ Rule DC

- [x] **Test Instructions**
  - [x] ✅ Rule TA
  - [x] ✅ Rule TB
  - [ ] ❌ Rule TC — `[TEST-04]`
  - [x] ✅ Rule TD
ETC.

### 10. Executive summary

- Overall grade: CRITICAL / POOR / DECENT / GOOD / GREAT
- Say explicitly why the grade is not the band above and not the band below — the boundary reasoning is the most useful sentence in the report
- Human-readable summary of key findings and recommendations
- A short table of the headline measurements, each labelled measured / estimated / failed
- Prioritized recommendations (P0…Pn), each citing the finding IDs it resolves
- Effort estimate per developer level (junior / middle / senior) with a pessimistic AI saving (cap 40%), and a note on where that saving does and does not apply
