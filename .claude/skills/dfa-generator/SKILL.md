---
name: dfa-generator
description: 'Generate comprehensive Design First Approach (DFA) documentation consistent with the COAX DFA methodology. Use when asked to "design a feature", "create technical specs", "start a DFA", "create dfa", or "plan architecture". Uses the bundled dfa_template.md to structure the output, then links the written DFA on its epic/milestone (never a sub-task) through the Observer MCP as a default-branch GitHub URL. Run on the strongest reasoning model available, at high reasoning effort or above.'
effort: xhigh
version: 1.5.0
updated: 2026-10-09
---

# Design First Approach (DFA) Generator

Generate DFA documentation per the COAX DFA methodology, structured by the bundled `dfa_template.md`, so every critical aspect of the design is considered before coding begins.

This skill is the authoritative source for **how a DFA is produced** — the interaction model, consistency and convention rules, the developer interview, and the output contract below apply whether it is invoked directly or by a parent skill (e.g. `zero-sprint`).

## When to Use This Skill

- The user asks to "design a feature", "create a DFA", "draft technical specs", or "plan architecture".
- The user provides a feature request and needs a structured technical plan.
- The user wants the design to follow the COAX DFA standards.

## Bundled Resources

- `assets/dfa_template.md` — the official COAX DFA template.

## Operating principles (non-negotiable)

1. **The developer is the feature owner — never produce a DFA without conversation.**
   - Interview the developer before designing anything (Step 3).
   - Whenever an important decision arises — data-model trade-offs, architecture style, technology choice, ambiguous requirement interpretation — pause, present the options with a recommendation, and follow the developer's choice. Interrupting the flow for this is correct.
   - You propose; the developer decides. No significant design decision is finalized silently. Keep a running **decision log** (decision, options considered, who decided) — it feeds the final review and summary.
   - If the developer cannot be reached interactively, stop at the first open decision and return the questions rather than assuming.

2. **Consistency with existing documentation.** The DFA must be logically coherent with everything already under `docs/`: no contradicting schema definitions, naming conventions, or architectural decisions. Where new requirements conflict with existing documentation, raise it with the developer and agree a resolution — possibly updating earlier docs/diagrams — **before** proceeding.

3. **Respect project conventions.** Before producing anything, read and follow all project instructions and agentic files: `.claude/CLAUDE.md`, `AGENTS.md`, rule files (`.claude/instructions/*`), and the other agents and skills in the repo.

## Step-by-Step Workflow

1. **Understand the Request** — analyze the feature request or problem statement; identify core business value, goals, and potential technical challenges.
2. **Read the Template & existing docs** — read `assets/dfa_template.md` for the required structure, then the existing documentation under `docs/` the DFA must stay consistent with (principle 2), noting conventions, existing tables, glossary terms and architectural decisions.
3. **Interview the developer** about: known constraints (tech stack, infrastructure, performance, security, budget/timeline); preferred implementation approaches for this feature; existing decisions that must be respected (non-negotiables); anything the request or existing docs left ambiguous. Record the answers — they bind the rest of the run.
4. **Draft the DFA** — pause to confirm important decisions as they arise (principle 1):
   - **Feature Description** — the Why, Goal, and Challenges.
   - **Non-functional Requirements** — relevant performance, security, scalability needs.
   - **Sequence Diagram** — a Mermaid sequence diagram of the flow.
   - **Actions** — detailed breakdown of implementation steps (new classes, methods, API endpoints, …).
   - **C4 Diagrams** — describe architectural changes in C4 concepts where there are any.
   - **Database Structure** — schema changes (new tables, columns, relationships).
   - **API Documentation** — specific endpoints, request/response formats.
   - **Test Coverage** — specific testing requirements.
   - **Impact Summary** — a single table mapping each impacted module to its change and its **Jira ticket**, including modules only touched, not just those owned. Resolve every ticket key via the **Atlassian MCP**; never type keys from memory. This *is* the backend Impact Summary — it lives in the DFA rather than as a separate document, and Frontend and QA both consume it.
5. **Review and Refine** — comprehensive, clear, actionable for developers, and consistent with existing docs (principle 2).
6. **Link the DFA on Jira** — once the file is written (a DFA output only to chat is not linked). Follow `.claude/instructions/artifacts.md` § *Linking an artifact on Jira*; in short:
   - **Target ticket: the epic/milestone whose key names the directory** (`docs/<KEY>/`). **Never a sub-task.** If the request came from a sub-task, walk `parent` upward until the issue is no longer sub-task level — the user story, or the epic. Under `docs/dfa/` (no epic context), link on the nearest non-sub-task ancestor of the requesting ticket; with no ticket at all, skip and say so.
   - **URL: built locally from the repository origin and the default branch** — `git remote get-url origin` and `git symbolic-ref refs/remotes/origin/HEAD` → `https://github.com/<owner>/<repo>/blob/<default-branch>/docs/<KEY>/NNN_dfa_<feature_name>.md`. The default branch, not the working branch: the file is not on the remote yet and the URL 404s until the DFA merges — say so. Never guess owner, repo or branch; ask if `origin` or the default branch cannot be resolved.
   - **Title: `DFA — <DFA title>`**, unique on the ticket. `DFA` is the exact prefix consumers match on; the qualifier is the document's own title — frontmatter `title:`, else its first `#` heading, else the file stem `NNN_dfa_<feature_name>` — so give the DFA a heading that names the feature. An epic carries several DFAs, and three links all titled `DFA` tell the reader nothing.
   - **Check, then add**: `getJiraIssueRemoteIssueLinks` (Atlassian MCP) on the target — the same URL already there means skip, not duplicate; the same full title with a different URL means the qualifier collided — append the `NNN` sequence or the ticket key and add under that. Otherwise `add_remote_link_to_jira_issue(jira_key, title: "DFA — <DFA title>", url)` via the **Observer MCP**. This is the one Jira write the skill makes on its own; nothing else on the ticket changes.
   - **Observer unavailable or the call fails** (not connected, project not yours in Observer, error) → record the exact error and hand the developer the key, the title `"DFA — <DFA title>"` and the URL to add by hand. Do not route around it through another Jira write path. Until linked, the DFA is not delivered — report it as such.

## Output contract

Always follow the structure of `dfa_template.md`. Write the DFA to:

```text
docs/<milestone-or-epic-code>/NNN_dfa_<feature_name>.md
```

- `<milestone-or-epic-code>` is the Jira key of the epic/milestone the feature belongs to (e.g. `docs/BBEE-27/`). With no epic/milestone context, place the DFA under `docs/dfa/` instead.
- `NNN` is a three-digit sequence starting at `001`; `<feature_name>` is snake_case.
- Alternatively, output the content directly in the chat for review — nothing is linked on Jira in that case.

Close the run by reporting where the DFA landed and how it was linked:

```text
DFA ........ docs/BBEE-27/001_dfa_orders.md@1.0.0
Linked on .. BBEE-27 (epic) · "DFA — Orders discount" → https://github.com/<owner>/<repo>/blob/main/docs/BBEE-27/001_dfa_orders.md   (ADDED | ALREADY LINKED — resolves once merged to main)
             | NOT LINKED — <exact error>; for the developer: BBEE-27 · "DFA — Orders discount" → <url>
```

Start by reading the template so you have the latest structure: `read_file .claude/skills/dfa-generator/assets/dfa_template.md`
