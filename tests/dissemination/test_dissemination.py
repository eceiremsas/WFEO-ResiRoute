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
    assert "{{n}} yol kapali" in template and "{{districts}} bolgesinde" in template
    assert "Ilce" not in template                        # districts are filled in later
    assert gsm7_length(template.replace("{{n}}", "100")) <= 160


def test_public_sms_template_is_filled_like_the_server_text(ctx):
    import dataclasses

    from resiroute.dissemination.sms import (
        fill_public_sms,
        public_alert_text,
        public_sms_template,
        sms_district,
    )

    _, _, reg = ctx
    alert = _first(reg, RecommendationKind.PUBLIC_ALERT)
    template = public_sms_template(alert)
    for names, n in ((["Beşiktaş"], 1), (["Kadıköy", "Üsküdar"], 2),
                     ([f"İlçe{i:02d}" for i in range(30)], 30), ([], 3)):
        one = dataclasses.replace(alert, payload={"districts": names, "closed_links": ["x"] * n})
        filled = fill_public_sms(template, [sms_district(d) for d in names], n)
        assert filled == public_alert_text(one)
        assert gsm7_length(filled) <= 160 and filled == to_gsm7(filled)
    assert fill_public_sms(template, ["Besiktas"], 1).startswith(
        "TATBIKAT - ResiRoute: Besiktas bolgesinde sel. 1 yol kapali.")
    assert " ilceniz bolgesinde" in fill_public_sms(template, [], 2)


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


def test_decision_book_uses_the_exercise_prefix_and_no_agency_alert(ctx, tmp_path):
    """The printed SMS is the public text (TATBIKAT - ResiRoute:), never an "AFAD UYARI"."""
    import inspect

    from resiroute.dissemination import decision_book
    from resiroute.dissemination.sms import PUBLIC_PREFIX

    _, run, _ = ctx
    source = inspect.getsource(decision_book)
    assert "UYARI" not in source and "AFAD" not in source
    assert decision_book.draft_public_sms(run.brief()).startswith(PUBLIC_PREFIX + " ")
    # No safety closure: no "0 yol kapali" draft, as on the server and in the browser.
    empty = {**run.brief(), "safety_closures": []}
    assert decision_book.draft_public_sms(empty) is None
    pdf = decision_book.build_decision_book([empty], tmp_path / "book.pdf")
    assert pdf.read_bytes().startswith(b"%PDF")


def test_public_texts_are_marked_as_an_exercise_and_name_no_agency(ctx):
    """A demonstrator must not impersonate an authority (e.g. AFAD) in public texts."""
    import dataclasses

    from resiroute.dissemination.sms import public_alert_text, public_sms_template

    net, _, reg = ctx
    alert = _first(reg, RecommendationKind.PUBLIC_ALERT)
    if alert.status.value == "proposed":
        reg.approve(alert.rec_id, "operator-1")
    for text in (public_alert_text(alert), public_sms_template(alert)):
        assert text.startswith("TATBIKAT - ResiRoute: ")
        assert "AFAD" not in text and text == to_gsm7(text)
    long = dataclasses.replace(alert, payload={**alert.payload, "closed_links": ["x"] * 999,
                                               "districts": [f"Ilce{i:02d}" for i in range(30)]})
    assert gsm7_length(public_alert_text(long)) <= 160

    xml = build_cap_alert(alert, net, EVENT_TIME)
    assert "AFAD" not in xml and "afad" not in xml
    root = ET.fromstring(xml.split("?>", 1)[1])
    ns = {"cap": CAP_NS}
    assert root.findtext("cap:sender", namespaces=ns) == "resiroute-demo@example.org"
    assert root.findtext("cap:status", namespaces=ns) == "Exercise"
    names = [i.findtext("cap:senderName", namespaces=ns) for i in root.findall("cap:info", ns)]
    assert names[0] == "İl Afet ve Acil Durum Müdürlüğü (tatbikat, örnek)"
    assert names[1] == "Provincial Disaster and Emergency Directorate (exercise, example)"
    assert all(n.endswith(")") for n in names)


def test_team_sms_names_vehicle_and_districts(ctx):
    from resiroute.dissemination.sms import team_move_text

    _, _, reg = ctx
    move = _first(reg, RecommendationKind.TEAM_MOVE)
    p = move.payload
    text = team_move_text(move)
    assert gsm7_length(text) <= 160 and text == to_gsm7(text)
    assert "_" not in text.split(":")[0]                     # no raw vehicle key
    assert to_gsm7(p["from_district"]) in text and to_gsm7(p["to_district"]) in text
    assert f"kavsak {p['to_node']}" in text and move.rec_id in text
