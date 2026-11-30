---
name: zero-sprint
description: 'Prepare general pre-development ("Zero Sprint") documentation for a single epic/milestone: scope analysis, high-level DBML schema, DFA tech document, and C4 diagrams — to surface requirement gaps and size the scope of effort within one week of one architect-developer. Use ONLY for pre-development scoping ("run zero sprint", "scope this epic/milestone before development"). Do NOT use for arbitrary Jira/Confluence links, single stories/bugs, or detailed feature design — links are the requirement source, not the trigger. Encodes the workflow, precedence and granularity rules, developer-interaction model, output contract, and validation checklist. Run on the strongest reasoning model available, at high reasoning effort or above.'
effort: xhigh
version: 2.1.0
updated: 2026-10-09
---

# Zero Sprint — Pre-Development Documentation Workflow

Produces **general** technical documentation for one epic/milestone **before any code is written**, so logical gaps, contradictions and missing requirements surface early and the scope of effort becomes clear. A scoping instrument, not detailed feature design: the whole exercise must fit **one week (5 business days) of one architect-developer**. Deliverables per epic: a high-level `.dbml` schema, a DFA tech document, and C4 diagrams where the architecture is affected.

Follow this skill end to end. Sibling skills used along the way: `dfa-generator` (DFA document) and `c4-architecture-diagrams` (diagram templates and placement).

## When to use — and when not

Only for **pre-development scoping** of an epic/milestone. Jira/Confluence links are its requirement *source*, not its trigger — never run Zero Sprint just because a link was pasted.

Decline and redirect:

- a single story, bug, or task → design it with `dfa-generator` directly;
- detailed feature design beyond what the requirements describe (invented columns, full request/response schemas) — development-phase work;
- documentation for scope already in development.

## Operating principles (non-negotiable)

1. **One epic/milestone per iteration.** Never document the whole project at once. Each run completes exactly one epic/milestone end to end. If the links cover several, ask which one to process first and touch only that one.

2. **General altitude — scope, not detail.** Document *what the system must consist of and why*, at the granularity needed to spot gaps and size effort:
   - Data model: entities, relationships, and their columns as far as the requirements describe them. Enumerate **every column described in Jira/Confluence**, plus the crucial structural ones (keys, foreign keys, type/status discriminators) — but **never invent columns** no requirement describes.
   - APIs at endpoint level (what exists, who calls it) — no full request/response schemas.
   - Sequence diagrams only for major cross-service/cross-container flows.

   Where a point genuinely needs more depth, that depth is development-phase work — record it as an open question or "Future work"; do not design it here.

3. **One-week budget.** Calibrate depth to 5 business days of one architect-developer: prefer whole-scope coverage at consistent shallow depth over deep coverage of part of it. A topic that cannot be settled within budget becomes an open question / risk with a recommendation, not an exhaustive research task. Ground each iteration in the overall picture — the **project description** in the root `AGENTS.md` and the **progress checklist** (Step 4) show how much of the project is already covered.

4. **Jira and Confluence are the source of truth.** Requirements there take precedence over code, existing docs and diagrams, unless the developer explicitly declares otherwise in conversation. The epic's stories define scope: functionality with no backing story is **not designed** — record it in a final "Future work" section of the DFA.

5. **Design-authoring principles are inherited from `dfa-generator`.** Its Operating principles — *the developer is the feature owner (never produce results without conversation; propose, the developer decides; keep a decision log; stop and return questions if the developer is unreachable)*, *consistency with existing documentation*, and *respect project conventions* — bind **every** Zero Sprint artifact, including the DBML schema and C4 diagrams. Read them there; do not restate them. The decision log they require feeds this skill's final summary and validation (Step 10, Validation).

## Preconditions — verify before any work

**1. Atlassian MCP connected and authenticated.** This skill runs in any MCP-capable agent runtime — Claude Code is the company default, but Cursor, Copilot and others work. Verify the Atlassian (Jira/Confluence) MCP server is reachable and authenticated with a cheap call (e.g. `atlassianUserInfo` or `getAccessibleAtlassianResources` — tool names come from the Atlassian MCP server, not the runtime). If the tools are missing or the call fails with an auth error, **stop** and guide the user step by step through connecting it in *their* runtime, then re-verify and resume:

- **Claude Code (default)**: run `/mcp`, select the Atlassian server, complete the browser OAuth flow. If the server is not configured at all, add it first (e.g. `claude mcp add --transport sse atlassian https://mcp.atlassian.com/v1/sse`), then authenticate via `/mcp`. For claude.ai connectors: authorize Atlassian in the claude.ai connector settings.
- **Other runtimes**: register the official Atlassian MCP server (`https://mcp.atlassian.com/v1/sse`) per that tool's MCP configuration docs and complete its OAuth flow.

Never scrape Jira/Confluence HTML as a workaround.

**2. `dfa-generator` skill available.** Check the available-skills list (or that `.claude/skills/dfa-generator/SKILL.md` exists). If unavailable, **stop** and ask the user to add it. Never hand-roll a DFA without it.

**3. `c4-architecture-diagrams` skill available** (this library's diagram skill). Same handling.

## Workflow

In order. Do not reach artifact generation before Steps 1–6 are complete.

**Step 1 — Verify preconditions** (above).

**Step 2 — Determine the target epic/milestone.** Inspect the provided links. If they span more than one, list them and ask which single one to process this iteration.

**Step 3 — Fetch and consolidate requirements.** Pull the epic and its child issues/stories from Jira; fetch linked Confluence pages, following child pages and linked issues — but only within this epic/milestone's scope. Consolidate into a scope statement: stories in scope, acceptance criteria, referenced designs, explicit non-goals.

**Step 4 — Read existing documentation and Zero Sprint state.**

- **Project description** — the repo-root **`AGENTS.md`**, section `## Project & domain`: the single source for the whole-project picture (purpose, main modules, target users, overall boundaries). Read it. If `AGENTS.md` is missing, or that section is absent or still a `TODO(...)`, run the **`init-agents`** prompt to create/refresh it (it asks the developer and writes the answer into `AGENTS.md`), then re-read. Never create a separate project-description file, and never store the description inside `docs/zero_sprint/` — a legacy `docs/zero_sprint/project_description.md` means `init-agents` has not migrated it yet: run `init-agents` and let it fold the content into `AGENTS.md`.
- **Progress checklist** (`docs/zero_sprint/progress_checklist.md`): read it, or create it. It lists every known epic/milestone with its Zero Sprint status (pending / in progress / documented) and a link to its `docs/<epic-code>/` folder. Analyze the completed/prepared scopes to understand the overall Zero Sprint scope of work and where this iteration fits.
- **Existing documentation**: read everything under `docs/` relevant to this scope — previous epic/milestone folders, `docs/dfa/`, `docs/architecture_diagrams/`, and the canonical DB schema and its rules (`docs/db/schema/*.dbml`, `docs/db/db.instructions.md`, `docs/db/AGENTS.md`). Note the conventions, existing tables, glossary terms and architectural decisions the new output must stay consistent with.

**Step 5 — Interview the developer.** Run `dfa-generator`'s developer interview (constraints, preferred approaches, non-negotiable decisions, anything ambiguous), scoped to this epic/milestone and to what Steps 3–4 left open. Record the answers; they bind the rest of the run.

**Step 6 — Analyze the scope.** Identify logical gaps, contradictions (including conflicts with existing docs), missing requirements, and the main effort drivers (new services/containers, integrations, data migrations, risky unknowns). Present blockers to the developer and get resolutions — never silently assume. Record resolutions in the decision log; out-of-scope discoveries go to "Future work".

**Step 7 — Database schema (`.dbml`).** Design this epic's schema changes into `docs/<epic-code>/` as one or more `.dbml` files, at Zero Sprint altitude (principle 2): entities, relationships and crucial columns only — full column-level design happens during development. Follow the DB rules and naming conventions from `docs/db/` (suffix conventions, business-term naming, normalization, enum/datetime preferences). Reference tables owned by other modules as stubs with a `// Full definition in <file>.dbml` comment, matching canonical schema style. **Pause and confirm important modeling decisions** (new vs extended tables, polymorphism, denormalization, retention) before finalizing.

**Step 8 — DFA tech document.** Invoke `dfa-generator` to produce the epic's DFA; it writes to `docs/<milestone-or-epic-code>/` per its own output contract (using the Jira key as `<milestone-or-epic-code>`). Keep every template section at Zero Sprint altitude: actions at module/component level, APIs at endpoint level, sequence diagrams for major flows only, no UI interaction design. Include the "Future work" section for out-of-story findings.

**Step 9 — C4 diagrams.** Invoke `c4-architecture-diagrams`:

- Ensure `docs/architecture_diagrams/` contains the **System (L1)** and **Container (L2)** diagrams — create them if missing (the output contract requires them), update them if this epic changes the overall picture.
- Add **Component (L3)** diagrams in `docs/<epic-code>/` only if the feature needs them.

**Step 10 — Update Zero Sprint state and summarize.** Update `docs/zero_sprint/progress_checklist.md`: mark this epic/milestone documented, add newly discovered ones as pending. Then report: artifacts produced (paths), a scope-of-effort overview (major work streams and effort drivers), decisions made and **by whom** (from the decision log), open questions, remaining risks.

## Output contract

Resolve `docs/` to the workspace's documentation hub — here, `bbt_hub/docs/`. If more than one candidate exists, confirm with the developer. Minimum artifacts per run:

```text
AGENTS.md                              # repo root — `## Project & domain` holds the project description (via init-agents)
docs/
├── zero_sprint/
│   └── progress_checklist.md          # epic/milestone status checklist, updated every iteration
├── <milestone-or-epic-code>/          # e.g. docs/BBEE-27/
│   ├── *.dbml                         # database schema (required, ≥1)
│   ├── NNN_dfa_*.md                   # DFA tech document via dfa-generator (required, ≥1)
│   └── *component*                    # C4 Component diagrams, only if the feature needs them
└── architecture_diagrams/
    ├── architecture_system.puml       # C4 Level 1 — System (required)
    └── architecture_containers.puml   # C4 Level 2 — Container (required)
```

- `<milestone-or-epic-code>` is the Jira key (e.g. `BBEE-27`).
- DFA naming and placement follow `dfa-generator`'s output contract; diagram format and naming follow `c4-architecture-diagrams`.
- Match these reference examples for structure, format and quality: `bbt_hub/docs/architecture_diagrams/` (C4-PlantUML `.puml` + rendered `.png`), `bbt_hub/docs/dfa/` (module DFAs and per-epic folders such as `bbt_hub/docs/dfa/BBEE-27/`), `bbt_hub/docs/db/schema/` (canonical DBML style).

## Validation — before declaring the run complete

Verify every item; fix or escalate anything that fails:

- [ ] `docs/<epic-code>/` exists with at least one `.dbml` file and at least one DFA `.md` file.
- [ ] `docs/architecture_diagrams/` contains the System (L1) and Container (L2) diagrams, updated if this epic changed the overall picture.
- [ ] Every important decision was explicitly confirmed with the developer and appears in the decision log with who decided it.
- [ ] No contradictions remain with existing `docs/` content — conflicts were resolved with the developer (including earlier docs updated if agreed).
- [ ] Scope matches the epic's stories; out-of-story items sit in "Future work", not in the design.
- [ ] Altitude respected: every documented column is described in Jira/Confluence or structurally crucial — no invented columns, no full request/response schemas anywhere.
- [ ] The root `AGENTS.md` has a filled `## Project & domain` section (created or refreshed via `init-agents` if it was missing), no stray `docs/zero_sprint/project_description.md` remains, and `progress_checklist.md` reflects this iteration's result.
- [ ] Deliverables fit the one-week budget — where depth competed with the timebox, depth was cut (and recorded as open questions / "Future work"), not scope coverage.
- [ ] The final summary lists artifacts, the scope-of-effort overview, decisions (and by whom), open questions, and remaining risks.
