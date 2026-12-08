"""Pinned third-party assets in the dashboard carry Subresource Integrity hashes."""

import re
from pathlib import Path

WEB = Path(__file__).resolve().parents[2] / "src" / "resiroute" / "web"
# Google Fonts serves browser-specific CSS, so it cannot carry a fixed integrity hash.
DYNAMIC = ("https://fonts.googleapis.com/",)


def test_external_scripts_and_styles_have_sri():
    html = (WEB / "index.html").read_text(encoding="utf-8")
    tags = re.findall(r"<(?:script|link)\b[^>]*\b(?:src|href)=\"https://[^>]*>", html)
    # Resources that execute or style the page; preconnect hints load nothing.
    loaded = [t for t in tags if t.startswith("<script") or 'rel="stylesheet"' in t]
    pinned = [t for t in loaded if not any(d in t for d in DYNAMIC)]
    assert len(pinned) >= 2  # MapLibre JS and CSS
    for tag in pinned:
        assert re.search(r'integrity="sha384-[A-Za-z0-9+/]{64}"', tag), tag
        assert 'crossorigin="anonymous"' in tag, tag
        assert re.search(r"@\d+\.\d+\.\d+/", tag), f"unpinned version: {tag}"
