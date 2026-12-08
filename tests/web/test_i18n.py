"""Interface language (contract C11): web/i18n.js holds {tr, en} with identical keys."""

import json
import re
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parents[2] / "src" / "resiroute" / "web"
PLACEHOLDER = re.compile(r"\{(\w+)\}")


def load_dictionary() -> dict:
    text = (WEB / "i18n.js").read_text(encoding="utf-8")
    m = re.search(r"/\*I18N-BEGIN\*/(.*?)/\*I18N-END\*/", text, re.S)
    assert m, "i18n.js must keep the dictionary between I18N-BEGIN and I18N-END"
    return json.loads(m.group(1))


@pytest.fixture(scope="module")
def d():
    return load_dictionary()


def test_languages_and_key_parity(d):
    assert set(d) == {"tr", "en"}
    assert set(d["tr"]) == set(d["en"])
    assert len(d["en"]) > 100


def test_values_are_complete_and_placeholders_match(d):
    for key in d["en"]:
        tr, en = d["tr"][key], d["en"][key]
        assert isinstance(tr, str) and tr.strip(), key
        assert isinstance(en, str) and en.strip(), key
        assert set(PLACEHOLDER.findall(tr)) == set(PLACEHOLDER.findall(en)), key


def test_english_has_no_turkish_letters(d):
    # Turkish place names are allowed; UI words must be English.
    allowed = {"pattern.south_frontal", "pattern.north_convective"}
    for key, en in d["en"].items():
        if key not in allowed:
            assert not re.search(r"[ğışĞİŞ]", en), (key, en)


def _used_keys() -> set[str]:
    app = (WEB / "app.js").read_text(encoding="utf-8")
    static = (WEB / "static-api.js").read_text(encoding="utf-8")
    html = (WEB / "index.html").read_text(encoding="utf-8")
    keys = set(re.findall(r"\bt\(\s*\"([\w.]+)\"", app))
    keys |= set(re.findall(r"\bT\(\s*\"([\w.]+)\"", static))
    # Keys chosen by a ternary: t(cond ? "a" : "b")
    keys |= set(re.findall(r"\?\s*\"([a-z_]+\.[\w.]+)\"\s*:\s*\"[\w.]+\"", app + static))
    keys |= set(re.findall(r"\?\s*\"[\w.]+\"\s*:\s*\"([a-z_]+\.[\w.]+)\"", app + static))
    # [title, format] pairs in the outputs list
    keys |= set(re.findall(r"\[\"(outputs\.[\w.]+)\"", app))
    keys |= set(re.findall(r"\"(validation\.[\w.]+)\"", app))
    keys |= set(re.findall(r'data-i18n="([\w.]+)"', html))
    for spec in re.findall(r'data-i18n-attr="([^"]+)"', html):
        keys |= {pair.split(":")[1] for pair in spec.split(";")}
    return keys


def test_every_key_used_by_the_interface_exists(d):
    used = _used_keys()
    assert len(used) > 80
    missing = sorted(k for k in used if k not in d["en"])
    assert not missing, missing


def test_dynamic_key_families_cover_known_values(d):
    for prefix, values in {
        "status": ["closed", "likely_closed", "no_known_obstruction"],
        "kind": ["team_move", "civil_closure", "emergency_corridor", "reopen_candidate",
                 "public_alert"],
        "hydro": ["underpass", "sag", "street", "torrent"],
        "service": ["ambulance", "fire"],
        "service.short": ["ambulance", "fire"],
        "pattern": ["uniform", "north_convective", "south_frontal"],
        "drainage": ["working", "pump_failure"],
        "soil": ["wet", "dry"],
        "ist.status": ["hit", "miss", "excluded"],
        "ist.layer": ["network", "links", "flooded_points", "gauges", "peak_share", "teams",
                      "forecast"],
        "ist.status_code": ["not_run_no_dem", "not_run_no_teams", "not_run_no_forecast",
                            "not_run_synthetic_only"],
        "provenance.short": ["measured", "simulated", "synthetic"],
    }.items():
        for v in values:
            assert f"{prefix}.{v}" in d["en"], f"{prefix}.{v}"


def test_dashboard_script_has_no_hard_coded_turkish():
    app = (WEB / "app.js").read_text(encoding="utf-8")
    assert not re.search(r"[çğıöşüÇĞİÖŞÜ]", app)


def test_language_toggle_and_script_order():
    html = (WEB / "index.html").read_text(encoding="utf-8")
    assert 'data-lang="tr"' in html and 'data-lang="en"' in html
    assert html.index('src="i18n.js"') < html.index('src="static-api.js"') < html.index(
        'src="app.js"')
    js = (WEB / "i18n.js").read_text(encoding="utf-8")
    assert 'get("lang")' in js and 'startsWith("tr")' in js


def test_synthetic_validation_does_not_name_the_measured_event(d):
    """The synthetic Validation tab must not borrow the date of the measured Istanbul case."""
    for lang in ("tr", "en"):
        for key in ("validation.a_metric", "validation.b_metric", "validation.c_metric",
                    "validation.d_metric", "validation.e_metric"):
            assert not re.search(r"13|Ekim|October", d[lang][key]), (lang, key)
    assert "synthetic replay" in d["en"]["validation.b_metric"]
