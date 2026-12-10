/* Live rain forecast for the measured Istanbul view (optional, user-triggered).
 *
 * Reads the ECMWF IFS 0.25° hourly precipitation forecast from Open-Meteo for the AKOM gauge
 * positions, in the browser, when the user presses the button. Nothing else in the dashboard
 * depends on it: if the request fails or times out, the frozen measured view stays as it is.
 *
 * Labels: this is a model forecast ("simulated"), never a measurement. It is not used by the
 * frozen October 2026 test and it does not change any recommendation.
 *
 * Why Open-Meteo and not İBB open data: data.ibb.gov.tr refuses requests from other web origins
 * (no CORS headers), so a static page cannot read it; Open-Meteo sends CORS headers and serves
 * the same ECMWF open data the frozen forecast file was taken from (forecast_day1_hourly.csv).
 *
 * Works in the browser (window.ResiLive) and in Node (module.exports) for tests.
 */
(function (root) {
  "use strict";

  const ENDPOINT = "https://api.open-meteo.com/v1/forecast";
  const MODEL = "ecmwf_ifs025";
  const HORIZON_H = 48;
  const WINDOW_H = 3;          // same duration as the peak column of the gauge table
  const HOUR = 3600 * 1000;
  // ECMWF hourly totals are de-accumulated from running sums, which leaves small negative
  // values (Open-Meteo returned -0.03 mm on 11 Dec 2026). Down to this limit they are read as
  // 0 mm; anything more negative is treated as missing.
  const NEG_TOLERANCE_MM = 0.1;
  const clean = (v) => (typeof v !== "number" || !Number.isFinite(v) ? null
    : v >= 0 ? v : v >= -NEG_TOLERANCE_MM ? 0 : null);

  // One request for all gauges; gauges that share a position are asked for once.
  function positions(gauges) {
    const keys = [];
    const index = new Map();
    for (const g of gauges) {
      const key = `${Number(g.lat).toFixed(4)},${Number(g.lon).toFixed(4)}`;
      if (!index.has(key)) { index.set(key, keys.length); keys.push(key); }
    }
    return { keys, index };
  }

  function buildUrl(gauges, days = 3) {
    if (!gauges || !gauges.length) throw new Error("no gauges");
    const { keys } = positions(gauges);
    const lat = keys.map((k) => k.split(",")[0]).join(",");
    const lon = keys.map((k) => k.split(",")[1]).join(",");
    return `${ENDPOINT}?latitude=${lat}&longitude=${lon}&hourly=precipitation` +
      `&models=${MODEL}&forecast_days=${days}&timezone=GMT`;
  }

  const parseTime = (s) => Date.parse(/[zZ]|[+-]\d\d:?\d\d$/.test(s) ? s : `${s}Z`);

  // Summary of one gauge over [start, start + horizon). Missing hours are reported, never
  // treated as dry: a window with a missing hour has no 3-hour maximum.
  function summarizeOne(loc, startMs, horizonH) {
    const times = (loc && loc.hourly && loc.hourly.time) || [];
    const values = (loc && loc.hourly && loc.hourly.precipitation) || [];
    const byHour = new Map();
    times.forEach((t, i) => byHour.set(parseTime(t), values[i]));
    const hours = [];
    for (let h = 0; h < horizonH; h += 1) {
      const t = startMs + h * HOUR;
      const v = byHour.get(t);
      hours.push({ t, mm: clean(v) });
    }
    const missing = hours.filter((x) => x.mm === null).length;
    const sum = (a) => a.reduce((s, x) => s + x.mm, 0);
    const known = (a) => a.length > 0 && a.every((x) => x.mm !== null);
    const first24 = hours.slice(0, 24);
    let max3 = null, max3At = null;
    for (let i = 0; i + WINDOW_H <= hours.length; i += 1) {
      const w = hours.slice(i, i + WINDOW_H);
      if (!known(w)) continue;
      const s = sum(w);
      if (max3 === null || s > max3) { max3 = s; max3At = hours[i].t; }
    }
    return {
      total24_mm: known(first24) ? sum(first24) : null,
      total48_mm: known(hours) ? sum(hours) : null,
      max3_mm: max3,
      max3_start: max3At === null ? null : new Date(max3At).toISOString(),
      missing_hours: missing,
      grid: loc ? { lat: loc.latitude, lon: loc.longitude } : null,
    };
  }

  // json: the Open-Meteo response (an array for several positions, an object for one).
  function summarize(json, gauges, nowMs, horizonH = HORIZON_H) {
    const list = Array.isArray(json) ? json : [json];
    const { keys, index } = positions(gauges);
    if (list.length !== keys.length) {
      throw new Error(`expected ${keys.length} forecast locations, got ${list.length}`);
    }
    const start = Math.floor(nowMs / HOUR) * HOUR;   // the current hour, UTC
    const rows = gauges.map((g) => {
      const key = `${Number(g.lat).toFixed(4)},${Number(g.lon).toFixed(4)}`;
      const s = summarizeOne(list[index.get(key)], start, horizonH);
      const ref = typeof g.peak_mm === "number" && g.peak_mm > 0 ? g.peak_mm : null;
      return {
        id: g.id, name: g.name, district: g.district, lat: g.lat, lon: g.lon, ...s,
        // Share of the gauge's 14 Oct 2026 3-hour peak (itself an estimate: peak share 0.38).
        share_of_event_peak: ref !== null && s.max3_mm !== null ? s.max3_mm / ref : null,
      };
    });
    const ranked = rows.filter((r) => r.max3_mm !== null).sort((a, b) => b.max3_mm - a.max3_mm);
    return {
      provenance: "simulated",
      source: "ECMWF IFS 0.25° via Open-Meteo",
      model: MODEL,
      fetched_at: new Date(nowMs).toISOString(),
      window_start: new Date(start).toISOString(),
      window_end: new Date(start + horizonH * HOUR).toISOString(),
      horizon_h: horizonH,
      window_h: WINDOW_H,
      rows,
      top: ranked[0] || null,
      incomplete: rows.filter((r) => r.missing_hours > 0).length,
    };
  }

  async function fetchForecast(gauges, opts = {}) {
    const fetchImpl = opts.fetchImpl || (typeof fetch === "function" ? fetch : null);
    if (!fetchImpl) throw new Error("fetch is not available");
    const timeoutMs = opts.timeoutMs || 10000;
    const now = opts.now != null ? opts.now : Date.now();
    const url = buildUrl(gauges);
    const ctl = typeof AbortController === "function" ? new AbortController() : null;
    const timer = ctl ? setTimeout(() => ctl.abort(), timeoutMs) : null;
    try {
      const res = await fetchImpl(url, ctl ? { signal: ctl.signal } : {});
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const out = summarize(await res.json(), gauges, now);
      out.url = url;
      return out;
    } finally {
      if (timer) clearTimeout(timer);
    }
  }

  const api = { ENDPOINT, MODEL, HORIZON_H, WINDOW_H, NEG_TOLERANCE_MM, buildUrl, summarize, fetchForecast };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.ResiLive = api;
})(typeof window !== "undefined" ? window : globalThis);
