---
name: implement
description: 'Work a Jira ticket end to end for Backend, Frontend or Mobile. Triages the run first: a Jira ticket key or link in the request always takes the full track, as does any other artifact-driven or wide-blast-radius work — a versioned implementation checklist under docs/tickets/, full context resolution (including every comment on the ticket and its parent, paged to the end), test-first Red-Green-Refactor, a green validate-implementation, and the DFA / Impact Summary linked on the parent user story or epic through the Observer MCP (never on the sub-task, always a default-branch URL); only a small self-contained prompted change with no ticket takes the fast track and skips the checklist, the test-first cycle and validate-implementation. Use when asked to "implement PROJ-123", "work on this ticket", "start this task", "pick up ", or when handed a ticket key or link to build.'
tools: Read, Glob, Grep, Bash, Write, Edit, TodoWrite
version: 2.8.0
updated: 2026-10-09
---

# Implement a Ticket

Entry point for Backend, Frontend and Mobile work. **The checklist comes first**: before resolving artifacts, before reading house rules, before any code, you create the file that carries the run — then you fill it in and tick it **as you go**, step by step. Context resolution is still front-loaded ahead of any code: no implementation until you know which artifacts the ticket has, which are missing, and what each says.

> **Why the checklist is first.** A checklist written after the work is a summary — it proves nothing and survives nothing. Written first and updated sequentially, it is the only durable record of a run that gets interrupted mid-resolution, mid-cycle, or at a blocked gate: the next agent opens the file and sees what was loaded, what was decided, and which step it stopped on.
>
> **Why resolution is still front-loaded.** Agents that start from the ticket title re-invent decisions already recorded in a DFA, a Figma design, or a `tokens.json`. Step 2 exists to stop that.

**Shape of a full-track run:** triage (0) → open the checklist (1) → resolve artifacts into it (2) → read house rules (3) → expand it into an executable plan (4) → test baseline, then Red-Green-Refactor per AC, ticking each cycle (5) → `validate-implementation` until green (6) → Impact summary (7) → close out the checklist and hand back (8).

**Shape of a fast-track run:** triage (0) → read the house rules that apply (3) → make the change → report it. Steps 1, 2, 4, 5, 6, 7 and 8 do not run.

> ⚠️ **This file will be split into two skills** — Backend, and Frontend / Mobile / client-side — once reviewed. Both are kept here so they can be reviewed side by side. Every section is tagged **[SHARED]**, **[BACKEND]** or **[FRONTEND / MOBILE]** so the split is mechanical: keep the shared sections in both files, drop the other discipline's.
>
> **[FULL TRACK]** / **[BOTH TRACKS]** is a *separate, orthogonal* axis — how much process a given run earns (Step 0), not which discipline it belongs to. Both files keep both sets of tags after the split.

## Step 0 — Triage: full track or fast track **[SHARED]**

**Decide this before anything else — before the checklist, before asking for a ticket key.**

### Short-circuit: a ticket key or link means full track, always

**If the request carries a Jira ticket key or URL — `PROJ-123`, an `atlassian.net/browse/…` link, or any other pointer to a ticket — the triage is over: full track.** Do not weigh it against the fast-track criteria, do not size the diff first, and do not ask "quick change or the full flow?". The ticket *is* the trigger, and none of the sections below can downgrade it.

A ticket that looks like a one-line fix still has ACs to cross-check, artifacts that must stay in sync, and a reviewer who reads the checklist at the human gate — the downstream consumers that justify the ceremony exist the moment a ticket does, whatever the diff turns out to be. The only thing that overrides this is the developer explicitly telling you to skip the process on that ticket; then say plainly which steps you skipped, per the fast-track report.

The full track exists because ticket-driven work has downstream consumers: QA scopes regression from the Impact summary, Frontend builds against the DFA's contract, a reviewer at the human gate reads the checklist to see which artifact versions the work was built from. A small change someone typed into a chat has none of that. Running the whole ceremony over it is not rigour, it is waste — and the cost lands on the developer waiting for it.

### Full track — mandatory when **any** of these is true

| Trigger | Why it earns the full track |
| --- | --- |
| A **Jira ticket key or link is provided** | Unconditional, per the short-circuit above — no size or blast-radius assessment can downgrade it |
| The work comes from a **DFA, Zero Sprint output, functional spec or any other detailed written description** | There are ACs to verify against and artifacts that must stay in sync — that is exactly what Steps 2, 6 and 7 protect |
| It **changes several modules, or a module other code depends on** | The blast radius is the point: dependents break silently, and only a suite catches it |
| It changes a **contract someone else builds against** — API shape, DB schema or migration, public interface, shared component, event/webhook payload, permissions config | A silent deviation breaks a consumer who is not in the room |
| It touches **authentication, authorization, security, money, or data deletion/migration** | Blast radius here is not proportional to diff size |
| The requester asks for **tests, validation, a checklist, or a review-ready diff** | They have named the deliverable; give them it |

### Fast track — everything else

A **small, self-contained, directly prompted change with no ticket attached to it**: one or a few files inside one module, no contract change, nothing else depending on it. A copy or label fix, a config or weight value, a display tweak, a rename, a small helper, a one-file bug fix. If a ticket key or link came with the request, this section does not apply, however small the change looks.

| | Full track | Fast track |
| --- | --- | --- |
| Step 1 — implementation checklist | required | **skip** |
| Step 2 — ticket + artifact resolution | required | **skip** — there is no ticket to resolve |
| Step 3 — house rules | required | **required**, for the files you touch |
| Step 4 — executable plan | required | **skip** |
| Step 5 — test baseline, Red-Green-Refactor | required | **not required** |
| Step 6 — `validate-implementation` green | required | **not required** |
| Step 7 — Impact summary | required | **skip** |
| Step 8 — link the artifacts on Jira, hand back | required | **skip** — just report what you changed |

**What the fast track never skips:** the hard limits below (no PR, no deploy, no server access) and the house rules in Step 3. A fast run may skip *verification*; it may not skip *correctness*. Match the surrounding code, and if a test file obviously covers what you touched, running it costs seconds — do it if it is that cheap, but nothing here blocks on a green suite.

**Escalate mid-run, without asking.** The triage is a first guess made before you have read the code. The moment the change turns out to reach further than it looked — a second module, a migration, a shared interface, a contract — say so and switch to the full track from that point. Discovering the blast radius late is normal; carrying on regardless is the failure.

**When it is genuinely ambiguous, ask.** One question — "quick change, or the full ticket flow?" — is cheaper than either mistake. It is never ambiguous when a ticket key or link was provided: that case is already decided.

## Jira is the single source of truth (AC2) **[FULL TRACK]**

Every input is resolved **from the ticket**. Never hunt for a plausible substitute, never infer a requirement no artifact states.

- **No ticket URL or key, on a run Step 0 put on the full track?** Ask before anything else — before the checklist too, since the ticket key is what names it. Do not start from a prose description: the ticket is what the ACs, links and attachments hang off. (A run with no ticket *and* no full-track trigger is not missing a ticket — it is a fast-track run.)
- **A needed artifact missing or unreachable?** **Ask the developer for its path or URL.** Name it, say what you need it for, wait. Do not guess, and do not substitute a file that merely looks related.

## Hard limits (§E — non-negotiable) **[SHARED]**

Agentic **inside** a phase; stop at its boundary. The first three bind **both tracks**; the last two are full-track obligations.

- **Never open a pull request.** Prepare the diff on a local/feature branch; a human opens and owns the PR.
- **Never access a server or deploy.** Deploy targets in `AGENTS.md` are read-only context.
- **Phase exit is a human gate.** Finishing this skill means "ready for review", not "done".
- **[FULL TRACK] Never report work complete without a green `validate-implementation`** (Step 6). Believing the work is finished triggers verification; it does not replace it. On the fast track there is no such gate — which is why **you say plainly that you skipped it**. Unverified work reported as verified is the one fast-track failure that matters.
- **[FULL TRACK] Never let the checklist fall behind the work.** A run whose file still says `PENDING` on a step you finished is misreporting itself, and at the human gate that is indistinguishable from not having done it.

---

## Step 1 — Open the implementation checklist **[SHARED] [FULL TRACK]**

**This is the first thing you do once Step 0 says full track.** Not after resolving artifacts, not after reading the house rules — first. The file exists before you know most of what goes in it, and that is the point: from here on, every step writes its result into it.

It is a **real file committed to the repo**, not a chat message. Everything after this step has a "record it in the checklist" obligation attached.

### 1a. Fetch just enough to place the file

One Atlassian MCP call: the ticket's **key, summary, `Updated` timestamp and parent key**. That is all the path and frontmatter need. Full resolution — comments, siblings, artifacts, drift — is Step 2, and its findings come back into this file.

### 1b. Where it goes — `docs/tickets/`, mirroring the Jira hierarchy

**Every checklist lives under `docs/tickets/`** — one home, so a reviewer or the next agent has exactly one place to look. Within it, the checklist sits in the ticket's own directory, nested to match the ticket tree:

| Situation | Path |
| --- | --- |
| The parent's directory already exists under `docs/tickets/` | `docs/tickets/<PARENT-KEY>/<TICKET-KEY>/implementation_checklist.md` |
| No parent directory there | `docs/tickets/<TICKET-KEY>/implementation_checklist.md` |

So subtask `PROJ-123` under epic `PROJ-100`, where `docs/tickets/PROJ-100/` exists, becomes `docs/tickets/PROJ-100/PROJ-123/implementation_checklist.md`.

- **Create `docs/tickets/` if absent** — it is the correct location even for the repo's first checklist. Never fall back to the top of `docs/`.
- **Check for the parent directory before creating anything** — `ls docs/tickets/` and look for the parent, grandparent and epic keys. A flat `docs/tickets/PROJ-123/` next to an existing `docs/tickets/PROJ-100/` breaks the mirror and the next agent will not find it. With several ancestors, nest under the **nearest**.
- **Place it once.** If Step 2b uncovers a deeper ancestor whose directory already exists, `git mv` the checklist there in one move and note the move in the file — never leave two copies, and never rename or move an existing *ticket* directory to make room.
- `docs/tickets/<TICKET-KEY>/` holds **the ticket's own working artifacts** — the checklist, the frontend spec, the consolidated Impact Summary. One ticket, one directory, so a reviewer opens one place. It is **not** for the DFAs and Zero Sprint output from 2c: those are epic-scoped and shared across tickets, they stay at `docs/<EPIC-OR-MILESTONE-KEY>/`, and you never move them here or look for them here.
- Never invent a hierarchy Jira does not have: nest only under a genuine ancestor key.

### 1c. Write the skeleton

Create the file with its frontmatter and **all five sections present**, with everything not yet known marked `PENDING`. `PENDING` is a real state — it says "this run has not reached that step yet", which is exactly what an interrupted run needs to communicate. Never omit a section, and never invent content to fill one.

**Frontmatter.** The default artifact rule applies (`instructions/artifacts-versioning.md`) — the checklist is versioned like any artifact, starts at `1.0.0`, and **every artifact resolved in Step 2 is recorded as an input with its version.** That is what makes it drift-checkable and what tells a reviewer which revision of the ACs the work was built against. At creation it carries only what 1a gave you:

```yaml
---
title: PROJ-123 — implementation checklist
version: 1.0.0
updated: <today>
ticket: PROJ-123
parent: PROJ-100
inputs:
  - PROJ-123 (Jira ACs)@<ticket Updated timestamp, UTC>
---
```

Skeleton body:

````markdown
## Context loaded

PENDING — Step 2 not yet run

## Decisions taken from comments

PENDING — Step 2 not yet run

## Acceptance criteria

PENDING — Step 2 not yet run

## Steps

- [ ] Step 2 — resolve ticket, comments, hierarchy, artifacts, drift
- [ ] Step 3 — read house rules (`AGENTS.md`, instructions directory)
- [ ] Step 4 — expand ACs and implementation steps below
- [ ] Step 5 — implement test-first (expanded in Step 4)
- [ ] Step 6 — `validate-implementation` green
- [ ] Step 7 — Impact summary
- [ ] Step 8 — artifacts linked on the parent story/epic (Observer MCP), hand-back
````

Those seven boxes are the run's own scaffolding — the real per-AC steps replace the Step 5 line in Step 4.

### 1d. The update protocol — how the file stays current **[SHARED]**

This is the rule the whole skill hangs on. Read it once, apply it at every step boundary.

- **Update after each unit of work, never in a batch at the end.** A unit is: a step finished, a Red-Green-Refactor cycle closed, a decision taken, a gap discovered, an artifact version pinned. If your last checklist edit is more than one unit old, you are behind — stop and catch up before continuing.
- **A box is ticked only when its own verification passed** — the test is green, not the code is written. `validate-implementation` is ticked when it runs green, not when you believe it would.
- **Replace `PENDING` with content, not with silence.** A section that stays `PENDING` past its step is a reporting failure.
- **When reality diverges from the plan, edit the checklist and say why** in a note under the step. Discovering that AC2 needs an unscoped migration is exactly what the human gate needs to see; silently doing it and ticking the original box hides it.
- **Mark blocked steps `BLOCKED` with what you are waiting on and who owns it** — never leave a blocked step looking unstarted, and never tick it to keep the file tidy.
- **Bump the checklist's `version` and `updated`** whenever you change its steps, ACs or inputs mid-run, per the default rule: MINOR for added steps/ACs/inputs, PATCH for notes and wording. Filling a `PENDING` section is a MINOR bump.
- **Use `TodoWrite` alongside it**: the file is the durable record, `TodoWrite` the in-session view. If they disagree, the file is what you fix.

## Step 2 — Resolve the ticket and its artifacts **[SHARED] [FULL TRACK]**

Everything you find here lands in the checklist's **Context loaded**, **Decisions taken from comments** and `inputs:` sections at the end of this step.

### 2a. Fetch the ticket with *all* its attributes

Use the **Atlassian MCP**, and read **every** attribute — any of them can carry a link:

- description and the **AC field**;
- **remote links** (DFA / Impact Summary / Test Plan live here — titled `<registry title> — <qualifier>`, so match the prefix: every `DFA — …` is a DFA);
- **attachments**;
- **custom fields**, including the Figma/design field;
- **every comment, read in full** — see 2a-i;
- labels, components, fix version, linked issues.

Collect every URL. A link buried in a comment is still a link.

### 2a-i. Read **every** comment, oldest to newest

**Comments are required reading, not a place to skim for links.** The AC amendment, the scope cut, the rejected approach and the undocumented edge case routinely live there. Reading the description and skipping the thread is the most common way an agent builds the wrong thing from a correct ticket.

1. **Page through to the end.** Jira paginates comments — the payload gives a page plus a `total`. **Compare what you received against `total` and fetch until they match.** The decisive comment is usually the newest, which is exactly the one a single unpaginated fetch drops.
2. **Read the whole comment, not its first line.** Long comments bury the qualifier ("…but only for admins", "…we're not doing the export in this ticket") at the bottom.
3. **Open what they carry.** Comment attachments and inline images are content: expected-UI screenshots, error dumps, payload samples, schema snippets.
4. **Read the parent's and relevant siblings' comments too** (2b) — epic-level decisions are argued one level up, not on your subtask.

| In a comment | What it means for you |
| --- | --- |
| An AC restated, narrowed or added | The AC field may be stale — see the conflict rule below |
| Scope explicitly cut ("not in this ticket") | Do not build it; say in your report that a comment excluded it |
| An edge case, error shape or validation rule | A test case, usually one the ACs do not name |
| An approach considered and rejected | Do not re-propose it — that re-litigates a settled decision |
| A link, path, key, env var, endpoint or ID | Collect it like any other artifact link |
| A question left unanswered | An open gap for your report — not something you may answer yourself |

**When a comment conflicts with the description or ACs, do not pick a winner silently.** The newest comment is usually current intent and the AC field usually the stale one — but the ACs are what `validate-implementation` cross-checks and what you quote verbatim into the checklist, so an undocumented divergence means the acceptance check verifies the wrong thing. **Say so, quote both, and ask the BA to update the AC field** before building to the comment. Same rule as "an ambiguous or missing AC always goes back to the BA" (Step 4), applied where a comment is what made the AC ambiguous.

**Record it in the checklist's Decisions section**: how many comments you read, and every material decision taken from them. "Read 14 comments" is not the point — "comment 2026-07-22 cut CSV export from scope" is.

### 2b. Walk the hierarchy — parent and siblings

Fetch the **parent** (story/epic) and the **siblings** under it. Context and artifacts are frequently attached one level up or to a neighbouring subtask:

- the parent usually holds the functional spec, epic-level scope, and the design;
- siblings show the rest of the scope — the API another subtask adds, the component someone already built, the migration that lands first;
- a sibling's DFA may already cover your change;
- **their comments count too** — apply 2a-i to the parent and to any sibling whose scope touches yours. An epic-level decision recorded only in the epic's thread still binds your subtask.

Note anything from a sibling your work must not contradict or duplicate. If this reveals an ancestor whose `docs/tickets/` directory already exists and is nearer than the one you used in 1b, relocate the checklist per the "place it once" rule.

### 2c. Search the repo docs by Jira code **[SHARED]**

Before assuming no DFA exists, **search** `docs/` **by ticket key, parent key and epic/milestone key**:

- `docs/<EPIC-OR-MILESTONE-KEY>/` — where `zero-sprint` and `dfa-generator` write, e.g. `docs/BBEE-27/001_dfa_orders.md`;
- `docs/dfa/<KEY>/` — DFAs with no epic context;
- `docs/zero_sprint/` — project-level aggregates from `zero-sprint`;
- any `.dbml` schema or `.puml` C4 diagram under `docs/` for the same key.

Grep the bare key too (`grep -r "BBEE-27" docs/`) — a DFA covering your ticket may be filed under a sibling's name. **Zero Sprint output is the highest-value context there is**, and easy to miss because it is filed by milestone rather than by ticket.

**Frontend and Mobile search too, even though Backend authors the DFA** — 2d has them consuming its API contract *and* its §9 Impact summary, and the remote link commonly sits on the parent or a sibling rather than the subtask. Report a DFA as absent only once this search has established it, never because the link was missing.

### 2d. Resolve the artifact set

Per the artifact registry (`instructions/artifacts.md`):

| Input | Where it lives | Needed by |
| --- | --- | --- |
| **Acceptance criteria** | the ticket's AC field | everyone — the acceptance cross-check depends on them |
| **User story / description** | the ticket | everyone |
| **Functional spec** | Confluence, via a ticket remote link | everyone, when the change is non-trivial |
| **Glossary / scope** | Confluence, via a ticket remote link | everyone, when domain terms are involved |
| **DFA** — API contract + Impact summary (§9) | `docs/…` per 2c, remote link "DFA — `<title>`" | **[BACKEND]** authors it · **[FRONTEND / MOBILE]** consume the contract **and the Impact summary** |
| **Zero Sprint docs** | `docs/<milestone>/`, `docs/zero_sprint/` | **[BACKEND]** — scope, schema, C4 |
| **UI design** | the ticket's Figma field | **[FRONTEND / MOBILE] only — Backend never consumes the design** |
| `tokens.json` | the frontend/mobile repo | **[FRONTEND / MOBILE]** |
| **design-spec** | repo — `docs/design-spec.md`, linked on the ticket | **[FRONTEND / MOBILE]** — what the design system means in this repo; produced by the tech's own design-artifact skill, never inside a ticket. Absent is a `WARN`, not a blocker |
| **Related repos** | the repo-root `AGENTS.md` `## Routing` block | anyone touching more than one repo |

Then **report a resolution table** before doing anything else — the same content you write into the checklist's **Context loaded** section:

```text
TICKET: PROJ-123 — <summary>
  parent ............... PROJ-100 (epic) — <summary>
  siblings ............. PROJ-121, PROJ-122 (2 relevant: shared Orders API)
  ACs .................. FOUND (4 criteria)
  comments ............. READ 14/14 on PROJ-123, 6/6 on PROJ-100
                         → 2026-07-22: CSV export cut from scope
                         → 2026-07-25: AC3 narrowed to admins only (AC field not updated — asking BA)
  Functional spec ...... FOUND — <confluence url> (on the parent)
  DFA .................. FOUND — docs/PROJ-100/001_dfa_orders.md@2.1.0
  Zero Sprint .......... FOUND — docs/PROJ-100/ (scope, schema, C4)@1.2.0
  Design (Figma) ....... MISSING → asking developer
  tokens.json .......... FOUND — tokens.json@1.4.0
  design-spec .......... FOUND — design-spec@1.3.0   | WARN — none yet in this repo
  drift ................ 1 STALE INPUT — DFA pinned to tokens.json@1.2.0 (now 1.4.0)
```

### 2e. Check the resolved set for drift **[SHARED]**

Run **`drift-check`** over the artifacts you just resolved — **now, before planning.** Drift found here is cheap; found after implementation it means you built against a contract that had already moved, and you rewrite the work. This is where it is actionable: a DFA pinned to a superseded `tokens.json`, or an Impact summary derived from a re-cut DFA, tells you the artifact you are about to trust describes an older reality.

| Verdict | What to do |
| --- | --- |
| **STALE INPUT**, MAJOR, on something you will build against | **Stop.** Re-derive before planning — by its owner, or by you if it is this phase's own artifact. Building on it knowingly is the mistake. |
| **STALE INPUT**, MINOR / PATCH | Note it, say what you concluded, proceed. |
| **BROKEN LINEAGE** | Treat as a missing artifact — ask the developer (see the gate below). |
| **UNTRACEABLE** | Expected while the `inputs:` convention is being adopted. Report the count; not a defect each. |

Record the result on the `drift` row of the checklist's Context loaded table.

### Gate on what is missing

- **A required input is missing** → **stop and ask the developer for its path or URL.** Name the artifact, say who owns it (per the registry), wait. Do not guess an API shape, colour, spacing value, or business rule an absent artifact was supposed to define.
- **No ACs at all** → stop. Without ACs there is nothing to verify against and `validate-implementation` cannot run its acceptance cross-check.
- **The artifact *this* phase produces is missing** → produce it first: **[BACKEND]** no DFA after searching per 2c → run `dfa-generator`, get it reviewed, continue. Broad or unclear epic scope → `zero-sprint` is the pre-development path, not this skill.
- **An optional artifact is missing** and the work is genuinely unblocked → proceed, and list the gap in the checklist and your final report so the human gate sees it.

Never write `TODO` in place of a business decision. A missing decision is a question for a human, not a placeholder in the code.

### ✅ Update the checklist before leaving Step 2

Non-optional, and this is the biggest single edit of the run:

1. Fill **Context loaded** with the 2d table, including MISSING and ON HOLD rows and the drift verdict. What you did *not* have is as load-bearing as what you did: it records which gaps the human gate must judge.
2. Fill **Decisions taken from comments** — every material decision from the threads per 2a-i, dated and attributed to its ticket. This is the only place a reviewer can see that a scope cut or narrowed AC came from the discussion rather than from you: the thread is not in the repo, and nobody re-reads 14 comments at the gate. Include any comment/AC conflict you raised with the BA and what you built meanwhile. Write `none — no comments on the ticket or parent` if that is the truth; do not leave it `PENDING`.
3. Add **every resolved artifact to `inputs:`** with its version. Where an artifact carries none of its own, use its tool-native revision (Jira/Confluence/Figma history) per `artifacts-versioning.md`; if there is genuinely nothing to cite, write `@untracked` rather than leaving it blank — a missing version is a fact, not a formatting gap.
4. Tick the **Step 2** box and bump `version` (MINOR) + `updated`.

If a gate above stopped you, record it as `BLOCKED` with what you asked for and from whom, and stop there — with the file already telling the story.

## Step 3 — Read the house rules for this repo **[SHARED] [BOTH TRACKS]**

1. The repo-root `AGENTS.md` — project domain, routing, `## Build & test`, `## Boundaries`, `## DoD / quality bar`.
2. The synced technology rules at `.claude/CLAUDE.md`, and **every** file in the instructions directory (that memory file tells you how to discover them). Not optional reading — they are the definition of "correct" for this codebase.

**This step runs on the fast track too** — it is what keeps a quick change from being a non-conforming one. On the fast track you may narrow it to the rules governing the files you are about to touch, but `## Boundaries` is read in full every time: it is what tells you the change you thought was trivial is off-limits.

**✅ [FULL TRACK] Update the checklist:** tick the **Step 3** box, and add `AGENTS.md@<version>` (plus any versioned instruction file you build against) to `inputs:`.

## Step 4 — Expand the checklist into an executable plan **[SHARED] [FULL TRACK]**

Still no production code. Now that Step 2 gave you the ACs and Step 3 the house rules, replace the placeholder Step 5 line with the plan that will actually be executed.

**First, if the house rules you just read name a skill to run before planning, run it now** — some stacks must resolve a design or a spec before a plan can be written, and the steps below are then written from its output rather than from the ticket title. Hand it what Step 2 already resolved instead of letting it re-fetch, and treat a blocking verdict from it as a `BLOCKED` for this step, per the rule at the end.

**Acceptance criteria** — one checkbox per AC, **quoted verbatim**. Not paraphrased: the Step 6 acceptance cross-check compares the implementation against these exact words.

**Steps** — the plan as checkboxes in execution order, each naming the file it touches, the layer it belongs in (per the tech's architecture rules) and the AC it serves. It starts with the 5a test baseline, because that is genuinely first.

### Shape of the filled-in checklist

````markdown
## Context loaded

| Artifact | Status | Version |
| --- | --- | --- |
| Acceptance criteria | FOUND (4 criteria) | PROJ-123@2026-07-26T11:04Z |
| Comments | READ 14/14 + 6/6 on parent — 2 decisions taken (below) | — |
| DFA | FOUND | docs/PROJ-100/001_dfa_orders.md@2.1.0 |
| Functional spec | FOUND (on parent) | <url>@rev-14 |
| Design (Figma) | MISSING — asked developer 2026-07-28 | — |
| design-spec | WARN — none in this repo yet; proceeding | — |
| Drift | 1 STALE INPUT (MINOR) — noted, proceeding | — |

## Decisions taken from comments

- 2026-07-22 (PROJ-123) — CSV export cut from this ticket's scope; not built
- 2026-07-25 (PROJ-100) — AC3 narrowed to admin users only; **AC field still says all users** — asked BA
  to update, building to the AC as written until they confirm

## Acceptance criteria

- [ ] AC1 — "<quoted verbatim from the ticket>"
- [ ] AC2 — "<quoted verbatim from the ticket>"

## Steps

- [x] Step 2 — context resolved (table above)
- [x] Step 3 — house rules read
- [x] Step 4 — plan expanded
- [ ] **Test baseline** — locate tests covering orders creation; run and record the count
- [ ] **Red** — failing spec for the AC1 discount rule → `spec/business/orders/apply_discount_spec.rb`
- [ ] **Green** — `business/orders/apply_discount.rb` (Business layer) — AC1
- [ ] **Refactor** — extract the rate table, re-run
- [ ] **Red** — failing request spec for the AC2 error shape
- [ ] **Green** — `app/controllers/api/orders_controller.rb` (App layer) — AC2
- [ ] `validate-implementation` green
- [ ] Impact summary into DFA §9, DFA version bumped
- [ ] Hand-back: artifact links listed for the developer
````

**✅ Update the checklist:** this step *is* a checklist edit — tick **Step 4**, bump `version` (MINOR) + `updated`.

If the plan reveals the DFA or design is wrong or unimplementable, **stop and say so**, and record it in the checklist as `BLOCKED`. Feasibility problems go back to the artifact's owner, not around them silently — Design, Backend and Frontend iterate for exactly this reason (see the conflict-resolution table in `instructions/workflow.md`). An ambiguous or missing AC always goes back to the BA; never resolve one yourself.

## Step 5 — Implement, test-first **[SHARED] [FULL TRACK]**

> **Fast track:** 5a and 5b do not apply — make the change directly, then go to the fast-track report at the end of Step 8. **5c still does**: the technology's own skills encode the house patterns, and a change that ignores them is wrong however small it is. If writing the change makes you reach for a migration, a second module or a contract, that is the escalation signal from Step 0 — switch tracks and start this step properly.

### 5a. Establish the test baseline — before touching production code

**First find out what the existing tests say.** Not writing code, not re-reading the DFA — running whatever already covers the area you are about to change.

1. **Search for tests covering the target feature.** `instructions/test.md` says where this tech keeps them; then grep by domain noun, class/component name, endpoint path, and Jira key.
2. **If tests exist — run them now and record the result.**
   - **They pass** → that is your baseline. Every failure after this point is yours, which is the entire reason for running them first.
   - **They fail before you changed anything** → **stop and report it.** A pre-existing failure is not yours to absorb into this diff: it buries a real problem in unrelated work and destroys the baseline separating your breakage from theirs. Name the failing tests and ask whether to fix them as separate work or proceed with a recorded red baseline.
   - **They cannot run at all** (missing fixtures, broken harness, no database) → report that too. Never proceed as though an unrunnable suite were green.
3. **If no tests cover the feature** → you are writing the first one, and it must fail first. Go to 5b.

**✅ Update the checklist:** record the outcome on the **Test baseline** step **with the numbers**: `12 examples, 0 failures` is evidence; "tests pass" is not.

### 5b. Red → Green → Refactor

Work **AC by AC**, one cycle at a time within each:

| Phase | What it means | Done when |
| --- | --- | --- |
| **Red** | Write the test that expresses the AC, then **run it and watch it fail**. | It fails **for the reason you intended** — read the message. A test failing on a typo, missing import or wrong path has proved nothing about the behaviour. |
| **Green** | Write the smallest production change that makes it pass. | The new test passes **and** the 5a baseline is still green. |
| **Refactor** | Clean up to the house patterns — the tech's architecture rules and its skills below. | Tests still pass; no behaviour added. |

- **Never write production code that no failing test points at.** A test written after the code it covers only proves the code does what it does.
- **Never weaken a test to reach Green.** No loosened assertion, widened matcher, added skip, or deleted case. A test that blocks you is either right — fix the code — or genuinely wrong, in which case say so explicitly and get it agreed before touching it. This is the exact failure mode `instructions/ai-review-checklist.md` §4 exists to catch, and a reviewer will be looking for it.
- **✅ Tick the checklist per cycle**, not per AC — and tick the AC's own box only when every cycle under it is green. A cycle that changed the plan (an extra file, a migration you did not foresee) gets its note added in the same edit.
- **Run the focused test every cycle and the scoped suite at each AC boundary.** `validate-implementation` runs everything at the end; do not let that be the first full run.

### 5c. Use the technology's own skills

Do not improvise what a skill already encodes — they carry the house patterns.

**[BACKEND]**

| Stack | Reach for |
| --- | --- |
| Ruby / Rails | `abdi` (scaffold Operation/Form/Action), `search-service`, `instructions/libraries.md` |
| Python | `instructions/libraries.md`, the reviewer's rules |
| Node.js | `cloudwatch-logging`, `image-processing`, `pdf-generation`, `instructions/libraries.md` |
| C# / .NET | `csharp-best-practices`, `instructions/architecture.md` (Operations — `public` entry point, `internal` step), `instructions/libraries.md` |

Implement against the DFA's API contract. If you must deviate, update the DFA and bump its version — the contract is what Frontend is building against, so a silent deviation breaks them.

**[FRONTEND / MOBILE]**

| Stack | Reach for |
| --- | --- |
| React | `react-best-practices`, `nextjs-best-practices`, `composition-patterns` |
| React Native | the RN rules in `.claude/CLAUDE.md` |

Consume the project's token layer rather than hardcoding values, and build against the DFA's API contract. A hardcoded hex that should have been a token is a defect, not a shortcut. **What that layer is, and which of its artifacts to read before writing styles, is the tech's own business** — `.claude/CLAUDE.md` and the tech's skills say so; this file does not restate it.

## Step 6 — Run `validate-implementation` (mandatory on the full track) **[SHARED] [FULL TRACK]**

> **Fast track:** skipped. There are no ACs to cross-check, no artifacts to drift-check and no dependent modules to regress, so the full battery buys nothing a reviewer will use. Say in your report that you skipped it and why — see the fast-track report shape at the end of Step 8. If you find yourself wanting to run it, Step 0 probably called the track wrong: switch.

**The moment you believe the work is done, run the technology's `validate-implementation` skill.** That belief is not a conclusion you may report — it is the trigger for verification. There is no path from "I think this is finished" to handing back that skips this step, and a task is never complete because the code looks right.

Iterate until green: read the output, fix the cause, re-run. `validate-implementation` is the agent layer of the three-layer model (agent self-check → CI gate → human phase-exit approval), and it owns the **acceptance cross-check** against the Step 4 ACs.

It also re-runs the **artifact drift-check**. Step 2e stops you building on a stale artifact; this second pass catches inputs that moved **while** you worked — routine, because Design, Backend and Frontend iterate on the same scope in parallel.

If a check cannot run, report which and why — never mark it PASS. Do not report the task complete while any check fails.

**✅ Update the checklist:** tick the `validate-implementation` box only once it is actually green, and add a note for any fix that changed the plan — the iterations here are where scope quietly grows.

## Step 7 — Write the Impact summary — **only after** `validate-implementation` **is green** **[FULL TRACK]**

**Do not write it earlier.** It states which modules *actually* changed, and that set is not final until verification passes: fixes made while iterating in Step 6 add, remove and move modules. An Impact summary written against the pre-verification diff describes code that no longer exists — and QA scopes regression from it.

### **[BACKEND]** — into the DFA, not a separate file

The backend Impact summary is **§9 of the DFA** (`dfa_template.md`). Fill in its table — one row per impacted module: **module · change · Jira ticket** — and bump the DFA's version. No standalone document. Include modules you only *touch*, not just those you own.

Resolve every Jira key via the **Atlassian MCP**; never type keys from memory. A change mapping to no ticket is a gap — raise it rather than inventing a key.

Frontend and QA both read this table, so name modules exactly — "various services updated" is unusable.

### **[FRONTEND / MOBILE]** — the consolidated Impact Summary

Produce the standalone document **QA receives as the single artifact for the whole change**. It digests (1) the backend Impact summary from the DFA §9 and (2) the modules Frontend / Mobile actually changed.

**Where it goes: `impact_summary.md` beside the checklist**, in the ticket's own directory under `docs/tickets/` — nested exactly as 1b placed the checklist, so a ticket that nests under a parent keeps all three artifacts together. Step 8 builds the `"Impact Summary — <TICKET-KEY>"` remote link from this path; a document filed anywhere else produces a link nobody can predict.

Consolidate, don't concatenate: **one table** in the same shape as DFA §9 — module · change · Jira ticket — covering both sides. Where the backend's stated impact turned out wrong or incomplete once you integrated against it, correct the row and say so explicitly; QA relies on this being current, not on matching what was planned.

Frontmatter per `instructions/artifacts-versioning.md`, with `upstream:` set to the DFA:

```yaml
---
version: 1.0.0
updated: <today>
upstream: dfa/PROJ-123@2.1.0
inputs:
  - dfa/PROJ-123@2.1.0
  - PROJ-123 (Jira ACs)@<ticket Updated timestamp, UTC>
  - tokens.json@1.4.0
---
```

**[SHARED]** After writing it, re-run `drift-check` alone to confirm its recorded `inputs:` are current — this is the one artifact `validate-implementation` could not have checked, because it did not exist yet.

**✅ Update the checklist:** tick the Impact summary box, then **close the file out** — tick every remaining box or annotate it, and if any input moved while you worked, update that row in `inputs:` to the version you actually finished against and bump the checklist's own `version`. A checklist left mid-ticked reads as an abandoned run.

## Step 8 — Link the artifacts on Jira, then hand back **[SHARED] [FULL TRACK]**

An artifact not linked on its ticket **is not delivered** (AC2), however complete it is in the repo. Close the loop before you stop — and close it yourself. The procedure is `instructions/artifacts.md` § *Linking an artifact on Jira*; this step applies it to what the run produced. Read that section, then:

### 8a. What gets linked

| You produced or updated | Remote-link title | Who |
| --- | --- | --- |
| The DFA — §9 filled, version bumped (Step 7) | `"DFA — <DFA title>"` | **[BACKEND]** |
| `docs/tickets/…/impact_summary.md` (Step 7) | `"Impact Summary — <TICKET-KEY>"` | **[FRONTEND / MOBILE]** |

**Titles are `<registry title> — <qualifier>`, unique on the ticket** (registry rule 2 and its §4). The registry word is the exact prefix consumers match; the qualifier says *which one*, because an epic carries several DFAs and a story with three sub-tasks carries three Impact Summaries. Read it from the artifact, never invent it: the DFA's qualifier is its own title (frontmatter `title:`, else the first `#` heading, else the file stem); the Impact Summary's is the **sub-task key** of the directory it sits in — `PROJ-123`, even though the link lands on the story. The checklist is **never** linked — it is not a registry artifact and QA does not consume it. Nothing else this run touched is linked unless the registry says it is linked on the ticket.

### 8b. On which ticket — go up from the sub-task

**Never on the sub-task the run started from.** 1a gave you the parent key and 2b fetched the hierarchy, so you already know the ancestors:

- `"Impact Summary"` → the **nearest ancestor that is not a sub-task** — the user story, or the epic where the sub-task hangs directly off it.
- `"DFA"` → the **epic/milestone whose key names the DFA's directory** (`docs/<EPIC-KEY>/`). It is epic-scoped and shared by the epic's stories; it is linked once, there.
- The run started from a story or epic directly → link on it.

Walk `parent` upward until the issue is no longer sub-task level; do not stop at the first parent if that parent is itself a sub-task. Say in the hand-back which ticket received the links and why it is that one.

### 8c. The URL — origin + default branch, built locally

```bash
git remote get-url origin                    # → git@github.com:coaxsoft/ai_infrastructure.git
git symbolic-ref refs/remotes/origin/HEAD    # → refs/remotes/origin/main
```

`https://github.com/<owner>/<repo>/blob/<default-branch>/<path>` — SSH remote normalised to `owner/repo`, `.git` dropped. **The default branch, not the working branch**: the link must outlive the feature branch, which is deleted after merge. The file is not on the remote yet — the hard limits forbid you from pushing — so the URL **404s until the PR merges**. Say so in the hand-back. `origin` absent, not GitHub, or no resolvable default branch → ask; never fabricate.

```text
https://github.com/coaxsoft/ai_infrastructure/blob/main/docs/PROJ-100/001_dfa_orders.md              ← "DFA — Orders discount", on PROJ-100 (epic)
https://github.com/coaxsoft/ai_infrastructure/blob/main/docs/tickets/PROJ-100/PROJ-123/impact_summary.md   ← "Impact Summary — PROJ-123", on PROJ-110 (story, parent of PROJ-123)
```

Apply the same prefix anywhere else in the report where you name an artifact for a human to open — the checklist path included — keeping the repo-relative path visible beside it for whoever works locally.

### 8d. Add the links — Observer MCP

1. `getJiraIssueRemoteIssueLinks` (Atlassian MCP) on the target ticket. Same URL already present, under any title → skip it and report it as already linked. Same full title, different URL → the qualifier collided; make yours more specific (append the ticket key, or the DFA's `NNN`) and add under that — never a second link under one title. Never delete or edit a link you did not add; name both in the hand-back.
2. `add_remote_link_to_jira_issue(jira_key: <target key>, title: <exact title>, url: <8c URL>)` — one call per artifact.

**These remote links are the one Jira write this skill makes on its own.** No comments, no transitions, no field changes, nothing on the sub-task.

**The link request fails → escalate.** `add_remote_link_to_jira_issue` refused or unavailable — the Observer MCP not connected, the developer not a member of the ticket's project in Observer, or any other error → stop before the hand-back and tell the developer, in a message of its own: the exact error, what fixes it (connect Observer — `init-agents` step 2 — or get added to the project in Observer), and the key · title · URL of every link waiting. Mark Step 8 `BLOCKED` with the same, and wait. Fixed → retry the links. The developer takes them over → report each as not linked. A non-interactive run cannot wait: it ends `ESCALATED` (output contract). Do not route around it through another Jira write path. An artifact you could not link is **not delivered** — report it that way.

Then report:

- The checklist path, and confirmation that every box is ticked or annotated.
- Per-AC status, with the file satisfying each.
- The 5a test baseline and the final test counts.
- The branch name and a summary of the diff.
- Where the Impact summary landed — DFA §9 (Backend) or the consolidated document (FE/Mobile), as a GitHub URL per 8c.
- Every decision taken from a comment thread, and any comment/AC conflict still unresolved.
- Every Step 2 gap still open, and every assumption you made.
- `validate-implementation` result.
- Which ticket the artifacts were linked on and why it is that one (8b); each link as title → URL, with the note that they resolve once the PR merges to the default branch. Any link that could not be added, with the exact error and what the developer must add by hand.

End with `READY FOR HUMAN REVIEW` — then stop. Do not open a PR.

### Fast-track hand-back

No links, no checklist, no ceremony — but the report is **not** optional, and it must be honest about what was not done:

- What you changed, file by file, and why.
- **That you skipped tests and `validate-implementation`, because the change was triaged as small and self-contained.** State it in one line; never let silence imply it was verified.
- Anything you noticed that argues the triage was wrong — a dependent you spotted late, a test you suspect this affects. That is the developer's cue to ask for the full track.

Then stop. The hard limits still apply: no PR, no deploy.

## Output contract

### Full track

```text
IMPLEMENT: PROJ-123
  Checklist ....... docs/tickets/PROJ-100/PROJ-123/implementation_checklist.md@1.3.0
                    created before Step 2 · <n>/<n> steps ticked
  Context ......... <n> artifacts resolved, <n> missing (listed)
                    parent <KEY>, <n> siblings reviewed
                    comments: <n>/<n> read (+<n>/<n> parent), <n> decisions taken (listed)
                    drift: IN SYNC | <n> stale (listed)
  Test baseline ... 12 examples, 0 failures (pre-existing) | NONE — first test written
  Tests ........... <n> added, <n> examples, 0 failures
  validation ....... PASS | FAIL (<failing checks>)
  Impact summary .. BE: <github url to dfa> §9  |  FE: <github url to consolidated doc>
  Branch .......... <branch> (not pushed — artifact links resolve once it merges to <default-branch>)
  Open gaps ....... <list or none>
  Linked on Jira .. <PARENT-KEY> (story | epic, reached from sub-task <TICKET-KEY>):
                    "DFA — <DFA title>" → <url> · "Impact Summary — <TICKET-KEY>" → <url>   (ADDED | ALREADY LINKED)
                    | NOT LINKED — <exact error>; for the developer: <key> · "<title>" → <url>
  → READY FOR HUMAN REVIEW
  | → ESCALATED — Jira links not added (<exact error>); non-interactive run, no answer
```

### Fast track

```text
IMPLEMENT (fast track): <one-line description of the change>
  Triage .......... FAST — no ticket provided; <which criterion made it small: single module, no dependents, no contract change>
  Changed ......... <file>:<what> (<n> files)
  House rules ..... AGENTS.md + <instruction files> read for the touched files
  Tests ........... SKIPPED (fast track) | <suite> run opportunistically: <n> examples, 0 failures
  Validation ...... SKIPPED (fast track)
  Notes ........... <anything that argues for a full-track pass, or none>
```

## Notes

- **QA is not in scope here.** QA drafts its plan from the ACs + the consolidated Impact Summary + the DFA; a separate phase behind a human gate.
- **BA and Design artifacts are inputs, never outputs of this skill** — see `instructions/artifacts.md` for who owns them.
- Step 2 is deliberately reusable. If a ticket-artifact resolver is later extracted into its own skill, call it rather than re-implementing resolution.
- **Linking is part of delivery, so the skill does it.** Handing the developer a list of URLs to paste was the previous behaviour, and the links did not get added — the developer had already moved on, and an unlinked artifact is invisible to QA. The write is narrow by design: remote links only, on the story or epic, through the Observer MCP; everything else on the ticket stays the developer's.
- **The checklist is a working artifact, not a phase deliverable.** It is not in the `instructions/artifacts.md` registry and QA does not consume it — the Impact Summary carries downstream. Its value is traceability *during* the run and at the human gate: which artifact versions the work was built from, and which steps actually completed. That is why it is created first and updated continuously rather than written at the end. It stays in the repo after hand-back.
- **The two tracks are a cost decision, not a quality one.** The full track's checklist, Impact summary and `validate-implementation` all exist to serve *someone downstream* — a reviewer, QA, a parallel Frontend team. When nobody downstream consumes them, producing them is overhead that slows the developer for no reader. The fast track drops the audit trail; it never drops the house rules, and it never lets unverified work be reported as verified.
- **The presence of a ticket is the one triage signal that is not a judgement call.** Everything else in Step 0 — module count, dependents, contract surface — is an estimate made before reading the code, which is why escalation exists. A ticket key or link is an observable fact about the request, so it decides the track outright rather than feeding the estimate.
- **The default under ambiguity is the full track**, not the fast one. Under-verifying a change that turned out to have dependents costs a broken build and a lost afternoon; over-verifying a two-line fix costs a few minutes. The asymmetry is the whole reason Step 0's trigger list is written as "any of these" rather than "most of these".
- **The repo's `CLAUDE.md` may state `validate-implementation` as unconditional.** Where it does, it is describing full-track work; Step 0 is the exception this skill defines. If that contradiction matters in your repo, fix it in `CLAUDE.md` rather than quietly diverging here.
- **Resuming an interrupted run:** if `docs/tickets/**/implementation_checklist.md` already exists for the ticket, do not start a new one. Read it, trust its ticked boxes, re-verify anything marked `BLOCKED` or `PENDING`, and continue from the first unticked step — bumping `version` as you go.
