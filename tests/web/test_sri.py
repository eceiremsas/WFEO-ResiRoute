"""The dashboard loads nothing from the internet; bundled assets keep their pinned hashes.

MapLibre GL JS 4.7.1 and the Fira Sans fonts are served from web/vendor/ so that the dashboard
works in an operations room without internet. The MapLibre files must equal the published npm
release (unpkg.com/maplibre-gl@4.7.1): their SHA-384 hashes are pinned here, so a modified vendor
copy fails this test. index.html carries no integrity attribute for these same-origin files,
because Chrome cannot check one on file:// and would then refuse to load MapLibre.
"""

import base64
import hashlib
import re
from pathlib import Path

WEB = Path(__file__).resolve().parents[2] / "src" / "resiroute" / "web"


def _sri(path: Path) -> str:
    return "sha384-" + base64.b64encode(hashlib.sha384(path.read_bytes()).digest()).decode()


def test_no_external_scripts_styles_or_fonts():
    html = (WEB / "index.html").read_text(encoding="utf-8")
    assert not re.findall(r"<(?:script|link)\b[^>]*\b(?:src|href)=\"https?://", html)
    css = (WEB / "app.css").read_text(encoding="utf-8")
    fonts = (WEB / "vendor" / "fonts" / "fonts.css").read_text(encoding="utf-8")
    assert "http" not in css and "http" not in fonts
    for name in re.findall(r"url\(([^)]+)\)", fonts):
        assert (WEB / "vendor" / "fonts" / name).is_file(), name
    assert (WEB / "vendor" / "fonts" / "OFL.txt").is_file()
    assert (WEB / "vendor" / "maplibre" / "LICENSE.txt").is_file()


PINNED = {
    "vendor/maplibre/maplibre-gl.js":
        "sha384-SYKAG6cglRMN0RVvhNeBY0r3FYKNOJtznwA0v7B5Vp9tr31xAHsZC0DqkQ/pZDmj",
    "vendor/maplibre/maplibre-gl.css":
        "sha384-MinO0mNliZ3vwppuPOUnGa+iq619pfMhLVUXfC4LHwSCvF9H+6P/KO4Q7qBOYV5V",
}


def test_bundled_maplibre_matches_its_pinned_hash():
    html = (WEB / "index.html").read_text(encoding="utf-8")
    tags = re.findall(r"<(?:script|link)\b[^>]*vendor/maplibre/[^>]*>", html)
    assert len(tags) == 2  # MapLibre JS and CSS
    for tag in tags:
        src = re.search(r'(?:src|href)="(vendor/maplibre/[^"]+)"', tag).group(1)
        assert "integrity=" not in tag, "SRI on a same-origin file breaks file:// in Chrome"
        assert _sri(WEB / src) == PINNED[src], src
