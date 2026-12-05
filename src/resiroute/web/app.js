/* ResiRoute operator dashboard. Plain JavaScript, no build step. */
"use strict";

const STATUS_COLOR = { closed: "#c8102e", likely_closed: "#e0a100", no_known_obstruction: "#7d9a86" };
const STATUS_TR = { closed: "Kapalı", likely_closed: "Muhtemelen kapalı", no_known_obstruction: "Bilinen engel yok" };
const KIND_TR = {
  team_move: "Ekip", civil_closure: "Kapatma", emergency_corridor: "Koridor",
  reopen_candidate: "Yeniden açma", public_alert: "Uyarı",
};
const SERVICE_TR = { ambulance: "Ambulans (8 dk)", fire: "İtfaiye (10 dk)" };
const FACILITY_TR = {
  dialysis: "Diyaliz", care_home: "Bakım evi", maternity: "Doğumevi", school: "Okul",
  hospital: "Hastane", assembly_area: "Toplanma alanı", population: "Nüfus hücresi",
};
const HYDRO_TR = { underpass: "alt geçit", sag: "çukur nokta", street: "sokak", torrent: "dere yatağı yolu" };
const MAP_VEHICLES = ["car", "large_suv", "ambulance_2x4", "ambulance_4x4", "fire_high_water", "bus", "pedestrian"];
const LADDER_VEHICLES = ["ambulance_2x4", "car", "large_car", "large_suv", "ambulance_4x4", "fire_high_water"];

const state = {
  backend: "api", meta: null, runId: null, brief: null, vehicle: "ambulance_2x4",
  linksByVehicle: {}, selectedLink: null, kindFilter: "all", map: null, mapReady: null,
};

const $ = (id) => document.getElementById(id);
const pct = (x) => (x == null ? "—" : `%${(x * 100).toFixed(1).replace(".", ",")}`);
const num = (x, d = 2) => (x == null ? "—" : Number(x).toFixed(d).replace(".", ","));
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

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

function toast(msg, isError = false) {
  const el = document.createElement("div");
  el.className = `toast${isError ? " err" : ""}`;
  el.setAttribute("role", "status");
  el.textContent = msg;
  document.body.appendChild(el);
  setTimeout(() => el.remove(), 3500);
}

/* ---------------------------------------------------------------- map */
function initMap() {
  state.map = new maplibregl.Map({
    container: "map",
    style: {
      version: 8,
      sources: {
        osm: {
          type: "raster", tileSize: 256,
          tiles: ["https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}"],
          attribution: "Altlık © Esri · Yol ağı: sentetik demo (OSM yapısı)", maxzoom: 16,
        },
      },
      layers: [
        { id: "bg", type: "background", paint: { "background-color": "#dfe6ea" } },
        { id: "osm", type: "raster", source: "osm", paint: { "raster-opacity": 0.75 } },
      ],
    },
    center: [29.11, 41.07], zoom: 11.6, attributionControl: { compact: true },
  });
  state.map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
  state.mapReady = new Promise((resolve) => state.map.on("load", resolve));
  state.mapReady.then(() => {
    const m = state.map;
    m.addSource("links", { type: "geojson", data: empty() });
    m.addLayer({
      id: "links", type: "line", source: "links",
      paint: {
        "line-color": ["match", ["get", "status"], "closed", STATUS_COLOR.closed, "likely_closed", STATUS_COLOR.likely_closed, STATUS_COLOR.no_known_obstruction],
        "line-width": ["match", ["get", "status"], "no_known_obstruction", ["match", ["get", "road_class"], "arterial", 3.5, "collector", 2.5, 1.6], 5],
      },
    });
    m.addLayer({ id: "links-selected", type: "line", source: "links", filter: ["==", ["get", "link_id"], ""], paint: { "line-color": "#14324a", "line-width": 9, "line-opacity": 0.35 } });
    m.addSource("facilities", { type: "geojson", data: empty() });
    m.addLayer({
      id: "facilities", type: "circle", source: "facilities",
      filter: ["!=", ["get", "kind"], "population"],
      paint: {
        "circle-radius": ["interpolate", ["linear"], ["get", "weight"], 2, 4, 5, 7],
        "circle-color": ["case", ["==", ["get", "covered"], true], "#14324a", "#ffffff"],
        "circle-stroke-color": ["case", ["==", ["get", "covered"], true], "#ffffff", "#c8102e"],
        "circle-stroke-width": 2,
      },
    });
    m.addSource("teams", { type: "geojson", data: empty() });
    m.addLayer({
      id: "teams", type: "circle", source: "teams", filter: ["==", ["get", "kind"], "team"],
      paint: {
        "circle-radius": 6, "circle-color": "#1f6fa8",
        "circle-stroke-color": ["case", ["==", ["get", "moved"], true], "#e0a100", "#ffffff"],
        "circle-stroke-width": ["case", ["==", ["get", "moved"], true], 4, 2],
      },
    });
    m.on("click", "links", (e) => selectLink(e.features[0].properties.link_id));
    m.on("click", "facilities", (e) => {
      const p = e.features[0].properties;
      new maplibregl.Popup().setLngLat(e.lngLat).setHTML(
        `<strong>${esc(p.name)}</strong><br>${esc(FACILITY_TR[p.kind] || p.kind)} · ağırlık ${num(p.weight, 1)}<br>` +
        `Ambulans süresi: ${p.travel_time_min === "null" || p.travel_time_min == null ? "ulaşılamaz" : num(p.travel_time_min, 1) + " dk"}`).addTo(m);
    });
    m.on("click", "teams", (e) => {
      const p = e.features[0].properties;
      new maplibregl.Popup().setLngLat(e.lngLat).setHTML(
        `<strong>${esc(p.team_id)}</strong><br>${esc(p.vehicle_class)}${p.moved === true || p.moved === "true" ? "<br>Kaydırma önerisi konumu" : ""}`).addTo(m);
    });
    for (const id of ["links", "facilities", "teams"]) {
      m.on("mouseenter", id, () => { m.getCanvas().style.cursor = "pointer"; });
      m.on("mouseleave", id, () => { m.getCanvas().style.cursor = ""; });
    }
  });
}
const empty = () => ({ type: "FeatureCollection", features: [] });

async function setSource(id, data) {
  await state.mapReady;
  if (state.map) state.map.getSource(id).setData(data);
}

/* ------------------------------------------------------------ controls */
function renderVehicles() {
  const box = $("vehicles");
  box.innerHTML = "";
  for (const key of MAP_VEHICLES) {
    const v = state.meta.vehicles.find((x) => x.key === key);
    const b = document.createElement("button");
    b.type = "button";
    b.setAttribute("role", "radio");
    b.setAttribute("aria-checked", String(key === state.vehicle));
    b.innerHTML = `<span>${esc(v.label_tr)}</span><span>${num(v.still_depth_m)} m</span>`;
    b.addEventListener("click", () => { state.vehicle = key; renderVehicles(); loadLinks(); });
    box.appendChild(b);
  }
}

function renderScenarioSelect(selectedId) {
  const sel = $("scenario");
  sel.innerHTML = "";
  const groups = {};
  for (const s of state.scenarios) (groups[s.pattern_description] ||= []).push(s);
  for (const [label, items] of Object.entries(groups)) {
    const og = document.createElement("optgroup");
    og.label = label;
    for (const s of items) {
      const o = document.createElement("option");
      o.value = s.id;
      o.textContent = `${s.return_period_years} yıl · ${s.duration_min} dk · ${s.drainage === "working" ? "pompa var" : "pompa arızalı"} · ${s.soil === "wet" ? "ıslak" : "kuru"} (${s.design_depth_mm} mm)`;
      og.appendChild(o);
    }
    sel.appendChild(og);
  }
  sel.value = selectedId;
  describeScenario();
}
function describeScenario() {
  const s = state.scenarios.find((x) => x.id === $("scenario").value);
  $("scenario-desc").textContent = s ? s.description_tr : "";
}

/* ---------------------------------------------------------------- runs */
async function runScenario() {
  const btn = $("run-btn");
  btn.disabled = true;
  btn.textContent = "Hesaplanıyor…";
  try {
    const hazards = [...document.querySelectorAll(".hazards input:checked")].map((i) => i.value);
    const res = await api("/api/runs", { method: "POST", body: JSON.stringify({ scenario_id: $("scenario").value, hazards }) });
    if (res.static_note) toast(res.static_note);
    state.runId = res.run_id;
    state.brief = res.brief;
    state.linksByVehicle = {};
    $("status-strip").textContent = `${res.brief.label_tr} · ${num(res.brief.runtime_s, 2)} sn`;
    $("provenance").textContent = `Veri: ${res.brief.provenance === "synthetic" ? "sentetik demo" : res.brief.provenance}`;
    renderDecision();
    await Promise.all([loadLinks(), loadFacilities(), loadTeams(), loadQueue(), loadOutputs()]);
  } catch (err) {
    toast(`Senaryo hesaplanamadı: ${err.message}`, true);
  } finally {
    btn.disabled = false;
    btn.textContent = "Senaryoyu hesapla";
  }
}

async function loadLinks() {
  if (!state.runId) return;
  const v = state.vehicle;
  state.linksByVehicle[v] ||= await api(`/api/runs/${encodeURIComponent(state.runId)}/links?vehicle=${v}`);
  await setSource("links", state.linksByVehicle[v]);
  if (state.selectedLink) selectLink(state.selectedLink);
}
async function loadFacilities() {
  await setSource("facilities", await api(`/api/runs/${encodeURIComponent(state.runId)}/facilities?service=ambulance`));
}
async function loadTeams() {
  await setSource("teams", await api(`/api/runs/${encodeURIComponent(state.runId)}/teams?after=true`));
}

/* ------------------------------------------------------ depth ladder */
async function selectLink(linkId) {
  state.selectedLink = linkId;
  await state.mapReady;
  if (state.map) state.map.setFilter("links-selected", ["==", ["get", "link_id"], linkId]);
  // States for every ladder vehicle (fetched once per vehicle and cached).
  const byVehicle = {};
  for (const v of LADDER_VEHICLES) {
    state.linksByVehicle[v] ||= await api(`/api/runs/${encodeURIComponent(state.runId)}/links?vehicle=${v}`);
    byVehicle[v] = state.linksByVehicle[v].features.find((f) => f.properties.link_id === linkId).properties;
  }
  const ref = byVehicle.car;
  $("ladder-title").textContent = `${ref.name} (${linkId})`;
  $("ladder-sub").textContent = `${ref.district} · ${HYDRO_TR[ref.hydro_kind] || ref.hydro_kind || "—"} · medyan ${num(ref.depth_p50_m)} m, P90 ${num(ref.depth_p90_m)} m`;

  const maxDepth = 0.9;
  const y = (d) => `${Math.min(d / maxDepth, 1) * 100}%`;
  const ticks = [0, 0.2, 0.4, 0.6, 0.8].map((t) => `<span class="tick" style="bottom:${y(t)}">${num(t, 1)} m</span>`).join("");
  const limits = LADDER_VEHICLES.map((key) => {
    const v = state.meta.vehicles.find((x) => x.key === key);
    const st = byVehicle[key].status;
    const over = st !== "no_known_obstruction";
    return `<div class="limit ${over ? "over" : "ok"}" style="bottom:${y(v.still_depth_m)}"><span>${esc(v.label_tr)}</span><em>${esc(STATUS_TR[st])}</em></div>`;
  }).join("");
  const flowing = ref.velocity_p50_ms > 0;
  $("ladder-body").innerHTML =
    `<div class="gauge" role="img" aria-label="Medyan su derinliği ${num(ref.depth_p50_m)} metre">${ticks}` +
    `<div class="water" style="height:${y(ref.depth_p50_m)}"></div>` +
    `<div class="p90" style="bottom:${y(ref.depth_p90_m)}"><span>P90</span></div>${limits}</div>` +
    `<p class="meta">${flowing ? `Akıntılı su: medyan hız ${num(ref.velocity_p50_ms)} m/s (d×v ölçütü uygulanır). ` : ""}` +
    `Etkenler: ${esc([...new Set(Object.values(byVehicle).flatMap((s) => s.drivers || []))].join(", ") || "yok")}` +
    `${ref.data_current === false ? " · veri bayat/eksik" : ""}</p>`;
}

/* ---------------------------------------------------- decision panel */
function renderDecision() {
  const b = state.brief;
  const diff = b.differential.open_for_large_suv_closed_for_ambulance_2x4.length;
  $("finding").innerHTML = `<strong>${diff} bağlantı</strong>büyük SUV için açık, 2x4 panelvan ambulans için kapalı ya da muhtemelen kapalı.`;

  let rows = `<tr><th>Hizmet</th><th>Olay öncesi</th><th>Senaryoda</th><th>Kaydırma sonrası</th></tr>`;
  for (const [svc, c] of Object.entries(b.coverage)) {
    rows += `<tr><td>${SERVICE_TR[svc] || svc}<br><small>Gini ${num(b.equity[svc].gini)}</small></td>` +
      `<td class="n">${pct(c.baseline.coverage)}</td><td class="n drop">${pct(c.impacted.coverage)}</td>` +
      `<td class="n gain">${pct(c.after_relocation)}</td></tr>`;
  }
  $("kpi").innerHTML = rows;

  const moves = Object.values(b.relocation).flatMap((p) => p.moves);
  $("moves").innerHTML = moves.length
    ? moves.map((m) => `<li><strong>${esc(m.team_id)}</strong> ${esc(m.from_district)} → ${esc(m.to_district)} <span>${num(m.travel_time_min, 1)} dk · +${pct(m.coverage_gain)}</span></li>`).join("")
    : `<li class="empty">Kaydırma gerekmiyor.</li>`;

  const cut = Object.entries(b.cut_off_facilities).flatMap(([svc, items]) => items.map((c) => ({ ...c, svc })));
  $("cutoff").innerHTML = cut.length
    ? cut.map((c) => `<li>${esc(c.name)} — ${esc(c.district)}: ${c.baseline_min} dk → ${c.unreachable ? "ulaşılamaz" : c.scenario_min + " dk"} (${esc(c.svc)})</li>`).join("")
    : `<li class="empty">Erişimi kopan kritik tesis yok.</li>`;
}

async function loadQueue() {
  const recs = await api(`/api/recommendations?run_id=${encodeURIComponent(state.runId)}`);
  const list = recs.filter((r) => state.kindFilter === "all" || r.kind === state.kindFilter);
  $("queue").innerHTML = list.length ? list.map((r) => `
    <li data-status="${r.status}">
      <div class="title">${esc(r.title_tr)}</div>
      <div class="why">${esc(KIND_TR[r.kind] || r.kind)} · ${esc(r.rationale)}</div>
      ${r.status === "proposed"
        ? `<div class="actions"><button class="approve" data-id="${r.id}" data-act="approve">Onayla</button><button data-id="${r.id}" data-act="reject">Reddet</button></div>`
        : `<div class="decided">${r.status === "approved" ? "Onaylandı" : "Reddedildi"}: ${esc(r.decided_by)}</div>`}
    </li>`).join("") : `<li class="empty">Bu türde öneri yok.</li>`;
}

async function decide(id, act) {
  const operator = $("operator").value.trim();
  if (operator.length < 2) {
    toast("Onay için operatör adını girin.", true);
    $("operator").focus();
    return;
  }
  try {
    await api(`/api/recommendations/${id}/${act}`, { method: "POST", body: JSON.stringify({ operator, note: "panel" }) });
    toast(act === "approve" ? `${id} onaylandı ve denetim kaydına yazıldı.` : `${id} reddedildi.`);
    await Promise.all([loadQueue(), loadOutputs()]);
  } catch (err) {
    toast(err.message, true);
  }
}

/* ------------------------------------------------------- outputs tab */
async function loadOutputs() {
  const base = `/api/runs/${encodeURIComponent(state.runId)}/outputs`;
  const recs = await api(`/api/recommendations?run_id=${encodeURIComponent(state.runId)}`);
  const approved = (kind) => recs.some((r) => r.kind === kind && r.status === "approved");
  const href = (kind, path) => (state.backend === "static" ? window.ResiStatic.outputUrl(state.runId, kind, state.vehicle) : path);
  const items = [
    ["Vatandaş uyarısı", "OASIS CAP 1.2 · TR, EN, AR, FA", () => href("cap", `${base}/cap.xml`), approved("public_alert")],
    ["Sürücüler (Waze / Google Maps)", "Waze CIFS JSON", () => href("waze_json", `${base}/waze.json`), approved("civil_closure")],
    ["Sürücüler (Waze, XML)", "Waze CIFS XML", () => href("waze_xml", `${base}/waze.xml`), approved("civil_closure")],
    ["Kurum karar kitabı", state.backend === "static" ? "PDF · 5 senaryo, önceden basılmış" : "PDF · basılı kullanım", () => href("book", `${base}/decision-book.pdf`), true],
    ["Acil ekipler için katman", `GeoJSON · ${state.vehicle}`, () => href("links", `/api/runs/${encodeURIComponent(state.runId)}/links?vehicle=${state.vehicle}`), true],
  ];
  $("outputs").innerHTML = items.map(([title, fmt, link, ok]) => ok
    ? `<li><a href="${esc(link())}" target="_blank" rel="noopener"><span>${title}<br><small>${fmt}</small></span><small>İndir</small></a></li>`
    : `<li><div class="off"><span>${title}<br><small>${fmt}</small></span><small>Onay bekliyor</small></div></li>`).join("");

  const sms = await api(`${base}/sms`);
  const parts = [];
  if (sms.public) parts.push(`<p><small>Vatandaş</small>${esc(sms.public)}</p>`);
  if (sms.closures) parts.push(`<p><small>Kapatma ekipleri</small>${esc(sms.closures)}</p>`);
  for (const t of sms.teams || []) parts.push(`<p><small>Ekip</small>${esc(t)}</p>`);
  $("sms").innerHTML = parts.join("") || `<p class="empty">Onaylanmış karar olmadan SMS üretilmez.</p>`;

  const audit = await api("/api/audit");
  $("audit-state").textContent = audit.intact
    ? `Hash zinciri doğrulandı · ${audit.entries.length} kayıt`
    : "Hash zinciri BOZUK — kayıtlar değiştirilmiş olabilir.";
  $("audit").innerHTML = audit.entries.slice(-12).reverse().map((e) =>
    `<li>${esc(e.timestamp.slice(11, 19))} · ${esc(e.actor)} · ${esc(e.action)} ${esc(e.subject)} <code>${e.entry_hash.slice(0, 10)}</code></li>`).join("");
}

/* ------------------------------------------- validation / wallet tabs */
let validationLoaded = false;
async function loadValidation() {
  if (validationLoaded) return;
  $("validation").innerHTML = `<tr><td class="empty">Testler çalışıyor…</td></tr>`;
  const v = await api("/api/validation");
  validationLoaded = true;
  $("validation-label").textContent = `Veri: ${v.labels.data_tr || v.labels.data}`;
  const a = v.A_model, b = v.B_decision, c = v.C_dem_correction, d = v.D_sensitivity, e = v.E_transfer;
  $("validation").innerHTML = `
    <tr><th>Test</th><th>Ölçüt</th><th>Sonuç</th></tr>
    <tr><td>A. Model</td><td>İlk 20'de yakalama (recall@20)</td><td class="n">${pct(a.recall_at_20)}</td></tr>
    <tr><td>B. Karar</td><td>Yalnız 13 Ekim tahminiyle korunan kritik erişim</td><td class="n">+${pct(b.protected_coverage)}</td></tr>
    <tr><td>C. DEM düzeltmesi</td><td>Düzeltmenin recall katkısı</td><td class="n">+${pct(c.contribution)}</td></tr>
    <tr><td>D. Duyarlılık</td><td>Ağırlık ±%50, eşik ±%20 altında aynı öneri</td><td class="n">${pct(d.identical_share)}</td></tr>
    <tr><td>E. Aktarım</td><td>Yangın: kapalı + muhtemelen kapalı, süre</td><td class="n">${e.closed_links.car} + ${e.likely_closed_links} · ${num(e.runtime_s, 2)} sn</td></tr>`;
  $("missed").innerHTML = a.missed.map((m) => `<li><strong>${esc(m.link_id)}</strong> (${esc(HYDRO_TR[m.kind] || m.kind)}): ${esc(m.reason_tr || m.reason)}</li>`).join("") || `<li class="empty">Kaçırılan nokta yok.</li>`;
}

let walletLoaded = false;
async function loadWallet() {
  if (walletLoaded) return;
  const w = await api("/api/wallet/demo");
  walletLoaded = true;
  const rows = Object.entries(w.aggregate.districts).map(([d, x]) =>
    `<tr><td>${esc(d)}</td><td class="n">${x.cards}</td><td class="n">${num(x.green_points, 0)}</td><td class="n">${num(x.resilience_points, 0)}</td><td class="n">${num(x.transit_balance_try, 0)} ₺</td></tr>`).join("");
  $("wallet").innerHTML = `<tr><th>İlçe</th><th>Kart</th><th>Yeşil</th><th>Dayanıklılık</th><th>Bakiye</th></tr>${rows}
    <tr><td colspan="5" class="hint">k-anonimlik ${w.aggregate.k_anonymity}: daha küçük gruplar gösterilmez · ${w.taps} kart okutma</td></tr>`;
}

/* ---------------------------------------------------------------- tabs */
function initTabs() {
  for (const btn of document.querySelectorAll(".tabs button")) {
    btn.addEventListener("click", () => {
      for (const b of document.querySelectorAll(".tabs button")) b.setAttribute("aria-selected", String(b === btn));
      for (const t of document.querySelectorAll(".tab")) t.hidden = t.id !== `tab-${btn.dataset.tab}`;
      if (btn.dataset.tab === "validation") loadValidation().catch((e) => toast(e.message, true));
      if (btn.dataset.tab === "wallet") loadWallet().catch((e) => toast(e.message, true));
    });
  }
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
  });
}

/* ----------------------------------------------------------- deep links */
// #vehicle=car&link=L0803h&tab=outputs opens the dashboard in that state (shareable, scriptable).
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
  if (btn) btn.click();
}

/* ---------------------------------------------------------------- boot */
// Live API when served by `resiroute serve`; otherwise the pre-computed static snapshot.
async function detectBackend() {
  if (location.protocol === "file:" || !window.fetch) return "static";
  try {
    const res = await fetch("/api/health", { cache: "no-store" });
    const type = res.headers.get("content-type") || "";
    return res.ok && type.includes("json") ? "api" : "static";
  } catch (_) {
    return "static";
  }
}

async function boot() {
  initTabs();
  if (window.maplibregl) initMap();
  else {
    $("map").innerHTML = `<p style="padding:20px">Harita kütüphanesi yüklenemedi (internet yok). Karar paneli ve çıktılar kullanılabilir.</p>`;
    state.mapReady = Promise.resolve();
  }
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
    state.scenarios = scenarios;
    const [minLon, minLat, maxLon, maxLat] = meta.bounds;
    if (state.map) {
      const fit = () => state.map.fitBounds([[minLon, minLat], [maxLon, maxLat]], { padding: 40, duration: 0 });
      fit();
      state.mapReady.then(fit);   // again once the style has loaded and the canvas has its size
    }
    $("mode").innerHTML = `<dt>Mod</dt><dd>${live.mode === "apply" ? "Uygula" : esc(live.mode)}</dd>` +
      `<dt>Eşleşen</dt><dd>${esc(live.matched)}</dd><dt>Seçilen</dt><dd>${esc(live.selected)}</dd>` +
      `<dt>Gerekçe</dt><dd>${live.stepped_up ? "Belirsizlik: bir üst senaryo" : "En yakın senaryo"}</dd>`;
    renderVehicles();
    renderScenarioSelect(live.selected);
    $("scenario").addEventListener("change", describeScenario);
    $("run-btn").addEventListener("click", runScenario);
    await runScenario();
    await applyDeepLink();
  } catch (err) {
    $("status-strip").textContent = `Sunucuya ulaşılamadı: ${err.message}`;
  }
}

document.addEventListener("DOMContentLoaded", boot);
