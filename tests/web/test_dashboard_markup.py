"""Operator dashboard structure: what the operator sees first and what guards a decision."""

import json
import re
from pathlib import Path

from resiroute.decision.roles import ROLES

WEB = Path(__file__).resolve().parents[2] / "src" / "resiroute" / "web"
HTML = (WEB / "index.html").read_text(encoding="utf-8")
APP = (WEB / "app.js").read_text(encoding="utf-8")


def load_dictionary() -> dict:
    text = (WEB / "i18n.js").read_text(encoding="utf-8")
    return json.loads(re.search(r"/\*I18N-BEGIN\*/(.*?)/\*I18N-END\*/", text, re.S).group(1))


def js_list(name: str) -> list[str]:
    m = re.search(rf"const {name} = \[(.*?)\];", APP, re.S)
    assert m, name
    return re.findall(r'"([^"]+)"', m.group(1))


def test_headline_comes_before_the_details_on_the_decision_tab():
    tab = HTML[HTML.index('id="tab-decision"'):]
    assert tab.index('id="headline"') < tab.index('id="kpi"') < tab.index('id="queue"')
    assert 'id="expert"' in tab  # jargon lives in a collapsed expert panel


def test_wallet_is_an_extra_not_a_main_tab():
    assert 'data-tab="wallet"' not in HTML
    extras = HTML[HTML.index('id="extras"'):]
    assert extras.index('id="wallet"') < extras.index("</details>")


def test_decisions_need_name_role_and_a_modal_confirm():
    for el in ('id="operator"', 'id="role"', 'id="toasts"', '<dialog class="confirm" id="confirm"',
               'id="confirm-word"', 'id="confirm-ok"', 'id="confirm-cancel"'):
        assert el in HTML, el
    d = load_dictionary()
    # The fallback list (older snapshots) is the backend's list, in the same order.
    assert js_list("ROLES_FALLBACK") == list(ROLES)
    for role in ROLES:
        assert f"role.{role}" in d["tr"] and f"role.{role}" in d["en"], role
    assert d["tr"]["dlg.word"] != d["en"]["dlg.word"]  # typed word follows the language


def test_queue_groups_put_ambulance_moves_first_and_name_an_authority():
    order = js_list("GROUP_ORDER")
    assert order[0] == "ambulance" and "public_alert" in order[:2]
    d = load_dictionary()
    for g in order:
        assert f"queue.group.{g}" in d["en"], g


def test_care_facilities_are_listed_first():
    assert js_list("FACILITY_ORDER")[:3] == ["hospital", "dialysis", "care_home"]


def test_vehicle_labels_use_4x2():
    d = load_dictionary()
    assert not any("2x4" in v for lang in d.values() for v in lang.values())
    assert '.replace("2x4", "4x2")' in APP  # older snapshots are normalised on display


def test_coverage_gains_are_shown_in_points_and_counters_say_pending():
    assert 'const pts = (x) => t("unit.points"' in APP
    assert "pct(m.coverage_gain)" not in APP and "pct(p.coverage_gain)" not in APP
    assert 'queue.pending_of' in APP


def test_a_role_mismatch_blocks_the_approval():
    # The approve paths check the role and return before any request is sent.
    assert "if (!roleOk(r, who))" in APP and "items.filter((r) => !roleOk(r, who))" in APP
    assert "approvers" in APP and "role: who.role" in APP
    static = (WEB / "static-api.js").read_text(encoding="utf-8")
    assert "static.role_refused" in static


def test_legend_and_expert_panel_read_the_status_thresholds():
    d = load_dictionary()
    for lang in ("tr", "en"):
        for key in ("legend.closed", "legend.likely", "expert.method"):
            assert "{civ}" in d[lang][key] or key == "legend.closed", (lang, key)
            assert "{closed}" in d[lang][key] or key == "legend.likely", (lang, key)
            assert not re.search(r"0[.,]3", d[lang][key]), (lang, key)
    assert "status_thresholds" in APP
    assert 'data-i18n="legend.likely"' not in HTML and 'id="legend-likely"' in HTML


def test_selector_and_ladder_show_all_eight_classes_including_the_pedestrian():
    from resiroute.core.vehicles import VEHICLE_CLASSES

    assert sorted(js_list("VEHICLES")) == sorted(VEHICLE_CLASSES)
    assert "const MAP_VEHICLES = VEHICLES;" in APP and "const LADDER_VEHICLES = VEHICLES;" in APP
