/* ResiRoute operator dashboard. Plain JavaScript, no build step. */
"use strict";

// Line colours keep >= 3:1 contrast against the map backgrounds (#e9edf0, #dfe6ea); likely
// closed is also dashed so that it does not rely on colour alone.
const STATUS_COLOR = { closed: "#c8102e", likely_closed: "#a36f00", no_known_obstruction: "#5f7d68" };
const TEAM_COLOR = "#6b4fa0";
// One list of the eight classes (resiroute.core.vehicles.VEHICLE_CLASSES) for the selector and
// the depth ladder; both deaths on the night of 14 October were pedestrians.
const VEHICLES = ["car", "large_car", "large_suv", "ambulance_2x4", "ambulance_4x4", "fire_high_water", "bus", "pedestrian"];
const MAP_VEHICLES = VEHICLES;
const LADDER_VEHICLES = VEHICLES;
const DEMO_LAYERS = ["links", "links-likely", "links-selected", "links-approved", "links-approved-bar", "facilities", "teams"];
const LINK_LAYERS = ["links", "links-likely"];
const IST_LAYERS = ["ist-links", "ist-gauges", "ist-points"];

// Facility types: colour and icon shape. Hospitals, dialysis and care homes matter most at
// night, so lists of cut-off facilities put them first (FACILITY_ORDER).
const FACILITY_STYLE = {
  hospital: { color: "#c8102e", shape: "cross" },
  dialysis: { color: "#1f6fa8", shape: "drop" },
  care_home: { color: "#6b4fa0", shape: "house" },
  disability_home: { color: "#0f6e6e", shape: "diamond" },
  maternity: { color: "#b0306a", shape: "heart" },
  assembly_area: { color: "#2d6a3e", shape: "square" },
  school: { color: "#8a6100", shape: "triangle" },
};
const FACILITY_ORDER = ["hospital", "dialysis", "care_home", "disability_home", "maternity", "assembly_area", "school"];
// Who decides what (shown on the queue groups). The approving role of each item comes from the
// backend (`approvers`, resiroute.decision.roles); a role that is not competent cannot approve.
const GROUP_ORDER = ["ambulance", "public_alert", "fire", "civil_closure", "emergency_corridor", "reopen_candidate"];
const GROUP_AUTHORITY = {
  ambulance: "authority.ambulance", fire: "authority.fire", public_alert: "authority.alert",
  civil_closure: "authority.road", emergency_corridor: "authority.road", reopen_candidate: "authority.road",
};
// Fallback for older snapshots without meta.roles.
const ROLES_FALLBACK = ["skkm", "itfaiye", "emniyet", "ibb_ulasim", "kgm", "valilik", "akom"];
const roleKeys = () => {
  const roles = (state.meta && state.meta.roles) || [];
  return roles.length ? roles.map((r) => r.key) : ROLES_FALLBACK;
};

const state = {
  backend: "api", meta: null, runId: null, brief: null, vehicle: "ambulance_2x4",
  linksByVehicle: {}, selectedLink: null, kindFilter: "all", map: null, mapReady: null,
  live: null, view: "demo", capTicks: new Set(), capTouched: false, capOperator: "", istanbul: null,
  recs: [], showEngineAudit: false,
};

const I = window.ResiI18n;
const t = (key, vars) => I.t(key, vars);
const $ = (id) => document.getElementById(id);
const pct = (x) => I.pct(x);
const num = (x, d = 2) => I.num(x, d);
// Coverage gains are differences of shares: percentage points, not per cent.
const pts = (x) => t("unit.points", { v: num(100 * x, 1) });
// A change in points with its sign: "+9,1 puan", "−12,5 puan" (num prints U+2212).
const signedPts = (x) => (x > 0 ? "+" : "") + pts(x);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const opt = (prefix, key, fallback) => (I.has(`${prefix}.${key}`) ? t(`${prefix}.${key}`) : (fallback ?? key ?? "—"));
// Turkish and European usage is 4x2 (wheels x driven wheels); older snapshots still say 2x4.
const vehicleLabel = (v) => (I.lang === "tr" ? v.label_tr : v.label_en || v.label_tr).replace("2x4", "4x2");

// Synthetic demo names are Turkish ("Okul S3 (sentetik)"); English view translates the generic
// parts so that the EN interface does not mix languages. Real names are never changed.
const NAME_EN = [
  [/\(sentetik\)/g, "(synthetic)"], [/^Hastane /, "Hospital "], [/^Diyaliz Merkezi /, "Dialysis centre "],
  [/^Bak\u0131m Evi /, "Care home "], [/^Engelli Bak\u0131m Evi /, "Disability group home "], [/^Do\u011Fumevi /, "Maternity unit "], [/^Okul /, "School "],
  [/^Toplanma Alan\u0131 /, "Assembly area "], [/^112 \u0130stasyonu /, "112 station "], [/^\u0130tfaiye /, "Fire station "],
  [/^AFAD Lojistik Noktas\u0131/, "AFAD logistics point"], [/Demo Sokak /g, "Demo Street "],
  [/Demo Ba\u011Flant\u0131 Yolu /g, "Demo Link Road "], [/Demo Arter /g, "Demo Arterial "],
  [/ kav\u015Fa\u011F\u0131/g, " junction"], [/ yak\u0131n\u0131/g, ""], [/isimsiz yol/g, "unnamed road"],
];
function localName(name) {
  let s = String(name ?? "");
  if (I.lang !== "tr") for (const [re, to] of NAME_EN) s = s.replace(re, to);
  return s;
}
// Times are shown in Turkish local time (UTC+03:00 all year).
function trt(iso, withDate = false) {
  if (!iso) return "—";
  const d = new Date(new Date(iso).getTime() + 3 * 3600 * 1000);
  const p = (n) => String(n).padStart(2, "0");
  const time = `${p(d.getUTCHours())}:${p(d.getUTCMinutes())}`;
  return withDate ? `${p(d.getUTCDate())}.${p(d.getUTCMonth() + 1)}.${d.getUTCFullYear()} ${time}` : time;
}
const trtHour = (iso) => new Date(new Date(iso).getTime() + 3 * 3600 * 1000).getUTCHours();
const vehicleByKey = (key) => (state.meta ? state.meta.vehicles.find((x) => x.key === key) : null);

async function api(path, options = {}) {
  if (state.backend === "static") return window.ResiStatic.request(path, options);
  const res = await fetch(path, { headers: { "Content-Type": "application/json" }, ...options });
  if (!res.ok) {
    let detail = res.statusText;
    try { detail = (await res.json()).detail ?? detail; } catch (_) { /* not JSON */ }
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  const type = res.headers.get("content-type") || "";
  return type.includes("json") ? res.json() : res.text();
}

// Toasts stack in one live region (newest at the bottom, at most four) and never overlap.
function toast(msg, isError = false) {
  const box = $("toasts");
  const el = document.createElement("div");
  el.className = `toast${isError ? " err" : ""}`;
  el.setAttribute("role", isError ? "alert" : "status");
  el.textContent = msg;
  el.title = t("toast.dismiss");
  el.addEventListener("click", () => el.remove());
  box.appendChild(el);
  while (box.children.length > 4) box.firstElementChild.remove();
  setTimeout(() => el.remove(), isError ? 6000 : 4000);
}

/* Facility icons drawn on a canvas: no glyph or sprite server, so they also work offline. */
function facilityIcon(kind, covered) {
  const st = FACILITY_STYLE[kind] || { color: "#14324a", shape: "square" };
  const size = 26, c = document.createElement("canvas");
  c.width = c.height = size;
  const g = c.getContext("2d");
  g.lineWidth = 2;
  if (!covered) { g.beginPath(); g.arc(13, 13, 12, 0, 2 * Math.PI); g.fillStyle = "#fff"; g.fill(); g.strokeStyle = "#c8102e"; g.lineWidth = 2.5; g.stroke(); }
  g.fillStyle = st.color; g.strokeStyle = "#fff"; g.lineWidth = 1.5;
  g.beginPath();
  if (st.shape === "cross") { g.rect(9.5, 5, 7, 16); g.rect(5, 9.5, 16, 7); }
  else if (st.shape === "drop") { g.moveTo(13, 4); g.bezierCurveTo(20, 12, 20, 21, 13, 21); g.bezierCurveTo(6, 21, 6, 12, 13, 4); }
  else if (st.shape === "house") { g.moveTo(13, 4); g.lineTo(21, 11); g.lineTo(21, 21); g.lineTo(5, 21); g.lineTo(5, 11); g.closePath(); }
  else if (st.shape === "heart") { g.arc(13, 13, 7.5, 0, 2 * Math.PI); }
  else if (st.shape === "diamond") { g.moveTo(13, 3.5); g.lineTo(22.5, 13); g.lineTo(13, 22.5); g.lineTo(3.5, 13); g.closePath(); }
  else if (st.shape === "triangle") { g.moveTo(13, 5); g.lineTo(21, 20); g.lineTo(5, 20); g.closePath(); }
  else { g.rect(6, 6, 14, 14); }
  g.fill("nonzero"); g.stroke();
  return { width: size, height: size, data: g.getImageData(0, 0, size, size).data };
}
const facilityIconUrl = (kind) => {
  const img = facilityIcon(kind, true), c = document.createElement("canvas");
  c.width = img.width; c.height = img.height;
  c.getContext("2d").putImageData(new ImageData(new Uint8ClampedArray(img.data), img.width, img.height), 0, 0);
  return c.toDataURL();
};

/* ---------------------------------------------------------------- map */
// The synthetic lattice is drawn on a plain background: over a real basemap its straight
// streets would cross the Bosphorus and read as a (wrong) map of Istanbul. Basemap tiles are
// shown only in the measured Istanbul view, which runs on a real network.
const BG_SYNTHETIC = "#e9edf0";
const BG_BASEMAP = "#dfe6ea";

function initMap() {
  state.map = new maplibregl.Map({
    container: "map",
    style: {
      version: 8,
      sources: {
        basemap: {
          type: "raster", tileSize: 256,
          // OpenStreetMap standard tiles (open data, ODbL; tile usage policy: low traffic, with
          // attribution). Only the measured Istanbul view shows them.
          tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
          maxzoom: 19,
        },
      },
      layers: [
        { id: "bg", type: "background", paint: { "background-color": BG_SYNTHETIC } },
        { id: "basemap", type: "raster", source: "basemap", layout: { visibility: "none" }, paint: { "raster-opacity": 0.75 } },
      ],
    },
    center: [29.11, 41.07], zoom: 11.6, attributionControl: false,
  });
  state.map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
  state.map.addControl(new maplibregl.ScaleControl({ unit: "metric" }), "bottom-left");
  applyAttribution();
  state.mapReady = new Promise((resolve) => state.map.on("load", resolve));
  // Offline: basemap tiles fail. The map keeps working on a plain background, and says so.
  state.map.on("error", (e) => {
    if (e && e.sourceId === "basemap") $("basemap-off").hidden = state.view !== "istanbul";
  });
  state.mapReady.then(() => {
    const m = state.map;
    m.addSource("links", { type: "geojson", data: empty() });
    m.addLayer({
      id: "links", type: "line", source: "links", filter: ["!=", ["get", "status"], "likely_closed"],
      paint: {
        "line-color": ["match", ["get", "status"], "closed", STATUS_COLOR.closed, STATUS_COLOR.no_known_obstruction],
        "line-width": ["match", ["get", "status"], "no_known_obstruction", ["match", ["get", "road_class"], "arterial", 3.5, "collector", 2.5, 1.6], 5],
      },
    });
    m.addLayer({
      id: "links-likely", type: "line", source: "links", filter: ["==", ["get", "status"], "likely_closed"],
      paint: { "line-color": STATUS_COLOR.likely_closed, "line-width": 5, "line-dasharray": [1.6, 0.8] },
    });
    m.addLayer({ id: "links-selected", type: "line", source: "links", filter: ["==", ["get", "link_id"], ""], paint: { "line-color": "#14324a", "line-width": 9, "line-opacity": 0.35 } });
    // Approved closures carry a barrier pattern (black and white), so approval shows on the map.
    m.addSource("approved", { type: "geojson", data: empty() });
    m.addLayer({ id: "links-approved", type: "line", source: "approved", paint: { "line-color": "#111", "line-width": 7 } });
    m.addLayer({ id: "links-approved-bar", type: "line", source: "approved", paint: { "line-color": "#fff", "line-width": 4, "line-dasharray": [1, 1] } });
    for (const kind of Object.keys(FACILITY_STYLE)) {
      m.addImage(`fac-${kind}`, facilityIcon(kind, true), { pixelRatio: 1.3 });
      m.addImage(`fac-${kind}-off`, facilityIcon(kind, false), { pixelRatio: 1.3 });
    }
    m.addSource("facilities", { type: "geojson", data: empty() });
    m.addLayer({
      id: "facilities", type: "symbol", source: "facilities",
      filter: ["!=", ["get", "kind"], "population"],
      layout: {
        "icon-image": ["concat", "fac-", ["get", "kind"], ["case", ["==", ["get", "covered"], true], "", "-off"]],
        "icon-allow-overlap": true, "icon-ignore-placement": true,
        "symbol-sort-key": ["match", ["get", "kind"], "hospital", 0, "dialysis", 1, "care_home", 2, 5],
      },
    });
    m.addSource("teams", { type: "geojson", data: empty() });
    m.addLayer({
      id: "teams", type: "circle", source: "teams", filter: ["==", ["get", "kind"], "team"],
      paint: {
        "circle-radius": 6, "circle-color": TEAM_COLOR,
        "circle-stroke-color": ["case", ["==", ["get", "moved"], true], "#e0a100", "#ffffff"],
        "circle-stroke-width": ["case", ["==", ["get", "moved"], true], 4, 2],
      },
    });
    // A click on a facility or team marker must not also select the road underneath.
    for (const id of LINK_LAYERS) {
      m.on("click", id, (e) => {
        if (m.queryRenderedFeatures(e.point, { layers: ["facilities", "teams"] }).length) return;
        selectLink(e.features[0].properties.link_id);
      });
    }
    const facPopup = (p, lngLat) => {
      const unreachable = p.travel_time_min === "null" || p.travel_time_min == null;
      return new maplibregl.Popup({ closeButton: false }).setLngLat(lngLat).setHTML(
        `<strong>${esc(localName(p.name))}</strong><br>${esc(opt("facility", p.kind))} · ${esc(p.district || "")}<br>` +
        esc(t("popup.ambulance_time", { time: unreachable ? t("common.unreachable") : t("unit.min_value", { v: num(p.travel_time_min, 1) }) })));
    };
    m.on("click", "facilities", (e) => facPopup(e.features[0].properties, e.lngLat).addTo(m));
    let hover = null;
    m.on("mousemove", "facilities", (e) => { if (hover) hover.remove(); hover = facPopup(e.features[0].properties, e.lngLat).addTo(m); });
    m.on("mouseleave", "facilities", () => { if (hover) hover.remove(); hover = null; });
    m.on("click", "teams", (e) => {
      const p = e.features[0].properties;
      const v = vehicleByKey(p.vehicle_class);
      new maplibregl.Popup().setLngLat(e.lngLat).setHTML(
        `<strong>${esc(p.team_id)}</strong><br>${esc(v ? vehicleLabel(v) : p.vehicle_class)}${p.moved === true || p.moved === "true" ? `<br>${esc(t("popup.moved"))}` : ""}`).addTo(m);
    });
    for (const id of [...LINK_LAYERS, "facilities", "teams"]) {
      m.on("mouseenter", id, () => { m.getCanvas().style.cursor = "pointer"; });
      m.on("mouseleave", id, () => { m.getCanvas().style.cursor = ""; });
    }
  });
}
const empty = () => ({ type: "FeatureCollection", features: [] });

/* Attribution for what the current view shows, rebuilt on every view or language change.
 * The Copernicus DEM's credit line is prescribed wording and stays in English. */
const COPERNICUS_DEM_CREDIT = "© DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 " +
  "provided under COPERNICUS by the European Union and ESA; all rights reserved";
function attributionFor(view) {
  const synthetic = esc(t("map.attribution.synthetic"));
  if (view !== "istanbul") return [synthetic];
  const real = state.istanbul && state.istanbul.layers && state.istanbul.layers.network !== "synthetic";
  const osmLink = `<a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">${esc(t("map.attribution.osm"))}</a>`;
  const osm = `${esc(t("map.attribution.network"))} ${osmLink} (ODbL) · ${esc(t("map.attribution.dem"))} ${COPERNICUS_DEM_CREDIT}`;
  return [real ? osm : synthetic, `${esc(t("map.attribution.basemap"))} ${osmLink}`];
}
function applyAttribution() {
  const m = state.map;
  if (!m) return;
  if (state.attribution) m.removeControl(state.attribution);
  state.attribution = new maplibregl.AttributionControl({ compact: true, customAttribution: attributionFor(state.view) });
  m.addControl(state.attribution, "bottom-right");
}

async function setSource(id, data) {
  await state.mapReady;
  if (state.map) state.map.getSource(id).setData(data);
}

/* ------------------------------------------------------------ controls */
// Still-water limit, plus the depth x velocity limit where it is the binding one in flow
// (pedestrian: d·v 0.22 m²/s; ARR).
const limitText = (v) => `${num(v.still_depth_m)} m` + (v.key === "pedestrian" && v.flow_dv_m2s ? ` · d·v ${num(v.flow_dv_m2s)} m²/s` : "");
function renderVehicles() {
  const box = $("vehicles");
  box.innerHTML = "";
  for (const key of MAP_VEHICLES.filter((k) => vehicleByKey(k))) {
    const v = vehicleByKey(key);
    const b = document.createElement("button");
    b.type = "button";
    b.setAttribute("role", "radio");
    b.setAttribute("aria-checked", String(key === state.vehicle));
    b.innerHTML = `<span>${esc(vehicleLabel(v))}</span><span>${esc(limitText(v))}</span>`;
    b.addEventListener("click", () => { state.vehicle = key; renderVehicles(); loadLinks(); });
    box.appendChild(b);
  }
}

const scenarioDesc = (s) => t("scenario.label", {
  t: s.return_period_years, d: s.duration_min, mm: num(s.design_depth_mm, 0),
  pattern: opt("pattern", s.pattern, s.pattern_description),
  drainage: opt("drainage.long", s.drainage), soil: opt("soil.long", s.soil),
});

// Human description of a scenario id such as T050-D180-north_convective-working-wet.
const SCENARIO_ID = /^T(\d+)-D(\d+)-([a-z_]+)-(working|pump_failure)-(wet|dry)$/;
function scenarioName(id) {
  const s = (state.scenarios || []).find((x) => x.id === id);
  if (s) return scenarioDesc(s);
  const m = SCENARIO_ID.exec(id || "");
  if (!m) return id || "—";
  return t("scenario.label_short", {
    t: Number(m[1]), d: Number(m[2]), pattern: opt("pattern", m[3]),
    drainage: opt("drainage.long", m[4]), soil: opt("soil.long", m[5]),
  });
}
const vehicleName = (key) => { const v = vehicleByKey(key); return v ? vehicleLabel(v) : key; };

function renderScenarioSelect(selectedId) {
  const sel = $("scenario");
  sel.innerHTML = "";
  const groups = {};
  for (const s of state.scenarios) (groups[s.pattern] ||= []).push(s);
  for (const [pattern, items] of Object.entries(groups)) {
    const og = document.createElement("optgroup");
    og.label = opt("pattern", pattern, items[0].pattern_description);
    for (const s of items) {
      const o = document.createElement("option");
      o.value = s.id;
      // The pattern is part of the label: two 50-year options differ only by it.
      o.textContent = t("scenario.option", {
        t: s.return_period_years, d: s.duration_min, mm: num(s.design_depth_mm, 0),
        pattern: opt("pattern.short", s.pattern, s.pattern),
        drainage: opt("drainage", s.drainage), soil: opt("soil", s.soil),
      });
      og.appendChild(o);
    }
    sel.appendChild(og);
  }
  sel.value = selectedId;
  describeScenario();
}
function describeScenario() {
  const s = state.scenarios.find((x) => x.id === $("scenario").value);
  $("scenario-desc").textContent = s ? scenarioDesc(s) : "";
  syncHazards();
}

// Static demo: hazards without a pre-computed run for this scenario are unticked and disabled.
function syncHazards(ranWith) {
  const avail = state.backend === "static" ? window.ResiStatic.hazardsFor($("scenario").value) : null;
  for (const box of document.querySelectorAll(".hazards input")) {
    if (box.value === "flood") continue;
    const ok = !avail || avail.includes(box.value);
    box.disabled = !ok;
    box.closest("label").title = ok ? "" : t("controls.hazard_unavailable");
    if (!ok) box.checked = false;
    if (ranWith) box.checked = ranWith.includes(box.value);
  }
}

// Plain language for the operator: the phase, what was observed and what is planned for.
function renderMode() {
  const live = state.live;
  if (!live) return;
  const period = (id) => { const m = SCENARIO_ID.exec(id || ""); return m ? Number(m[1]) : "—"; };
  const obs = Object.entries(live.observed_mm || {}).sort((a, b) => b[1] - a[1])[0];
  // The scenario actually shown: the live selection, or the operator's own choice after "Run".
  const shown = (state.brief && state.brief.scenario_id) || live.selected;
  const manual = shown !== live.selected;
  const depths = (id) => ((state.scenarios || []).find((x) => x.id === id) || {}).district_depths_mm || {};
  const shownDepths = depths(shown);
  // Per district: what was observed against the matched scenario and the one planned for, so
  // that a high district value is read against the same district's scenario depth.
  const rows = (live.districts || []).map((r) => `<tr><td>${esc(r.district)}</td><td class="n">${num(r.observed_mm, 0)}</td>` +
    `<td class="n">${num(r.matched_mm, 0)}</td><td class="n">${shownDepths[r.district] != null ? num(shownDepths[r.district], 0) : manual ? "—" : num(r.selected_mm, 0)}</td></tr>`).join("");
  const table = rows ? `<dd class="wide"><table class="mode-table"><tr><th>${esc(t("mode.col_district"))}</th><th>${esc(t("mode.col_observed"))}</th>` +
    `<th>${esc(t("mode.col_matched", { t: period(live.matched) }))}</th><th>${esc(t(manual ? "mode.col_operator" : "mode.col_planned", { t: period(shown) }))}</th></tr>${rows}</table></dd>` : "";
  const planning = manual
    ? t("mode.planning_operator", { t: period(shown), live: period(live.selected) })
    : t(live.stepped_up ? "mode.planning_up" : "mode.planning_same", { t: period(live.selected) });
  $("mode").innerHTML = `<dt>${esc(t("mode.phase"))}</dt><dd>${esc(live.mode === "apply" ? t("mode.phase_apply") : live.mode)}</dd>` +
    (obs ? `<dt>${esc(t("mode.observed"))}</dt><dd>${esc(t("mode.observed_text", { min: live.duration_min || 180, mm: num(obs[1], 0), district: obs[0] }))}</dd>` : "") +
    (live.rmse_mm != null ? `<dt>${esc(t("mode.match"))}</dt><dd>${esc(t("mode.match_text", { rmse: num(live.rmse_mm, 1), t: period(live.matched) }))}</dd>` : "") +
    table +
    (live.capped ? `<dd class="wide warn">${esc(t("mode.capped"))}</dd>` : "") +
    `<dt>${esc(t("mode.planning"))}</dt><dd title="${esc(scenarioName(shown))}">${esc(planning)}</dd>`;
}

// Order in which provenance labels are listed on the chip.
const PROVENANCE_ORDER = ["measured", "reported", "simulated", "estimate", "synthetic"];

function renderStatus() {
  const chip = $("provenance");
  if (state.view === "istanbul" && state.istanbul) {
    // The measured case mixes sources; the chip lists every label its layers carry.
    const ist = state.istanbul;
    const labels = new Set(Object.values(ist.layers || {}).flatMap((l) => String(l).split("/")));
    const shown = PROVENANCE_ORDER.filter((l) => labels.has(l));
    chip.textContent = t("provenance.chip", { p: shown.map((l) => opt("provenance.short", l)).join(" · ") });
    chip.dataset.provenance = "mixed";
    $("status-strip").textContent = `${t("ist.title")} · ${t("ist.strip", { points: ist.summary.observed_points, gauges: ist.gauges.length })}`;
    return;
  }
  const b = state.brief;
  if (!b) return;
  $("status-strip").textContent = scenarioDesc(b.scenario);
  chip.textContent = t("provenance.chip", { p: opt("provenance", b.provenance) });
  chip.dataset.provenance = b.provenance;
}

/* ---------------------------------------------------------------- runs */
async function runScenario() {
  const btn = $("run-btn");
  btn.disabled = true;
  btn.textContent = t("controls.running");
  try {
    const hazards = [...document.querySelectorAll(".hazards input:checked")].map((i) => i.value);
    const res = await api("/api/runs", { method: "POST", body: JSON.stringify({ scenario_id: $("scenario").value, hazards }) });
    if (res.static_note) toast(res.static_note);
    state.runId = res.run_id;
    // Tick exactly the hazards of the run that is shown (after a static fallback, fewer).
    syncHazards(String(res.run_id).split("+").slice(1));
    state.brief = res.brief;
    renderMode();
    state.linksByVehicle = {};
    state.capTicks = new Set();
    renderStatus();
    renderDecision();
    // Facilities and team positions first: move titles name the nearest facility.
    await Promise.all([loadLinks(), loadFacilities(), loadTeams()]);
    await Promise.all([loadQueue(), loadOutputs()]);
    await renderHeadline();
  } catch (err) {
    toast(t("error.run_failed", { msg: err.message }), true);
  } finally {
    btn.disabled = false;
    btn.textContent = t("controls.run");
  }
}

async function loadLinks() {
  if (!state.runId) return;
  const v = state.vehicle;
  state.linksByVehicle[v] ||= await api(`/api/runs/${encodeURIComponent(state.runId)}/links?vehicle=${v}`);
  await setSource("links", state.linksByVehicle[v]);
  addDistrictLabels(state.linksByVehicle[v]);
  updateApprovedLayer();
  renderClosedList();
  if (state.selectedLink) selectLink(state.selectedLink);
}

/* Keyboard route to the depth ladder: the closed / likely-closed links of the vehicle on the map. */
function renderClosedList() {
  let box = $("closed-links");
  if (!box) {
    box = document.createElement("details");
    box.id = "closed-links";
    box.className = "closed-links";
    $("headline").after(box);
    box.addEventListener("click", (e) => {
      const b = e.target.closest("button[data-link]");
      if (!b) return;
      selectLink(b.dataset.link).catch((err) => toast(err.message, true));
      const f = state.linksByVehicle[state.vehicle].features.find((x) => x.properties.link_id === b.dataset.link);
      if (f && state.map) {
        const c = f.geometry.coordinates[Math.floor(f.geometry.coordinates.length / 2)];
        state.map.easeTo({ center: c, duration: matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 500 });
      }
    });
  }
  const fc = state.linksByVehicle[state.vehicle];
  if (!fc) return;
  const rank = { closed: 0, likely_closed: 1 };
  const items = fc.features.map((f) => f.properties).filter((p) => p.status in rank)
    .sort((a, b) => rank[a.status] - rank[b.status] || b.p_block - a.p_block);
  const open = box.open;
  box.innerHTML = `<summary>${esc(t("closed.summary", { n: items.length, vehicle: vehicleName(state.vehicle) }))}</summary>` +
    (items.length ? `<ul class="plain">${items.map((p) => `<li><button type="button" class="linkish" data-link="${esc(p.link_id)}">` +
      `${esc(localName(p.name))}</button> <small>${esc(p.district)} · ${esc(opt("status", p.status))} · ${pct(p.p_block)}</small></li>`).join("")}</ul>`
      : `<p class="empty">${esc(t("closed.none"))}</p>`);
  box.open = open;
}
async function loadFacilities() {
  state.facilitiesGeo = await api(`/api/runs/${encodeURIComponent(state.runId)}/facilities?service=ambulance`);
  await setSource("facilities", state.facilitiesGeo);
}
async function loadTeams() {
  state.teamsGeo = await api(`/api/runs/${encodeURIComponent(state.runId)}/teams?after=true`);
  await setSource("teams", state.teamsGeo);
}

/* ------------------------------------------------------ depth ladder */
async function selectLink(linkId) {
  state.selectedLink = linkId;
  await state.mapReady;
  if (state.map) state.map.setFilter("links-selected", ["==", ["get", "link_id"], linkId]);
  // States for every ladder vehicle (fetched once per vehicle and cached).
  const byVehicle = {};
  for (const v of LADDER_VEHICLES.filter((k) => vehicleByKey(k))) {
    state.linksByVehicle[v] ||= await api(`/api/runs/${encodeURIComponent(state.runId)}/links?vehicle=${v}`);
    byVehicle[v] = state.linksByVehicle[v].features.find((f) => f.properties.link_id === linkId).properties;
  }
  const ref = byVehicle.car;
  $("ladder-title").textContent = `${localName(ref.name)} (${linkId})`;
  $("ladder-sub").textContent = t("ladder.sub", {
    district: ref.district, kind: ref.hydro_kind ? opt("hydro", ref.hydro_kind) : "—",
    p50: num(ref.depth_p50_m), p90: num(ref.depth_p90_m),
  });

  const maxDepth = 0.9;
  const y = (d) => `${Math.min(d / maxDepth, 1) * 100}%`;
  const ticks = [0, 0.2, 0.4, 0.6, 0.8].map((x) => `<span class="tick" style="bottom:${y(x)}">${num(x, 1)} m</span>`).join("");
  // Classes with the same limit share a line; their labels are stacked above it.
  const seen = {};
  const limits = LADDER_VEHICLES.filter((key) => vehicleByKey(key)).map((key) => {
    const v = vehicleByKey(key);
    const st = byVehicle[key].status;
    const over = st !== "no_known_obstruction";
    const stack = (seen[v.still_depth_m] = (seen[v.still_depth_m] ?? -1) + 1);
    return `<div class="limit ${over ? "over" : "ok"}" style="bottom:${y(v.still_depth_m)};--stack:${stack}"><span>${esc(vehicleLabel(v))}${v.key === "pedestrian" ? ` (d·v ${esc(num(v.flow_dv_m2s))})` : ""}</span><em>${esc(opt("status", st))}</em></div>`;
  }).join("");
  // Screen readers get the same verdicts as the drawn ladder, one per vehicle class.
  const verdicts = LADDER_VEHICLES.filter((key) => byVehicle[key]).map((key) => t("ladder.aria_vehicle", {
    vehicle: vehicleName(key), limit: num(vehicleByKey(key).still_depth_m), status: opt("status", byVehicle[key].status),
  })).join("; ");
  const aria = `${t("ladder.aria", { d: num(ref.depth_p50_m) })}, P90 ${num(ref.depth_p90_m)} m. ${verdicts}.`;
  const flowing = ref.velocity_p50_ms > 0;
  const drivers = [...new Set(Object.values(byVehicle).flatMap((s) => s.drivers || []))];
  // A closure without water says where it comes from: who reported what, and when.
  const report = ((state.meta && state.meta.field_reports) || []).find((r) => r.link_id === linkId);
  const reportText = report ? t("ladder.report", {
    id: report.report_id, time: trt(report.reported_at), source: opt("report.source", report.source),
    kind: opt("report.kind", report.kind), verified: report.verified ? t("ladder.verified") : "",
  }) : "";
  const dry = (ref.depth_p50_m || 0) < 0.005 && byVehicle.ambulance_2x4.status !== "no_known_obstruction";
  $("ladder-body").innerHTML =
    `<div class="gauge" role="img" aria-label="${esc(aria)}">${ticks}` +
    `<div class="water" style="height:${y(ref.depth_p50_m)}"></div>` +
    `<div class="p90" style="bottom:${y(ref.depth_p90_m)}"><span>P90</span></div>${limits}</div>` +
    `<p class="meta">${flowing ? esc(t("ladder.flowing", { v: num(ref.velocity_p50_ms) })) + " " : ""}` +
    `${esc(t("ladder.drivers", { list: drivers.map((d) => opt("driver", d)).join(", ") || t("common.none") }))}` +
    `${ref.data_current === false ? ` · ${esc(t("ladder.stale"))}` : ""}</p>` +
    (reportText ? `<p class="meta report">${dry ? `${esc(t("ladder.no_water"))} ` : ""}${esc(reportText)}</p>` : "");
}

/* ---------------------------------------------------- decision panel */
function renderDecision() {
  const b = state.brief;
  if (!b) return;
  let rows = `<tr><th>${esc(t("kpi.service"))}</th><th>${esc(t("kpi.before"))}</th><th>${esc(t("kpi.scenario"))}</th><th>${esc(t("kpi.after"))}</th></tr>`;
  for (const [svc, c] of Object.entries(b.coverage)) {
    rows += `<tr><td>${esc(opt("service", svc))}</td>` +
      `<td class="n">${pct(c.baseline.coverage)}</td><td class="n drop">${pct(c.impacted.coverage)}</td>` +
      `<td class="n gain">${pct(c.after_relocation)}</td></tr>`;
  }
  // The note explains an after-move value above the pre-event one; shown only when that happens.
  if (Object.values(b.coverage).some((c) => c.after_relocation > c.baseline.coverage)) {
    rows += `<tr><td colspan="4" class="hint">${esc(t("kpi.after_hint"))}</td></tr>`;
  }
  $("kpi").innerHTML = rows;
  // Statistics and method names stay out of the operator view (expert details).
  $("expert").innerHTML = `<summary>${esc(t("expert.title"))}</summary><p>${esc(t("expert.gini", {
    a: num(b.equity.ambulance && b.equity.ambulance.gini), f: num(b.equity.fire && b.equity.fire.gini) }))}</p>` +
    `<p>${esc(t("expert.method", thresholdVars() || { closed: "…", civ: "…", emg: "…" }))}</p><p>${esc(t("expert.runtime", { s: num(b.runtime_s, 2) }))}</p>`;

  const moves = Object.values(b.relocation).flatMap((p) => p.moves);
  $("moves").innerHTML = moves.length
    ? moves.map((m) => `<li><strong>${esc(m.team_id)}</strong> <small>${esc(vehicleName(m.vehicle_class))}</small> ${esc(m.from_district)} → ${esc(m.to_district)} <span>${esc(t("unit.min_value", { v: num(m.travel_time_min, 0) }))} · +${esc(pts(m.coverage_gain))}</span></li>`).join("")
    : `<li class="empty">${esc(t("decision.no_moves"))}</li>`;

  // Hospitals, dialysis and care homes first; schools last, with a note at night.
  const rank = (k) => { const i = FACILITY_ORDER.indexOf(k); return i < 0 ? 99 : i; };
  const cut = Object.entries(b.cut_off_facilities).flatMap(([svc, items]) => items.map((c) => ({ ...c, svc })))
    .sort((x, y) => rank(x.kind) - rank(y.kind) || x.name.localeCompare(y.name));
  const when = state.meta && state.meta.now;
  const night = when && (trtHour(when) >= 22 || trtHour(when) < 6);
  $("cutoff").innerHTML = cut.length
    ? cut.map((c) => `<li class="fac"><img alt="" src="${facilityIconUrl(c.kind)}" width="16" height="16"> ${esc(t("cutoff.item", {
      name: localName(c.name), kind: opt("facility", c.kind), district: c.district,
      before: t("unit.min_value", { v: num(c.baseline_min, 1) }),
      now: c.unreachable ? t("common.unreachable") : t("unit.min_value", { v: num(c.scenario_min, 1) }),
      service: opt("service.short", c.svc) }))}` +
      (c.kind === "school" && night ? ` <small class="note">${esc(t("cutoff.night", { time: trt(when) }))}</small>` : "") + "</li>").join("")
    : `<li class="empty">${esc(t("decision.no_cutoff"))}</li>`;
}

/* Operator headline: data time and age, what is closed for ambulances, the coverage lost and
 * what awaits approval. The research comparison (SUV vs ambulance) is the second line. */
async function renderHeadline() {
  const b = state.brief;
  if (!b || !state.meta) return;
  const amb = "ambulance_2x4";
  state.linksByVehicle[amb] ||= await api(`/api/runs/${encodeURIComponent(state.runId)}/links?vehicle=${amb}`);
  const closed = state.linksByVehicle[amb].features.map((f) => f.properties).filter((p) => p.status !== "no_known_obstruction");
  const byDistrict = {};
  for (const p of closed) byDistrict[p.district] = (byDistrict[p.district] || 0) + 1;
  const where = Object.entries(byDistrict).sort((x, y) => y[1] - x[1]).map(([d, n]) => `${d} ${n}`).join(", ");
  const event = state.meta.now;
  let data;
  if (state.backend === "static") {
    data = t("head.data_static", { event: trt(event, true), built: trt(window.ResiStatic.generatedAt(), true) });
  } else {
    const mins = Math.max(0, Math.round((Date.now() - new Date(event).getTime()) / 60000));
    const age = mins < 120 ? t("age.min", { n: mins }) : mins < 2880 ? t("age.h", { n: Math.round(mins / 60) }) : t("age.d", { n: Math.round(mins / 1440) });
    data = t("head.data_live", { event: trt(event, true), age }) + (mins > 30 ? ` <b class="stale">${esc(t("head.stale"))}</b>` : "");
    data = data.replace(/^[^<]*/, (x) => esc(x));
  }
  const c = b.coverage.ambulance;
  const pending = state.recs.filter((r) => r.status === "proposed");
  const counts = {};
  for (const r of pending) counts[r.kind] = (counts[r.kind] || 0) + 1;
  const list = Object.entries(counts).map(([k, n]) => `${opt("kind", k)} ${n}`).join(", ");
  const diff = b.differential.open_for_large_suv_closed_for_ambulance_2x4.length;
  $("headline").innerHTML =
    `<p class="h-data">${state.backend === "static" ? esc(data) : data}</p>` +
    `<p class="h-main">${esc(t("head.closed", { vehicle: vehicleName(amb), n: closed.length, where: where ? ` (${where})` : "" }))}</p>` +
    (c ? `<p>${esc(t("head.coverage", { before: pct(c.baseline.coverage), now: pct(c.impacted.coverage),
      delta: num((c.impacted.coverage - c.baseline.coverage) * 100, 1), after: pct(c.after_relocation) }))}</p>` : "") +
    `<p>${pending.length ? `${esc(t("head.pending", { n: pending.length, list }))} <a href="#queue-title">${esc(t("head.go_queue"))}</a>` : esc(t("head.pending_none"))}</p>` +
    `<p class="h-sub">${esc(t("head.suv", { n: diff, m: (b.differential.same_threshold || []).length }))}</p>`;
}

/* Operator-facing titles are built from the payload and the place names the backend adds
 * (street, junction, landmark), so they show names a crew can act on, not engine ids. */
const NEAR_M = 400;
function distM([lon1, lat1], [lon2, lat2]) {
  const k = Math.PI / 180;
  const x = (lon2 - lon1) * k * Math.cos(((lat1 + lat2) / 2) * k);
  return Math.hypot(x, (lat2 - lat1) * k) * 6371000;
}
// Older snapshots without `place`: the nearest named facility within NEAR_M, else the junction id.
function movePlace(r) {
  const p = r.payload || {};
  if (r.place) return localName(I.lang === "tr" ? r.place.text_tr : r.place.text_en);
  const team = state.teamsGeo && state.teamsGeo.features.find((f) => f.properties.team_id === p.team_id);
  const named = [...((state.facilitiesGeo && state.facilitiesGeo.features) || []), ...((state.teamsGeo && state.teamsGeo.features) || [])]
    .filter((f) => f.properties.name && f.properties.kind !== "population" && f.properties.kind !== "team");
  if (team && named.length) {
    let best = null;
    for (const f of named) {
      const d = distM(team.geometry.coordinates, f.geometry.coordinates);
      if (!best || d < best.d) best = { d, name: f.properties.name };
    }
    if (best.d <= NEAR_M) return `${p.to_district}, ${t("rec.near", { name: localName(best.name) })}`;
  }
  return `${p.to_district}, ${t("rec.junction", { id: p.to_node })}`;
}
const linkName = (r) => localName(r.place ? r.place.name : (r.payload.name || r.payload.link_id));
// Street, district and the cross streets at both ends, so that six sections of one long road
// are told apart ("Demo Link Road V6, Beykoz (between X and Y)").
const linkPlace = (r) => (r.place && r.place.text_tr
  ? localName(I.lang === "tr" ? r.place.text_tr : r.place.text_en || r.place.text_tr)
  : `${linkName(r)} (${r.payload.district || "—"})`);
// Road groups (closures, corridors, reopenings) list the sections of one road together.
const ROAD_GROUPS = new Set(["civil_closure", "emergency_corridor", "reopen_candidate"]);
const roadKey = (r) => `${linkName(r)} (${r.payload.district || "—"})`;
function roadCards(items) {
  const roads = new Map();
  for (const r of items) {
    const k = roadKey(r);
    if (!roads.has(k)) roads.set(k, []);
    roads.get(k).push(r);
  }
  return [...roads.entries()].map(([road, rs]) => (rs.length > 1
    ? `<li class="road"><div class="road-title">${esc(t("queue.road", { road, n: rs.length }))}</div><ul class="cards">${rs.map(card).join("")}</ul></li>`
    : card(rs[0]))).join("");
}
function recTitle(r) {
  const p = r.payload || {};
  const fallback = I.lang === "tr" ? r.title_tr : r.title_en || r.title_tr;
  if (r.kind === "team_move" && p.team_id) {
    const local = p.from_district === p.to_district && Number(p.travel_time_min) < 3;
    return t(local ? "rec.team_local" : "rec.team_move", { team: p.team_id, vehicle: vehicleName(p.vehicle_class), from: p.from_district || "—", place: movePlace(r) });
  }
  if (r.kind === "civil_closure" && p.link_id) {
    return t("rec.civil_closure", { place: linkPlace(r) });
  }
  if (r.kind === "emergency_corridor" && p.link_id) {
    return t("rec.emergency_corridor", { place: linkPlace(r), vehicles: (p.open_for || []).map(vehicleName).join(", ") });
  }
  if (r.kind === "public_alert" && Array.isArray(p.districts)) {
    return t("rec.public_alert", { districts: p.districts.join(", ") || "—" });
  }
  return fallback;
}
function recRationale(r) {
  const p = r.payload || {};
  if (r.kind === "team_move" && p.coverage_gain != null) {
    // Why this vehicle goes there: its route is computed on the roads open to its own class.
    return t("rationale.team_move", { vehicle: vehicleName(p.vehicle_class), min: num(p.travel_time_min, 0),
      service: opt("service.short", p.service), gain: pts(p.coverage_gain) });
  }
  if (r.kind === "civil_closure" && p.reason === "safety") {
    const report = ((state.meta && state.meta.field_reports) || []).find((x) => x.link_id === p.link_id);
    if (report && (p.drivers || []).includes("field_report") && !(p.depth_p50_m > 0.005)) {
      return t("rationale.closure_field", { status: opt("status", p.status).toLowerCase(), report: opt("report.kind", report.kind) });
    }
    return t("rationale.closure_safety", { status: opt("status", p.status), p: pct(p.p_block) });
  }
  if (r.kind === "civil_closure" && p.reason === "corridor_priority" && p.coverage_gain != null) {
    return t("rationale.closure_priority", { gain: pts(p.coverage_gain) });
  }
  if (I.has(`rationale.${r.kind}`)) return t(`rationale.${r.kind}`);
  return r.rationale;
}
const groupOf = (r) => (r.kind === "team_move" ? (r.payload.service === "fire" ? "fire" : "ambulance") : r.kind);

// Grouped by type, ambulance moves and the public alert first; one "approve group" per group.
async function loadQueue() {
  const recs = await api(`/api/recommendations?run_id=${encodeURIComponent(state.runId)}`);
  state.recs = recs;
  const list = recs.filter((r) => state.kindFilter === "all" || r.kind === state.kindFilter);
  const groups = {};
  for (const r of list) (groups[groupOf(r)] ||= []).push(r);
  const narrow = matchMedia("(max-width: 760px)").matches;
  const open = state.openGroups || {};
  $("queue").innerHTML = list.length ? GROUP_ORDER.filter((g) => groups[g]).map((g) => {
    const items = groups[g].sort((x, y) => (y.priority || 0) - (x.priority || 0));
    const pending = items.filter((r) => r.status === "proposed");
    const isOpen = g in open ? open[g] : !narrow || g === "ambulance";
    return `<li class="group" data-group="${esc(g)}"><details${isOpen ? " open" : ""}>` +
      `<summary><span class="g-title">${esc(t(`queue.group.${g}`))} <span class="count">${esc(t("queue.pending_of", { n: pending.length, total: items.length }))}</span></span>` +
      `<small>${esc(t("queue.authority", { who: t(GROUP_AUTHORITY[g]) }))}</small></summary>` +
      (pending.length > 1 && g !== "public_alert" ? `<button type="button" class="group-approve" data-group="${esc(g)}">${esc(t("queue.approve_group", { n: pending.length }))}</button>` : "") +
      `<ul class="cards">${ROAD_GROUPS.has(g) ? roadCards(items) : items.map((r) => card(r)).join("")}</ul></details></li>`;
  }).join("") : `<li class="empty">${esc(t("queue.empty"))}</li>`;
  if (state.brief) renderHeadline().catch(() => {});
  updateApprovedLayer();
}
function card(r) {
  const title = recTitle(r);
  const tid = `rt-${r.id}`;
  const decided = r.status === "approved" ? "queue.approved_by" : "queue.rejected_by";
  // A static replay has no build-time clock: the proposal is stamped at the scenario time.
  const replay = !r.created_at && state.meta && state.meta.now;
  const created = r.created_at || (replay ? state.meta.now : null);
  const hours = (state.meta && state.meta.proposal_valid_hours) || 3;
  const until = r.valid_until || (created ? new Date(new Date(created).getTime() + hours * 3600 * 1000).toISOString() : null);
  return `<li data-status="${esc(r.status)}"><div class="title" id="${esc(tid)}"><span class="rid">${esc(r.id)}</span> ${esc(title)}</div>` +
    `<div class="why">${esc(recRationale(r))}${created ? ` · <small>${esc(t(replay ? "queue.proposed_replay" : "queue.proposed_at", { time: trt(created) }))}</small>` : ""}${until ? ` · <small>${esc(t("queue.valid_until", { time: trt(until) }))}</small>` : ""}</div>` +
    (r.status === "proposed"
      ? `<div class="actions"><button type="button" class="approve" data-id="${esc(r.id)}" data-act="approve" aria-label="${esc(t("queue.approve_aria", { title, id: r.id }))}">${esc(t("queue.approve"))}</button>` +
        `<button type="button" data-id="${esc(r.id)}" data-act="reject" aria-label="${esc(t("queue.reject_aria", { title, id: r.id }))}">${esc(t("queue.reject"))}</button></div>`
      : `<div class="decided">${esc(t(decided, { name: r.decided_role ? `${r.decided_by}, ${opt("role", r.decided_role)}` : r.decided_by, time: trt(r.decided_at) }))}</div>`) + "</li>";
}

// Approved closures drawn with a barrier pattern.
function updateApprovedLayer() {
  const fc = state.linksByVehicle[state.vehicle];
  if (!fc || !state.map) return;
  const ids = new Set(state.recs.filter((r) => r.kind === "civil_closure" && r.status === "approved").map((r) => r.payload.link_id));
  setSource("approved", { type: "FeatureCollection", features: fc.features.filter((f) => ids.has(f.properties.link_id)) });
}

function operatorOk() {
  const operator = $("operator").value.trim();
  const role = $("role").value;
  if (operator.length < 2 || !role) {
    const el = operator.length < 2 ? $("operator") : $("role");
    toast(t(operator.length < 2 ? "queue.need_operator" : "queue.need_role"), true);
    el.classList.add("missing");
    el.focus();
    return null;
  }
  $("operator").classList.remove("missing");
  $("role").classList.remove("missing");
  document.querySelectorAll("#toasts .toast.err").forEach((el) => el.remove());
  return { operator, role, roleLabel: t(`role.${role}`) };
}

async function sendDecision(r, act, who) {
  // Both backends check the role key against the item's approvers and write it to the audit.
  await api(`/api/recommendations/${r.id}/${act}`, { method: "POST",
    body: JSON.stringify({ operator: who.operator, note: `panel · ${who.roleLabel}`, role: who.role }) });
}

async function decide(id, act) {
  const who = operatorOk();
  if (!who) return;
  const r = state.recs.find((x) => x.id === id);
  if (!r) return;
  if (!roleOk(r, who)) {
    toast(t("queue.role_mismatch", { who: authorityOf(r), role: who.roleLabel }), true);
    $("role").classList.add("missing");
    $("role").focus();
    return;
  }
  try {
    if (act === "approve" && r.kind === "public_alert") {
      if (!(await confirmAlert(r, who))) return;
    }
    await sendDecision(r, act, who);
    toast(t(act === "approve" ? "queue.approved_toast" : "queue.rejected_toast", { title: recTitle(r), id }));
    await Promise.all([loadQueue(), loadOutputs()]);
  } catch (err) {
    toast(err.message, true);
  }
}

async function approveGroup(g) {
  const who = operatorOk();
  if (!who) return;
  const items = state.recs.filter((r) => groupOf(r) === g && r.status === "proposed");
  if (!items.length) return;
  const refused = items.filter((r) => !roleOk(r, who));
  if (refused.length) {
    toast(t("queue.role_blocked", { who: authorityOf(refused[0]), role: who.roleLabel }), true);
    $("role").classList.add("missing");
    $("role").focus();
    return;
  }
  const ok = await confirmDialog({
    title: t("dlg.group_title", { n: items.length, group: t(`queue.group.${g}`) }),
    body: `<p>${esc(t("dlg.group_body"))}</p><ul class="plain">${items.map((r) => `<li><span class="rid">${esc(r.id)}</span> ${esc(recTitle(r))}</li>`).join("")}</ul>`,
  });
  if (!ok) return;
  try {
    for (const r of items) await sendDecision(r, "approve", who);
    toast(t("queue.group_toast", { n: items.length }));
  } catch (err) {
    toast(err.message, true);
  }
  await Promise.all([loadQueue(), loadOutputs()]);
}
// The role list keeps the operator's choice across languages and meta reloads.
function fillRoles() {
  const sel = $("role");
  const role = sel.value;
  sel.innerHTML = `<option value="">${esc(t("role.none"))}</option>` + roleKeys().map((r) => `<option value="${r}">${esc(opt("role", r, r))}</option>`).join("");
  sel.value = role;
}
// Older snapshots without `approvers`: the same rule as resiroute.decision.roles by group.
const ROLE_FOR = { ambulance: ["skkm"], fire: ["itfaiye"], public_alert: ["valilik"], civil_closure: ["emniyet", "ibb_ulasim"], emergency_corridor: ["emniyet", "ibb_ulasim"], reopen_candidate: ["emniyet", "ibb_ulasim"] };
const approversOf = (r) => (Array.isArray(r.approvers) ? r.approvers : ROLE_FOR[groupOf(r)] || []);
const roleOk = (r, who) => approversOf(r).includes(who.role);
const authorityOf = (r) => approversOf(r).map((k) => opt("role", k, k)).join(" + ") || t(GROUP_AUTHORITY[groupOf(r)]);

/* Modal confirmation (native <dialog>): resolves true only on an explicit confirm. */
function confirmDialog({ title, body, word = null }) {
  const dlg = $("confirm");
  $("confirm-title").textContent = title;
  $("confirm-body").innerHTML = body;
  const typed = $("confirm-word");
  const ok = $("confirm-ok");
  $("confirm-type").hidden = !word;
  typed.value = "";
  $("confirm-type-label").textContent = word ? t("dlg.alert_type", { word }) : "";
  ok.disabled = !!word;
  typed.oninput = () => { ok.disabled = typed.value.trim().toLocaleUpperCase(I.lang) !== word; };
  return new Promise((resolve) => {
    const done = (v) => { dlg.close(); resolve(v); };
    ok.onclick = () => done(true);
    $("confirm-cancel").onclick = () => done(false);
    dlg.oncancel = (e) => { e.preventDefault(); done(false); };
    dlg.showModal();
    (word ? typed : $("confirm-cancel")).focus();
  });
}

// Public alert: preview of every channel, the area and the recipient estimate, typed confirm.
async function confirmAlert(r, who) {
  const pre = state.backend === "static" && window.ResiStatic.previewPublic ? window.ResiStatic.previewPublic(state.runId) : null;
  const districts = pre ? pre.districts : (r.payload.districts || []);
  const roads = pre ? pre.roads.map(localName) : [];
  const people = ((state.facilitiesGeo && state.facilitiesGeo.features) || [])
    .filter((f) => f.properties.kind === "population" && districts.includes(f.properties.district))
    .reduce((s, f) => s + (Number(f.properties.population) || 0), 0);
  const body =
    (pre && !pre.approvedYet ? `<p class="warn">${esc(t("dlg.alert_pending"))}</p>` : "") +
    `<p>${esc(t("dlg.alert_area", { districts: districts.join(", ") || "—" }))}</p>` +
    // The card lists every proposed district; the alert covers those with approved closures.
    (pre && pre.approvedYet && (r.payload.districts || []).length > districts.length
      ? `<p class="hint">${esc(t("dlg.alert_area_note", { n: r.payload.districts.length, districts: districts.join(", ") || "—" }))}</p>` : "") +
    (roads.length ? `<p>${esc(t("dlg.alert_roads", { roads: roads.join(", ") }))}</p>` : "") +
    (people ? `<p>${esc(t("dlg.alert_people", { n: people.toLocaleString(I.lang === "tr" ? "tr-TR" : "en-GB") }))}</p>` : "") +
    (pre ? `<h4>${esc(t("dlg.alert_sms"))}</h4><p class="sms-preview">${esc(pre.sms)}</p>` : "") +
    `<h4>${esc(t("dlg.alert_cap"))}</h4><p>${esc(t("dlg.alert_cap_text", { districts: districts.join(", ") || "—", hours: capOpts().hours }))}</p>` +
    `<p>${esc(t("dlg.alert_waze"))}</p>` +
    `<p class="hint">${esc(t("dlg.alert_note"))}</p>`;
  return confirmDialog({ title: t("dlg.alert_title"), body, word: t("dlg.word") });
}

/* ------------------------------------------------------- outputs tab */
const capTemplateMode = () => state.backend === "static" && !!window.ResiStatic.capTemplate(state.runId);

async function loadOutputs() {
  if (!state.runId) return;
  const base = `/api/runs/${encodeURIComponent(state.runId)}/outputs`;
  const recs = await api(`/api/recommendations?run_id=${encodeURIComponent(state.runId)}`);
  const approved = (kind) => recs.some((r) => r.kind === kind && r.status === "approved");
  const href = (kind, path) => (state.backend === "static" ? window.ResiStatic.outputUrl(state.runId, kind, state.vehicle) : path);
  const templated = capTemplateMode();
  const items = [
    // A static snapshot without outputs.cap_template cannot build CAP from approved items.
    ["outputs.cap", "outputs.cap_fmt", () => href("cap", `${base}/cap.xml`), approved("public_alert"), templated,
      state.backend === "static" && !templated ? "outputs.cap_unavailable" : null, "resiroute-alert.cap.xml"],
    ["outputs.waze", "outputs.waze_fmt", () => href("waze_json", `${base}/waze.json`), approved("civil_closure"), false, null, "resiroute-closures.waze.json"],
    ["outputs.waze_xml", "outputs.waze_xml_fmt", () => href("waze_xml", `${base}/waze.xml`), approved("civil_closure"), false, null, "resiroute-closures.waze.xml"],
    ["outputs.book", state.backend === "static" ? "outputs.book_fmt_static" : "outputs.book_fmt", () => href("book", `${base}/decision-book.pdf`), true, false, null, "resiroute-karar-kitabi.pdf"],
    ["outputs.layer", "outputs.layer_fmt", () => href("links", `/api/runs/${encodeURIComponent(state.runId)}/links?vehicle=${state.vehicle}`), true, false, null, `resiroute-links-${state.vehicle}.geojson`],
  ];
  $("outputs").innerHTML = items.map(([title, fmt, link, ok, inPage, offKey, file]) => {
    const label = `<span>${esc(t(title))}<br><small>${esc(t(fmt, { vehicle: vehicleName(state.vehicle) }))}</small></span>`;
    if (offKey) return `<li><div class="off">${label}<small>${esc(t(offKey))}</small></div></li>`;
    if (!ok) return `<li><div class="off">${label}<small>${esc(t("outputs.awaiting"))}</small></div></li>`;
    if (inPage) return `<li><a href="#cap-compose" data-inpage="cap">${label}<small>${esc(t("outputs.compose"))}</small></a></li>`;
    // Blob URLs would otherwise open as an unnamed tab; `download` saves them under a real name.
    return `<li><a href="${esc(link())}" download="${esc(file)}">${label}<small>${esc(t("outputs.download"))}</small></a></li>`;
  }).join("");
  renderCapCompose(recs, templated);

  const sms = await api(`${base}/sms`);
  const parts = [];
  if (sms.public) parts.push(`<p><small>${esc(t("sms.public"))}</small>${esc(sms.public)}</p>`);
  else if (sms.public_blocked) parts.push(`<p class="empty"><small>${esc(t("sms.public"))}</small>${esc(t("sms.public_blocked"))}</p>`);
  // One SMS per approved closure (older servers send a single text).
  const closures = [].concat(sms.closures || []);
  if (closures.length) parts.push(`<p><small>${esc(t("sms.closures"))}</small></p>`);
  for (const x of closures) parts.push(`<p>${esc(x)}</p>`);
  for (const x of sms.teams || []) parts.push(`<p><small>${esc(t("sms.team"))}</small>${esc(x)}</p>`);
  $("sms").innerHTML = parts.join("") || `<p class="empty">${esc(t("sms.none"))}</p>`;
  await loadAudit();
}

// Human decisions by default (the engine's proposals bury them); date and time in TRT; the full
// hash is in the tooltip.
async function loadAudit() {
  const audit = await api("/api/audit");
  $("audit-state").textContent = audit.intact
    ? t("audit.intact", { n: audit.entries.length })
    : t("audit.broken");
  const shown = audit.entries.filter((e) => state.showEngineAudit || e.action !== "propose").slice(-20).reverse();
  $("audit").innerHTML = shown.length ? shown.map((e) => {
    const role = e.details && e.details.role ? ` (${opt("role", e.details.role, e.details.role)})` : "";
    return `<li>${esc(trt(e.timestamp, true))} TRT · ${esc(e.actor)}${esc(role)} · ${esc(opt("audit.action", e.action, e.action))} ${esc(e.subject)} ` +
      `<code title="${esc(e.entry_hash)}">${esc(e.entry_hash.slice(0, 12))}…</code></li>`;
  }).join("") : `<li class="empty">${esc(t("audit.none_human"))}</li>`;
}

/* CAP from approved items only (snapshot with outputs.cap_template). The operator ticks the
 * approved closures to announce and names the person issuing the alert; only then is the CAP
 * XML filled in, shown and offered for download. */
function renderCapCompose(recs, templated) {
  const box = $("cap-compose");
  box.hidden = !templated;
  if (!templated) return;
  const alert = recs.some((r) => r.kind === "public_alert" && r.status === "approved");
  // Only safety closures named in the public alert can be announced (outputs.cap_closed_links).
  const safe = window.ResiStatic.capClosedLinks(state.runId);
  const closures = recs.filter((r) => r.kind === "civil_closure" && r.status === "approved" &&
    (!safe || safe.includes(r.payload.link_id)));
  for (const id of [...state.capTicks]) if (!closures.some((r) => r.id === id)) state.capTicks.delete(id);
  // Pre-tick every approved closure until the operator changes the selection.
  if (!state.capTouched) for (const r of closures) state.capTicks.add(r.id);
  if (!state.capOperator) state.capOperator = $("operator").value.trim();
  const list = $("cap-items");
  if (!alert || !closures.length) {
    list.innerHTML = `<li class="empty">${esc(t(alert ? "cap.no_closures" : "cap.no_alert"))}</li>`;
  } else {
    list.innerHTML = closures.map((r) => `<li><label><input type="checkbox" value="${esc(r.id)}"${state.capTicks.has(r.id) ? " checked" : ""}> ` +
      `<span class="rid">${esc(r.id)}</span> ${esc(recTitle(r))}</label></li>`).join("");
  }
  $("cap-operator").value = state.capOperator;
  updateCapPreview(alert && closures.length > 0);
}

function updateCapPreview(possible = true) {
  const pre = $("cap-preview");
  const dl = $("cap-download");
  const msg = $("cap-status");
  const ids = [...state.capTicks];
  const name = state.capOperator.trim();
  let xml = null;
  if (!possible) msg.textContent = t("cap.status_blocked");
  else if (!ids.length) msg.textContent = t("cap.status_tick");
  else if (name.length < 2) msg.textContent = t("cap.status_name");
  else {
    try {
      xml = window.ResiStatic.renderCap(state.runId, ids, name, capOpts());
      msg.textContent = t("cap.status_ready", { n: ids.length });
    } catch (err) {
      msg.textContent = err.message;
    }
  }
  pre.hidden = !xml;
  dl.hidden = !xml;
  pre.textContent = xml || "";
  if (xml) dl.href = window.ResiStatic.blobUrl(`${state.runId}|cap-composed`, xml, "application/xml");
  else dl.removeAttribute("href");
}

const capOpts = () => ({ kind: $("cap-kind").value, hours: Number($("cap-hours").value) || 6 });
function renderIssued() {
  const list = window.ResiStatic.issuedCaps ? window.ResiStatic.issuedCaps(state.runId) : [];
  $("cap-issued").textContent = list.length ? t("cap.issued", { list: list.map((m) => `${opt("cap.kind", m.kind)} ${m.sent.slice(11, 16)}`).join(", ") }) : "";
}
function initCapCompose() {
  for (const id of ["cap-kind", "cap-hours"]) $(id).addEventListener("change", () => updateCapPreview());
  $("cap-items").addEventListener("change", (e) => {
    const box = e.target.closest("input[type=checkbox]");
    if (!box) return;
    state.capTouched = true;
    if (box.checked) state.capTicks.add(box.value); else state.capTicks.delete(box.value);
    updateCapPreview();
  });
  $("cap-operator").addEventListener("input", (e) => { state.capOperator = e.target.value; updateCapPreview(); });
  $("cap-download").removeAttribute("href");   // never navigate to "#" before a CAP exists
  $("cap-download").addEventListener("click", (e) => {
    const dl = e.currentTarget;
    if (dl.hidden || !dl.getAttribute("href")) { e.preventDefault(); return; }
    // The download is the issue: it is logged first, and refused if it cannot be logged.
    try {
      window.ResiStatic.logCap(state.runId, [...state.capTicks], state.capOperator.trim(), capOpts());
      renderIssued();
    } catch (err) {
      e.preventDefault();
      toast(err.message, true);
      updateCapPreview();
      return;
    }
    loadAudit().catch((err) => toast(err.message, true));
  });
  $("outputs").addEventListener("click", (e) => {
    if (!e.target.closest("a[data-inpage]")) return;
    e.preventDefault();
    $("cap-compose").scrollIntoView({ behavior: "smooth", block: "start" });
    const first = $("cap-items").querySelector("input") || $("cap-operator");
    first.focus({ preventScroll: true });
  });
}

/* ------------------------------------------- validation / wallet tabs */
let validationData = null;
async function loadValidation() {
  if (!validationData) {
    $("validation").innerHTML = `<tr><td class="empty">${esc(t("validation.running"))}</td></tr>`;
    validationData = await api("/api/validation");
  }
  const v = validationData;
  $("validation-label").textContent = t("common.data_label", { label: I.lang === "tr" ? v.labels.data_tr || v.labels.data : v.labels.data });
  const a = v.A_model, b = v.B_decision, c = v.C_dem_correction, d = v.D_sensitivity, e = v.E_transfer;
  $("validation").innerHTML = `
    <tr><th>${esc(t("validation.test"))}</th><th>${esc(t("validation.metric"))}</th><th>${esc(t("validation.result"))}</th></tr>
    <tr><td>${esc(t("validation.a"))}</td><td>${esc(t("validation.a_metric"))}</td><td class="n">${pct(a.recall_at_20)}</td></tr>
    <tr><td>${esc(t("validation.b"))}</td><td>${esc(t("validation.b_metric"))}</td><td class="n">${signedPts(b.protected_coverage)}</td></tr>
    <tr><td>${esc(t("validation.c"))}</td><td>${esc(t("validation.c_metric"))}</td><td class="n">${signedPts(c.contribution)}</td></tr>${c.contribution < 0 ? `<tr><td colspan="3" class="hint">${esc(t("validation.c_note"))}</td></tr>` : ""}
    <tr><td>${esc(t("validation.d"))}</td><td>${esc(t("validation.d_metric"))}</td><td class="n">${pct(d.identical_share)}</td></tr>
    <tr><td>${esc(t("validation.e"))}</td><td>${esc(t("validation.e_metric"))}</td><td class="n">${esc(t("validation.e_value", { closed: e.closed_links.car, likely: e.likely_closed_links, s: num(e.runtime_s, 2) }))}</td></tr>`;
  $("missed").innerHTML = a.missed.map((m) => `<li><strong>${esc(m.link_id)}</strong> (${esc(opt("hydro", m.kind))}): ${esc(missReason(m))}</li>`).join("") || `<li class="empty">${esc(t("validation.no_missed"))}</li>`;
}

// A missed underpass is not "not a low point": it is missing from the model's inventory.
function missReason(m) {
  if (m.kind === "underpass" && (m.reason_code === "not_low_point" || /low point|birikme|\u00E7ukur/i.test(m.reason || ""))) return t("ist.missed_underpass");
  return I.lang === "tr" ? m.reason_tr || m.reason : m.reason;
}

let walletData = null;
async function loadWallet() {
  if (!walletData) walletData = await api("/api/wallet/demo");
  const w = walletData;
  const rows = Object.entries(w.aggregate.districts).map(([d, x]) =>
    `<tr><td>${esc(d)}</td><td class="n">${x.cards}</td><td class="n">${num(x.green_points, 0)}</td><td class="n">${num(x.resilience_points, 0)}</td><td class="n">${num(x.transit_balance_try, 0)} ₺</td></tr>`).join("");
  $("wallet").innerHTML = `<tr><th>${esc(t("wallet.district"))}</th><th>${esc(t("wallet.cards"))}</th><th>${esc(t("wallet.green"))}</th><th>${esc(t("wallet.resilience"))}</th><th>${esc(t("wallet.balance"))}</th></tr>${rows}
    <tr><td colspan="5" class="hint">${esc(t("wallet.footer", { k: w.aggregate.k_anonymity, taps: w.taps }))}</td></tr>`;
}

/* ------------------------------------- measured case: Istanbul, Oct 2026 */
// Optional demo/istanbul.js (window.RESIROUTE_ISTANBUL). Without it the tab stays hidden.
// Its existence is probed at boot (HEAD request); the file is loaded on the tab's first use.
const ISTANBUL_SRC = "demo/istanbul.js";
async function probeIstanbul() {
  if (location.protocol === "file:" || !window.fetch) {
    // No HEAD request on file://: load the (small) script instead to learn whether it exists.
    const data = await loadIstanbulData();
    if (data) state.istanbul = data;
    return !!data;
  }
  try {
    const res = await fetch(ISTANBUL_SRC, { method: "HEAD", cache: "no-store" });
    return res.ok;
  } catch (_) {
    return false;
  }
}
function loadIstanbulData(src = ISTANBUL_SRC) {
  if (window.RESIROUTE_ISTANBUL) return Promise.resolve(window.RESIROUTE_ISTANBUL);
  return new Promise((resolve) => {
    const el = document.createElement("script");
    el.src = src;
    el.onload = () => resolve(window.RESIROUTE_ISTANBUL || null);
    el.onerror = () => resolve(null);
    document.head.appendChild(el);
  });
}

const IST_TIER_COLOR = ["#c8102e", "#a36f00", "#4f6b80", "#8a9aa6"];

function istTier(rank, ist) {
  const k0 = ist.summary.primary_k || 20;
  const kmax = Math.max(k0, ...(ist.summary.k || []));
  if (rank == null) return 3;
  if (rank <= k0) return 0;
  if (rank <= kmax) return 1;
  return 2;
}

function istFeatures(ist) {
  const links = ist.links.rows.map(([id, rank, p, kind, name, flat]) => {
    const coords = [];
    for (let i = 0; i < flat.length; i += 2) coords.push([flat[i], flat[i + 1]]);
    return { type: "Feature", geometry: { type: "LineString", coordinates: coords },
      properties: { id, rank, p, kind, name, tier: istTier(rank, ist) } };
  }).sort((a, b) => b.properties.tier - a.properties.tier);   // top ranks drawn last
  const points = ist.points.map((p) => ({ type: "Feature", geometry: { type: "Point", coordinates: [p.lon, p.lat] },
    properties: { id: p.id, status: p.status } }));
  const gauges = ist.gauges.map((g) => ({ type: "Feature", geometry: { type: "Point", coordinates: [g.lon, g.lat] },
    properties: { id: g.id, total: g.total_mm } }));
  return { links, points, gauges };
}

async function ensureIstanbulLayers() {
  await state.mapReady;
  const m = state.map;
  if (!m || m.getSource("ist-links")) return;
  const ist = state.istanbul;
  const f = istFeatures(ist);
  m.addSource("ist-links", { type: "geojson", data: { type: "FeatureCollection", features: f.links } });
  m.addLayer({
    id: "ist-links", type: "line", source: "ist-links", layout: { visibility: "none" },
    paint: {
      "line-color": ["match", ["get", "tier"], 0, IST_TIER_COLOR[0], 1, IST_TIER_COLOR[1], 2, IST_TIER_COLOR[2], IST_TIER_COLOR[3]],
      "line-width": ["match", ["get", "tier"], 0, 5, 1, 3.5, 2, 2, 1.2],
    },
  });
  m.addSource("ist-gauges", { type: "geojson", data: { type: "FeatureCollection", features: f.gauges } });
  m.addLayer({
    id: "ist-gauges", type: "circle", source: "ist-gauges", layout: { visibility: "none" },
    paint: {
      "circle-radius": ["interpolate", ["linear"], ["sqrt", ["max", ["get", "total"], 0]], 0, 5, 20, 16],
      "circle-color": "#1f6fa8", "circle-opacity": 0.35, "circle-stroke-color": "#1f6fa8", "circle-stroke-width": 2,
    },
  });
  m.addSource("ist-points", { type: "geojson", data: { type: "FeatureCollection", features: f.points } });
  m.addLayer({
    id: "ist-points", type: "circle", source: "ist-points", layout: { visibility: "none" },
    paint: {
      "circle-radius": 7,
      "circle-color": ["match", ["get", "status"], "hit", "#14324a", "miss", "#ffffff", "#c9d3db"],
      "circle-stroke-color": ["match", ["get", "status"], "hit", "#ffffff", "miss", "#c8102e", "#3d5568"],
      "circle-stroke-width": ["match", ["get", "status"], "miss", 3, 2],
    },
  });
  m.on("click", "ist-links", (e) => {
    const p = e.features[0].properties;
    istPopup(e.lngLat, `<strong>${esc(p.name || p.id)}</strong> (${esc(p.id)})<br>` +
      esc(t("ist.popup.link", {
        rank: p.rank == null || p.rank === "null" ? "—" : p.rank,
        p: p.p == null || p.p === "null" ? "—" : num(p.p, 2),
        kind: p.kind && p.kind !== "null" ? opt("hydro", p.kind) : "—",
      })));
  });
  m.on("click", "ist-points", (e) => showIstPoint(e.features[0].properties.id, e.lngLat));
  m.on("click", "ist-gauges", (e) => showIstGauge(e.features[0].properties.id, e.lngLat));
  for (const id of IST_LAYERS) {
    m.on("mouseenter", id, () => { m.getCanvas().style.cursor = "pointer"; });
    m.on("mouseleave", id, () => { m.getCanvas().style.cursor = ""; });
  }
}

let istPopupRef = null;
function istPopup(lngLat, html) {
  if (!state.map) return;
  if (istPopupRef) istPopupRef.remove();
  istPopupRef = new maplibregl.Popup().setLngLat(lngLat).setHTML(html).addTo(state.map);
}
function pointText(p) {
  const status = t(`ist.status.${p.status}`);
  const rank = p.first_rank != null ? ` · ${t("ist.first_rank", { r: I.int(p.first_rank) })}` : "";
  const reason = p.status === "miss" ? ` · ${missReason(p)}` : "";
  return `${status}${rank}${reason}`;
}
function showIstPoint(id, lngLat) {
  const p = state.istanbul.points.find((x) => x.id === id);
  if (!p) return;
  istPopup(lngLat || [p.lon, p.lat], `<strong>${esc(p.id)} · ${esc(p.name)}</strong><br>${esc(opt("hydro", p.kind))} · ${esc(pointText(p))}<br>` +
    `<small>${esc(p.publisher)} · ${esc(p.reported_at)}</small><br>` +
    `<a href="${esc(p.source_url)}" target="_blank" rel="noopener">${esc(t("ist.source"))}</a>` +
    (p.archive_url ? ` · <a href="${esc(p.archive_url)}" target="_blank" rel="noopener">${esc(t("ist.archive"))}</a>` : ""));
}
function showIstGauge(id, lngLat) {
  const g = state.istanbul.gauges.find((x) => x.id === id);
  if (!g) return;
  istPopup(lngLat || [g.lon, g.lat], `<strong>${esc(g.name)}</strong> (${esc(g.id)})<br>${esc(g.district)}<br>` +
    esc(t("ist.gauge.popup", { total: num(g.total_mm, 1), h: state.istanbul.summary.peak_hours, peak: num(g.peak_mm, 1) })));
}

function setView(view) {
  if (state.view === view) return;
  state.view = view;
  document.body.dataset.view = view;
  applyAttribution();
  renderStatus();
  const m = state.map;
  if (!m || !m.getLayer("links")) return;
  const ist = view === "istanbul";
  m.setLayoutProperty("basemap", "visibility", ist ? "visible" : "none");
  m.setPaintProperty("bg", "background-color", ist ? BG_BASEMAP : BG_SYNTHETIC);
  for (const id of DEMO_LAYERS) m.setLayoutProperty(id, "visibility", ist ? "none" : "visible");
  for (const id of IST_LAYERS) if (m.getLayer(id)) m.setLayoutProperty(id, "visibility", ist ? "visible" : "none");
  if (istPopupRef && !ist) istPopupRef.remove();
  if (!ist) $("basemap-off").hidden = true;
  for (const mk of state.districtMarkers || []) mk.getElement().hidden = ist;
  const b = ist ? state.istanbul.bounds : state.meta && state.meta.bounds;
  if (b) m.fitBounds([[b[0], b[1]], [b[2], b[3]]], { padding: 40, duration: 0 });
}

// The TR data label from the snapshot still carries English enum values (road network "measured")
// and decimal points; both are localised here for display. The frozen label calls the road
// network "measured": only its topology and geometry are (ERRATA E3), which is added here.
function dataLabel(label) {
  // Before the provenance words are localised; "yol a\S+" avoids Turkish letters in the script.
  const scope = (s) => s.replace(/\b(road network|yol a\S+) measured\b(?! \()/, (m) => `${m} ${t("ist.network_scope")}`);
  if (I.lang !== "tr") return scope(label.en);
  return String(scope(label.tr || label.en))
    .replace(/\b(measured|simulated|estimate|reported|synthetic)\b/g, (w) => opt("provenance.short", w, w))
    .replace(/(\d)\.(\d)/g, "$1,$2");
}

// The measured report writes its notes in English (they are part of the frozen output); the
// known ones are shown in the interface language.
const IST_NOTES = [
  [/^(\S+): not present and not preregistered$/, (m) => t("ist.note.not_present", { file: m[1] })],
  [/^(\S+) and (\S+) have identical coordinates; merged into rainfall zone (\S+) \(rainfall = mean of their peaks\)$/,
    (m) => t("ist.note.merged", { a: m[1], b: m[2], zone: m[3] })],
];
function istNote(text) {
  for (const [re, fn] of IST_NOTES) {
    const m = re.exec(text);
    if (m) return fn(m);
  }
  return t("ist.note.untranslated", { text });
}
function renderIstanbul() {
  const ist = state.istanbul;
  if (!ist) return;
  const s = ist.summary;
  const layers = Object.entries(ist.layers).map(([layer, label]) =>
    `<li><span>${esc(opt("ist.layer", layer))}</span><span class="label label-${esc(String(label).split("/")[0])}">${esc(String(label).split("/").map((x) => opt("provenance.short", x)).join(" / "))}</span></li>`).join("");
  $("ist-banner").innerHTML = `<p><strong>${esc(t("ist.banner.title"))}</strong> ${esc(dataLabel(ist.data_label))}</p><ul class="layer-labels">${layers}</ul>`;
  $("ist-sha").textContent = ist.preregistration_sha256 || "—";
  renderIstContext();
  // The scenario-template paragraph (ist.match) is in the event panel only, not repeated here.
  $("ist-summary").textContent = t("ist.summary", {
    points: s.observed_points, links: I.int(ist.links.total_modelled), scenario: s.scenario ? scenarioName(s.scenario) : "—",
    shown: I.int(ist.links.shown), top: I.int(ist.links.top_n),
  }) + (ist.links.probabilities === "computed" ? "" : ` ${t("ist.no_probabilities")}`);

  const share = (v) => t("ist.recall.top_share", { s: num(Number(v) * 100, 0) });
  const rows = [...ist.recall.rows].sort((x, y) => x.k - y.k).map((r) => `<tr><th scope="row">${esc(r.cut === "k" ? t("ist.recall.top_k", { k: r.k }) : `${share(r.value)} (k = ${I.int(r.k)})`)}</th>` +
    `<td class="n">${pct(r.model)}</td><td class="n">${pct(r.b0)}</td><td class="n">${pct(r.b1)}</td></tr>`).join("");
  $("ist-recall").innerHTML = `<tr><th scope="col">${esc(t("ist.recall.cut"))}</th><th scope="col">${esc(t("ist.recall.model"))}</th><th scope="col">${esc(t("ist.recall.b0"))}</th><th scope="col">${esc(t("ist.recall.b1"))}</th></tr>${rows}`;
  const ci = ist.recall.ci95 || [];
  $("ist-ci").textContent = ci.length === 2
    ? t("ist.recall.ci", { k: ist.recall.primary_k, lo: pct(ci[0]), hi: pct(ci[1]) }) : "";

  const st = (x) => (x && x.status && x.status !== "ok" ? opt("ist.status_code", x.status, x.status) : null);
  const B = ist.tests.B || {}, C = ist.tests.C || {}, D = ist.tests.D || {}, E = ist.tests.E || {};
  // Moves by station and junction name; older data files carry only OSM ids, which are not shown.
  const moves = Array.isArray(B.moves_named) ? B.moves_named.map((m) => m[I.lang] || m.en).join("; ")
    : (B.moves || []).length ? t("ist.tests.moves_n", { n: B.moves.length }) : "";
  const bText = st(B) || t("ist.tests.b_ok", {
    moves: moves || t("common.none"),
    scenario: B.forecast_scenario ? scenarioName(B.forecast_scenario) : "—",
    before: pct(B.coverage_without_moves), after: pct(B.coverage_with_moves),
    delta: signedPts(B.protected_coverage),
  });
  const cText = st(C) || t("ist.tests.c_ok", { with: pct(C.recall_with_correction), without: pct(C.recall_without_correction) });
  const dText = st(D) || (D.identical_share != null
    ? t("ist.tests.d_ok", { share: pct(D.identical_share), j: num(D.mean_jaccard, 2) }) : "—");
  const eText = st(E) || "—";
  $("ist-tests").innerHTML = [["validation.b_forecast", bText], ["validation.c", cText], ["validation.d", dText], ["validation.e", eText]]
    .map(([k, v]) => `<tr><th scope="row">${esc(t(k))}</th><td>${esc(v)}</td></tr>`).join("");

  $("ist-points").innerHTML = ist.points.map((p) => `<li class="pt-${esc(p.status)}"><button type="button" data-point="${esc(p.id)}">` +
    `<span class="pt-mark" aria-hidden="true"></span><span><strong>${esc(p.id)}</strong> ${esc(p.name)}<br><small>${esc(opt("hydro", p.kind))} · ${esc(pointText(p))}</small></span></button></li>`).join("");
  $("ist-gauges").innerHTML = `<tr><th scope="col">${esc(t("ist.gauge.name"))}</th><th scope="col">${esc(t("ist.gauge.total"))}</th><th scope="col">${esc(t("ist.gauge.peak", { h: s.peak_hours }))}</th></tr>` +
    ist.gauges.map((g) => `<tr><td><button type="button" class="linkish" data-gauge="${esc(g.id)}">${esc(g.name)}</button><br><small>${esc(g.district)}</small></td>` +
      `<td class="n">${num(g.total_mm, 1)}</td><td class="n">${g.peak_mm == null ? "—" : num(g.peak_mm, 1)}</td></tr>`).join("");
  $("ist-legend").innerHTML = [
    ["line", IST_TIER_COLOR[0], t("ist.legend.top", { k: s.primary_k })],
    ["line", IST_TIER_COLOR[1], t("ist.legend.next", { k: Math.max(...(s.k || [s.primary_k])) })],
    ["line", IST_TIER_COLOR[2], t("ist.legend.rest")],
    ["line", IST_TIER_COLOR[3], t("ist.legend.unranked")],
    ["hit", "", t("ist.legend.hit")], ["miss", "", t("ist.legend.miss")], ["excluded", "", t("ist.legend.excluded")],
    ["gauge", "", t("ist.legend.gauge")],
  ].map(([shape, color, label]) => `<li><i class="lg lg-${shape}"${color ? ` style="background:${color}"` : ""}></i>${esc(label)}</li>`).join("");
  $("ist-notes").innerHTML = ist.notes.length ? ist.notes.map((n) => `<li>${esc(istNote(n))}</li>`).join("") : `<li class="empty">${esc(t("common.none"))}</li>`;
}

// Optional live forecast (live-forecast.js). Only on request; a failure leaves the frozen view as it is.
let liveData = null;
function renderLive() {
  const ist = state.istanbul;
  const status = $("ist-live-status"), table = $("ist-live-table");
  if (!liveData) { table.hidden = true; return; }
  if (liveData.error) {
    status.innerHTML = `<span class="error">${esc(t("ist.live.failed", { err: liveData.error }))}</span>`;
    table.hidden = true;
    return;
  }
  const L = liveData;
  const top = L.top;
  status.innerHTML = `<span class="label label-simulated">${esc(opt("provenance.short", "simulated"))}</span> ` +
    esc(t("ist.live.meta", { source: L.source, fetched: trt(L.fetched_at, true), start: trt(L.window_start, true), end: trt(L.window_end, true) })) +
    "<br>" + esc(top
      ? t("ist.live.top", { h: L.window_h, mm: num(top.max3_mm, 1), name: top.name, at: trt(top.max3_start, true),
        share: top.share_of_event_peak == null ? "—" : pct(top.share_of_event_peak) })
      : t("ist.live.none")) +
    (L.incomplete ? `<br>${esc(t("ist.live.incomplete", { n: L.incomplete }))}` : "");
  const cell = (v, d = 1) => (v == null ? "—" : num(v, d));
  table.innerHTML = `<tr><th scope="col">${esc(t("ist.gauge.name"))}</th><th scope="col">${esc(t("ist.live.col24"))}</th>` +
    `<th scope="col">${esc(t("ist.live.colmax", { h: L.window_h }))}</th><th scope="col">${esc(t("ist.live.colshare", { h: (ist && ist.summary.peak_hours) || L.window_h }))}</th></tr>` +
    [...L.rows].sort((a, b) => (b.max3_mm ?? -1) - (a.max3_mm ?? -1)).map((r) =>
      `<tr><td>${esc(r.name)}<br><small>${esc(r.district || "")}</small></td><td class="n">${cell(r.total24_mm)}</td>` +
      `<td class="n">${cell(r.max3_mm)}${r.max3_start ? `<br><small>${esc(trt(r.max3_start, true))}</small>` : ""}</td>` +
      `<td class="n">${r.share_of_event_peak == null ? "—" : pct(r.share_of_event_peak)}</td></tr>`).join("");
  table.hidden = false;
}

async function loadLive() {
  const btn = $("ist-live-load");
  if (!state.istanbul) return;
  if (!window.ResiLive) {
    liveData = { error: "live-forecast.js not loaded" };
    renderLive();
    return;
  }
  btn.disabled = true;
  $("ist-live-status").textContent = t("ist.live.loading");
  try {
    liveData = await window.ResiLive.fetchForecast(state.istanbul.gauges, { timeoutMs: 10000 });
  } catch (e) {
    liveData = { error: e && e.name === "AbortError" ? t("ist.live.timeout") : String((e && e.message) || e) };
  } finally {
    btn.disabled = false;
  }
  renderLive();
}

function initIstanbulPanel() {
  const liveBtn = $("ist-live-load");
  if (liveBtn) liveBtn.addEventListener("click", loadLive);
  $("tab-istanbul").addEventListener("click", (e) => {
    const p = e.target.closest("button[data-point]");
    const g = e.target.closest("button[data-gauge]");
    const item = p ? state.istanbul.points.find((x) => x.id === p.dataset.point)
      : g ? state.istanbul.gauges.find((x) => x.id === g.dataset.gauge) : null;
    if (!item || !state.map) return;
    state.map.flyTo({ center: [item.lon, item.lat], zoom: Math.max(state.map.getZoom(), 14) });
    if (p) showIstPoint(item.id); else showIstGauge(item.id);
  });
}

async function showIstanbul() {
  // The synthetic view goes away at once; a spinner covers the map until the measured data
  // and its layers are ready, so the two never show on one screen.
  document.body.dataset.view = "istanbul";
  $("map-loading").hidden = false;
  try {
    if (!state.istanbul) {
      $("ist-summary").textContent = t("ist.loading");
      state.istanbul = await loadIstanbulData();
      if (!state.istanbul) throw new Error(t("ist.load_failed"));
    }
    await ensureIstanbulLayers();
    renderIstanbul();
    state.view = "demo";   // let setView apply the map changes
    setView("istanbul");
  } finally {
    $("map-loading").hidden = true;
  }
}

// Left panel on the measured tab: the measured event, not the synthetic scenario controls.
function renderIstContext() {
  const ist = state.istanbul;
  if (!ist) return;
  const s = ist.summary;
  const top = [...ist.gauges].sort((a, b) => b.total_mm - a.total_mm)[0];
  const peak = Math.max(...ist.gauges.map((g) => g.peak_mm || 0));
  const w = ist.event_window || {};
  $("ist-context").innerHTML = `<h2>${esc(t("ist.ctx.title"))}</h2>` +
    (w.start ? `<p class="hint">${esc(t("ist.ctx.window", { start: trt(w.start, true), end: trt(w.end, true) }))}</p>` : "") +
    (top ? `<p>${esc(t("ist.ctx.gauges", { n: ist.gauges.length, total: num(top.total_mm, 1), name: top.name, h: s.peak_hours, peak: num(peak, 1) }))}</p>` : "") +
    `<p>${esc(t("ist.ctx.points", { n: s.observed_points }))}</p>` +
    `<p class="hint">${esc(t("ist.match", { scenario: s.scenario ? scenarioName(s.scenario) : "—", h: s.peak_hours }))}</p>`;
}

/* ---------------------------------------------------------------- tabs */
function activateTab(btn) {
  const tabs = [...document.querySelectorAll(".tabs button")];
  for (const b of tabs) {
    b.setAttribute("aria-selected", String(b === btn));
    b.tabIndex = b === btn ? 0 : -1;
  }
  for (const panel of document.querySelectorAll(".tab")) panel.hidden = panel.id !== `tab-${btn.dataset.tab}`;
  const tab = btn.dataset.tab;
  if (tab === "validation") loadValidation().catch((e) => toast(e.message, true));
  if (tab === "istanbul") showIstanbul().catch((e) => toast(e.message, true));
  else setView("demo");
}

function initTabs() {
  const list = document.querySelector(".tabs");
  list.addEventListener("click", (e) => {
    const btn = e.target.closest("button[data-tab]");
    if (btn) activateTab(btn);
  });
  // Arrow keys move between tabs (WAI-ARIA tabs pattern).
  list.addEventListener("keydown", (e) => {
    if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key)) return;
    const tabs = [...list.querySelectorAll("button[data-tab]")].filter((b) => !b.hidden);
    const i = tabs.indexOf(document.activeElement);
    if (i < 0) return;
    const next = e.key === "Home" ? 0 : e.key === "End" ? tabs.length - 1
      : (i + (e.key === "ArrowRight" ? 1 : -1) + tabs.length) % tabs.length;
    tabs[next].focus();
    activateTab(tabs[next]);
    e.preventDefault();
  });
  for (const btn of document.querySelectorAll(".queue-filter button")) {
    btn.addEventListener("click", () => {
      state.kindFilter = btn.dataset.kind;
      for (const b of document.querySelectorAll(".queue-filter button")) b.setAttribute("aria-pressed", String(b === btn));
      loadQueue();
    });
  }
  $("queue").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-act]");
    if (b) decide(b.dataset.id, b.dataset.act);
    const g = e.target.closest("button.group-approve");
    if (g) approveGroup(g.dataset.group);
  });
  // Remember which groups the operator opened or closed across re-renders.
  $("queue").addEventListener("toggle", (e) => {
    const li = e.target.closest("li.group");
    if (li) (state.openGroups ||= {})[li.dataset.group] = e.target.open;
  }, true);
  $("extras").addEventListener("toggle", () => {
    if ($("extras").open) loadWallet().catch((e) => toast(e.message, true));
  });
  $("audit-engine").addEventListener("change", (e) => { state.showEngineAudit = e.target.checked; loadAudit().catch(() => {}); });
  fillRoles();
}

/* ------------------------------------------------------------ language */
function initLanguage() {
  for (const b of document.querySelectorAll(".lang-toggle button")) {
    b.addEventListener("click", () => I.set(b.dataset.lang));
  }
  I.onChange(() => {
    if (state.meta) { renderVehicles(); renderMode(); renderClosedList(); }
    if (state.scenarios) renderScenarioSelect($("scenario").value);
    renderStatus();
    renderDecision();
    const tab = document.querySelector('.tabs button[aria-selected="true"]');
    const current = tab ? tab.dataset.tab : "decision";
    const jobs = [];
    if (state.runId) jobs.push(loadQueue(), loadOutputs());
    if (state.selectedLink && state.runId) jobs.push(selectLink(state.selectedLink));
    if (validationData || current === "validation") jobs.push(loadValidation());
    if (walletData) jobs.push(loadWallet());
    fillRoles();
    renderLegend();
    if (state.istanbul) renderIstanbul();
    if (liveData) renderLive();
    if (state.brief) jobs.push(renderHeadline());
    applyAttribution();
    Promise.all(jobs).catch((e) => toast(e.message, true));
    if (state.backend === "static") $("static-banner").querySelector("[data-runs]").textContent = window.ResiStatic.runCount();
  });
}

/* ----------------------------------------------------------- deep links */
// #vehicle=car&link=L0803h&tab=outputs&lang=en opens the dashboard in that state.
async function applyDeepLink() {
  const p = new URLSearchParams(location.hash.slice(1));
  const vehicle = p.get("vehicle");
  if (vehicle && MAP_VEHICLES.includes(vehicle)) {
    state.vehicle = vehicle;
    renderVehicles();
    await loadLinks();
  }
  const link = p.get("link");
  if (link && /^L\d{4}[hv]$/.test(link)) await selectLink(link);
  const tab = p.get("tab");
  const btn = tab && document.querySelector(`.tabs button[data-tab="${CSS.escape(tab)}"]`);
  if (btn && !btn.hidden) activateTab(btn);
}

/* ---------------------------------------------------------------- boot */
// Live API when served by `resiroute serve`; otherwise the pre-computed static snapshot.
// Known static hosts skip the /api/health probe, which would only log a 404 there.
const STATIC_HOSTS = /(^|\.)github\.io$|(^|\.)gitlab\.io$|(^|\.)netlify\.app$|(^|\.)pages\.dev$/;
async function detectBackend() {
  if (location.protocol === "file:" || !window.fetch || window.RESIROUTE_SNAPSHOT) return "static";
  if (STATIC_HOSTS.test(location.hostname)) return "static";
  try {
    const res = await fetch("/api/health", { cache: "no-store" });
    const type = res.headers.get("content-type") || "";
    return res.ok && type.includes("json") ? "api" : "static";
  } catch (_) {
    return "static";
  }
}

// Facility legend with the same icons as the map.
// Status thresholds come from the backend (resiroute.core.status via meta.status_thresholds),
// so the legend and the expert panel cannot drift from the engine.
function thresholdVars() {
  const th = state.meta && state.meta.status_thresholds;
  return th ? { closed: num(th.closed, 2), civ: num(th.likely_closed_civilian, 2), emg: num(th.likely_closed_emergency, 2) } : null;
}
function renderLegend() {
  const th = thresholdVars();
  $("legend-closed").textContent = th ? t("legend.closed", th) : t("legend.closed_plain");
  $("legend-likely").textContent = th ? t("legend.likely", th) : t("legend.likely_plain");
  $("legend-fac").innerHTML = FACILITY_ORDER.map((k) => `<li><img alt="" src="${facilityIconUrl(k)}" width="16" height="16"><span>${esc(opt("facility", k))}</span></li>`).join("");
}
function tickClock() {
  // The static replay shows the scenario clock, the clock its proposals and decisions use.
  const ms = state.backend === "static" && window.ResiStatic.now ? window.ResiStatic.now() : Date.now();
  $("clock").textContent = trt(new Date(ms).toISOString());
}
// District names on the synthetic map (HTML markers: no glyph server needed offline).
function addDistrictLabels(fc) {
  if (!state.map || state.districtMarkers) return;
  const acc = {};
  for (const f of fc.features) {
    const c = f.geometry.coordinates[0];
    const a = (acc[f.properties.district] ||= [0, 0, 0]);
    a[0] += c[0]; a[1] += c[1]; a[2] += 1;
  }
  state.districtMarkers = Object.entries(acc).map(([d, [x, y, n]]) => {
    const el = document.createElement("div");
    el.className = "district-label";
    el.textContent = d;
    el.setAttribute("aria-hidden", "true");
    return new maplibregl.Marker({ element: el }).setLngLat([x / n, y / n]).addTo(state.map);
  });
}

async function boot() {
  I.apply();
  renderLegend();
  tickClock();
  setInterval(tickClock, 20000);
  initLanguage();
  initTabs();
  initCapCompose();
  initIstanbulPanel();
  if (window.maplibregl) initMap();
  else {
    const p = document.createElement("p");
    p.style.padding = "20px";
    p.textContent = t("map.unavailable");
    $("map").appendChild(p);
    state.mapReady = Promise.resolve();
  }
  const istanbul = probeIstanbul().then((found) => { $("tab-btn-istanbul").hidden = !found; });
  state.backend = await detectBackend();
  if (state.backend === "static") {
    try {
      await window.ResiStatic.load();
    } catch (err) {
      $("status-strip").textContent = err.message;
      return;
    }
    const banner = $("static-banner");
    banner.hidden = false;
    banner.querySelector("[data-runs]").textContent = window.ResiStatic.runCount();
  }
  try {
    const [meta, scenarios, live] = await Promise.all([api("/api/meta"), api("/api/scenarios"), api("/api/live-selection")]);
    state.meta = meta;
    tickClock();   // the static replay switches to the scenario clock once its meta is loaded
    renderLegend();
    fillRoles();
    state.scenarios = scenarios;
    state.live = live;
    const [minLon, minLat, maxLon, maxLat] = meta.bounds;
    if (state.map) {
      const fit = () => { if (state.view === "demo") state.map.fitBounds([[minLon, minLat], [maxLon, maxLat]], { padding: 40, duration: 0 }); };
      fit();
      state.mapReady.then(fit);   // again once the style has loaded and the canvas has its size
    }
    renderMode();
    renderVehicles();
    renderScenarioSelect(live.selected);
    $("scenario").addEventListener("change", describeScenario);
    $("run-btn").addEventListener("click", runScenario);
    await runScenario();
    await istanbul;
    await applyDeepLink();
  } catch (err) {
    $("status-strip").textContent = t("error.unreachable", { msg: err.message });
  }
}

document.addEventListener("DOMContentLoaded", boot);
