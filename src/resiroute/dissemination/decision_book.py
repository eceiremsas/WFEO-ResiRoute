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

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from resiroute.decision.workflow import Recommendation, RecommendationKind
from resiroute.dissemination.sms import fit, public_alert_text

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
    return "—" if x is None else f"%{x * 100:.1f}"


#: Printed in place of the SMS when a scenario has no safety closure to announce.
NO_PUBLIC_SMS = ("— Güvenlik kapatması yok: kamu SMS'i üretilmez (sunucu ve çevrimdışı "
                 "pano da üretmez).")


def draft_public_sms(brief: dict) -> str | None:
    """Outage-mode SMS draft for the printed book, worded exactly as the approved public SMS.

    Built from the same payload as the run's public-alert recommendation (districts and
    links of the safety closures); it is a draft until the alert is approved. ``None`` when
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
    return public_alert_text(draft)


def scenario_page(brief: dict, styles, unicode_ok: bool, max_rows: int = 10) -> list:
    u = unicode_ok
    story: list = []
    banner = Table([[Paragraph(_text(
        f"VERİ ETİKETİ: {brief['provenance'].upper()} — Öneri niteliğindedir; insan onayı "
        "olmadan uygulanmaz. Sistem hiçbir yolu 'güvenli' ilan etmez.", u), styles["banner"])]],
        colWidths=[180 * mm])
    banner.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), NAVY)]))
    story += [Paragraph(_text(f"Karar sayfası — {brief['scenario_id']}", u), styles["title"]),
              Paragraph(_text(brief.get("label_tr", ""), u), styles["sub"]),
              Spacer(1, 3), banner, Spacer(1, 4)]

    amb = brief["coverage"].get("ambulance", {})
    fire = brief["coverage"].get("fire", {})
    kpi = [["Hizmet", "Olay öncesi kapsama", "Senaryoda", "Ekip kaydırma sonrası", "Gini (kayıp)"]]
    for name, c, svc in (("Ambulans (8 dk)", amb, "ambulance"), ("İtfaiye (10 dk)", fire, "fire")):
        if c:
            kpi.append([name, _pct(c["baseline"]["coverage"]), _pct(c["impacted"]["coverage"]),
                        _pct(c["after_relocation"]), brief["equity"][svc]["gini"]])
    story.append(_table(kpi, [38 * mm, 38 * mm, 30 * mm, 42 * mm, 32 * mm], styles, u))

    diff = brief["differential"]["open_for_large_suv_closed_for_ambulance_2x4"]
    story.append(Paragraph(_text(
        f"Araç sınıfı farkı: {len(diff)} bağlantı büyük SUV için açık, 2x4 panelvan ambulans "
        "için kapalı/muhtemelen kapalı.", u), styles["sub"]))

    story.append(Paragraph(_text("1. Ekip hareketleri", u), styles["h"]))
    moves = [["Ekip", "Araç", "Nereden", "Nereye", "Süre", "Kapsama katkısı"]]
    for plan in brief["relocation"].values():
        for m in plan["moves"]:
            moves.append([m["team_id"], m["vehicle_class"], f"{m['from_district']} {m['from_node']}",
                          f"{m['to_district']} {m['to_node']}", f"{m['travel_time_min']} dk",
                          _pct(m["coverage_gain"])])
    if len(moves) == 1:
        moves.append(["—", "", "", "", "", "Kaydırma gerekmiyor"])
    story.append(_table(moves, [24 * mm, 30 * mm, 36 * mm, 36 * mm, 18 * mm, 36 * mm], styles, u))

    story.append(Paragraph(_text("2. Sivil trafiğe kapatma önerileri", u), styles["h"]))
    rows = [["Bağlantı", "Ad", "İlçe", "Durum (binek)", "P(engel)", "Medyan derinlik"]]
    for c in brief["safety_closures"][:max_rows]:
        rows.append([c["link_id"], c["name"], c["district"], STATUS_TR[c["status"]],
                     c["p_block"], f"{c['depth_p50_m']:.2f} m"])
    for c in brief["priority_closures"][:3]:
        rows.append([c["link_id"], c["name"], c["district"], "Acil koridor önceliği",
                     f"+{_pct(c['coverage_gain'])}", "—"])
    extra = len(brief["safety_closures"]) - max_rows
    if extra > 0:
        rows.append(["…", f"+{extra} bağlantı daha (GeoJSON katmanında)", "", "", "", ""])
    if len(rows) == 1:
        rows.append(["—", "Kapatma önerisi yok", "", "", "", ""])
    story.append(_table(rows, [20 * mm, 52 * mm, 22 * mm, 34 * mm, 22 * mm, 30 * mm], styles, u))

    story.append(Paragraph(_text("3. Acil koridorlar (sivile kapalı, acil araca açık)", u),
                           styles["h"]))
    rows = [["Bağlantı", "Ad", "İlçe", "Açık olduğu acil araçlar"]]
    for c in brief["emergency_corridors"][:max_rows]:
        rows.append([c["link_id"], c["name"], c["district"], ", ".join(c["open_for"])])
    if len(rows) == 1:
        rows.append(["—", "Koridor yok", "", ""])
    story.append(_table(rows, [22 * mm, 60 * mm, 28 * mm, 70 * mm], styles, u))

    story.append(Paragraph(_text("4. Erişimi kopan kritik tesisler", u), styles["h"]))
    rows = [["Tesis", "Tür", "İlçe", "Önce", "Senaryoda", "Hizmet"]]
    for svc, items in brief["cut_off_facilities"].items():
        for c in items[:max_rows]:
            rows.append([c["name"], c["kind"], c["district"], f"{c['baseline_min']} dk",
                         "ulaşılamaz" if c["unreachable"] else f"{c['scenario_min']} dk", svc])
    if len(rows) == 1:
        rows.append(["—", "Erişimi kopan tesis yok", "", "", "", ""])
    story.append(_table(rows, [50 * mm, 26 * mm, 24 * mm, 22 * mm, 30 * mm, 28 * mm], styles, u))

    story.append(Paragraph(_text("5. Toplu taşıma", u), styles["h"]))
    rows = [["Hat", "Tür", "Durum", "Etkilenen bağlantı"]]
    for t in brief["transit"]:
        rows.append([t["name"], t["mode"], TRANSIT_TR[t["status"]],
                     len(t["affected_links"]) or "—"])
    story.append(_table(rows, [70 * mm, 25 * mm, 40 * mm, 45 * mm], styles, u))

    sms = draft_public_sms(brief) or NO_PUBLIC_SMS
    approval = Table([[Paragraph(_text("Kesinti modu SMS (160 karakter):", u), styles["cell"]),
                       Paragraph(_text(sms, u), styles["cell"])],
                      [Paragraph(_text("Onaylayan / imza / saat:", u), styles["cell"]), ""]],
                     colWidths=[45 * mm, 135 * mm], rowHeights=[None, 12 * mm])
    approval.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.3, colors.grey),
                                  ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story += [Spacer(1, 6), KeepTogether([approval])]
    return story


def build_decision_book(briefs: Iterable[dict], path: str | Path,
                        title: str = "ResiRoute Karar Kitabı") -> Path:
    """Render a PDF decision book with one page per scenario brief."""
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

    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=12 * mm, bottomMargin=14 * mm, title=title,
                            author="ResiRoute")
    story: list = [
        Paragraph(_text(title, unicode_ok), styles["title"]),
        Paragraph(_text("Olay öncesi hesaplanmış senaryo sayfaları. Elektrik veya internet "
                        "kesildiğinde basılı olarak kullanılır. Gözlenen yağışa en yakın "
                        "senaryonun sayfasını açın; belirsizlikte bir üst senaryoyu seçin.",
                        unicode_ok), styles["sub"]),
        Spacer(1, 6),
    ]
    index = [["Sayfa", "Senaryo", "Açıklama", "Ambulans kapsama (senaryo)"]]
    for i, b in enumerate(briefs, start=2):
        amb = b["coverage"].get("ambulance", {})
        index.append([i, b["scenario_id"], b.get("label_tr", ""),
                      _pct(amb.get("impacted", {}).get("coverage")) if amb else "—"])
    story.append(_table(index, [14 * mm, 52 * mm, 84 * mm, 30 * mm], styles, unicode_ok))
    for b in briefs:
        story.append(PageBreak())
        story += scenario_page(b, styles, unicode_ok)
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return path
