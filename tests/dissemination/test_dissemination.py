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
    assert all(i["description"].startswith("TATBİKAT / EXERCISE (ResiRoute): ")
               for i in feed["incidents"])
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
    assert gsm7_length(team_move_sms(move, ctx[0])) <= 160
    closures = reg.approved(RecommendationKind.CIVIL_CLOSURE)
    texts = closure_sms(closures, ctx[0])
    assert len(texts) == len(closures)
    assert all(gsm7_length(t) <= 160 and t == to_gsm7(t) for t in texts)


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
    # Population cells carry their head count for the public-alert recipient estimate.
    cells = [f["properties"] for f in fac["features"] if f["properties"]["kind"] == "population"]
    assert cells and all(c["population"] > 0 for c in cells)
    assert all("population" not in f["properties"] for f in fac["features"]
               if f["properties"]["kind"] != "population")
    st = stations_layer(net, run.relocation["ambulance"].positions_after)
    assert any(f["properties"].get("moved") for f in st["features"]) == bool(
        run.relocation["ambulance"].moves)


def test_decision_book_pdf(ctx, tmp_path):
    _, run, _ = ctx
    out = build_decision_book([run.brief(), run.brief()], tmp_path / "book.pdf")
    data = out.read_bytes()
    assert data.startswith(b"%PDF") and len(data) > 5000


def test_decision_book_names_streets_and_indexes_real_pages(ctx, tmp_path):
    import re

    from resiroute.dissemination import decision_book

    net, run, _ = ctx
    brief = run.brief()
    styles, ok = decision_book._styles()
    story = decision_book.scenario_page(brief, styles, ok, network=net)
    text = " ".join(getattr(f, "text", "") for f in story)
    cells = []
    for f in story:
        for row in getattr(f, "_cellvalues", []):
            cells += [getattr(c, "text", str(c)) for c in row]
    flat = text + " ".join(cells)
    move = next(m for p in brief["relocation"].values() for m in p["moves"])
    assert f"kavşak {move['to_node']}" not in flat and "kavşağı" in flat
    assert "2x4" not in flat and "ambulance_" not in flat and "Sivil" not in flat
    assert "SYNTHETIC" not in flat and "Spatially uniform" not in flat
    assert any(type(f).__name__ == "Drawing" for f in story)        # the mini-map
    # Pages are measured: a scenario that needs two pages shifts the next index entry.
    pdf = decision_book.build_decision_book([brief, brief], tmp_path / "b.pdf", network=net)
    pages = int(re.search(rb"/Count (\d+)", pdf.read_bytes()).group(1))
    assert pages >= 3


def test_decision_book_prints_the_full_ladder_of_the_event_pattern():
    from resiroute.dissemination.decision_book import decision_book_scenarios

    ids = decision_book_scenarios(demo_library())
    assert len(ids) == 28        # 8 return periods x 2 pump states + 2 patterns x 3 x 2
    # The live rule (nearest, then one step up) can be followed on paper for the event
    # pattern: the matched T025 and the step-up T050 are next to each other.
    north = [i for i in ids if "north_convective-working" in i]
    assert [int(i[1:4]) for i in north] == [2, 5, 10, 25, 50, 100, 250, 500]
    assert "T025-D180-north_convective-working-wet" in ids


def test_decision_book_prints_the_engineers_rule_in_b1_order():
    """Tier 0 works without the model: the book lists B1's links, in B1's kind order."""
    from resiroute.dissemination import decision_book
    from resiroute.validation.metrics import baseline_underpass_rain_ranking

    net = build_demo_network()
    watch = decision_book.b1_watch_list(net)
    kinds = [r["kind"] for r in watch]
    assert kinds == sorted(kinds, key=["underpass", "sag", "torrent"].index)
    assert "street" not in kinds and kinds[0] == "underpass"
    # Same links as the head of the B1 ranking used in the measured validation.
    b1 = baseline_underpass_rain_ranking(net, {})
    assert {r["link_id"] for r in watch} == set(b1[:len(watch)])
    styles, ok = decision_book._styles()
    flow = decision_book._b1_section(net, styles, ok)
    assert len(flow[-1]._cellvalues) == len(watch) + 1        # header + one row per link
    capped = decision_book._b1_section(net, styles, ok, max_rows=5)
    assert len(capped[-1]._cellvalues) == 5 + 2               # header, 5 rows, "+N more"


def test_decision_book_opens_with_the_paper_ladder_and_a_matching_table():
    from resiroute.dissemination import decision_book
    from resiroute.service import ResiRouteService

    svc = ResiRouteService(n_samples=40)
    briefs = [svc.run(sid, ("flood",)).brief() for sid in
              ("T010-D180-north_convective-working-wet", "T025-D180-north_convective-working-wet")]
    assert "north_convective: 10 yıl → 25 yıl" in decision_book._ladder_text(briefs)
    styles, ok = decision_book._styles()
    flow = decision_book._matching_table(briefs, styles, ok)
    assert flow and len(flow[2]._cellvalues) == 3      # header + one row per scenario


def test_cap_template_needs_no_approval_and_carries_placeholders(ctx):
    import dataclasses

    from resiroute.decision import DecisionStatus
    from resiroute.dissemination import build_cap_template

    net, _, reg = ctx
    alert = dataclasses.replace(_first(reg, RecommendationKind.PUBLIC_ALERT),
                                status=DecisionStatus.PROPOSED, decided_by=None)
    template = build_cap_template(alert, net)
    root = ET.fromstring(template.split("?>", 1)[1])
    ns = {"cap": CAP_NS}
    assert root.findtext("cap:note", namespaces=ns).startswith("Approved by {{approver}} (exercise role; decision")
    for info in root.findall("cap:info", ns):
        assert "{{districts}}" in info.findtext("cap:headline", namespaces=ns)
        assert "{{n}}" in info.findtext("cap:description", namespaces=ns)
        assert "{{roads}}" in info.findtext("cap:description", namespaces=ns)
    assert root.findtext("cap:sent", namespaces=ns) == "{{sent}}"
    assert "{{areas}}" in template and "<area>" not in template
    with pytest.raises(DecisionError):
        build_cap_alert(alert, net, EVENT_TIME)


def test_public_sms_keeps_time_and_advice_with_many_districts(ctx):
    import dataclasses

    from resiroute.dissemination.sms import public_alert_text, public_sms_template

    net, _, reg = ctx
    alert = _first(reg, RecommendationKind.PUBLIC_ALERT)
    many = [f"Ilce{i:02d}" for i in range(30)]
    links = sorted(net.links)[:12]
    big = dataclasses.replace(alert, payload={**alert.payload, "districts": many,
                                              "closed_links": links})
    text = public_alert_text(big, net, issued=EVENT_TIME)
    assert gsm7_length(text) <= 160
    assert " ilce. Kapali" in text and ".." not in text and "09:00, 6 sa gecerli" in text
    assert text.endswith("Acil 112")
    template = public_sms_template(big)
    assert "{{roads}}" in template and "{{districts}}" in template and "{{time}}" in template
    assert "Ilce" not in template                        # districts are filled in later


def test_public_sms_names_roads_and_gives_no_metro_advice(ctx):
    import dataclasses

    from resiroute.dissemination.places import link_place
    from resiroute.dissemination.sms import public_alert_text

    net, _, reg = ctx
    alert = _first(reg, RecommendationKind.PUBLIC_ALERT)
    link = alert.payload["closed_links"][0]
    one = dataclasses.replace(alert, payload={"districts": [net.links[link].district],
                                              "closed_links": [link]})
    text = public_alert_text(one, net, issued=EVENT_TIME, hours=4)
    assert to_gsm7(link_place(net, link)["name"]) in text
    assert link not in text                              # a street name, not the engine id
    assert "metro" not in text.lower()
    assert "Suya aracla/yaya girmeyin" in text and "4 sa gecerli" in text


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
        filled = fill_public_sms(template, [sms_district(d) for d in names], [], "09:00")
        assert filled == public_alert_text(one, issued=EVENT_TIME)
        assert gsm7_length(filled) <= 160 and filled == to_gsm7(filled)
    assert fill_public_sms(template, ["Besiktas"], ["Ana Cd."], "09:00").startswith(
        "TATBIKAT-ResiRoute 09:00, 6 sa gecerli. Sel: Besiktas. Kapali: Ana Cd.")
    assert "Sel: ilceniz." in fill_public_sms(template, [], [], "x")


def test_decision_book_sms_is_the_public_alert_text(ctx):
    from resiroute.dissemination.decision_book import draft_public_sms
    from resiroute.dissemination.sms import BLANK_TIME, public_alert_text

    _, run, reg = ctx
    alert = _first(reg, RecommendationKind.PUBLIC_ALERT)
    net = ctx[0]
    assert draft_public_sms(run.brief(), net) == public_alert_text(alert, net,
                                                                    time_text=BLANK_TIME)
    many = {**run.brief(), "safety_closures": [
        {"district": f"Ilce{i:02d}", "link_id": f"L{i}"} for i in range(30)]}
    text = draft_public_sms(many)
    assert gsm7_length(text) <= 160 and BLANK_TIME in text and text.endswith("Acil 112")


def test_decision_book_uses_the_exercise_prefix_and_no_agency_alert(ctx, tmp_path):
    """The printed SMS is the public text (TATBIKAT - ResiRoute:), never an "AFAD UYARI"."""
    import inspect

    from resiroute.dissemination import decision_book
    from resiroute.dissemination.sms import PUBLIC_PREFIX

    _, run, _ = ctx
    source = inspect.getsource(decision_book)
    assert "UYARI" not in source and "AFAD" not in source
    assert decision_book.draft_public_sms(run.brief()).startswith(PUBLIC_PREFIX + " ")
    assert "sivil" not in source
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
        assert text.startswith("TATBIKAT-ResiRoute ")
        assert "AFAD" not in text and text == to_gsm7(text)
    long = dataclasses.replace(alert, payload={**alert.payload, "closed_links": ["x"] * 999,
                                               "districts": [f"Ilce{i:02d}" for i in range(30)]})
    assert gsm7_length(public_alert_text(long)) <= 160

    xml = build_cap_alert(alert, net, EVENT_TIME)
    root = ET.fromstring(xml.split("?>", 1)[1])
    # The note names the exercise role that approved; nothing else names an agency.
    note = root.find(f"{{{CAP_NS}}}note")
    assert "(exercise role; decision" in note.text
    root.remove(note)
    rest = ET.tostring(root, encoding="unicode")
    assert "AFAD" not in rest and "afad" not in rest
    ns = {"cap": CAP_NS}
    assert root.findtext("cap:sender", namespaces=ns) == "resiroute-demo@example.org"
    assert root.findtext("cap:status", namespaces=ns) == "Exercise"
    names = [i.findtext("cap:senderName", namespaces=ns) for i in root.findall("cap:info", ns)]
    assert names[0] == "ResiRoute tatbikat iletisi (resmî kurum değil)"
    assert names[1] == "ResiRoute exercise message (not an official agency)"
    assert all(n.endswith(")") for n in names)
    # Receivers often show only headline and description: both carry the exercise mark.
    info = root.findall("cap:info", ns)
    assert info[0].findtext("cap:headline", namespaces=ns).startswith("TATBİKAT: ")
    assert info[1].findtext("cap:description", namespaces=ns).startswith("EXERCISE: ")
    actual = ET.fromstring(build_cap_alert(alert, net, EVENT_TIME, status="Actual")
                           .split("?>", 1)[1])
    assert "EXERCISE" not in actual.find("cap:info", ns)[0].text + str(
        actual.findtext("cap:info/cap:headline", namespaces=ns))


def test_team_sms_names_a_junction_not_a_node_id(ctx):
    from resiroute.dissemination.places import node_place
    from resiroute.dissemination.sms import team_move_text

    net, _, reg = ctx
    move = _first(reg, RecommendationKind.TEAM_MOVE)
    p = move.payload
    text = team_move_text(move, net)
    assert gsm7_length(text) <= 160 and text == to_gsm7(text)
    assert "_" not in text.split(":")[0]                     # no raw vehicle key
    assert "2x4" not in text                                 # TR/EU usage is 4x2
    assert p["to_node"] not in text and move.rec_id in text
    place = node_place(net, p["to_node"])
    assert to_gsm7(place["junction"])[:20] in text
    assert f"{place['lat']:.4f},{place['lon']:.4f}" in text
    assert "." not in text.split("~")[1].split(" dk")[0]       # whole minutes
    assert text.endswith(f"Karar {move.rec_id} {{{{time}}}}, 3 sa gecerli.")


def test_approved_team_sms_states_issue_time_and_validity(ctx):
    import re

    net, _, reg = ctx
    move = _first(reg, RecommendationKind.TEAM_MOVE)
    if move.status.value == "proposed":
        reg.approve(move.rec_id, "operator-1")
    text = team_move_sms(move, net)
    assert gsm7_length(text) <= 160 and "{{" not in text
    assert re.search(rf"Karar {move.rec_id} \d\d:\d\d, 3 sa gecerli\.$", text)


def test_closure_sms_gives_crews_a_street_and_cross_streets(ctx):
    from resiroute.dissemination.places import link_place
    from resiroute.dissemination.sms import closure_text

    net, _, reg = ctx
    closure = _first(reg, RecommendationKind.CIVIL_CLOSURE)
    text = closure_text(closure, net, 2, 5)
    lid = closure.payload["link_id"]
    place = link_place(net, lid)
    assert text.startswith(f"KAPATMA 2/5 {closure.rec_id}: ")
    assert to_gsm7(place["name"]) in text and to_gsm7(place["district"]) in text
    assert lid not in text.replace(place["name"], "")          # the id only inside the name
    assert "sivil" not in text.lower() and "Arac trafigine kapatin" in text
    assert gsm7_length(text) <= 160


def test_places_fall_back_for_unnamed_roads():
    from resiroute.dissemination.places import link_place, link_text
    from resiroute.network.model import Node, RoadLink, RoadNetwork

    net = RoadNetwork("t", [Node("a", 41.0, 29.0, "Beykoz"), Node("b", 41.001, 29.0, "Beykoz")],
                      [RoadLink("x", "a", "b", 100.0, "local", 30.0, "", "Beykoz")])
    place = link_place(net, "x")
    assert place["name"] == "isimsiz yol" and not place["named"]
    assert link_text(place) == "isimsiz yol, Beykoz (41.0005, 29.0000)"


def test_cap_names_roads_uses_approval_time_and_district_hulls(ctx):
    import dataclasses

    net, _, reg = ctx
    alert = _first(reg, RecommendationKind.PUBLIC_ALERT)
    if alert.status.value == "proposed":
        reg.approve(alert.rec_id, "operator-1")
    links = alert.payload["closed_links"][:1]
    one = dataclasses.replace(alert, payload={"districts": [net.links[links[0]].district],
                                              "closed_links": links})
    xml = build_cap_alert(one, net)
    ns = {"cap": CAP_NS}
    root = ET.fromstring(xml.split("?>", 1)[1])
    assert root.findtext("cap:sent", namespaces=ns).endswith("+03:00")
    assert root.findtext("cap:msgType", namespaces=ns) == "Alert"
    infos = root.findall("cap:info", ns)
    en = infos[1]
    assert "road sections are" not in xml and "(1):" in en.findtext("cap:description",
                                                                     namespaces=ns)
    assert net.links[links[0]].name in en.findtext("cap:description", namespaces=ns)
    assert "metro" not in xml.lower() and "sivil" not in xml and "civil traffic" not in xml
    assert en.findtext("cap:web", namespaces=ns) and en.findtext("cap:contact", namespaces=ns)
    poly = en.findtext("cap:area/cap:polygon", namespaces=ns).split()
    district = net.links[links[0]].district
    inside = [n for n in net.nodes.values() if n.district == district]
    lats = [float(p.split(",")[0]) for p in poly]
    lons = [float(p.split(",")[1]) for p in poly]
    assert poly[0] == poly[-1] and len(poly) >= 4
    # Every vertex is a node of the district: a hull, not a box that reaches outside it.
    assert all(any(abs(n.lat - la) < 1e-5 and abs(n.lon - lo) < 1e-5 for n in inside)
               for la, lo in zip(lats, lons, strict=True))
    assert validate_cap(xml) == []


def test_cap_update_and_all_clear_reference_the_first_message(ctx):
    net, _, reg = ctx
    alert = _first(reg, RecommendationKind.PUBLIC_ALERT)
    if alert.status.value == "proposed":
        reg.approve(alert.rec_id, "operator-1")
    ns = {"cap": CAP_NS}
    first = ET.fromstring(build_cap_alert(alert, net).split("?>", 1)[1])
    ref = ",".join(first.findtext(f"cap:{k}", namespaces=ns)
                   for k in ("sender", "identifier", "sent"))
    with pytest.raises(ValueError):
        build_cap_alert(alert, net, kind="cancel")
    later = alert.decided_at + timedelta(hours=2)
    for kind, msg, response in (("update", "Update", "Avoid"), ("clear", "Update", "AllClear"),
                                ("cancel", "Cancel", "None")):
        xml = build_cap_alert(alert, net, sent=later, kind=kind, references=(ref,))
        root = ET.fromstring(xml.split("?>", 1)[1])
        assert root.findtext("cap:msgType", namespaces=ns) == msg
        assert root.findtext("cap:references", namespaces=ns) == ref
        assert root.findtext("cap:info/cap:responseType", namespaces=ns) == response
        assert validate_cap(xml) == []


def test_public_cap_names_the_approving_role_not_the_person(ctx):
    import dataclasses

    from resiroute.dissemination import build_cap_alert

    net, _, reg = ctx
    alert = _first(reg, RecommendationKind.PUBLIC_ALERT)
    xml = build_cap_alert(dataclasses.replace(alert, decided_role="valilik"), net)
    assert "Approved by Governorship / AFAD (exercise role; decision" in xml
    assert alert.decided_by not in xml
    # Without a recorded role the competent role for public alerts is named.
    assert "Approved by Governorship / AFAD" in build_cap_alert(alert, net)


def test_osm_road_types_copied_into_names_count_as_unnamed():
    from resiroute.dissemination.places import junction_name, link_place
    from resiroute.network.model import Node, RoadLink, RoadNetwork

    nodes = [Node("a", 41.0, 29.0, "Pendik"), Node("b", 41.001, 29.0, "Pendik"),
             Node("c", 41.002, 29.0, "Pendik")]
    links = [RoadLink("x", "a", "b", 100.0, "trunk", 50.0, "trunk_link", "Pendik"),
             RoadLink("y", "b", "c", 100.0, "trunk", 50.0, "Teknopark Bulvarı", "Pendik"),
             RoadLink("z", "a", "c", 100.0, "tertiary", 30.0, "tertiary", "Pendik")]
    net = RoadNetwork("t", nodes, links)
    assert not link_place(net, "x")["named"]
    assert junction_name(net, "b") == "Teknopark Bulvarı"
    assert "tertiary" not in junction_name(net, "a")
