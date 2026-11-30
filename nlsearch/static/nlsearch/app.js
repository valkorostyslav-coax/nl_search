/* Stayly UI: NL query -> /api/nl-search/ (validated filters) -> REST API -> results.
 * Results, chip edits and the classic filter form call the REST API directly (no LLM). */
"use strict";

const $ = (sel, root = document) => root.querySelector(sel);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const money = (v) => "₴" + Number(v).toLocaleString("uk-UA");
const PAGE_SIZE = 12;
const MAX_RELAXATIONS = 3;

let CONTRACT = null;
let LOCATION = null;
let SEARCHES = []; // current searches: {resource, endpoint, params, chips, resource_label}

const csrf = () => (document.cookie.match(/csrftoken=([^;]+)/) || [])[1] || "";

async function api(url, opts = {}) {
  const res = await fetch(url, {
    ...opts,
    headers: { "Content-Type": "application/json", "X-CSRFToken": csrf(), ...(opts.headers || {}) },
  });
  let data = null;
  try { data = await res.json(); } catch { data = null; }
  return { ok: res.ok, status: res.status, data };
}

/* ------------------------------------------------------------------ boot */
async function boot() {
  CONTRACT = (await api("/api/nl-search/contract/")).data;
  $("#search-form").addEventListener("submit", (ev) => { ev.preventDefault(); search({ query: $("#q").value }); });
  $("#classic-btn").addEventListener("click", () => renderClassic(null, "properties", {}));
  $("#use-loc").addEventListener("change", (ev) => (ev.target.checked ? requestLocation() : (LOCATION = null, $("#loc-status").textContent = "")));
}

function requestLocation() {
  return new Promise((resolve) => {
    if (!navigator.geolocation) { $("#loc-status").textContent = "Geolocation not available."; return resolve(null); }
    $("#loc-status").textContent = "Locating…";
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        LOCATION = { lat: pos.coords.latitude, lng: pos.coords.longitude };
        $("#use-loc").checked = true;
        $("#loc-status").textContent = `📍 ${LOCATION.lat.toFixed(3)}, ${LOCATION.lng.toFixed(3)}`;
        resolve(LOCATION);
      },
      () => { $("#loc-status").textContent = "Location denied. Pick a city instead."; resolve(null); },
      { timeout: 8000 },
    );
  });
}

/* ------------------------------------------------------------------ NL search */
async function search(payload) {
  if (!payload.state && !String(payload.query || "").trim()) return;
  const out = $("#output");
  out.innerHTML = $("#tpl-loading").innerHTML;
  setStatus("");
  const { ok, data } = await api("/api/nl-search/", { method: "POST", body: JSON.stringify({ ...payload, location: LOCATION }) });
  if (!ok) { out.innerHTML = ""; setStatus(data?.detail || "Something went wrong.", "bad"); return; }
  render(data);
}

function setStatus(msg, kind = "warn") {
  const el = $("#status");
  el.hidden = !msg;
  el.className = `status ${kind}`;
  el.textContent = msg;
}

function render(resp) {
  const out = $("#output");
  out.innerHTML = "";
  SEARCHES = [];
  if (resp.status === "needs_clarification") {
    out.appendChild(renderClarification(resp.clarification));
  } else if (resp.status === "fallback") {
    const fb = resp.fallback;
    setStatus(fb.message || "Use the filters below.");
    const s = (resp.searches || [])[0];
    if (s) { SEARCHES.push(s); out.appendChild(renderSearchCard(s, 0)); }
    renderClassic(out, fb.resource || "properties", fb.prefill || {}, true);
  } else {
    resp.searches.forEach((s, i) => {
      SEARCHES.push(s);
      out.appendChild(renderSearchCard(s, i));
      if (s.mode === "ready") loadResults(i);
    });
  }
  out.appendChild(renderMeta(resp.meta));
}

/* ------------------------------------------------------------------ clarification */
function renderClarification(c) {
  const card = document.createElement("div");
  card.className = "card clarify";
  card.innerHTML = `<div class="q">🤔 ${esc(c.question)}</div>
    <div class="opts">${c.options.map((o) => `<button type="button" data-id="${esc(o.id)}" data-loc="${o.needs_location ? 1 : 0}">${esc(o.label)}</button>`).join("")}</div>
    ${c.allow_free_text ? `<form><input placeholder="…or answer in your own words" maxlength="300"><button type="submit">Answer</button></form>` : ""}`;
  card.querySelector(".opts").addEventListener("click", async (ev) => {
    const b = ev.target.closest("button");
    if (!b) return;
    if (b.dataset.loc === "1" && !LOCATION && !(await requestLocation())) return;
    search({ state: c.state, option_id: b.dataset.id });
  });
  const form = card.querySelector("form");
  if (form) form.addEventListener("submit", (ev) => {
    ev.preventDefault();
    const answer = form.querySelector("input").value.trim();
    if (answer) search({ state: c.state, answer });
  });
  return card;
}

/* ------------------------------------------------------------------ search card */
function renderSearchCard(s, idx) {
  const card = document.createElement("div");
  card.className = "card";
  card.dataset.idx = idx;
  const notes = [...(s.assumptions || []), ...(s.issues || []).map((i) => i.message)];
  const derived = s.chips.filter((c) => c.derived).map((c) => `ℹ️ ${esc(c.label)}: ${esc(c.derived)}`);
  card.innerHTML = `
    <div class="summary"><span class="kind">${esc(s.resource_label)}</span><span class="interp">${esc(s.interpretation)}</span></div>
    <div class="searched-for"><span class="lead">Your search:</span><span class="chips"></span>
      <button type="button" class="link refine">+ Add filters</button></div>
    ${derived.length ? `<div class="derived">${derived.join("<br>")}</div>` : ""}
    ${s.unmapped_terms?.length ? `<div class="unmapped">We couldn’t apply: ${s.unmapped_terms.map((t) => `“${esc(t)}”`).join(", ")}</div>` : ""}
    ${notes.length ? `<ul class="issues">${notes.map((n) => `<li>${esc(n)}</li>`).join("")}</ul>` : ""}
    <div class="classic-slot"></div>
    <div class="results"></div>`;
  renderChips(card, idx);
  card.querySelector(".refine").addEventListener("click", () => {
    const slot = card.querySelector(".classic-slot");
    if (slot.innerHTML) { slot.innerHTML = ""; return; }
    slot.appendChild(filterForm(s.resource, s.params, (params) => { slot.innerHTML = ""; applyParams(idx, params, null); }, false));
  });
  return card;
}

function renderChips(card, idx) {
  const s = SEARCHES[idx];
  const box = card.querySelector(".chips");
  box.innerHTML = s.chips.length ? "" : '<span class="muted">no filters (everything)</span>';
  s.chips.forEach((chip, ci) => {
    const el = document.createElement("span");
    el.className = `chip ${chip.kind === "note" ? "note" : ""} ${chip.edited ? "edited" : ""}`;
    el.title = chip.derived || "";
    el.innerHTML = `<span class="k">${esc(chip.label)}:</span> ${esc(chip.value)}
      ${chip.origin ? `<span class="orig">← “${esc(chip.origin)}”</span>` : ""}
      ${chip.kind === "filter" ? `<button type="button" class="edit" title="Edit">✎</button><button type="button" class="rm" title="Remove">×</button>` : ""}`;
    if (chip.kind === "filter") {
      el.querySelector(".rm").addEventListener("click", () => {
        const params = { ...s.params };
        Object.keys(chip.params).forEach((k) => delete params[k]);
        applyParams(idx, params, chip.group);
      });
      el.querySelector(".edit").addEventListener("click", () => openChipEditor(el, idx, chip));
    }
    box.appendChild(el);
  });
}

function openChipEditor(el, idx, chip) {
  document.querySelectorAll(".chip-editor").forEach((e) => e.remove());
  const s = SEARCHES[idx];
  const defs = CONTRACT.resources[s.resource].params.filter((p) => p.group === chip.group && !p.hidden);
  const editor = document.createElement("div");
  editor.className = "chip-editor";
  editor.innerHTML = `<div class="filters">${defs.map((p) => fieldHtml(p, chip.params[p.name])).join("")}</div>
    <div class="form-actions"><button type="button" class="primary apply">Apply</button><button type="button" class="cancel">Cancel</button></div>`;
  editor.querySelector(".cancel").onclick = () => editor.remove();
  editor.querySelector(".apply").onclick = () => {
    const params = { ...s.params };
    Object.assign(params, readFields(editor, defs));
    defs.forEach((p) => { if (params[p.name] === undefined || params[p.name] === "") delete params[p.name]; });
    applyParams(idx, params, chip.group);
  };
  el.appendChild(editor);
}

/* Re-run the REST API with edited params (no LLM call). */
async function applyParams(idx, params, editedGroup) {
  const s = SEARCHES[idx];
  const old = Object.fromEntries(s.chips.map((c) => [c.group, c]));
  s.params = params;
  s.chips = chipsFromParams(s.resource, params).map((c) => {
    const prev = old[c.group];
    const same = prev && JSON.stringify(prev.params) === JSON.stringify(c.params);
    return same ? prev : { ...c, edited: true };
  });
  s.chips.push(...Object.values(old).filter((c) => c.kind === "note"));
  const card = document.querySelector(`.card[data-idx="${idx}"]`);
  document.querySelectorAll(".chip-editor").forEach((e) => e.remove());
  renderChips(card, idx);
  s.api_url = `${s.endpoint}?${new URLSearchParams(stringify(params))}`;
  await loadResults(idx);
}

const stringify = (params) => Object.fromEntries(Object.entries(params).map(([k, v]) => [k, String(v)]));
const listUrl = (s, params, pageSize) => `${s.endpoint}?${new URLSearchParams({ ...stringify(params), page_size: pageSize })}`;

/* Fetch a search's first page from the REST API. */
async function loadResults(idx) {
  const s = SEARCHES[idx];
  const card = document.querySelector(`.card[data-idx="${idx}"]`);
  const box = card.querySelector(".results");
  box.innerHTML = $("#tpl-loading").innerHTML;
  const { ok, data } = await api(listUrl(s, s.params, PAGE_SIZE));
  if (!ok) {
    box.innerHTML = `<div class="errors">We couldn’t load results for these filters. Try changing them.</div>`;
    return;
  }
  const relaxations = data.count === 0 ? await suggestRelaxations(s) : null;
  renderResults(card, s, data, relaxations);
}

/* Zero results: how many matches would removing each filter chip give? */
async function suggestRelaxations(s) {
  const chips = s.chips.filter((c) => c.kind === "filter" && c.group !== "ordering");
  const options = await Promise.all(chips.map(async (chip) => {
    const params = Object.fromEntries(Object.entries(s.params).filter(([k]) => !(k in chip.params)));
    const { ok, data } = await api(listUrl(s, params, 1));
    return ok && data.count ? { label: `${chip.label}: ${chip.value}`, count: data.count, params } : null;
  }));
  return options.filter(Boolean).sort((a, b) => b.count - a.count).slice(0, MAX_RELAXATIONS);
}

function chipsFromParams(resource, params) {
  const groups = {};
  CONTRACT.resources[resource].params.forEach((p) => {
    if (params[p.name] !== undefined) (groups[p.group] = groups[p.group] || { group: p.group, label: p.label, params: {}, kind: "filter" }).params[p.name] = params[p.name];
  });
  return Object.values(groups).map((g) => ({ ...g, label: GROUP_LABEL[g.group] || g.label, value: fmtGroup(g.group, g.params) }));
}

/* Same format as the server's chips: "Fri 20 Nov". */
const fmtDay = (iso) => {
  const d = new Date(`${iso}T00:00:00`);
  const year = d.getFullYear() !== new Date().getFullYear() ? ` ${d.getFullYear()}` : "";
  return `${d.toLocaleDateString("en-GB", { weekday: "short" })} ${d.getDate()} ${d.toLocaleDateString("en-GB", { month: "short" })}${year}`;
};

const GROUP_LABEL = { price: "Price / night", total: "Total", dates: "Dates", location: "Location", type: "Type", ordering: "Sort", rating: "Rating", instant_book: "Booking" };
function fmtGroup(group, p) {
  const range = (lo, hi, f = (x) => x) => (lo != null && hi != null ? (lo == hi ? f(lo) : `${f(lo)} – ${f(hi)}`) : lo != null ? `≥ ${f(lo)}` : `≤ ${f(hi)}`);
  switch (group) {
    case "price": return range(p.min_price, p.max_price, money);
    case "total": return range(p.min_total, p.max_total, money);
    case "bedrooms": return range(p.min_bedrooms, p.max_bedrooms) + " bd";
    case "dates": {
      if (!p.available_from) return `Check-in ${range(p.check_in_from, p.check_in_to, fmtDay)}`;
      const nights = Math.round((new Date(p.available_to) - new Date(p.available_from)) / 864e5);
      return `${fmtDay(p.available_from)} – ${fmtDay(p.available_to)} · ${nights} night${nights === 1 ? "" : "s"}`;
    }
    case "location": return `Within ${p.radius_km} km of you`;
    case "rating": return `★ ${p.min_rating}+`;
    case "guests": return `${p.guests ?? p.min_guests}+ guests`;
    case "instant_book": return String(p.instant_book) === "true" ? "Instant book" : "Request to book";
    default: return Object.values(p).join(", ").replaceAll("_", " ");
  }
}

/* ------------------------------------------------------------------ results */
const TYPE_ICON = { apartment: "🏢", house: "🏠", studio: "🛋️", villa: "🏡", cabin: "🛖", room: "🛏️" };
const label = (v) => esc(String(v).replaceAll("_", " "));

function propertyCard(p) {
  const amenities = p.amenities.slice(0, 4).map((a) => `<span>${label(a)}</span>`).join("");
  const more = p.amenities.length > 4 ? `<span>+${p.amenities.length - 4}</span>` : "";
  const facts = [
    p.bedrooms ? `${p.bedrooms} bedroom${p.bedrooms === 1 ? "" : "s"}` : "Studio layout",
    `up to ${p.max_guests} guest${p.max_guests === 1 ? "" : "s"}`,
    p.distance_km != null ? `${p.distance_km} km away` : null,
  ].filter(Boolean);
  return `<article class="listing">
    <div class="thumb t-${esc(p.property_type)}"><span>${TYPE_ICON[p.property_type] || "🏠"}</span>${p.instant_book ? '<span class="flash">⚡ Instant book</span>' : ""}</div>
    <div class="body">
      <div class="row"><h4>${esc(p.title)}</h4><span class="rating">★ ${p.rating} <small>(${p.review_count})</small></span></div>
      <div class="where">📍 ${esc(p.city)} · ${label(p.property_type)}</div>
      <div class="facts">${facts.join(" · ")}</div>
      <div class="amen">${amenities}${more}</div>
      <div class="price"><b>${money(p.price_per_night)}</b> / night</div>
    </div></article>`;
}

function bookingRow(b) {
  return `<div class="res-row">
    <div class="res-main"><b>${esc(b.guest_name)}</b><span>${esc(b.property_title)} · ${esc(b.city)}</span></div>
    <div class="res-when">${fmtDay(b.check_in)} · ${b.nights} night${b.nights === 1 ? "" : "s"}</div>
    <span class="pill s-${esc(b.status)}">${esc(b.status)}</span>
    <div class="res-total">${money(b.total_price)}</div></div>`;
}

function renderResults(card, s, data, relaxations) {
  const box = card.querySelector(".results");
  const noun = s.resource === "properties" ? "stay" : "booking";
  const head = `<div class="results-head"><b title="${esc(`GET ${s.api_url || s.endpoint}`)}">${data.count} ${noun}${data.count === 1 ? "" : "s"} found</b></div>`;
  let body = "";
  if (data.count === 0) {
    body = relaxations?.length
      ? `<div class="relax">Nothing matches all your filters. Try without:<br>${relaxations.map((r, i) =>
          `<button type="button" data-i="${i}">${esc(r.label)} · ${r.count} found</button>`).join("")}</div>`
      : `<div class="relax">Nothing matches all your filters. Try removing one.</div>`;
  } else if (s.resource === "properties") {
    body = `<div class="grid">${data.results.map(propertyCard).join("")}</div>`;
  } else {
    body = `<div class="res-list">${data.results.map(bookingRow).join("")}</div>`;
  }
  box.innerHTML = head + body;
  box.querySelectorAll(".relax button[data-i]").forEach((b) => b.addEventListener("click", () => {
    const r = relaxations[Number(b.dataset.i)];
    applyParams(Number(card.dataset.idx), r.params, null);
  }));
}

/* ------------------------------------------------------------------ classic filter form (fallback) */
function fieldHtml(p, value) {
  const id = `f-${p.name}-${Math.random().toString(36).slice(2, 7)}`;
  const label = `${esc(p.label)}${p.unit ? ` (${esc(p.unit)})` : ""}`;
  if (p.kind === "enum_list") {
    const selected = String(value ?? "").split(",");
    return `<div><label>${label}</label><div class="checks" data-name="${p.name}">${p.choices.map((c) =>
      `<label><input type="checkbox" value="${esc(c)}" ${selected.includes(c) ? "checked" : ""}>${esc(c.replaceAll("_", " "))}</label>`).join("")}</div></div>`;
  }
  if (p.kind === "enum" || p.kind === "city") {
    const choices = p.kind === "city" ? CONTRACT.cities : p.choices;
    return `<div><label for="${id}">${label}</label><select id="${id}" data-name="${p.name}"><option value="">any</option>${choices.map((c) =>
      `<option ${String(value) === c ? "selected" : ""}>${esc(c)}</option>`).join("")}</select></div>`;
  }
  if (p.kind === "bool") {
    return `<div><label for="${id}">${label}</label><select id="${id}" data-name="${p.name}"><option value="">any</option>
      <option value="true" ${String(value) === "true" ? "selected" : ""}>yes</option><option value="false" ${String(value) === "false" ? "selected" : ""}>no</option></select></div>`;
  }
  const type = p.kind === "date" ? "date" : p.kind === "text" ? "text" : "number";
  const extra = type === "number" ? `${p.min != null ? `min="${p.min}"` : ""} ${p.max != null ? `max="${p.max}"` : ""} step="any"` : "";
  return `<div><label for="${id}">${label}</label><input id="${id}" type="${type}" data-name="${p.name}" value="${esc(value ?? "")}" ${extra}></div>`;
}

function readFields(root, defs) {
  const out = {};
  defs.forEach((p) => {
    const el = root.querySelector(`[data-name="${p.name}"]`);
    if (!el) return;
    if (p.kind === "enum_list") {
      const vals = [...el.querySelectorAll("input:checked")].map((i) => i.value);
      out[p.name] = vals.length ? vals.join(",") : undefined;
    } else {
      out[p.name] = el.value === "" ? undefined : el.value;
    }
  });
  return out;
}

function filterForm(resource, prefill, onSubmit, withResourcePicker) {
  const wrap = document.createElement("div");
  wrap.className = "card";
  const draw = (res) => {
    const defs = CONTRACT.resources[res].params.filter((p) => !p.hidden);
    wrap.innerHTML = `
      ${withResourcePicker ? `<div class="form-actions" style="margin:0 0 10px">${Object.entries(CONTRACT.resources).map(([k, r]) =>
        `<button type="button" class="${k === res ? "primary" : ""}" data-res="${k}">${esc(r.label)}</button>`).join("")}</div>` : ""}
      <div class="filters">${defs.map((p) => fieldHtml(p, prefill[p.name])).join("")}</div>
      <div class="form-actions"><button type="button" class="primary go">Search</button><span class="errors"></span></div>`;
    wrap.querySelectorAll("[data-res]").forEach((b) => (b.onclick = () => { prefill = {}; draw(b.dataset.res); }));
    wrap.querySelector(".go").onclick = () => {
      const params = Object.fromEntries(Object.entries(readFields(wrap, defs)).filter(([, v]) => v !== undefined));
      if (params.radius_km && prefill.lat != null) Object.assign(params, { lat: prefill.lat, lng: prefill.lng }); // hidden geo params
      onSubmit(params, res);
    };
  };
  draw(resource);
  return wrap;
}

/* Classic UI: used for fallback (low confidence / unmappable / LLM down) and the Filters button. */
function renderClassic(container, resource, prefill, keep = false) {
  const out = container || $("#output");
  if (!keep) { out.innerHTML = ""; setStatus(""); }
  const title = document.createElement("h3");
  title.textContent = "Filters";
  out.appendChild(title);
  out.appendChild(filterForm(resource, prefill, (params, res) => {
    const r = CONTRACT.resources[res];
    const s = { resource: res, resource_label: r.label, endpoint: r.path, params, chips: chipsFromParams(res, params), interpretation: "Manual filters", confidence: 1 };
    SEARCHES = [s];
    out.innerHTML = "";
    const card = renderSearchCard({ ...s, issues: [], assumptions: [], unmapped_terms: [] }, 0);
    out.appendChild(card);
    applyParams(0, params, null);
  }, true));
}

/* ------------------------------------------------------------------ meta */
function renderMeta(m) {
  const d = document.createElement("div");
  d.className = "card meta";
  const cache = { miss: "LLM call", exact: "cache: exact hit", pattern: "cache: pattern hit", resolved: "resolved without LLM", none: "—" }[m.cache] || m.cache;
  d.innerHTML = `${esc(cache)} · ${m.latency_ms} ms · $${Number(m.cost_usd).toFixed(5)}
    ${m.over_budget ? '<span class="badge warn">over budget</span>' : '<span class="badge ok">within budget</span>'}
    ${m.saved_cost_usd ? `<span class="badge info">saved $${Number(m.saved_cost_usd).toFixed(5)}</span>` : ""}`;
  return d;
}


boot();
