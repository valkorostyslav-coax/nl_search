---
name: c4-architecture-diagrams
description: 'Create or update C4 architecture diagrams (System/L1, Container/L2, Component/L3) in the house PlantUML style, using the bundled ready-to-fill templates. Use when asked to "draw C4 diagrams", "update the container diagram", "add a component diagram for a feature/epic", or when the zero-sprint workflow reaches its diagram step. Defines when each level is required vs optional, where each diagram is placed, and naming conventions.'
version: 1.0.0
updated: 2026-07-23
---

# C4 Architecture Diagrams

Produce C4 model diagrams as **C4-PlantUML** (`.puml`) files matching the house style of `bbt_hub/docs/architecture_diagrams/`. Always study 1–2 existing diagrams there before writing, and keep new diagrams consistent with them.

## Bundled templates (in `assets/`)

- `assets/system_diagram_template.puml` — C4 Level 1 (System Context)
- `assets/container_diagram_template.puml` — C4 Level 2 (Container)
- `assets/component_diagram_template.puml` — C4 Level 3 (Component)

Read the matching template, copy it to the target location, and replace every `<PLACEHOLDER>`. Delete example elements you don't need; never leave placeholders in a committed diagram.

## When each level is required vs optional, and where it lives

`docs/` below is the documentation hub root (in this workspace: `bbt_hub/docs/`).

| Level | Required? | Location & file name |
| --- | --- | --- |
| **System (L1)** | **Required** — exactly one for the overall architecture. Create it if missing; update it when an epic adds/removes external actors or systems. | `docs/architecture_diagrams/architecture_system.puml` |
| **Container (L2)** | **Required** — exactly one for the overall architecture. Update it when an epic adds/removes containers or data stores, or changes major flows between them. | `docs/architecture_diagrams/architecture_containers.puml` |
| **Component (L3)** | **Optional** — only when a feature introduces or meaningfully changes the internals of a container. | Service-level (long-lived): `docs/architecture_diagrams/<service_name>_components.puml` (e.g. `api_service_components.puml`). Epic-scoped: `docs/<epic-code>/NNN_<feature_name>_components.puml`, numbered in sequence with the epic's DFA files. |

Unchanged architecture ⇒ no new/edited L1–L2 diagrams; say so explicitly instead of redrawing them.

## Naming conventions

- Files and element aliases: `snake_case`. Epic-scoped files carry a three-digit sequence prefix (`001_`, `002_`, …) shared with the epic's DFA documents; the file name must contain `component` so it matches the `*component*` output-contract glob.
- Titles: `title <Level> Diagram for <Scope> (L<n>)`, e.g. `title Container Diagram for BlackBee — Trip History (L2)`.
- Aliases name the thing, not the type: `web_app`, `msg_broker`, `persistence_normalizer`.

## House style rules

- Start from the official C4-PlantUML stdlib include for the level (`C4_Context.puml` / `C4_Container.puml` / `C4_Component.puml`) — see templates.
- `LAYOUT_TOP_DOWN()` by default and `skinparam linetype polyline`. Use `LAYOUT_LEFT_RIGHT()` only when top-down is unreadable.
- Every `Rel(from, to, "action", "technology/protocol")` carries an action label; include the technology/protocol argument whenever it is meaningful (`"HTTPS"`, `"Kafka"`, `"SQL"`, `"Redis Protocol"`, `"TCP/UDP"`).
- Descriptions state responsibility, not implementation trivia. Technology goes in the dedicated technology argument.
- Reuse the exact aliases, names, and descriptions of existing elements when a diagram overlaps with `architecture_containers.puml` — the same container must not appear under two names anywhere in `docs/`.
- Optional highlight of new/changed elements: `AddElementTag("new", $bgColor="#2E7D32", $fontColor="#ffffff")` plus `$tags="new"` on the element (pattern used in `infrastructure_completeness.puml`).

## Rendering

Existing diagrams ship as `.puml` + rendered `.png` pairs. After writing a `.puml`, render it if PlantUML is available (`plantuml -tpng <file>.puml`, or `docker run --rm -v "$PWD":/data plantuml/plantuml -tpng /data/<file>.puml`). If rendering isn't possible in the environment, keep the `.puml`, validate its syntax by review, and tell the developer the `.png` still needs rendering.

## Checklist before finishing

- [ ] Correct level chosen; L1/L2 exist in `docs/architecture_diagrams/` and reflect any overall-picture changes from this work.
- [ ] Files in the right locations with conforming names (epic component diagrams contain `component` in the file name).
- [ ] No `<PLACEHOLDER>` text left; no orphan elements without relationships.
- [ ] Aliases/names consistent with existing diagrams and the DFA/DBML terminology for the same scope.
- [ ] `.png` rendered next to each `.puml`, or the developer was told rendering is pending.
