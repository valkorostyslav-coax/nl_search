# Natural-Language Search via REST API Filter Translation

Users type free text ("cheap place in Lviv this weekend for 2 people", "скасовані бронювання за минулий місяць").
Claude **translates** it into parameters for an existing REST API with structured filters. The LLM is a
query translator, not a search engine: it never sees listings, and every result comes from the REST API.

## Quick start

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py seed_demo                  # 240 properties, 450 bookings in 9 cities

# with Claude
cp .env.example .env                              # then put your ANTHROPIC_API_KEY into .env
.venv/bin/python manage.py runserver                  # http://127.0.0.1:8000/

.venv/bin/pytest                                      # no network: the model is replaced by a scripted fake
NL_SEARCH_LIVE_TESTS=1 .venv/bin/pytest tests/test_live.py  # 4 smoke tests against the real model (key from .env)
.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/mypy . && .venv/bin/bandit -q -r listings nlsearch
```

## Architecture

```
listings/            the "existing" REST API (DRF + django-filter)
  models.py          Property, Amenity, Booking
  choices.py         TextChoices enums (property type, amenity, booking status)
  constants.py       API limits and sort orders
  forms.py           cross-field validation of the filter params (400 on invalid input)
  filters.py         THE contract: FilterSets (params, ranges, enums)
  serializers.py     response serializers
  views.py, urls.py, pagination.py, seed.py
nlsearch/
  constants.py       tunable values and lookup tables (limits, labels, aliases, pricing)
  exceptions.py      TranslatorError, BadRequest, DateResolutionError
  serializers.py     request body of /api/nl-search/
  contract.py        API contract for the LLM/UI; ranges and enums are read from the FilterSets
  tools.py           Claude tool schemas built from the contract
  prompts.py         system prompt (cached prefix) + per-query user message
  llm.py             Claude call: error mapping, cost from usage
  ir.py              intermediate representation the LLM fills (semantic, not query strings)
  dates.py           relative dates -> concrete windows ("this weekend", "last quarter")
  normalize.py       IR -> API params: "cheap", "near me", stays vs check-ins
  cities.py          exact / alias (Kiev, Львові) / fuzzy (typos) city matching
  validate.py        validate against the contract BEFORE calling the API
  clarify.py         clarification options as deterministic actions
  cache.py           exact + pattern cache of translations
  pipeline.py        orchestration, confidence gate, clarification state
  chips.py           "we searched for" chips with provenance
```

Flow: `query → cache → Claude (tool choice = routing, arguments = IR) → normalize → validate →
clarify | fallback | params + api_url + chips` → the browser calls the REST API (+ "remove a filter"
suggestions on 0 results).

## How each ticket item is covered

| Ticket item | Where / how |
|---|---|
| Study the REST API: params, ranges, validation | `listings/filters.py` (FilterSets + form `clean()`), mirrored in `nlsearch/contract.py`; `tests/test_contract.py` fails on drift |
| Function schema mirroring the contract | `nlsearch/tools.py`: one tool per endpoint, enums read from the FilterSets; `ask_clarification` and `cannot_translate` for non-search outcomes |
| Intent extraction (attributes, ranges, sort) | Tool arguments → `ir.PropertySearch` / `ir.BookingSearch`; `evidence` ties every field to the query fragment it came from |
| Routing across resources | Tool choice = endpoint. Two tools with `alternative_reading=true` = ambiguity → ask the user; two with `false` = multiple intents → both run |
| Value normalization | `dates.py` (20 presets, months, explicit dates); `normalize.py`: "cheap/premium" from the real price distribution of that city and type, "2k" → 2000, "near me" → browser location + radius, month-long windows → flexible (not filtered) |
| Ambiguous / partial / contradictory input + clarification | 5 patterns: ambiguous resource, missing location ("near me"), numeric contradiction (min > max), unknown/typo city, and the model's own question (e.g. "cheap luxury villa"). Only the last one needs another LLM call; the rest are answered by applying a signed, stateless IR patch |
| Validate LLM output before sending | `validate.py`: unknown params dropped, invalid enums dropped, numbers clamped, cities corrected, cross-field rules checked; the FilterSet still runs on the final call and an unexpected rejection falls back to the form |
| "We searched for X, Y, Z" with edit/refine | Chips show the value, the user's original words (← "cheap") and how it was derived; ✎ edit / × remove / "refine with filters" call the REST API directly, no LLM |
| Fallback to traditional filters on low confidence | Confidence = model confidence × validation/unmapped penalties. Below 0.5, or on rejection / timeout / refusal / missing key, the classic filter form is shown, pre-filled |
| Caching | Exact cache (normalized text) + **pattern cache** (`cheap flat in <CITY_0> under <NUM_0>`): "…in Odesa under 1500" reuses the translation of "…in Lviv under 2000". The IR is cached before date resolution, so "this weekend" stays correct on later days; absolute dates are cached only for the day. The tools + system prompt prefix uses Anthropic prompt caching |
| Cost / latency budget | `effort: low`, `max_tokens` cap, 20 s timeout, 1 retry, 300-char query limit (checked before the LLM call), cost computed from `usage`; tokens, cost, latency and cache state returned in every response's `meta` with an `over_budget` flag + warning log |

## Practice checklist

- **6+ filters on 2+ resources**: `/api/properties/` (16 params), `/api/bookings/` (11 params).
- **10+ realistic queries** across easy, fuzzy, ambiguous, unmappable, multi-intent and Ukrainian cases:
  `test_queries.txt` (to type into the UI), 23 of them also run as tests in `tests/scenarios.py`.
- **Routing across 2+ resources in one flow**: the `multi_intent` scenario, plus the ambiguity flow.
- **Clarification for 2+ ambiguity patterns**: 5 (see above).
- **"What we searched for" with edit/refine**: chips in the UI.
- **Fallback to the filter UI on low confidence**: `too_vague`, `out_of_scope`, `action_request`, and every LLM failure.
- **5+ edge-case tests**: `tests/test_edge_cases.py` (typos, multiple intents, no matches, contradictions,
  out-of-contract LLM values, clamping, empty input), plus failure-mode tests in `tests/test_pipeline.py`.

## Configuration (`settings.NL_SEARCH`)

Only what differs between environments lives in settings:

| Key (env var) | Default | Meaning |
|---|---|---|
| `MODEL` (`NL_SEARCH_MODEL`) | `claude-haiku-5-5` | Compare with `claude-sonnet-5-5` / `claude-opus-5-5` |
| `EFFORT` (`NL_SEARCH_EFFORT`) | `low` | Translation is a small extraction task |
| `TIMEOUT_S` (`NL_SEARCH_TIMEOUT_S`) | 20 | Per-request timeout of the LLM call (1 retry) |
| `LATENCY_BUDGET_MS` / `COST_BUDGET_USD` | 6000 / 0.02 | Over-budget queries are flagged and logged |

Behaviour constants (confidence gate, page size, `MAX_TOKENS`, cache TTL, "near me" radius, flexible-window
length) live in `nlsearch/constants.py`; `PROMPT_VERSION` stays in `prompts.py` next to the prompt (bump it to
invalidate cached translations).

## Design decisions worth discussing

- **The LLM fills a semantic IR, not query strings.** It says `price_level: budget` and `dates.preset: this_weekend`.
  Code turns that into numbers. Dates stay correct when cached, "cheap" follows the real data, and the
  model can't invent price thresholds.
- **Tool schemas are not `strict`.** Strict mode allows at most 24 optional parameters per request and the two
  search tools have 34, so the model's output is never trusted: Pydantic plus the validator check every value
  (ranges, enums, cities) before the API is called.
- **Clarifications are stateless.** The pending translation is signed (`django.core.signing`, 1 h) and sent
  back by the client. Picking an option patches the IR deterministically, with no second LLM call.
- **`/api/nl-search/` only translates.** It returns, per search, the validated `params`, the `endpoint` and the
  ready `api_url`; the browser then calls `/api/properties/` or `/api/bookings/` itself, exactly like chip edits and
  the filter form do. There is no server-to-server call. With zero results the browser asks the API how many matches
  each "remove this filter" option would give (`page_size=1`). `tests/test_pipeline.py` checks that every returned
  `api_url` is accepted by the real REST API.
