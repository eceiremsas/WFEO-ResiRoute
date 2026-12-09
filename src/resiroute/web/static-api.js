/* ResiRoute static backend.
 *
 * Answers the dashboard's API requests from the pre-computed snapshot written by
 * `resiroute static-demo` (demo/snapshot.js). Used when the page is opened from disk or served
 * by a static host such as GitHub Pages. Approval, rejection and the SHA-256 hash-chained audit
 * trail run in the browser with the same rules and the same hash formula as the Python service.
 */
"use strict";

window.ResiStatic = (() => {
  // Interface text comes from i18n.js when loaded (the browser); bare keys elsewhere (Node tests).
  const T = (key, vars) => (window.ResiI18n ? window.ResiI18n.t(key, vars) : key);
  let S = null;
  const decisions = {};          // rec_id -> {status, decided_by, decided_at, note}
  let audit = [];
  const linkCache = {};
  const blobUrls = {};

  /* ------------------------------------------------------------ loading */
  function load(src = "demo/snapshot.js") {
    if (S) return Promise.resolve(S);
    return new Promise((resolve, reject) => {
      const done = () => {
        S = window.RESIROUTE_SNAPSHOT;
        audit = S.audit.map((e) => ({ ...e }));
        resolve(S);
      };
      if (window.RESIROUTE_SNAPSHOT) return done();
      const el = document.createElement("script");
      el.src = src;
      el.onload = done;
      el.onerror = () => reject(new Error(T("static.load_failed")));
      document.head.appendChild(el);
    });
  }

  /* -------------------------------------------------------------- SHA-256 */
  // Compact SHA-256 so the audit chain also verifies where crypto.subtle is unavailable.
  const K = new Uint32Array([
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
  ]);
  function sha256(text) {
    const bytes = new TextEncoder().encode(text);
    const bitLen = bytes.length * 8;
    const total = ((bytes.length + 9 + 63) >> 6) << 6;
    const buf = new Uint8Array(total);
    buf.set(bytes);
    buf[bytes.length] = 0x80;
    const view = new DataView(buf.buffer);
    view.setUint32(total - 8, Math.floor(bitLen / 0x100000000));
    view.setUint32(total - 4, bitLen >>> 0);
    const H = new Uint32Array([0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19]);
    const W = new Uint32Array(64);
    const rotr = (x, n) => (x >>> n) | (x << (32 - n));
    for (let off = 0; off < total; off += 64) {
      for (let i = 0; i < 16; i++) W[i] = view.getUint32(off + i * 4);
      for (let i = 16; i < 64; i++) {
        const s0 = rotr(W[i - 15], 7) ^ rotr(W[i - 15], 18) ^ (W[i - 15] >>> 3);
        const s1 = rotr(W[i - 2], 17) ^ rotr(W[i - 2], 19) ^ (W[i - 2] >>> 10);
        W[i] = (W[i - 16] + s0 + W[i - 7] + s1) >>> 0;
      }
      let [a, b, c, d, e, f, g, h] = H;
      for (let i = 0; i < 64; i++) {
        const t1 = (h + (rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25)) + ((e & f) ^ (~e & g)) + K[i] + W[i]) >>> 0;
        const t2 = ((rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22)) + ((a & b) ^ (a & c) ^ (b & c))) >>> 0;
        h = g; g = f; f = e; e = (d + t1) >>> 0; d = c; c = b; b = a; a = (t1 + t2) >>> 0;
      }
      H[0] += a; H[1] += b; H[2] += c; H[3] += d; H[4] += e; H[5] += f; H[6] += g; H[7] += h;
    }
    return [...H].map((x) => x.toString(16).padStart(8, "0")).join("");
  }

  // Same serialisation as Python's json.dumps(..., sort_keys=True, ensure_ascii=False).
  function pyJson(v) {
    if (v === null || v === undefined) return "null";
    if (Array.isArray(v)) return `[${v.map(pyJson).join(", ")}]`;
    if (typeof v === "object") {
      return `{${Object.keys(v).sort().map((k) => `${JSON.stringify(k)}: ${pyJson(v[k])}`).join(", ")}}`;
    }
    if (typeof v === "boolean") return v ? "true" : "false";
    if (typeof v === "number") return Number.isInteger(v) ? String(v) : String(v);
    return JSON.stringify(v);
  }
  const GENESIS = "0".repeat(64);
  const entryHash = (e, prev) => sha256(pyJson([e.sequence, e.timestamp, e.actor, e.action, e.subject, e.details, prev]));

  function verifyAudit() {
    let prev = GENESIS;
    for (let i = 0; i < audit.length; i++) {
      const e = audit[i];
      if (e.sequence !== i || e.previous_hash !== prev || e.entry_hash !== entryHash(e, prev)) return false;
      prev = e.entry_hash;
    }
    return true;
  }
  function appendAudit(actor, action, subject, details) {
    const prev = audit.length ? audit[audit.length - 1].entry_hash : GENESIS;
    const e = { sequence: audit.length, timestamp: new Date().toISOString().replace("Z", "+00:00"), actor, action, subject, details, previous_hash: prev };
    e.entry_hash = entryHash(e, prev);
    audit.push(e);
  }

  /* -------------------------------------------------------------- helpers */
  const runIdOf = (scenarioId, hazards) => `${scenarioId}+${[...new Set(hazards)].sort().join("+")}`;
  function runOr404(rid) {
    const r = S.runs[rid];
    if (!r) throw new Error(T("static.unknown_run", { id: rid }));
    return r;
  }
  const withDecision = (rec) => ({ ...rec, ...(decisions[rec.id] || {}) });
  const recsOf = (rid) => runOr404(rid).recommendations.map(withDecision);
  const approvedOf = (rid, kind) => recsOf(rid).filter((r) => r.kind === kind && r.status === "approved");

  function links(rid, vehicle) {
    const key = `${rid}|${vehicle}`;
    if (linkCache[key]) return linkCache[key];
    const rows = runOr404(rid).links[vehicle];
    if (!rows) throw new Error(T("static.unknown_vehicle", { id: vehicle }));
    const features = S.geometry.map((g, i) => {
      const [st, p, d50, d90, v50, cur, drivers] = rows[i];
      return {
        type: "Feature", id: g.id,
        geometry: { type: "LineString", coordinates: g.c },
        properties: {
          link_id: g.id, name: g.name, road_class: g.road_class, district: g.district,
          structure: g.structure, hydro_kind: g.hydro_kind, vehicle,
          status: S.status_codes[st], p_block: p, data_current: cur === 1,
          depth_p50_m: d50, depth_p90_m: d90, velocity_p50_ms: v50,
          drivers: drivers ? drivers.split("|") : [],
        },
      };
    });
    linkCache[key] = { type: "FeatureCollection", features };
    return linkCache[key];
  }

  // Approved civil closures that the public alert lists as safety closures (cap_closed_links);
  // older snapshots without that key count every approved closure.
  function safetyClosures(rid) {
    const out = runOr404(rid).outputs;
    const approved = approvedOf(rid, "civil_closure");
    if (!Array.isArray(out.cap_closed_links)) return approved;
    const safe = new Set(out.cap_closed_links);
    return approved.filter((r) => safe.has(out.closures[r.id] && out.closures[r.id].link_id));
  }

  // Same rules as resiroute.dissemination.sms.fill_public_sms: GSM-7 septets (extension
  // characters count twice), at most 160; trailing districts give way to "vd." (and others).
  const SMS_LIMIT = 160;
  const GSM7_EXTENDED = "^{}\\[~]|€";
  const NO_DISTRICT = "ilceniz";
  const gsm7Length = (text) => [...text].reduce((s, c) => s + (GSM7_EXTENDED.includes(c) ? 2 : 1), 0);
  function publicSms(out, closures) {
    const base = out.sms_public_template.replace("{{n}}", String(closures.length));
    // Older snapshots name the proposal's districts in the template itself.
    if (!base.includes("{{districts}}")) return base;
    const approved = new Set(closures.map((r) => r.payload.district).filter(Boolean));
    const names = (out.sms_districts || []).filter(([d]) => approved.has(d)).map(([, s]) => s);
    for (let k = names.length; k > 0; k--) {
      const text = base.replace("{{districts}}", names.slice(0, k).join(", ") + (k < names.length ? " vd." : ""));
      if (gsm7Length(text) <= SMS_LIMIT) return text;
    }
    return base.replace("{{districts}}", NO_DISTRICT);
  }

  function sms(rid) {
    const out = runOr404(rid).outputs;
    const res = { teams: [] };
    // Public text names and counts approved safety closures only (template from the
    // snapshot). With no approved safety closure there is nothing to announce
    // (public_blocked); a snapshot without the template has no public text at all.
    if (approvedOf(rid, "public_alert").length && out.sms_public_template) {
      const safe = safetyClosures(rid);
      if (safe.length) res.public = publicSms(out, safe);
      else res.public_blocked = true;
    }
    const closures = approvedOf(rid, "civil_closure");
    if (closures.length) {
      // Same text as resiroute.dissemination.sms.closure_sms (link ids are GSM-7 safe).
      const ids = closures.slice(0, 8).map((r) => out.closures[r.id].link_id).join(", ");
      const more = closures.length > 8 ? ` +${closures.length - 8}` : "";
      res.closures = `KAPATMA (${closures.length}): ${ids}${more}. Bariyer ekipleri sevk edilsin.`;
    }
    for (const r of approvedOf(rid, "team_move")) if (out.team_sms[r.id]) res.teams.push(out.team_sms[r.id]);
    return res;
  }

  const SYSTEM_ACTOR = "resiroute-engine";     // resiroute.decision.workflow.SYSTEM_ACTOR
  function decide(recId, act, body) {
    const operator = (body.operator || "").trim();
    if (operator.length < 2) throw new Error(T("static.need_operator"));
    // As DecisionRegister: the engine never approves its own recommendations.
    if (operator === SYSTEM_ACTOR) throw new Error(T("static.engine_operator"));
    let rec = null;
    for (const r of Object.values(S.runs)) rec = rec || r.recommendations.find((x) => x.id === recId);
    if (!rec) throw new Error(T("static.unknown_rec", { id: recId }));
    const cur = withDecision(rec);
    if (cur.status !== "proposed") throw new Error(T(cur.status === "approved" ? "static.already_approved" : "static.already_rejected", { id: recId }));
    decisions[recId] = {
      status: act === "approve" ? "approved" : "rejected",
      decided_by: operator, decided_at: new Date().toISOString(), note: body.note || "",
    };
    appendAudit(operator, act, recId, { note: body.note || "" });
    return withDecision(rec);
  }

  /* ------------------------------------------------------------- routing */
  async function request(path, options = {}) {
    await load();
    const url = new URL(path, "http://static.invalid");
    const p = url.pathname;
    const q = url.searchParams;
    const method = (options.method || "GET").toUpperCase();
    const body = options.body ? JSON.parse(options.body) : {};
    let m;

    if (p === "/api/health") return { status: "ok", mode: "static", version: S.version };
    if (p === "/api/meta") return S.meta;
    if (p === "/api/scenarios") return S.scenarios;
    if (p === "/api/live-selection") return S.live;
    if (p === "/api/audit") return { intact: verifyAudit(), entries: audit };
    if (p === "/api/validation") return S.validation;
    if (p === "/api/wallet/demo") return S.wallet;
    if (p === "/api/recommendations") return q.get("run_id") ? recsOf(q.get("run_id")) : Object.keys(S.runs).flatMap(recsOf);
    if (p === "/api/runs" && method === "POST") {
      const scenarioId = body.scenario_id || S.live.selected;
      let rid = runIdOf(scenarioId, body.hazards || ["flood", "field_reports"]);
      let note = null;
      if (!S.runs[rid]) {
        const fallback = runIdOf(scenarioId, ["flood", "field_reports"]);
        if (!S.runs[fallback]) throw new Error(T("static.not_precomputed"));
        note = T("static.hazard_fallback");
        rid = fallback;
      }
      return { run_id: rid, brief: S.runs[rid].brief, static_note: note };
    }
    if ((m = p.match(/^\/api\/runs\/([^/]+)\/(links|facilities|teams|brief)$/))) {
      const rid = decodeURIComponent(m[1]);
      if (m[2] === "links") return links(rid, q.get("vehicle") || "ambulance_2x4");
      if (m[2] === "facilities") return runOr404(rid).facilities;
      if (m[2] === "teams") return runOr404(rid).teams;
      return runOr404(rid).brief;
    }
    if ((m = p.match(/^\/api\/runs\/([^/]+)\/outputs\/sms$/))) return sms(decodeURIComponent(m[1]));
    if ((m = p.match(/^\/api\/recommendations\/([^/]+)\/(approve|reject)$/)) && method === "POST") {
      return decide(decodeURIComponent(m[1]), m[2], body);
    }
    throw new Error(T("static.unsupported", { req: `${method} ${p}` }));
  }

  /* --------------------------------------------------- downloadable files */
  function blobUrl(key, text, type) {
    if (blobUrls[key]) URL.revokeObjectURL(blobUrls[key]);
    blobUrls[key] = URL.createObjectURL(new Blob([text], { type }));
    return blobUrls[key];
  }
  function outputUrl(rid, kind, vehicle) {
    const out = runOr404(rid).outputs;
    // CAP is only composed in the page from outputs.cap_template and approved closures
    // (renderCap); a snapshot without the template offers no CAP file at all.
    if (kind === "cap") return null;
    const closures = approvedOf(rid, "civil_closure").map((r) => out.closures[r.id]);
    if (kind === "waze_json") {
      return blobUrl(`${rid}|wj`, JSON.stringify({ incidents: closures.map((c) => c.cifs) }, null, 2), "application/json");
    }
    if (kind === "waze_xml") {
      const body = closures.map((c) => c.cifs_xml).join("");
      const xml = `<?xml version="1.0" encoding="UTF-8"?>\n<incidents>\n${body}</incidents>`;
      return blobUrl(`${rid}|wx`, xml, "application/xml");
    }
    if (kind === "book") return "demo/karar-kitabi.pdf";
    if (kind === "links") return blobUrl(`${rid}|links`, JSON.stringify(links(rid, vehicle)), "application/geo+json");
    return null;
  }

  /* ------------------------------------------- CAP from approved items */
  // Snapshots with outputs.cap_template build the CAP message in the browser from the approved
  // closures the operator ticked; placeholders {{operator}}, {{n}} and {{districts}}.
  const xmlEsc = (v) => String(v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&apos;" }[c]));
  function capTemplate(rid) {
    const r = S && S.runs[rid];
    return (r && r.outputs && r.outputs.cap_template) || null;
  }
  function capItems(rid, recIds, operator) {
    const name = (operator || "").trim();
    if (name.length < 2) throw new Error(T("static.need_operator"));
    if (!approvedOf(rid, "public_alert").length) throw new Error(T("cap.status_blocked"));
    const approved = safetyClosures(rid);
    const items = [...new Set(recIds)].map((id) => approved.find((r) => r.id === id));
    if (!items.length || items.some((r) => !r)) throw new Error(T("static.cap_unapproved"));
    return { name, items };
  }
  function capClosedLinks(rid) {
    const r = S && S.runs[rid];
    const links = r && r.outputs && r.outputs.cap_closed_links;
    return Array.isArray(links) ? links : null;
  }
  function renderCap(rid, recIds, operator) {
    const template = capTemplate(rid);
    if (!template) throw new Error(T("static.cap_no_template"));
    const { name, items } = capItems(rid, recIds, operator);
    // Code-point order, as the server's sorted() (service._approved_alert) and the public SMS.
    const districts = [...new Set(items.map((r) => r.payload.district).filter(Boolean))]
      .sort().join(", ");
    const values = { operator: xmlEsc(name), n: String(items.length), districts: xmlEsc(districts) };
    return template.replace(/\{\{(operator|n|districts)\}\}/g, (_, k) => values[k]);
  }
  function logCap(rid, recIds, operator) {
    const { name, items } = capItems(rid, recIds, operator);
    appendAudit(name, "issue_cap", rid, { recommendations: items.map((r) => r.id) });
  }

  return {
    load, request, outputUrl, capTemplate, renderCap, logCap, blobUrl, capClosedLinks,
    runCount: () => (S ? Object.keys(S.runs).length : 0),
    // Hazards that appear in at least one pre-computed run of this scenario.
    hazardsFor: (scenarioId) => (S ? [...new Set(Object.values(S.runs)
      .filter((r) => r.scenario_id === scenarioId).flatMap((r) => r.hazards))] : null),
    _internals: { sha256, pyJson, verifyAudit },
  };
})();
