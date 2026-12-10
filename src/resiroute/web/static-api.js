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
  let loadedAt = Date.now();
  // A replay runs on the scenario clock: the snapshot's event time plus the time since the page
  // loaded, so decisions, SMS and CAP times fall inside the proposals' validity window.
  function replayNow() {
    const base = S && S.meta ? Date.parse(S.meta.now) : NaN;
    return Number.isFinite(base) ? base + (Date.now() - loadedAt) : Date.now();
  }

  /* ------------------------------------------------------------ loading */
  function load(src = "demo/snapshot.js") {
    if (S) return Promise.resolve(S);
    return new Promise((resolve, reject) => {
      const done = () => {
        S = window.RESIROUTE_SNAPSHOT;
        loadedAt = Date.now();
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
    const e = { sequence: audit.length, timestamp: new Date(replayNow()).toISOString().replace("Z", "+00:00"), actor, action, subject, details, previous_hash: prev };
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
  // characters count twice), at most 160. Roads give way first ("+2"), then districts ("+2 ilce");
  // one street is kept whenever one fits.
  const SMS_LIMIT = 160;
  const GSM7_EXTENDED = "^{}\\[~]|€";
  const NO_DISTRICT = "ilceniz";
  const NO_ROAD = "bolgedeki yollar";
  const DEFAULT_HOURS = 6;
  const gsm7Length = (text) => [...text].reduce((s, c) => s + (GSM7_EXTENDED.includes(c) ? 2 : 1), 0);
  const uniq = (xs) => xs.filter((x, i) => x && xs.indexOf(x) === i);
  function shorten(names, suffix) {
    const out = names.length ? [names.join(", ")] : [];
    for (let k = names.length - 1; k > 0; k--) out.push(names.slice(0, k).join(", ") + suffix(names.length - k));
    return out;
  }
  function fillPublicSms(template, districts, roads, time, hours = DEFAULT_HOURS) {
    const base = template.replace("{{time}}", time).replace("{{hours}}", String(hours));
    const dOpts = [...shorten(districts, (k) => ` +${k} ilce`), NO_DISTRICT];
    for (const rOpts of [shorten(roads, (k) => ` +${k}`), [NO_ROAD]]) {
      for (const d of dOpts) {
        for (const r of rOpts) {
          const text = base.replace("{{districts}}", d).replace("{{roads}}", r);
          if (gsm7Length(text) <= SMS_LIMIT) return text;
        }
      }
    }
    return base.replace("{{districts}}", NO_DISTRICT).replace("{{roads}}", NO_ROAD);
  }
  // Turkish local time (UTC+03:00 all year since 2016), as resiroute.dissemination.sms.TRT.
  const TRT_MS = 3 * 3600 * 1000;
  const pad = (n) => String(n).padStart(2, "0");
  function trtParts(when) {
    const d = new Date(new Date(when).getTime() + TRT_MS);
    return { y: d.getUTCFullYear(), mo: pad(d.getUTCMonth() + 1), d: pad(d.getUTCDate()),
      h: pad(d.getUTCHours()), mi: pad(d.getUTCMinutes()), s: pad(d.getUTCSeconds()) };
  }
  const trtClock = (when) => { const p = trtParts(when); return `${p.h}:${p.mi}`; };
  const trtIso = (when) => { const p = trtParts(when); return `${p.y}-${p.mo}-${p.d}T${p.h}:${p.mi}:${p.s}+03:00`; };
  const trtStamp = (when) => { const p = trtParts(when); return `${p.y}${p.mo}${p.d}T${p.h}${p.mi}${p.s}`; };

  function publicSms(out, closures, issuedAt, hours = DEFAULT_HOURS) {
    const approved = new Set(closures.map((r) => r.payload.district).filter(Boolean));
    const names = (out.sms_districts || []).filter(([d]) => approved.has(d)).map(([, s]) => s);
    if (out.sms_public_template.includes("{{roads}}")) {
      const links = new Set(closures.map((r) => out.closures[r.id] && out.closures[r.id].link_id));
      const roads = uniq((out.sms_roads || []).filter(([l]) => links.has(l)).map(([, s]) => s));
      return fillPublicSms(out.sms_public_template, names, roads, trtClock(issuedAt || replayNow()), hours);
    }
    // Older snapshots: a count ({{n}}) and possibly the districts.
    const base = out.sms_public_template.replace("{{n}}", String(closures.length));
    if (!base.includes("{{districts}}")) return base;
    for (let k = names.length; k > 0; k--) {
      const text = base.replace("{{districts}}", names.slice(0, k).join(", ") + (k < names.length ? ` +${names.length - k} ilce` : ""));
      if (gsm7Length(text) <= SMS_LIMIT) return text;
    }
    return base.replace("{{districts}}", NO_DISTRICT);
  }

  function sms(rid) {
    const out = runOr404(rid).outputs;
    const res = { teams: [] };
    // Public text names approved safety closures only (template from the snapshot), issued
    // at the alert's approval time. With no approved safety closure there is nothing to
    // announce (public_blocked); a snapshot without the template has no public text at all.
    const alerts = approvedOf(rid, "public_alert");
    if (alerts.length && out.sms_public_template) {
      const safe = safetyClosures(rid);
      if (safe.length) res.public = publicSms(out, safe, alerts[0].decided_at);
      else res.public_blocked = true;
    }
    const closures = approvedOf(rid, "civil_closure");
    if (closures.length) {
      // One SMS per approved closure, as resiroute.dissemination.sms.closure_sms.
      res.closures = closures.map((r, i) => {
        const c = out.closures[r.id];
        if (c.sms) return c.sms.replace("{{i}}", String(i + 1)).replace("{{n}}", String(closures.length));
        return `KAPATMA ${i + 1}/${closures.length} ${r.id}: ${c.link_id}. Arac trafigine kapatin.`;
      });
    }
    // Team drafts carry {{time}}: the approval time, as the server's team_move_sms.
    for (const r of approvedOf(rid, "team_move")) if (out.team_sms[r.id]) res.teams.push(out.team_sms[r.id].replace("{{time}}", trtClock(r.decided_at)));
    return res;
  }

  /* Preview of the public texts for an alert that is about to be approved: the closures named
   * are the approved safety closures, or (if none is approved yet) every proposed one. */
  function previewPublic(rid) {
    const out = runOr404(rid).outputs;
    if (!out.sms_public_template) return null;
    const safeLinks = new Set(out.cap_closed_links || []);
    let items = safetyClosures(rid);
    const approvedYet = items.length > 0;
    if (!approvedYet) items = recsOf(rid).filter((r) => r.kind === "civil_closure" && r.status === "proposed" && safeLinks.has(out.closures[r.id] && out.closures[r.id].link_id));
    const districts = uniq(items.map((r) => r.payload.district)).sort();
    return { sms: publicSms(out, items, replayNow()), districts, closures: items, approvedYet,
      roads: uniq(items.map((r) => out.closures[r.id] && out.closures[r.id].name)) };
  }

  const SYSTEM_ACTOR = "resiroute-engine";     // resiroute.decision.workflow.SYSTEM_ACTOR
  function decide(recId, act, body) {
    const operator = (body.operator || "").trim();
    if (operator.length < 2) throw new Error(T("static.need_operator"));
    // As DecisionRegister: the engine never approves its own recommendations.
    if (operator.toLowerCase() === SYSTEM_ACTOR) throw new Error(T("static.engine_operator"));
    let rec = null;
    for (const r of Object.values(S.runs)) rec = rec || r.recommendations.find((x) => x.id === recId);
    if (!rec) throw new Error(T("static.unknown_rec", { id: recId }));
    const cur = withDecision(rec);
    if (cur.status !== "proposed") throw new Error(T(cur.status === "approved" ? "static.already_approved" : "static.already_rejected", { id: recId }));
    // As the API (ResiRouteService.decide): an approval needs a role, and a claimed role must
    // be competent (resiroute.decision.roles.check_role).
    if (act === "approve" && !body.role) throw new Error(T("static.role_refused", { id: recId }));
    if (body.role && Array.isArray(rec.approvers) && !rec.approvers.includes(body.role)) {
      throw new Error(T("static.role_refused", { id: recId }));
    }
    decisions[recId] = {
      status: act === "approve" ? "approved" : "rejected",
      decided_by: operator, decided_at: new Date(replayNow()).toISOString(), note: body.note || "",
      decided_role: body.role || "",
    };
    // The approver's role key (skkm, itfaiye, emniyet, ...) goes into the chain.
    appendAudit(operator, act, recId, body.role ? { note: body.note || "", role: body.role } : { note: body.note || "" });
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
  // Snapshots with outputs.cap_templates build the CAP message in the browser from the
  // approved closures the operator ticked. Kinds: alert, update, clear (all clear), cancel;
  // the last three reference the messages issued before in this tab.
  const xmlEsc = (v) => String(v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&apos;" }[c]));
  const issued = {};               // rid -> [{identifier, sent, sender, kind}]
  function capTemplate(rid, kind = "alert") {
    const r = S && S.runs[rid];
    const out = r && r.outputs;
    if (!out) return null;
    if (out.cap_templates) return out.cap_templates[kind] || null;
    return kind === "alert" ? out.cap_template || null : null;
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
  // The public CAP names the approving body (resiroute.dissemination.cap.approver_label), never
  // the operator: the name stays in the audit trail only.
  function approverLabel(alert) {
    const roles = (S && S.meta && S.meta.roles) || [];
    const key = alert.decided_role || (alert.approvers || [])[0];
    const role = roles.find((r) => r.key === key);
    return role ? role.label_en : "the competent authority";
  }
  function capClosedLinks(rid) {
    const r = S && S.runs[rid];
    const links = r && r.outputs && r.outputs.cap_closed_links;
    return Array.isArray(links) ? links : null;
  }
  const areaXml = (district, polygon) =>
    `    <area>\n      <areaDesc>${xmlEsc(district)}</areaDesc>\n      <polygon>${polygon}</polygon>\n    </area>`;
  // Same as the server: sender of the template, the issue time in +03:00.
  function capMessage(rid, recIds, operator, opts = {}) {
    const kind = opts.kind || "alert";
    const template = capTemplate(rid, kind);
    if (!template) throw new Error(T("static.cap_no_template"));
    const { items } = capItems(rid, recIds, operator);   // the issuer is named, but only in the audit
    const earlier = issued[rid] || [];
    if (kind !== "alert" && !earlier.length) throw new Error(T("cap.need_earlier"));
    const out = runOr404(rid).outputs;
    const sent = opts.sentAt || replayNow();
    const hours = opts.hours || DEFAULT_HOURS;
    const msgType = { alert: "Alert", update: "Update", clear: "Update", cancel: "Cancel" }[kind];
    const alert = approvedOf(rid, "public_alert")[0];
    const identifier = `RESIROUTE-${alert.scenario_id}-${alert.id}-${msgType}-${trtStamp(sent)}`;
    // Code-point order, as the server's sorted() (service._approved_alert) and the public SMS.
    const districts = [...new Set(items.map((r) => r.payload.district).filter(Boolean))].sort();
    const roads = uniq(items.map((r) => out.closures[r.id] && out.closures[r.id].name));
    const areas = out.cap_areas || {};
    const references = kind === "alert" ? "" : earlier.map((m) => `${m.sender},${m.identifier},${m.sent}`).join(" ");
    const values = {
      approver: xmlEsc(approverLabel(alert)), n: String(items.length), districts: xmlEsc(districts.join(", ")),
      roads: xmlEsc(roads.join(", ") || "—"), identifier: xmlEsc(identifier),
      sent: trtIso(sent), expires: trtIso(new Date(sent).getTime() + hours * 3600 * 1000),
      references: xmlEsc(references),
      areas: districts.filter((d) => areas[d]).map((d) => areaXml(d, areas[d])).join("\n"),
    };
    values.operator = values.approver;   // older snapshots: the placeholder was {{operator}}
    let xml = template.replace(/\{\{(approver|operator|n|districts|roads|identifier|sent|expires|references|areas)\}\}/g, (_, k) => values[k]);
    if (!references) xml = xml.replace(/\s*<references><\/references>/, "");
    const sender = (/<sender>([^<]*)<\/sender>/.exec(xml) || [])[1] || "";
    return { xml, identifier, sent: values.sent, sender, kind, items };
  }
  const renderCap = (rid, recIds, operator, opts) => capMessage(rid, recIds, operator, opts).xml;
  function logCap(rid, recIds, operator, opts) {
    const msg = capMessage(rid, recIds, operator, opts);
    appendAudit(operator.trim(), "issue_cap", rid,
      { recommendations: msg.items.map((r) => r.id), kind: msg.kind, identifier: msg.identifier });
    (issued[rid] ||= []).push({ identifier: msg.identifier, sent: msg.sent, sender: msg.sender, kind: msg.kind });
    return msg;
  }
  const issuedCaps = (rid) => (issued[rid] || []).slice();

  return {
    load, request, outputUrl, capTemplate, renderCap, capMessage, logCap, issuedCaps, blobUrl,
    capClosedLinks, previewPublic, trtClock, trtIso, now: replayNow,
    generatedAt: () => (S ? S.generated_at || null : null),
    runCount: () => (S ? Object.keys(S.runs).length : 0),
    // Hazards that appear in at least one pre-computed run of this scenario.
    hazardsFor: (scenarioId) => (S ? [...new Set(Object.values(S.runs)
      .filter((r) => r.scenario_id === scenarioId).flatMap((r) => r.hazards))] : null),
    _internals: { sha256, pyJson, verifyAudit, fillPublicSms },
  };
})();
