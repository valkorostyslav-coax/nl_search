---
name: drift-check
description: 'Find stale project artifacts (AC5) — a DFA, Impact Summary, ADR, schema or diagram whose recorded `inputs:` have since moved to newer versions, so it silently describes an older reality. Use when asked to "check for drift", "is this DFA stale", "verify artifact versions", "did anything go out of sync", after a later iteration changed an artifact others consumed, or as part of the validate-implementation self-check.'
tools: Read, Glob, Grep, Bash
version: 1.0.4
updated: 2026-08-28
---

# Drift Check (AC5)

Versioning exists so a consumer can compare an input's **live** version against the version an artifact was actually built from. This skill performs that comparison across **this project's artifacts**. Without it, `version:` and `inputs:` frontmatter is bookkeeping nobody reads.

Conventions it relies on: `instructions/artifacts-versioning.md` (the frontmatter contract) and `instructions/artifacts.md` (who owns what).

> **Why drift happens.** Design, Backend and Frontend iterate on the same scope (see `instructions/workflow.md`), and each pass may revise an artifact another one already consumed. An iteration that leaves a stale consumer behind has produced the very inconsistency it was meant to remove.

## What it checks

Derived artifacts record what they were built from:

```yaml
upstream: dfa/PROJ-123@2.1.0
inputs:
  - dfa/PROJ-123@2.1.0
  - tokens.json@1.4.0
  - PROJ-123 (Jira ACs)@2026-07-20T14:32Z
```

Drift is when a recorded input has since moved on: the artifact still looks authoritative while describing a reality that changed underneath it.

## Steps

1. **Collect artifacts carrying `inputs:` or `upstream:`** — typically under `docs/`: DFAs, Impact Summaries, ADRs, review docs, `.dbml` schemas and `.puml` diagrams (the last two carry the fields in a comment header).
2. **Resolve each recorded input to its current version.** Repo artifacts → the live file's frontmatter (or comment header). `tokens.json` → its metadata block. Jira / Confluence / Figma / QA Sphere → compare the recorded revision against the current one via the connector.
3. **Classify each artifact.**

   | Verdict | Condition |
   | --- | --- |
   | **IN SYNC** | every recorded input matches its current version |
   | **STALE INPUT** | an input has advanced past the recorded version |
   | **BROKEN LINEAGE** | a recorded input no longer exists (renamed or deleted) |
   | **UNTRACEABLE** | a derived artifact with no `inputs:` / `upstream:` at all |

4. **Rank stale inputs by severity.** A **MAJOR** bump in an input means the derived artifact may now be wrong; **MINOR** means it may be incomplete; **PATCH** is usually noise. Always say which.
5. **Name the consumer, not just the input.** "`tokens.json` moved to 2.0.0" is not actionable alone — say which artifacts are pinned to the old version and therefore need re-checking.

## Output

```text
DRIFT CHECK — <repo> — <date>

  IN SYNC ............ <n>
  STALE INPUT ........ <n>
  BROKEN LINEAGE ..... <n>
  UNTRACEABLE ........ <n>

  docs/PROJ-123/001_dfa_orders.md
    inputs: tokens.json@1.4.0 → now 2.0.0 (MAJOR)     STALE — likely wrong
  docs/tickets/PROJ-123/impact_summary.md
    upstream: dfa/PROJ-123@2.1.0 → now 3.0.0 (MAJOR)  STALE — re-derive before QA reads it
  docs/adr/004_queue_choice.md
    no inputs: recorded                               UNTRACEABLE

ACTIONS
  1. <the highest-severity, most concrete next step>
```

If nothing is stale, say so explicitly: `DRIFT CHECK: PASS — no stale inputs`.

## Notes

- **Report, do not silently repair.** Bumping a version to make drift disappear destroys the signal. The one safe autofix is adding a missing `inputs:` block when you can determine the real inputs — and saying that you did.
- **`UNTRACEABLE` is expected** while the `inputs:` convention is still being adopted. Report the count as a baseline rather than flagging each one as a defect.
- **A stale input is not automatically a defect** — a PATCH bump rarely invalidates anything. Judge by severity and say what you concluded, so a human can disagree.
- If a connector needed to resolve a Jira / Confluence / Figma revision is unavailable, say which inputs you could not check. Never assume `IN SYNC`.
