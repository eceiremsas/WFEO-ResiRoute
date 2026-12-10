"""Optional live forecast in the measured Istanbul view (web/live-forecast.js)."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parents[2] / "src" / "resiroute" / "web"

NODE_CHECK = r"""
const L = require(process.argv[process.argv.length - 1]);
const gauges = [
  { id: "A", name: "A", district: "D", lat: 41.1, lon: 29.0, peak_mm: 100 },
  { id: "B", name: "B", district: "D", lat: 41.1, lon: 29.0, peak_mm: 50 },
  { id: "C", name: "C", district: "D", lat: 41.2, lon: 29.1, peak_mm: null },
];
const hours = (vals) => ({
  time: vals.map((_, i) => new Date(Date.UTC(2026, 11, 11, 0) + i * 3600e3).toISOString().slice(0, 16)),
  precipitation: vals,
});
const a = Array(72).fill(0); a[12] = 4; a[13] = 6; a[14] = 10;   // 20 mm in 12:00-15:00Z
const c = Array(72).fill(1); c[20] = null;                        // one missing hour
c[30] = -0.03; c[31] = -0.03; c[32] = -0.03;                      // rounding: read as 0 mm
const json = [{ latitude: 41, longitude: 29, hourly: hours(a) }, { latitude: 41.25, longitude: 29, hourly: hours(c) }];
const now = Date.UTC(2026, 11, 11, 9, 40);
const s = L.summarize(json, gauges, now);
let mismatch = null;
try { L.summarize(json.slice(0, 1), gauges, now); } catch (e) { mismatch = e.message; }
const failing = L.fetchForecast(gauges, { fetchImpl: async () => ({ ok: false, status: 503 }), now })
  .then(() => "resolved", (e) => e.message);
failing.then((err) => console.log(JSON.stringify({
  url: L.buildUrl(gauges), start: s.window_start, prov: s.provenance, rows: s.rows, top: s.top.id,
  incomplete: s.incomplete, mismatch, err,
})));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js not installed")
def test_summary_peaks_missing_hours_and_failures():
    out = subprocess.run(["node", "-e", NODE_CHECK, str(WEB / "live-forecast.js")],
                         capture_output=True, text=True, check=True, timeout=60)
    r = json.loads(out.stdout)
    assert "latitude=41.1000,41.2000" in r["url"] and "ecmwf_ifs025" in r["url"]
    assert r["start"] == "2026-12-11T09:00:00.000Z" and r["prov"] == "simulated"
    a, b, c = r["rows"]
    assert a["max3_mm"] == 20 and a["max3_start"] == "2026-12-11T12:00:00.000Z"
    assert a["share_of_event_peak"] == 0.2 and b["share_of_event_peak"] == 0.4
    assert c["share_of_event_peak"] is None                 # no event peak, no ratio
    assert c["missing_hours"] == 1 and c["total48_mm"] is None   # missing is never dry
    assert c["total24_mm"] is None and c["max3_mm"] == 3
    assert r["top"] == "A" and r["incomplete"] == 1
    assert "expected 2" in r["mismatch"] and r["err"] == "HTTP 503"


def test_dashboard_loads_it_and_every_key_is_translated():
    html = (WEB / "index.html").read_text(encoding="utf-8")
    assert '<script src="live-forecast.js"></script>' in html
    assert html.index("live-forecast.js") < html.index('src="app.js"')
    i18n = (WEB / "i18n.js").read_text(encoding="utf-8")
    keys = re.findall(r'"(ist\.live\.[a-z0-9]+)"', i18n)
    assert keys and all(keys.count(k) == 2 for k in set(keys))   # once in tr, once in en
    app = (WEB / "app.js").read_text(encoding="utf-8")
    used = set(re.findall(r'"(ist\.live\.[a-z0-9]+)"', app + html))
    assert used <= set(keys)


def test_pages_workflow_publishes_every_local_file_the_dashboard_loads():
    """The Pages build copies an explicit file list; a file missing there is a 404 online."""
    root = WEB.parents[2]
    workflow = (root / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
    html = (WEB / "index.html").read_text(encoding="utf-8")
    local = [p for p in re.findall(r'(?:src|href)="([^"#:]+)"', html)
             if not p.startswith(("demo/", "vendor/"))]
    assert local, "no local files found in index.html"
    for name in local:
        assert f"src/resiroute/web/{name}" in workflow, f"{name} is not copied to the site"
