import json
import xml.etree.ElementTree as ET
from datetime import timedelta

import pytest

from resiroute.decision import DecisionError, DecisionRegister, RecommendationKind
from resiroute.demo_data import EVENT_TIME, demo_library
from resiroute.dissemination import (
    build_cap_alert,
    build_cifs_json,
    build_cifs_xml,
    build_decision_book,
    closure_sms,
    facilities_layer,
    links_layer,
    public_alert_sms,
    stations_layer,
    team_move_sms,
    to_gsm7,
    validate_cap,
)
from resiroute.dissemination.cap import CAP_NS
from resiroute.dissemination.sms import gsm7_length
from resiroute.hazards import FloodPlugin
from resiroute.network.demo import build_demo_network
from resiroute.pipeline import register_recommendations, run_scenario


@pytest.fixture(scope="module")
def ctx():
    net = build_demo_network()
    s = demo_library().find(50, 180, "north_convective", "working", "wet")
    run = run_scenario(net, [FloodPlugin(s, EVENT_TIME - timedelta(minutes=5), n_samples=150)],
                       EVENT_TIME, s.scenario_id, s.describe_tr(), scenario_meta=s.to_dict())
    reg = DecisionRegister()
    register_recommendations(run, reg)
    return net, run, reg


def _first(reg, kind):
    return next(r for r in reg.all() if r.kind is kind)


def test_unapproved_decisions_cannot_be_disseminated(ctx):
    net, _, reg = ctx
    alert = _first(reg, RecommendationKind.PUBLIC_ALERT)
    if alert.status.value == "proposed":
        with pytest.raises(DecisionError):
            build_cap_alert(alert, net, EVENT_TIME)
        with pytest.raises(DecisionError):
            public_alert_sms(alert)


def test_cap_alert_is_valid_and_multilingual(ctx):
    net, _, reg = ctx
    alert = _first(reg, RecommendationKind.PUBLIC_ALERT)
    if alert.status.value == "proposed":
        reg.approve(alert.rec_id, "operator-1")
    xml = build_cap_alert(alert, net, EVENT_TIME)
    assert validate_cap(xml) == []
    root = ET.fromstring(xml.split("?>", 1)[1])
    ns = {"cap": CAP_NS}
    langs = [i.findtext("cap:language", namespaces=ns) for i in root.findall("cap:info", ns)]
    assert langs == ["tr-TR", "en-US", "ar", "fa-IR"]
    assert root.findtext("cap:status", namespaces=ns) == "Exercise"
    assert "güvenli" not in xml.lower() and "safe" not in xml.lower()
    with pytest.raises(ValueError):
        build_cap_alert(alert, net, EVENT_TIME.replace(tzinfo=None))


def test_validate_cap_reports_problems():
    bad = f'<alert xmlns="{CAP_NS}"><identifier>x</identifier></alert>'
    problems = validate_cap(bad)
    assert "missing alert/sender" in problems and "no info block" in problems


def test_waze_cifs_from_approved_closures(ctx):
    net, _, reg = ctx
    closures = [r for r in reg.all() if r.kind is RecommendationKind.CIVIL_CLOSURE][:3]
    for c in closures:
        if c.status.value == "proposed":
            reg.approve(c.rec_id, "operator-1")
    feed = json.loads(build_cifs_json(closures, net, EVENT_TIME))
    assert len(feed["incidents"]) == len(closures)
    inc = feed["incidents"][0]
    assert inc["type"] == "ROAD_CLOSED" and inc["direction"] == "BOTH_DIRECTIONS"
    assert len(inc["polyline"].split()) >= 4
    xml = build_cifs_xml(closures, net, EVENT_TIME)
    assert ET.fromstring(xml.split("?>", 1)[1]).tag == "incidents"


def test_sms_fits_one_gsm7_segment(ctx):
    _, _, reg = ctx
    alert = _first(reg, RecommendationKind.PUBLIC_ALERT)
    sms = public_alert_sms(alert)
    assert gsm7_length(sms) <= 160
    assert sms == to_gsm7(sms)
    move = _first(reg, RecommendationKind.TEAM_MOVE)
    reg.approve(move.rec_id, "operator-1")
    assert gsm7_length(team_move_sms(move)) <= 160
    closures = reg.approved(RecommendationKind.CIVIL_CLOSURE)
    assert gsm7_length(closure_sms(closures)) <= 160


def test_gsm7_transliteration():
    assert to_gsm7("Şişli, Ağaçlı, İğdır") == "Sisli, Agacli, Igdir"
    assert to_gsm7("Üsküdar Çekmeköy") == "Üsküdar Çekmeköy"


def test_geojson_layers(ctx):
    net, run, _ = ctx
    links = links_layer(net, run.passability, "ambulance_2x4")
    assert links["type"] == "FeatureCollection"
    assert len(links["features"]) == len(net.links)
    lon, lat = links["features"][0]["geometry"]["coordinates"][0]
    assert 28 < lon < 30 and 40 < lat < 42
    fac = facilities_layer(net, run.impacted["ambulance"].covered,
                           run.impacted["ambulance"].times_s)
    assert all("covered" in f["properties"] for f in fac["features"])
    st = stations_layer(net, run.relocation["ambulance"].positions_after)
    assert any(f["properties"].get("moved") for f in st["features"]) == bool(
        run.relocation["ambulance"].moves)


def test_decision_book_pdf(ctx, tmp_path):
    _, run, _ = ctx
    out = build_decision_book([run.brief(), run.brief()], tmp_path / "book.pdf")
    data = out.read_bytes()
    assert data.startswith(b"%PDF") and len(data) > 5000


def test_cap_template_needs_no_approval_and_carries_placeholders(ctx):
    import dataclasses

    from resiroute.decision import DecisionStatus
    from resiroute.dissemination import build_cap_template

    net, _, reg = ctx
    alert = dataclasses.replace(_first(reg, RecommendationKind.PUBLIC_ALERT),
                                status=DecisionStatus.PROPOSED, decided_by=None)
    template = build_cap_template(alert, net, EVENT_TIME)
    root = ET.fromstring(template.split("?>", 1)[1])
    ns = {"cap": CAP_NS}
    assert root.findtext("cap:note", namespaces=ns).startswith("Approved by {{operator}};")
    for info in root.findall("cap:info", ns):
        assert "{{districts}}" in info.findtext("cap:headline", namespaces=ns)
        assert "{{n}}" in info.findtext("cap:description", namespaces=ns)
        assert info.findtext("cap:area/cap:areaDesc", namespaces=ns) == "{{districts}}"
    with pytest.raises(DecisionError):
        build_cap_alert(alert, net, EVENT_TIME)


def test_public_sms_keeps_count_and_advice_with_many_districts(ctx):
    import dataclasses

    from resiroute.dissemination.sms import public_alert_text, public_sms_template

    _, _, reg = ctx
    alert = _first(reg, RecommendationKind.PUBLIC_ALERT)
    many = [f"Ilce{i:02d}" for i in range(30)]
    big = dataclasses.replace(alert, payload={**alert.payload, "districts": many,
                                              "closed_links": ["x"] * 7})
    text = public_alert_text(big)
    assert gsm7_length(text) <= 160
    assert " vd. " in text and " 7 yol kapali" in text and text.endswith("Acil: 112")
    template = public_sms_template(big)
    assert "{{n}} yol kapali" in template
    assert gsm7_length(template.replace("{{n}}", "100")) <= 160


def test_decision_book_sms_is_the_public_alert_text(ctx):
    from resiroute.dissemination.decision_book import draft_public_sms
    from resiroute.dissemination.sms import public_alert_text

    _, run, reg = ctx
    alert = _first(reg, RecommendationKind.PUBLIC_ALERT)
    assert draft_public_sms(run.brief()) == public_alert_text(alert)
    many = {**run.brief(), "safety_closures": [
        {"district": f"Ilce{i:02d}", "link_id": f"L{i}"} for i in range(30)]}
    text = draft_public_sms(many)
    assert gsm7_length(text) <= 160 and "30 yol kapali" in text and text.endswith("Acil: 112")
