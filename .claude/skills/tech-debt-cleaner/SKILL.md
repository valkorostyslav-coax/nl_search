---
name: tech-debt-cleaner
description: Technology-agnostic autonomous drain of a recorded tech-debt backlog, for any stack. Resolves the tech-debt scope from Observer (or asks once for the epic key), groups the Jira child tasks into backend and frontend by their [BE]/[FE] prefix or, failing that, by context, works only the group that belongs to the repository the skill runs in, takes the ones that sit in To Do, writes a run manifest under docs/tech_debt/, triages out whatever needs a human (keys, credentials, product decisions, missing context), branches, then fixes the rest one at a time through the `implement` skill — assigning each task to the current user if unassigned, moving it to In Progress, and commenting progress, completion with duration or a skip reason on Jira. Build/test/lint is delegated to AGENTS.md and validate-implementation, so nothing here is stack-specific. Use when asked to "clean up tech debt", "work the tech debt backlog", "run tech-debt-cleaner", or "fix the tech debt epic".
tools: Read, Glob, Grep, Bash, Write, Edit, TodoWrite, Skill
version: 1.4.1
updated: 2026-09-09
---

# Tech Debt Cleaner

Drains a recorded tech-debt backlog with no human in the loop: decide up front which tasks a machine can finish alone, record that decision in a committed manifest, then work the rest one at a time through `implement`, keeping Jira in sync.

**Run shape:** resolve the scope and this repo's side (1) → fetch child tasks, group them BE/FE and keep this repository's (2) → triage (3) → write the manifest (4) → branch (5) → per-task loop (6) → close out (7).

## Autonomy contract — read first

**Ask the user exactly one question, in exactly one situation: when the tech-debt epic cannot be identified** (Step 1 dead end). Decide everything else.

- **Never ask about an individual task.** A task that raises a question is a triage verdict: mark it `HUMAN ASSISTANCE REQUIRED — IGNORED`, write the question into the manifest, comment nothing on Jira, move on.
- **Never ask "should I continue?"** The loop runs to the end of the list.
- **`implement`'s gates are overridden here.** Convert every "stop and ask the developer" (missing artifact, missing AC, ambiguous requirement) into `HUMAN ASSISTANCE REQUIRED` (before work starts) or `SKIPPED` (mid-run). The run never blocks.
- **Never weaken a test, delete a failing one, or widen an assertion to reach green.** The autonomy is about not asking, not about faking a pass. A task that cannot go green honestly is `SKIPPED`.

### Hard limits (not overridable)

- **Never open a pull request. Never push. Never deploy.** The branch stays local.
- **Never touch anything in the repo-root `AGENTS.md` `## Boundaries` list** — deploy config, secrets, credentials, non-local databases, OAuth/auth internals, synced `.claude/` files. A task whose fix lands there is `HUMAN ASSISTANCE REQUIRED` by definition, whatever its description says.
- **Jira writes are exactly three, on the tech-debt child tasks only:** a comment · an assignee set **only when the task is unassigned** · a transition **To Do → In Progress**. Never create an issue, never edit another field, never transition past In Progress, never reassign an already-assigned task.
- **Only tasks that belong to the repository this skill runs in are eligible** — Step 2's repository filter. A backend epic's `[FE]` tasks are another repo's work: never open, comment on, assign or transition them.
- **Only tasks sitting in `To Do` are eligible** — Step 2, a filter and not a preference.

### Portability — nothing here is stack-specific

Needs **git**, the **Atlassian MCP** and somewhere to write the manifest. **Observer is optional** — it only resolves the epic; without it Step 1 falls through to the one permitted question and Steps 2–7 are identical. Everything else is delegated:

| Concern | Owner |
| --- | --- |
| Build, test, lint and run commands | repo-root `AGENTS.md` `## Build & test` |
| What "correct" means in this codebase | `AGENTS.md` + the synced technology rules |
| How one task gets implemented and verified | **`implement`**, which resolves the stack itself |
| What the verification gate runs | the technology's **`validate-implementation`**, invoked by `implement` |
| Known-flaky tests, deferred lint offenses, branch names | `AGENTS.md` |

**Never name a test runner, linter, package manager or framework command in this file.** Read it from `AGENTS.md`; where `AGENTS.md` does not state it, record the gap in the manifest — do not guess.

## Step 1 — Resolve the tech-debt tracked scope from Observer, and this repository's side

1. Read the repo-root `AGENTS.md` `## Routing` block for the `observer:` project URL — the trailing path segment is the Observer project id (`.../projects/89` → `89`).
2. `list_tracked_scopes(by_project: <project_id>, by_category: "tech_debt")`. The Observer field is **`category`**, enum `other | tech_debt | support | communication`; records carry `id`, `name`, `jira_key`, `jira_url`, `jira_status`.
3. Take the scope's **`jira_key`** — the tech-debt epic. It names the branch, the manifest and every Jira comment in the run.
4. Resolve **the current user** once and cache it: `atlassianUserInfo` → `accountId`, display name, email. 6a assigns unassigned tasks to that `accountId`; record it in the manifest frontmatter. If it cannot be resolved, proceed — skip the assignment in 6a and say so in the manifest. **Never guess an account id or look one up by name.**
5. **Resolve this repository's side — `backend`, `frontend` or `both`.** It decides which half of the backlog Step 2 keeps, so settle it before any task is read. Take the first row that applies:

   | Signal | Side |
   | --- | --- |
   | `git remote get-url origin` matches `AGENTS.md` `## Routing` `backend_repo:` | `backend` |
   | …matches `frontend_repo:` | `frontend` |
   | Both keys are present and point at **the same** URL, or one repo URL covers both | `both` (monorepo) |
   | Only one of the two keys is a real URL (the other is absent or `TODO(...)`), and it matches this remote | that side |
   | Neither matches, or `AGENTS.md` has no usable routing | Infer from the repo itself — the technology rules `AGENTS.md` imports, the stack in the manifest files, the top-level layout. A server/API/service codebase is `backend`; an app/UI codebase is `frontend`; a repo that plainly holds both is `both` |
   | Still undecidable after that | `both` — record the failure in the manifest and lean on the per-task evidence in Step 2 instead. **Never ask** |

   Record the side, the remote URL and the signal that decided it in the manifest frontmatter.

**Resolution rules — ask nothing until the last row is reached:**

| Situation | What to do |
| --- | --- |
| Exactly one `tech_debt` scope with a `jira_key` | Use it |
| Several scopes, one open (`jira_status` not Done/Closed), the rest closed | Use the open one; record the others as not selected |
| Several open scopes | Use the one with the **most incomplete child tasks**; record the choice and the alternatives |
| A `tech_debt` scope whose `jira_key` is blank | Not resolvable — ask |
| No `tech_debt` scope, or no `observer:` id in `AGENTS.md` | Ask |
| The Observer MCP is not connected for this repo | Expected where Observer does not track the project. Not an error — do not reach Observer another way. Ask, then run Steps 2–7 unchanged |

**The one permitted question.** Ask for the tech-debt epic's Jira key or URL — nothing else, and nothing conditional on it. Do not guess a key from `docs/`, from branch names or from `docs/tickets/`. Once answered, resume at Step 2; if they cannot answer, end the run and report that no backlog was resolvable.

## Step 2 — Fetch every child task from Jira

Use the Atlassian MCP. This JQL covers both hierarchy shapes, since the parent may be an Epic or a plain Story/Task:

```text
searchJiraIssuesUsingJql(jql: 'parent = <KEY> OR "Epic Link" = <KEY> ORDER BY created ASC')
```

- **Page to the end** — compare what you received against `total` and keep fetching until they match. A truncated fetch silently drops the tail of the backlog.
- `getJiraIssue` each child in full — status, **assignee**, description, acceptance criteria field, labels, linked issues, attachments, **and every comment, oldest to newest, paged to the end.** A comment routinely carries the scope cut or the missing credential that decides the Step 3 verdict.
- Check `docs/tickets/<KEY>*/` for prior-run write-ups: context, not proof of completion — status decides.

### Group the backlog into backend and frontend

A tech-debt epic usually spans both repositories. Classify **every** child task as `BE`, `FE`, `SHARED` or `UNCLEAR` before filtering anything — the grouping is reported in the manifest whichever side runs.

1. **The prefix decides, when there is one.** Read the summary's leading tag, case-insensitively and whatever the brackets: `[BE]` `(BE)` `BE:` `[Backend]` `[API]` `[Server]` → `BE`; `[FE]` `(FE)` `FE:` `[Frontend]` `[UI]` `[Web]` `[Client]` → `FE`; `[BE/FE]`, `[Fullstack]`, both tags → `SHARED`. A tag naming a repo or app directly (`[admin-web]`, `[api]`) maps to whichever side that repo is.
2. **No prefix → classify from context.** Weigh, roughly in this order of trust: Jira `components` and `labels`; the repo or paths the description and comments name; linked issues and attachments; then the subject matter — migrations, models, endpoints, jobs, queries, serializers, service objects, server-side caching and API contracts are `BE`; components, routes, views, styling, state stores, bundlers, browser or device behaviour, accessibility and design-system work are `FE`. Cross-cutting work with a real change on both sides (an endpoint plus its consumer, a shared type or contract) is `SHARED`.
3. **Confirm against this repo's code before trusting a guess.** For any task without a prefix, grep for the files, symbols or endpoints it names. Found here → it is this repo's task regardless of the guess; found nowhere here and the description points at the other stack → the other side's.
4. **`UNCLEAR` is a real verdict.** A task too thin to place — no prefix, no components, no path, no symbol that exists here — is `UNCLEAR`. Do not force it into a side and do not ask about it.

Record the classification and the signal that produced it (`prefix` · `component: API` · `path match: app/models/…` · `subject matter`) for every task — the manifest carries it.

### The repository filter — only this repository's tasks

**A task is eligible only if its group belongs to this repository**, using the side resolved in Step 1.5:

| This repo's side | Eligible groups |
| --- | --- |
| `backend` | `BE` and `SHARED` |
| `frontend` | `FE` and `SHARED` |
| `both` (monorepo, or side undecidable) | `BE`, `FE` and `SHARED` |

- `SHARED` is eligible, but **only the part of it that lands in this repo is ever implemented.** If the acceptance condition cannot be met from this repo alone, it is `HUMAN ASSISTANCE REQUIRED` in Step 3, with the cross-repo dependency written out.
- `UNCLEAR` is **not eligible** on either side. List it in the manifest's `Other repository / unclassified` table with what is missing, so a human can place it. Never work it on a guess.
- **Excluded tasks get no comment, no assignee change, no transition and no work** — exactly as with the `To Do` filter below.
- A backlog where **nothing** is classified as the other side and no repo split exists in `AGENTS.md` is a single-repo project: everything is this repo's, and the grouping is reporting only.

### The `To Do` filter — the only tasks this skill may work

Applied **on top of** the repository filter — a task is worked only when it passes both. **Of this repository's tasks, one is eligible if and only if its status is `To Do`.** No exception, no judgement call. Excluded: `In Progress` · `In Review` / `Code Review` / `QA` / `Blocked` / `On Hold` · `Done` / `Closed` / `Resolved` / `Cancelled` · **any other custom status** — never map an unfamiliar status onto `To Do` because its name sounds similar.

- Match the **category** as well as the name — boards rename the left-hand column (`Open`, `Backlog`, `Selected for Development`). A status counts as `To Do` only when its Jira **category is `To Do`** *and* it is the board's not-yet-started column. Category `To Do` but an ambiguous name → exclude.
- **Excluded tasks get no comment, no assignee change, no transition and no work.** List them in the manifest's `Not in scope` table with their status, so the counts reconcile against Jira.
- **Re-verify the status immediately before taking a task into work** (6a) — triage ages.

## Step 3 — Triage every eligible task

Over this repository's `To Do` tasks from Step 2 and nothing else — never a task the repository filter excluded. Decide one of two verdicts **before any code is written**, from the description, the AC field, the comments and a look at the code the task points at.

### `HUMAN ASSISTANCE REQUIRED — IGNORED`

Mark it when **any** of these holds:

- Needs a secret, key, token, credential or account
- Needs an environment the agent must not touch — production host, non-local database, deploy config, nginx, systemd
- Needs a product or business decision ("decide the retention window")
- Needs a third-party console change — Jira/GitHub app settings, DNS, cloud provider, org policy
- Depends on an artifact that does not exist and cannot be derived — a DFA, a design, an unwritten contract
- Too thin to derive an acceptance condition — one-line title, no AC, no reproducible symptom
- The fix lands inside `AGENTS.md` `## Boundaries` — OAuth internals, `.claude/` synced files, deploy targets
- A `SHARED` task whose acceptance condition cannot be met from this repository alone — record the cross-repo dependency ("the `[FE]` half needs the new endpoint's consumer updated in `<frontend_repo>`")
- A known-blocked migration the repo documents as needing its own ticket

**Record the exact question or blocker in the manifest** — the specific thing a human must supply ("needs the value of `GITHUB_APP_PRIVATE_KEY` for the test environment"), never a vague "needs clarification". Ignored tasks get **no Jira comment** and no work; the manifest documents them.

### `TAKEN INTO WORK`

Everything else: a derivable acceptance condition, and a fix in code, tests, config-in-repo or docs the agent may edit. **Order the list cheapest-and-safest first** — independent tasks before dependent ones; where one task depends on another, put the dependency first and note it. Tasks contained entirely in this repo come before `SHARED` ones.

## Step 4 — Write the run manifest

Path: `docs/tech_debt/<nn>_techdebt_cleanup_run.md`; create the directory if absent. `<nn>` is the next free zero-padded two-digit sequence there (`01`, `02`, …) — never overwrite an existing run file. **Write it before creating the branch and before touching any code**, then keep it current.

```markdown
---
title: Tech-debt cleanup run — <EPIC-KEY>
version: 1.0.0
updated: <YYYY-MM-DD>
epic: <EPIC-KEY>
observer_project: <id>            # or: not tracked in Observer — epic supplied by the user
observer_tracked_scope: <scope id> — <scope name>   # or: n/a
repository: <origin remote URL>
repository_side: backend | frontend | both      # resolved in Step 1.5
side_signal: <what decided it — e.g. matches AGENTS.md backend_repo>
branch: <EPIC-KEY>/tech_debt_<DDMMYYYY>
agent_jira_account: <accountId> — <display name>
---

## Run summary

| | |
| --- | --- |
| Started | <YYYY-MM-DD HH:MM UTC> |
| Finished | PENDING |
| Child tasks found | <n> |
| Backend (`BE`) | <n> |
| Frontend (`FE`) | <n> |
| Shared (`SHARED`) | <n> |
| Unclassified (`UNCLEAR`) | <n> |
| This repository (<side>) | <n> |
| Other repository / unclassified — excluded | <n> |
| Eligible (this repository, `To Do`) | <n> |
| Not in scope (status ≠ To Do) | <n> |
| Taken into work | <n> |
| Human assistance required — ignored | <n> |
| Completed | PENDING |
| Skipped (struggled) | PENDING |

## Backlog grouping

| Key | Title | Group | Signal | This repo? |
| --- | --- | --- | --- | --- |
| CXOB-XXX | [BE] <title> | BE | prefix | yes |
| CXOB-YYY | [FE] <title> | FE | prefix | no |
| CXOB-ZZZ | <title> | BE | component: API + path match app/services/ | yes |

`Group`: `BE` | `FE` | `SHARED` | `UNCLEAR`. `Signal`: what placed it — prefix, component, label, path
match, subject matter.

## Tasks taken into work

| # | Key | Title | Group | Run status | Assignee | Jira transition | Iterations | Duration | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | CXOB-XXX | <title> | BE | PENDING | — | — | — | — | |
| 2 | CXOB-YYY | <title> | SHARED | PENDING | — | — | — | — | |

`Run status`: `PENDING` → `IN PROGRESS` → `COMPLETED` | `SKIPPED — struggled`.
`Assignee`: `assigned to agent` | `already <name>` | `unchanged — no account resolved`.
`Jira transition`: `To Do → In Progress` | `not available — <reason>`.

## Human assistance required — ignored

### CXOB-ZZZ — <title>

**Blocker:** <the signal from Step 3>
**What a human must supply:**

- <the exact question, value, decision or access needed — one line each>

## Other repository / unclassified — not this repo's work

| Key | Title | Group | Signal | Why excluded |
| --- | --- | --- | --- | --- |
| CXOB-YYY | [FE] <title> | FE | prefix | this repo is backend |
| CXOB-QQQ | <title> | UNCLEAR | no prefix, no component, nothing found in this repo | cannot be placed — needs a human |

## Not in scope — status is not `To Do`

| Key | Title | Group | Jira status | Assignee |
| --- | --- | --- | --- | --- |

## Log

- <YYYY-MM-DD HH:MM UTC> — run started, <n> tasks resolved from <EPIC-KEY>; grouped <n> BE / <n> FE /
  <n> SHARED / <n> UNCLEAR, <n> belong to this repository (<side>)
```

Every verdict, question and outcome lands here. Update **after each task**, never batched at the end, bumping `version` (MINOR for a task outcome, PATCH for a note). **The manifest is the deliverable, not the diff.**

## Step 5 — Branch

Branch off **the repo's own integration branch** — resolve it, never assume it: the `AGENTS.md` branch-model line names it (`dev`, `develop`, `main`, `master`, `trunk`); failing that use `origin`'s default branch (`git symbolic-ref refs/remotes/origin/HEAD`). Never branch off whatever happens to be checked out.

```bash
git checkout <integration-branch>
git checkout -b <EPIC-KEY>/tech_debt_<DDMMYYYY>
```

`<DDMMYYYY>` is today's date, zero-padded (`date +%d%m%Y`) — e.g. `CXOB-712/tech_debt_09082026`.

**Commit the manifest as the branch's first commit**, before any task work, then commit after each completed task so a task that goes wrong reverts without losing the ones before it.

**Resuming.** If the branch exists, check it out and continue that run: read the newest manifest in `docs/tech_debt/`, resume from the first row still `PENDING`, and never re-comment on a row already `COMPLETED` or `SKIPPED`. A resumed run's tasks are already `In Progress`, so Step 2's `To Do` filter would exclude them — **the manifest, not the board, decides what a resumed run picks back up.**

## Step 6 — The per-task work loop

Work the `TAKEN INTO WORK` list **strictly one task at a time**, in the Step 3 order.

### 6a. Open the task — status gate, assignee, transition, comment

Do these **in order** — each is a precondition for the next.

1. **Re-verify the status.** `getJiraIssue(<TASK-KEY>)` — still `To Do`? If it moved since triage, **do not work it**: move its row into the manifest's `Not in scope` table with the new status and a note that it changed mid-run, write no comment, next task.
2. **Assign it if unassigned.** `editJiraIssue(<TASK-KEY>, assignee: <accountId from Step 1.4>)`.
   - Already assigned to anyone — including the agent's own account — **leave it exactly as it is**; record `already <name>` in the row.
   - No account id resolved in Step 1.4 → skip the assignment, record `unchanged — no account resolved`, continue. Not a blocker.
3. **Transition to In Progress.** `getTransitionsForJiraIssue(<TASK-KEY>)`, pick the transition whose target status is `In Progress` (status category `In Progress`), then `transitionJiraIssue`.
   - Several candidates → the one whose target is named exactly `In Progress`; failing that, the single transition whose target category is `In Progress`.
   - **Ambiguous or absent** — no `In Progress` target, or more than one plausible one — do not guess a workflow: record `not available — <reason>` in the row and continue with the work.
4. `date -u` — record the wall-clock start.
5. **Comment on the Jira task** with `addCommentToJiraIssue`, verbatim:

   ```text
   Taken into progress by agent
   ```

   **Capture the `created` timestamp the API returns** — that server-side value is the authoritative start time for the duration in 6c and survives an interrupted run as a local variable would not.
6. Set the row to `IN PROGRESS`, fill its `Assignee` and `Jira transition` cells, add a `Log` line.

### 6b. Do the work through `implement`

Invoke the **`implement` skill** with the task key. A Jira key always takes the full track: the task gets its own `docs/tickets/**/implementation_checklist.md`, test-first cycles and a `validate-implementation` gate. **Do not re-implement any of that here, and do not second-guess the commands it chooses** — `implement` and `validate-implementation` are the layer that knows this repo's stack.

**Where `implement` would stop and ask, this skill does not:**

| `implement` gate | Behaviour here |
| --- | --- |
| Missing artifact / missing AC / ambiguous AC | Derive the acceptance condition from the description, comments and code. If it genuinely cannot be derived, abandon as `SKIPPED — struggled` with the reason |
| "Ask the developer for the path or URL" | Search the repo first (`docs/`, `docs/tickets/<EPIC-KEY>*/`, grep the key). Not found → `SKIPPED` |
| Pre-existing red baseline in the touched area | Record the exact failing tests and work against that baseline. Known-flaky tests `AGENTS.md` documents are not regressions. Never absorb an unrelated fix |
| The verification gate cannot run at all (no runner configured, no database, broken harness) | Record what could not run and why, then `SKIPPED`. **Never treat an unrunnable gate as a pass** |
| "Ask the developer to link artifacts on Jira" | Skip — the authorized Jira write set is the comment templates, the unassigned-only assignee and the To Do → In Progress transition. Nothing else |

**The iteration budget: 10.** One iteration is one *attempt-and-verify* cycle — a change plus the test/lint run that judges it. Reading code, fetching the ticket and writing the first failing test are not iterations; the count starts at the first attempt to make something pass.

- Count iterations explicitly and keep the running count in the manifest row.
- **At 10 without a green `validate-implementation`, stop the task.** Do not spend an eleventh.
- On stopping: `git checkout -- .` / `git clean -fd` back to the last good commit, then go to 6d.

### 6c. On completion

A task is complete only when `implement` reports a **green `validate-implementation`** — whichever of the acceptance cross-check, scoped tests, linters, architecture and secret checks this technology's gate defines. Believing it is done does not count.

1. Commit on the branch, message: `<TASK-KEY> <short summary>`.
2. Duration = `now − created timestamp of the "Taken into progress by agent" comment`. Plain text, omitting zero leading units: `47seconds`, `4mins 32seconds`, `1hr 12mins 5seconds`.
3. Comment on Jira:

   ```text
   task successfully completed <EPIC-KEY>/tech_debt_<DDMMYYYY>

   Duration: 4mins 32seconds
   ```

4. **Leave the Jira status at In Progress** — never In Review, Done or anything else. The work is finished but unreviewed, and `implement`'s exit is a human gate.
5. Update the row to `COMPLETED` with the iteration count and duration, add a `Log` line, bump `version`, commit the manifest.

### 6d. On skipping after 10 iterations

1. Confirm the working tree is clean (the revert in 6b).
2. Comment on Jira:

   ```text
   Skipped by agent after 10 iterations without a verified fix.

   Reason: <one or two concrete sentences — what was attempted and what blocked it>
   Duration: 18mins 04seconds
   No code was committed for this task; it needs a human.
   ```

3. **Leave the status at In Progress and the assignee as set.** Never transition back to To Do — a skipped task stays visible on the assignee's board with the comment explaining why.
4. Update the row to `SKIPPED — struggled` with the iteration count, the duration and a short note naming what blocked it. Add a `Log` line and commit.
5. **Continue to the next task.** A skip never ends the run.

### 6e. If a task turns out to need a human mid-run

A blocker discovered late — a missing key only shows up when the test needs it — is a skip with a triage reason, not a struggle:

- Revert the working tree.
- Comment on Jira: `Skipped by agent — human assistance required.` then `Reason: <the exact thing a human must supply>` and the `Duration:` line.
- Leave the status at In Progress and the assignee as set, as in 6d.
- Move the task from `Tasks taken into work` into the manifest's **`Human assistance required — ignored`** section with its question written out, and note in its row that it was re-triaged mid-run.

## Step 7 — Close the run out

1. Fill in the manifest's `Finished`, `Completed` and `Skipped` counts, replace every remaining `PENDING`, bump `version`.
2. Commit the final manifest.
3. Report — and stop. No PR, no push, no deploy.

```text
TECH DEBT CLEANUP: <EPIC-KEY>
  Scope ........... Observer scope <id> — <name> (project <id>) | epic supplied by user
  Manifest ........ docs/tech_debt/<nn>_techdebt_cleanup_run.md@<version>
  Repository ...... <side> — <origin remote URL>
  Branch .......... <EPIC-KEY>/tech_debt_<DDMMYYYY> (local, <n> commits)
  Tasks found ..... <n> child tasks
  Grouping ........ <n> BE · <n> FE · <n> SHARED · <n> UNCLEAR
  This repo ....... <n> (<n> excluded as other repository / unclassified)
  Eligible ........ <n> in To Do (<n> excluded: <status breakdown>)
  Taken into work . <n> (<n> assigned to <display name>, <n> moved to In Progress)
  Completed ....... <n> — <keys>
  Skipped ......... <n> — <keys, with one-line reasons>
  Human needed .... <n> — <keys> (questions in the manifest)
  Total duration .. <e.g. 2hrs 41mins>
  → READY FOR HUMAN REVIEW
```
