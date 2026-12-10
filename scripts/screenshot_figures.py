"""Screenshots of the operator dashboard for the written submission (figures 4 and 5).

Run with a Python that has Playwright and Chromium installed (not a project dependency)::

    resiroute static-demo --out <copy-of-src/resiroute/web>/demo    # fresh snapshot, in a copy
    python -m http.server 8010 --directory <copy-of-src/resiroute/web>
    python scripts/screenshot_figures.py [base-url]                # default http://localhost:8010/

Build the snapshot into a *copy* of ``src/resiroute/web`` so that the committed generated files
(``snapshot.js``, ``istanbul.js``, ``karar-kitabi.pdf``) stay as the last regeneration left them.

Writes, at 1440 px CSS width and device scale factor 2 (2880 px PNG):

* ``docs/submission/figures/dashboard-ambulance.png`` and ``docs/assets/dashboard.png``: the 4x2
  ambulance view with the flooded sag L0605v selected (its depth ladder open);
* ``docs/submission/figures/dashboard-approval.png``: the approval queue with the operator name
  filled in and the three ambulance moves approved, next to the outputs panel after approval.

Everything shown is synthetic demonstration data; the dashboard labels it so on screen.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "docs" / "submission" / "figures"
ASSETS = ROOT / "docs" / "assets"
BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8010/"
WIDTH, HEIGHT, SCALE = 1440, 900, 2
APPROVAL_HEIGHT = 1150    # taller window: more of the queue and the outputs in one view
LINK = "L0605v"            # a sag: likely closed for the 4x2 ambulance, open for a large SUV
OPERATOR = "Duty officer (demo)"
# The competent role per queue group (resiroute.decision.roles); any other role is refused.
ROLE_AMBULANCE = "skkm"    # Provincial Health EMS command (SKKM, 112)
ROLE_CLOSURE = "emniyet"   # traffic police (with IBB Transport) on city roads
ROLE_ALERT = "valilik"     # Governorship / AFAD

READY = """() => {
  if (typeof state === "undefined" || !state.map || !state.brief) return false;
  if (!state.map.loaded()) return false;
  if (state.map.querySourceFeatures("links").length === 0) return false;
  const want = new URLSearchParams(location.hash.slice(1)).get("link");
  return !want || state.selectedLink === want;
}"""


def open_dashboard(page: Page, hash_: str) -> None:
    page.goto("about:blank")
    page.goto(f"{BASE}#{hash_}")
    page.wait_for_function(READY, timeout=120_000, polling=500)
    page.wait_for_timeout(1500)          # let the map finish its fade-in


def ambulance_view(page: Page) -> None:
    open_dashboard(page, f"lang=en&vehicle=ambulance_2x4&link={LINK}")
    for out in (FIG / "dashboard-ambulance.png", ASSETS / "dashboard.png"):
        page.screenshot(path=str(out))
        print(f"wrote {out.relative_to(ROOT)}")


def approval_view(page: Page, tmp: Path) -> None:
    page.set_viewport_size({"width": WIDTH, "height": APPROVAL_HEIGHT})
    open_dashboard(page, "lang=en&vehicle=ambulance_2x4")
    page.fill("#operator", OPERATOR)
    page.select_option("#role", ROLE_AMBULANCE)
    # The ambulance moves, as one group.
    page.click('li.group[data-group="ambulance"] button.group-approve')
    page.click("#confirm-ok")
    page.wait_for_selector('li.group[data-group="ambulance"] li[data-status="approved"]')
    # One safety closure, then the public alert (typed confirmation), each by its own role.
    page.select_option("#role", ROLE_CLOSURE)
    page.locator('li.group[data-group="civil_closure"] button[data-act="approve"]').first.click()
    page.wait_for_selector('li.group[data-group="civil_closure"] li[data-status="approved"]')
    page.select_option("#role", ROLE_ALERT)
    page.click('li.group[data-group="public_alert"] button[data-act="approve"]')
    page.fill("#confirm-word", "CONFIRM")
    page.click("#confirm-ok")
    page.wait_for_selector('li.group[data-group="public_alert"] li[data-status="approved"]')
    page.wait_for_timeout(800)
    page.evaluate("document.getElementById('toasts').innerHTML = ''")
    css_width = page.locator("#panel").bounding_box()["width"]
    page.evaluate("""() => {
      const panel = document.getElementById('panel');
      const title = document.getElementById('queue-title');
      panel.scrollTop += title.getBoundingClientRect().top - panel.getBoundingClientRect().top - 70;
    }""")
    page.wait_for_timeout(300)
    queue = tmp / "queue.png"
    page.locator("#panel").screenshot(path=str(queue))
    page.click("#tab-btn-outputs")
    page.wait_for_timeout(800)
    page.evaluate("document.getElementById('panel').scrollTop = 0")
    page.wait_for_timeout(300)
    outputs = tmp / "outputs.png"
    page.locator("#panel").screenshot(path=str(outputs))
    compose(page, tmp, [queue, outputs],
            ["1. Approval queue: ambulance moves (SKKM), one closure (Police) and the "
             "public alert (Governorship / AFAD) approved, each by its competent role",
             "2. Outputs panel after approval"],
            FIG / "dashboard-approval.png", css_width)


def compose(page: Page, tmp: Path, shots: list[Path], captions: list[str], out: Path,
            css_width: float) -> None:
    """Place panel screenshots side by side on one page and capture that page."""
    cells = "".join(
        f'<figure><figcaption>{c}</figcaption><img src="{s.as_uri()}"></figure>'
        for s, c in zip(shots, captions, strict=True))
    w = round(css_width)
    style = (
        "body{margin:0;padding:16px;background:#fff;font:15px 'Segoe UI',Arial,sans-serif;"
        "width:max-content}div{display:flex;gap:20px;align-items:flex-start}"
        "figure{margin:0}figcaption{font-weight:600;margin:0 0 8px;width:" + f"{w}px}}"
        "img{display:block;width:" + f"{w}px;" + "border:1px solid #bbb}"
        "p{margin:10px 0 0;color:#444;font-size:13px}")
    html = (f"<!doctype html><meta charset=utf-8><style>{style}</style><div>{cells}</div>"
            "<p>Synthetic demonstration data (ResiRoute static dashboard). "
            "Nothing leaves the system without a named person's approval.</p>")
    src = tmp / "compose.html"
    src.write_text(html, encoding="utf-8")
    page.goto(src.as_uri())
    page.wait_for_load_state("load")
    page.locator("body").screenshot(path=str(out))
    print(f"wrote {out.relative_to(ROOT)}")


def main() -> int:
    FIG.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw, tempfile.TemporaryDirectory() as tmp:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT},
                                device_scale_factor=SCALE, locale="en-GB")
        ambulance_view(page)
        approval_view(page, Path(tmp))
        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
