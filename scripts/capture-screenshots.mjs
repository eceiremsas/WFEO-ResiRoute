#!/usr/bin/env node
/*
 * Captures the README screenshots of the operator dashboard.
 *
 *   resiroute static-demo                       # make sure the snapshot is current
 *   python -m http.server 8010 --directory src/resiroute/web
 *   node scripts/capture-screenshots.mjs [chrome-path] [base-url]
 *
 * Uses the Chrome DevTools Protocol through Node's built-in WebSocket (Node >= 22), waits until
 * the map has actually drawn the road network, then writes PNG files to docs/assets/.
 */
import { spawn } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const CHROME = process.argv[2] || process.env.CHROME || "google-chrome";
const BASE = process.argv[3] || "http://localhost:8010/";
const PORT = 9333;
const OUT = new URL("../docs/assets/", import.meta.url);

const SHOTS = [
  { file: "dashboard.png", hash: "vehicle=ambulance_2x4&link=L0707h", width: 1600, height: 1000 },
  { file: "dashboard-car.png", hash: "vehicle=car&link=L0707h", width: 1600, height: 1000 },
  { file: "dashboard-validation.png", hash: "tab=validation", width: 1600, height: 1000 },
  { file: "dashboard-mobile.png", hash: "", width: 430, height: 900, mobile: true },
];

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const chrome = spawn(CHROME, [
  "--headless=new", "--hide-scrollbars", "--disable-gpu", `--remote-debugging-port=${PORT}`,
  `--user-data-dir=${join(tmpdir(), "resiroute-shots")}`, "--no-first-run", "about:blank",
], { stdio: "ignore" });

async function target() {
  for (let i = 0; i < 50; i++) {
    try {
      const list = await (await fetch(`http://127.0.0.1:${PORT}/json`)).json();
      const page = list.find((t) => t.type === "page");
      if (page) return page.webSocketDebuggerUrl;
    } catch (_) { /* not up yet */ }
    await sleep(200);
  }
  throw new Error("Chrome did not start");
}

const ws = new WebSocket(await target());
await new Promise((r) => ws.addEventListener("open", r, { once: true }));
let seq = 0;
const pending = new Map();
ws.addEventListener("message", (ev) => {
  const msg = JSON.parse(ev.data);
  if (msg.id && pending.has(msg.id)) {
    pending.get(msg.id)(msg);
    pending.delete(msg.id);
  }
});
const send = (method, params = {}) => new Promise((resolve, reject) => {
  const id = ++seq;
  pending.set(id, (m) => (m.error ? reject(new Error(m.error.message)) : resolve(m.result)));
  ws.send(JSON.stringify({ id, method, params }));
});
const evaluate = async (expression) =>
  (await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true })).result.value;

mkdirSync(OUT, { recursive: true });
for (const shot of SHOTS) {
  await send("Emulation.setDeviceMetricsOverride", {
    width: shot.width, height: shot.height, deviceScaleFactor: shot.mobile ? 2 : 1, mobile: !!shot.mobile,
  });
  await send("Page.navigate", { url: "about:blank" });
  await send("Page.navigate", { url: `${BASE}#${shot.hash}` });
  const ready = `(() => {
    if (typeof state === "undefined" || !state.map || !state.brief) return false;
    if (!state.map.loaded() || !state.map.areTilesLoaded()) return false;
    if (state.map.querySourceFeatures("links").length === 0) return false;
    const want = new URLSearchParams(location.hash.slice(1)).get("link");
    return !want || state.selectedLink === want;
  })()`;
  let ok = false;
  for (let i = 0; i < 240 && !ok; i++) {
    ok = await evaluate(ready).catch(() => false);
    if (!ok) await sleep(500);
  }
  if (!ok) throw new Error(`${shot.file}: dashboard did not become ready`);
  await sleep(1500);
  const { data } = await send("Page.captureScreenshot", { format: "png" });
  writeFileSync(new URL(shot.file, OUT), Buffer.from(data, "base64"));
  console.log(`wrote docs/assets/${shot.file}`);
}

ws.close();
chrome.kill();
