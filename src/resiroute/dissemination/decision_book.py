"""Printed decision book (proposal, sections 7 and 11).

One page per scenario: closures, emergency corridors, team movements, facilities that lose
access, transit status, coverage before/after, and a pre-written SMS for outage mode. The book is
pre-computed before the event so that decisions remain available when power or internet fail.

Every page carries the provenance label and the statement that the content is a recommendation
that takes effect only after human approval.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path

from reportlab.graphics.shapes import Circle, Drawing, Line, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Flowable,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from resiroute.decision.workflow import Recommendation, RecommendationKind
from resiroute.dissemination.places import link_place, link_text, node_place, node_text
from resiroute.dissemination.sms import BLANK_TIME, fit, public_alert_text
from resiroute.network.model import FACILITY_LABELS_TR, RoadNetwork
from resiroute.validation.metrics import KIND_ORDER

FONT_CANDIDATES = [
    ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
    ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/segoeuib.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
     "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ("/Library/Fonts/Arial Unicode.ttf", "/Library/Fonts/Arial Unicode.ttf"),
    ("/System/Library/Fonts/Supplemental/Arial.ttf",
     "/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
]
NAVY = colors.HexColor("#0b4f7c")
LIGHT = colors.HexColor("#eef3f7")
STATUS_TR = {"closed": "Kapalı", "likely_closed": "Muhtemelen kapalı",
             "no_known_obstruction": "Bilinen engel yok"}
TRANSIT_TR = {"running": "Çalışıyor", "disrupted": "Aksama", "suspended": "Durduruldu"}
PROVENANCE_TR = {"synthetic": "SENTETİK", "measured": "ÖLÇÜLMÜŞ", "simulated": "SİMÜLE",
                 "estimate": "TAHMİNİ"}
SERVICE_TR = {"ambulance": "Ambulans", "fire": "İtfaiye"}
#: Vehicle names in Turkish/European usage (4x2 = two-wheel drive).
VEHICLE_TR = {"car": "Binek araç", "large_car": "Büyük binek", "large_suv": "Büyük SUV",
              "ambulance_2x4": "4x2 panelvan ambulans", "ambulance_4x4": "4x4 ambulans",
              "fire_high_water": "İtfaiye yüksek su aracı", "bus": "Otobüs", "pedestrian": "Yaya"}
#: Facilities that matter most at night come first in the cut-off list.
FACILITY_ORDER = ("hospital", "dialysis", "care_home", "maternity", "assembly_area", "school")
#: English fragments that the scenario library's Turkish label still carries.
LABEL_FIXES_TR = {"Spatially uniform design storm": "mekânsal olarak düzgün tasarım yağışı"}

_fonts: tuple[str, str, bool] | None = None


def _register_fonts() -> tuple[str, str, bool]:
    """Register a Unicode TTF font; returns (regular, bold, unicode_capable)."""
    global _fonts
    if _fonts is not None:
        return _fonts
    for regular, bold in FONT_CANDIDATES:
        if Path(regular).exists() and Path(bold).exists():
            pdfmetrics.registerFont(TTFont("RR-Regular", regular))
            pdfmetrics.registerFont(TTFont("RR-Bold", bold))
            _fonts = ("RR-Regular", "RR-Bold", True)
            return _fonts
    _fonts = ("Helvetica", "Helvetica-Bold", False)
    return _fonts


def _styles():
    regular, bold, unicode_ok = _register_fonts()
    base = getSampleStyleSheet()
    styles = {
        "title": ParagraphStyle("t", parent=base["Title"], fontName=bold, fontSize=15,
                                textColor=NAVY, alignment=0, spaceAfter=2),
        "sub": ParagraphStyle("s", parent=base["Normal"], fontName=regular, fontSize=8.5,
                              textColor=colors.HexColor("#334155"), leading=11),
        "h": ParagraphStyle("h", parent=base["Heading3"], fontName=bold, fontSize=10,
                            textColor=NAVY, spaceBefore=6, spaceAfter=3),
        "cell": ParagraphStyle("c", parent=base["Normal"], fontName=regular, fontSize=7.5,
                               leading=9),
        "banner": ParagraphStyle("b", parent=base["Normal"], fontName=bold, fontSize=8,
                                 textColor=colors.white, leading=10),
    }
    return styles, unicode_ok


def _text(value: object, unicode_ok: bool) -> str:
    s = "" if value is None else str(value)
    s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return s if unicode_ok else fit(s, limit=10_000)


def _table(rows: list[list], widths: list[float], styles, unicode_ok: bool) -> Table:
    data = [[Paragraph(_text(c, unicode_ok), styles["cell"]) for c in row] for row in rows]
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), LIGHT),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#b8c4ce")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 1.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
    ]))
    return t


def _pct(x: float | None) -> str:
    return "—" if x is None else f"%{x * 100:.1f}".replace(".", ",")


def _pts(x: float | None) -> str:
    """A coverage gain: a difference of shares, in percentage points (puan)."""
    return "—" if x is None else f"+{x * 100:.1f} puan".replace(".", ",")


def _num(x: float, d: int = 2) -> str:
    """Turkish number format (decimal comma)."""
    return f"{x:.{d}f}".replace(".", ",")


def _label_tr(text: str) -> str:
    for en, tr in LABEL_FIXES_TR.items():
        text = text.replace(en, tr)
    return text


def _where_link(network: RoadNetwork | None, c: dict) -> str:
    """Street, district and cross streets of a closure row (name only without a network)."""
    if network is not None and c.get("link_id") in network.links:
        return link_text(link_place(network, c["link_id"]))
    return f"{c.get('name') or c.get('link_id')}, {c.get('district', '')}"


def _where_node(network: RoadNetwork | None, district: str, node: str) -> str:
    if network is not None and node in network.nodes:
        return node_text(node_place(network, node))
    return f"{district} (kavşak {node})"


def mini_map(brief: dict, network: RoadNetwork, width: float = 180 * mm,
             height: float = 42 * mm) -> Drawing:
    """Small overview map: roads, closures, corridors, team moves and cut-off facilities."""
    lats = [n.lat for n in network.nodes.values()]
    lons = [n.lon for n in network.nodes.values()]
    lat0, lat1, lon0, lon1 = min(lats), max(lats), min(lons), max(lons)
    pad = 4
    sx = (width - 2 * pad) / ((lon1 - lon0) or 1)
    sy = (height - 2 * pad) / ((lat1 - lat0) or 1)
    k = min(sx, sy)
    ox = pad + (width - 2 * pad - (lon1 - lon0) * k) / 2

    def xy(lat: float, lon: float) -> tuple[float, float]:
        return ox + (lon - lon0) * k, pad + (lat - lat0) * k

    d = Drawing(width, height)
    d.add(Rect(0, 0, width, height, fillColor=colors.HexColor("#f4f6f8"), strokeColor=None))

    def line(link_id: str, color, w: float) -> None:
        pts = [xy(lat, lon) for lat, lon in network.links[link_id].geometry]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:], strict=False):
            d.add(Line(x0, y0, x1, y1, strokeColor=color, strokeWidth=w))

    for lid in network.links:
        line(lid, colors.HexColor("#c3ccd4"), 0.6)
    for c in brief["emergency_corridors"]:
        if c["link_id"] in network.links:
            line(c["link_id"], colors.HexColor("#a36f00"), 1.8)
    for c in brief["safety_closures"]:
        if c["link_id"] in network.links:
            line(c["link_id"], colors.HexColor("#c8102e"), 2.2)
    for plan in brief["relocation"].values():
        for m in plan["moves"]:
            if m["from_node"] in network.nodes and m["to_node"] in network.nodes:
                a, b = network.nodes[m["from_node"]], network.nodes[m["to_node"]]
                (x0, y0), (x1, y1) = xy(a.lat, a.lon), xy(b.lat, b.lon)
                d.add(Line(x0, y0, x1, y1, strokeColor=colors.HexColor("#6b4fa0"),
                           strokeWidth=1.2, strokeDashArray=[2, 1.5]))
                d.add(Circle(x1, y1, 2.6, fillColor=colors.HexColor("#6b4fa0"),
                             strokeColor=colors.white, strokeWidth=0.6))
    for items in brief["cut_off_facilities"].values():
        for f in items:
            fac = network.facilities.get(f.get("facility_id", ""))
            if fac is not None:
                x, y = xy(network.nodes[fac.node].lat, network.nodes[fac.node].lon)
                d.add(Circle(x, y, 2.4, fillColor=colors.white,
                             strokeColor=colors.HexColor("#c8102e"), strokeWidth=1))
    for district in sorted({n.district for n in network.nodes.values()}):
        pts = [xy(n.lat, n.lon) for n in network.nodes.values() if n.district == district]
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        d.add(String(cx, cy, district, fontName=_register_fonts()[1], fontSize=7,
                     fillColor=colors.HexColor("#3d5568"), textAnchor="middle"))
    legend = ("Kırmızı: araç trafiğine kapatma · Turuncu: acil koridor · Mor: ekip kaydırma "
              "(nokta = hedef) · Halka: erişimi kopan tesis")
    d.add(String(pad, height - 8, legend, fontName=_register_fonts()[0], fontSize=6,
                 fillColor=colors.HexColor("#334155")))
    return d


#: Link kinds of the engineer's rule (baseline B1), in the order the rule checks them.
B1_KINDS_TR = {"underpass": "Alt geçit", "sag": "Çukur nokta (su toplanan yol noktası)",
               "torrent": "Dere kenarı dik yol"}
#: Rows printed in the watch list; a city-scale network lists the rest in the GeoJSON layer.
B1_MAX_ROWS = 120


def b1_watch_list(network: RoadNetwork) -> list[dict]:
    """The engineer's rule (baseline B1) as a printed list, computed before the event.

    B1 checks every underpass first, then sags, then steep links next to a waterway, and within
    each kind starts from the zone with the most rain. Rain is only known on the night, so the
    paper version groups the links by kind and then by district; the operator orders the
    districts by the observed rain (the matching table gives the district totals). Same kinds
    and order as :func:`resiroute.validation.metrics.baseline_underpass_rain_ranking`.
    """
    rows = []
    for lid, link in network.links.items():
        h = link.hydro
        if h is None or h.kind not in B1_KINDS_TR:
            continue
        rows.append({"link_id": lid, "kind": h.kind, "district": h.district,
                     "pumped": bool(h.pumped), "name": link.name})
    rows.sort(key=lambda r: (KIND_ORDER[r["kind"]], r["district"], r["name"] or "",
                             r["link_id"]))
    return rows


def _b1_section(network: RoadNetwork, styles, unicode_ok: bool,
                max_rows: int = B1_MAX_ROWS) -> list:
    """Front-matter page: the engineer's rule as a list, for the first minutes of an event."""
    watch = b1_watch_list(network)
    if not watch:
        return []
    counts = {k: sum(r["kind"] == k for r in watch) for k in B1_KINDS_TR}
    rows = [["#", "Tür", "Yol (ilçe, arası)", "İlçe", "Pompaya bağlı"]]
    for i, r in enumerate(watch[:max_rows], start=1):
        rows.append([str(i), B1_KINDS_TR[r["kind"]], _where_link(network, r), r["district"],
                     "evet" if r["pumped"] else "hayır"])
    extra = len(watch) - max_rows
    if extra > 0:
        rows.append(["", f"+{extra} yol daha (GeoJSON katmanında)", "", "", ""])
    return [
        PageBreak(),
        Paragraph(_text("Mühendis kuralı (B1): ilk bakılacak yollar", unicode_ok),
                  styles["title"]),
        Paragraph(_text(
            "Model ya da internet olmadan kullanılır. Yağış başlayınca önce alt geçitleri, "
            "sonra çukur noktaları, sonra dere kenarındaki dik yolları kontrol edin; her "
            "grupta en çok yağış alan ilçeden başlayın (ilçe toplamları: 1. sayfadaki yağış "
            "eşleştirme tablosu). Pompaya bağlı noktalar elektrik kesilince ilk dolar. Bu liste "
            "olaydan önce yol türlerinden hesaplanır; bir yolun kapalı olduğunu göstermez, "
            "nereye önce bakılacağını gösterir. 14 Ekim 2026 İstanbul gecesinde bu kural "
            "6 sel noktasının 2'sini yolların ilk %1'inde buldu, ResiRoute modeli 1'ini; "
            "fark, şanstan ayırt edilemeyecek kadar küçüktür.", unicode_ok), styles["sub"]),
        Spacer(1, 3),
        Paragraph(_text(
            f"Alt geçit: {counts['underpass']} · Çukur nokta: {counts['sag']} · "
            f"Dere kenarı dik yol: {counts['torrent']}", unicode_ok), styles["sub"]),
        Spacer(1, 3),
        _table(rows, [10 * mm, 40 * mm, 86 * mm, 26 * mm, 18 * mm], styles, unicode_ok),
    ]


#: Printed in place of the SMS when a scenario has no safety closure to announce.
NO_PUBLIC_SMS = ("— Güvenlik kapatması yok: kamu SMS'i üretilmez (sunucu ve çevrimdışı "
                 "pano da üretmez).")


def draft_public_sms(brief: dict, network: RoadNetwork | None = None) -> str | None:
    """Outage-mode SMS draft for the printed book, worded exactly as the approved public SMS.

    Built from the same payload as the run's public-alert recommendation (districts and
    links of the safety closures); it is a draft until the alert is approved, so the issue
    time is a blank to fill in by hand (:data:`BLANK_TIME`). ``None`` when
    the scenario has no safety closure: the server and the offline dashboard publish no
    public text then (no "0 yol kapali"), so the book prints none either.
    """
    closures = brief["safety_closures"]
    if not closures:
        return None
    draft = Recommendation(
        rec_id="draft", kind=RecommendationKind.PUBLIC_ALERT, title_tr="", title_en="",
        rationale="", scenario_id=brief["scenario_id"],
        payload={"districts": sorted({c["district"] for c in closures}),
                 "closed_links": [c["link_id"] for c in closures]},
    )
    return public_alert_text(draft, network, time_text=BLANK_TIME)


def scenario_page(brief: dict, styles, unicode_ok: bool, max_rows: int = 6,
                  network: RoadNetwork | None = None) -> list:
    u = unicode_ok
    story: list = []
    label = PROVENANCE_TR.get(brief["provenance"], str(brief["provenance"]).upper())
    banner = Table([[Paragraph(_text(
        f"VERİ ETİKETİ: {label} — Öneri niteliğindedir; insan onayı "
        "olmadan uygulanmaz. Sistem hiçbir yolu 'güvenli' ilan etmez.", u), styles["banner"])]],
        colWidths=[180 * mm])
    banner.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), NAVY)]))
    story += [Paragraph(_text(f"Karar sayfası — {brief['scenario_id']}", u), styles["title"]),
              Paragraph(_text(_label_tr(brief.get("label_tr", "")), u), styles["sub"]),
              Spacer(1, 3), banner, Spacer(1, 4)]
    if network is not None:
        story += [mini_map(brief, network), Spacer(1, 3)]

    amb = brief["coverage"].get("ambulance", {})
    fire = brief["coverage"].get("fire", {})
    kpi = [["Hizmet", "Olay öncesi kapsama", "Senaryoda", "Ekip kaydırma sonrası",
            "Kaybın dağılımı (Gini)"]]
    for name, c, svc in (("Ambulans (8 dk)", amb, "ambulance"), ("İtfaiye (10 dk)", fire, "fire")):
        if c:
            kpi.append([name, _pct(c["baseline"]["coverage"]), _pct(c["impacted"]["coverage"]),
                        _pct(c["after_relocation"]), _num(brief["equity"][svc]["gini"])])
    story.append(_table(kpi, [38 * mm, 38 * mm, 30 * mm, 42 * mm, 32 * mm], styles, u))

    diff = brief["differential"]["open_for_large_suv_closed_for_ambulance_2x4"]
    story.append(Paragraph(_text(
        f"Araç sınıfı farkı: {len(diff)} yol büyük SUV için açık, 4x2 panelvan ambulans "
        "için kapalı/muhtemelen kapalı.", u), styles["sub"]))

    story.append(Paragraph(_text("1. Ekip hareketleri", u), styles["h"]))
    moves = [["Ekip", "Araç", "Nereden", "Nereye", "Süre", "Kapsama katkısı"]]
    for plan in brief["relocation"].values():
        for m in plan["moves"]:
            moves.append([m["team_id"], VEHICLE_TR.get(m["vehicle_class"], m["vehicle_class"]),
                          m["from_district"],
                          _where_node(network, m["to_district"], m["to_node"]),
                          f"~{round(m['travel_time_min'])} dk", _pts(m["coverage_gain"])])
    if len(moves) == 1:
        moves.append(["—", "", "", "", "", "Kaydırma gerekmiyor"])
    story.append(_table(moves, [18 * mm, 30 * mm, 22 * mm, 76 * mm, 14 * mm, 20 * mm], styles, u))

    story.append(Paragraph(_text("2. Araç trafiğine kapatma önerileri", u), styles["h"]))
    rows = [["Yol (ilçe, arası)", "Durum (binek)", "Geçemez olasılığı", "Medyan derinlik"]]
    for c in brief["safety_closures"][:max_rows]:
        depth = c["depth_p50_m"]
        why = (f"{_num(depth)} m" if depth > 0.005
               else "0 m: saha raporu / su dışı engel")
        rows.append([_where_link(network, c), STATUS_TR[c["status"]],
                     "—" if c["p_block"] is None else _pct(c["p_block"]), why])
    for c in brief["priority_closures"][:3]:
        rows.append([_where_link(network, c), "Acil koridor önceliği",
                     f"ambulans kapsaması {_pts(c['coverage_gain'])}", "—"])
    extra = len(brief["safety_closures"]) - max_rows
    if extra > 0:
        rows.append([f"+{extra} yol daha (GeoJSON katmanında)", "", "", ""])
    if len(rows) == 1:
        rows.append(["Kapatma önerisi yok", "", "", ""])
    story.append(_table(rows, [92 * mm, 32 * mm, 28 * mm, 28 * mm], styles, u))

    story.append(Paragraph(_text("3. Acil koridorlar (araç trafiğine kapalı, acil araçlar "
                                 "hariç)", u), styles["h"]))
    rows = [["Yol (ilçe, arası)", "Açık olduğu acil araçlar"]]
    for c in brief["emergency_corridors"][:4]:
        rows.append([_where_link(network, c),
                     ", ".join(VEHICLE_TR.get(v, v) for v in c["open_for"])])
    if len(rows) == 1:
        rows.append(["Koridor yok", ""])
    story.append(_table(rows, [110 * mm, 70 * mm], styles, u))

    story.append(Paragraph(_text("4. Erişimi kopan kritik tesisler (önce hastane, diyaliz, "
                                 "bakımevi)", u), styles["h"]))
    rows = [["Tesis", "Tür", "İlçe", "Önce", "Senaryoda", "Hizmet"]]
    cut = [(svc, c) for svc, items in brief["cut_off_facilities"].items() for c in items]
    rank = {k: i for i, k in enumerate(FACILITY_ORDER)}
    cut.sort(key=lambda x: (rank.get(x[1]["kind"], 99), x[1]["name"]))
    for svc, c in cut[:max_rows]:
        rows.append([c["name"], FACILITY_LABELS_TR.get(c["kind"], c["kind"]), c["district"],
                     f"{_num(c['baseline_min'], 1)} dk",
                     "ulaşılamaz" if c["unreachable"] else f"{_num(c['scenario_min'], 1)} dk",
                     SERVICE_TR.get(svc, svc)])
    if len(rows) == 1:
        rows.append(["Erişimi kopan tesis yok", "", "", "", "", ""])
    story.append(_table(rows, [50 * mm, 30 * mm, 24 * mm, 22 * mm, 28 * mm, 26 * mm], styles, u))

    hit = [f"{t['name']} ({TRANSIT_TR[t['status']].lower()})" for t in brief["transit"]
           if t["status"] != "running"]
    story.append(Paragraph(_text("5. Toplu taşıma: " + ("; ".join(hit) if hit else
                                                       "tüm hatlar çalışıyor") + ".", u),
                           styles["sub"]))

    sms = draft_public_sms(brief, network) or NO_PUBLIC_SMS
    approval = Table([[Paragraph(_text("Kesinti modu SMS (160 karakter; saati onayda "
                                       "yazın):", u), styles["cell"]),
                       Paragraph(_text(sms, u), styles["cell"])],
                      [Paragraph(_text("Onaylayan / kurum / imza / saat:", u), styles["cell"]),
                       ""]],
                     colWidths=[45 * mm, 135 * mm], rowHeights=[None, 12 * mm])
    approval.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.3, colors.grey),
                                  ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story += [Spacer(1, 4), KeepTogether([approval])]
    return story


BOOK_RETURN_PERIODS = (10, 50, 100)
"""Return periods printed for every rainfall pattern."""
BOOK_FULL_LADDER_PATTERN = "north_convective"
"""Pattern printed at every return period of the library, so that the live rule (nearest
scenario, one step up when uncertain) can be followed on paper for the pattern of the event."""


def decision_book_scenarios(library) -> list[str]:
    """Scenarios of the printed book: 180-minute wet-soil storms, both drainage states.

    The pattern :data:`BOOK_FULL_LADDER_PATTERN` is printed at every return period of the
    library; the other patterns at :data:`BOOK_RETURN_PERIODS` (28 scenarios with the
    demonstration library). Ordered by pattern, drainage and return period, so that the next
    page of the same pattern and drainage state is the step-up. The CLI
    (``resiroute decision-book``) and the static demo print the same book.
    """
    chosen = [s for s in library if s.duration_min == 180 and s.soil == "wet" and (
        s.return_period_years in BOOK_RETURN_PERIODS or s.pattern.key == BOOK_FULL_LADDER_PATTERN)]
    patterns = list(library.patterns)
    drainage = list(library.drainage_states)
    chosen.sort(key=lambda s: (patterns.index(s.pattern.key), drainage.index(s.drainage),
                               s.return_period_years))
    return [s.scenario_id for s in chosen]


def _ladder_text(briefs: list[dict]) -> str:
    """The paper version of the live step-up rule, from the return periods actually printed."""
    ladders: dict[str, list[int]] = {}
    for b in briefs:
        sc = b.get("scenario") or {}
        if sc.get("pattern") and sc.get("return_period_years"):
            rps = ladders.setdefault(sc["pattern"], [])
            if sc["return_period_years"] not in rps:
                rps.append(sc["return_period_years"])
    return "; ".join(f"{_label_tr(p)}: " + " → ".join(f"{t} yıl" for t in sorted(r))
                     for p, r in ladders.items())


def _matching_table(briefs: list[dict], styles, unicode_ok: bool) -> list:
    """District rain totals of each printed scenario, to find the nearest page on paper."""
    rows: dict[tuple[str, int], tuple[dict[str, float], float]] = {}
    districts: list[str] = []
    for b in briefs:
        sc = b.get("scenario") or {}
        if sc.get("drainage") != "working" or sc.get("design_depth_mm") is None:
            continue  # the pump state does not change the rain
        depths = sc.get("district_depths_mm") or {}   # empty: the same depth everywhere
        rows[(sc["pattern"], sc["return_period_years"])] = (depths, sc["design_depth_mm"])
        districts += [d for d in depths if d not in districts]
    if not rows or not districts:
        return []
    head = [["Yağış deseni", "Yıl", *districts]]
    body = [[_label_tr(p), str(t), *(f"{rows[(p, t)][0].get(d, rows[(p, t)][1]):.0f}"
                                      for d in districts)]
            for p, t in rows]
    width = 180 * mm
    first = 52 * mm
    rest = (width - first - 14 * mm) / max(len(districts), 1)
    return [
        Paragraph(_text("Yağış eşleştirme tablosu (180 dakikalık ilçe toplamları, mm)",
                        unicode_ok), styles["h"]),
        Paragraph(_text("Gözlenen 3 saatlik ilçe toplamlarını satırlarla karşılaştırın. Bütün "
                        "ilçelerde en yakın satır (ilçeler arası farkların karelerinin "
                        "ortalaması en küçük) eşleşen senaryodur; canlı sistem aynı kuralı "
                        "kullanır (RMSE). Yağış bir ilçede satırın yüzde 15'inden fazla "
                        "üstündeyse ya da ölçüm uydu tahminiyse aynı desende bir üst yılın "
                        "sayfasını açın.", unicode_ok), styles["sub"]),
        _table(head + body, [first, 14 * mm, *[rest] * len(districts)], styles, unicode_ok),
        Spacer(1, 6),
    ]


def build_decision_book(briefs: Iterable[dict], path: str | Path,
                        title: str = "ResiRoute Karar Kitabı",
                        network: RoadNetwork | None = None) -> Path:
    """Render a PDF decision book with one section per scenario brief.

    With the ``network`` every page names streets, junctions and landmarks instead of engine
    ids and carries a small overview map, and the book opens with the engineer's rule (B1) as a
    printed watch list (:func:`b1_watch_list`), so the cheapest tier works without the model.
    """
    briefs = list(briefs)
    styles, unicode_ok = _styles()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    generated = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont(styles["sub"].fontName, 7)
        canvas.setFillColor(colors.grey)
        canvas.drawString(15 * mm, 8 * mm, _text(
            f"ResiRoute · WFEO Hackathon 2027 · Oluşturma: {generated}", unicode_ok))
        canvas.drawRightString(195 * mm, 8 * mm, f"{doc.page}")
        canvas.restoreState()

    def render(start_pages: list[int]) -> list[int]:
        """Build the book; returns the page on which each scenario starts.

        A scenario can need more than one page (long lists, the map), so the index is built
        in a second pass with the page numbers the first pass measured.
        """
        found: list[int] = []
        doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=15 * mm,
                                rightMargin=15 * mm, topMargin=12 * mm, bottomMargin=14 * mm,
                                title=title, author="ResiRoute")
        story: list = [
            Paragraph(_text(title, unicode_ok), styles["title"]),
            Paragraph(_text("Olay öncesi hesaplanmış senaryo sayfaları. Elektrik veya internet "
                            "kesildiğinde basılı olarak kullanılır. Gözlenen yağışa en yakın "
                            "senaryonun sayfasını açın (eşleştirme tablosu); belirsizlikte aynı "
                            "desen ve pompa durumunda bir sonraki sayfayı, yani bir üst yılı "
                            "seçin. Basılı merdiven: " + _ladder_text(briefs) + ".",
                            unicode_ok), styles["sub"]),
            Spacer(1, 6),
            *_matching_table(briefs, styles, unicode_ok),
        ]
        index = [["Sayfa", "Senaryo", "Açıklama", "Ambulans kapsama (senaryo)"]]
        for i, b in enumerate(briefs):
            amb = b["coverage"].get("ambulance", {})
            page = start_pages[i] if i < len(start_pages) else "—"
            index.append([page, b["scenario_id"], _label_tr(b.get("label_tr", "")),
                          _pct(amb.get("impacted", {}).get("coverage")) if amb else "—"])
        story.append(_table(index, [14 * mm, 52 * mm, 84 * mm, 30 * mm], styles, unicode_ok))
        if network is not None:
            story += _b1_section(network, styles, unicode_ok)
        for b in briefs:
            story += [PageBreak(), _PageMark(found)]
            story += scenario_page(b, styles, unicode_ok, network=network)
        doc.build(story, onFirstPage=footer, onLaterPages=footer)
        return found

    first = render([])
    if render(first) != first:  # the index grew onto another page: measure once more
        render(render(first))
    return path


class _PageMark(Flowable):
    """Zero-size flowable that records the page it is drawn on."""

    def __init__(self, sink: list[int]) -> None:
        super().__init__()
        self.sink = sink
        self.width = self.height = 0

    def wrap(self, *_):
        return 0, 0

    def draw(self) -> None:
        self.sink.append(self.canv.getPageNumber())
