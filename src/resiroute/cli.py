"""Command-line interface.

    resiroute demo                 run the 14 Oct 2026 replay and print the decision summary
    resiroute serve                start the API and dashboard (http://127.0.0.1:8000)
    resiroute validate             run validation tests A-E and write a Markdown/JSON report
                                   (--dataset NAME: measured validation on observed event data)
    resiroute decision-book        pre-compute the printed decision book (PDF)
    resiroute live-forecast        write today's ECMWF rain forecast (Open-Meteo) for the gauges
                                   as an hourly CSV in the forecast-file format (simulated)
    resiroute export               write CAP / Waze / GeoJSON / SMS for explicitly approved
                                   recommendations: list them first, then
                                   --approve-as NAME --role ROLE --run-fingerprint HEX
                                   --approve R0001 ...
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from resiroute import __version__

DEFAULT_OUT = Path("outputs")
AUDIT_PATH_HELP = ("persist the SHA-256 audit log as JSON Lines in this file; an existing file "
                   "is verified and extended, a broken chain is refused (default: in memory)")


def _service(args, write_audit: bool = True):
    """The service; ``--audit-path`` (serve, export) loads, verifies and extends that log."""
    from resiroute.decision.audit import AuditLog
    from resiroute.service import ResiRouteService

    audit = AuditLog(getattr(args, "audit_path", None), write=write_audit)
    return ResiRouteService(n_samples=args.samples, audit=audit)


def _unknown_scenarios(svc, ids) -> bool:
    """Report scenario ids missing from the library on stderr; True if any is missing."""
    known = {s.scenario_id for s in svc.library}
    missing = [sid for sid in ids if sid not in known]
    if missing:
        print(f"error: unknown scenario id(s) {', '.join(missing)}; list them with "
              "GET /api/scenarios or see the decision book.", file=sys.stderr)
    return bool(missing)


def cmd_demo(args) -> int:
    svc = _service(args)
    sel = svc.live_selection()
    print(f"ResiRoute {__version__} — demo replay (synthetic data, labelled)")
    print(f"Mode: {sel['mode']}  |  selected scenario: {sel['selected']}")
    for reason in sel["reasons"]:
        print(f"  - {reason}")
    run = svc.run(sel["selected"], ("flood", "field_reports"), with_sensitivity=True)
    b = run.brief()
    print(f"\nRuntime: {b['runtime_s']:.2f} s   provenance: {b['provenance']}")
    print("\nLinks closed / likely closed per vehicle class:")
    for v, counts in b["link_status_counts"].items():
        print(f"  {v:<16} {counts['closed']:>3} closed  {counts['likely_closed']:>3} likely")
    diff = b["differential"]["open_for_large_suv_closed_for_ambulance_2x4"]
    print(f"\nDistinctive finding: {len(diff)} links open for a large SUV but not for a 2x4 "
          "ambulance.")
    for service, cov in b["coverage"].items():
        print(f"\n{service}: coverage {cov['baseline']['coverage']:.1%} -> "
              f"{cov['impacted']['coverage']:.1%} (event) -> {cov['after_relocation']:.1%} "
              f"(after relocation); Gini {b['equity'][service]['gini']}")
        for m in b["relocation"][service]["moves"]:
            print(f"   move {m['team_id']}: {m['from_node']} -> {m['to_node']} "
                  f"({m['to_district']}), +{100 * m['coverage_gain']:.1f} pts")
    print(f"\nRecommendations awaiting approval: {len(svc.recommendations())}")
    if args.json:
        Path(args.json).write_text(json.dumps(b, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Brief written to {args.json}")
    return 0


def cmd_serve(args) -> int:
    import uvicorn

    from resiroute.api import create_app

    svc = _service(args)
    if args.audit_path:
        print(f"Audit log: {args.audit_path} ({len(svc.register.audit)} entries, chain intact)")
    else:
        print("Audit log kept in memory only; pass --audit-path FILE to persist it.")
    app = create_app(svc)
    if app.state.auth_required:
        print("Approve/reject require 'Authorization: Bearer $RESIROUTE_API_TOKEN'.")
    else:
        print("Demo mode: RESIROUTE_API_TOKEN is not set, so anyone who can reach the API "
              "can approve or reject.")
    uvicorn.run(app, host=args.host, port=args.port)
    return 0


def cmd_validate(args) -> int:
    if args.dataset:
        from resiroute.validation.measured import main as measured_main

        argv = ["--dataset", args.dataset, "--out", args.out]
        if args.data_dir:
            argv += ["--data-dir", args.data_dir]
        if args.network:
            argv += ["--network", args.network]
        if args.draft:
            argv.append("--draft")
        return measured_main(argv)
    if args.data_dir or args.network or args.draft:
        print("error: --data-dir, --network and --draft require --dataset NAME", file=sys.stderr)
        return 2
    from resiroute.network.demo import build_demo_network
    from resiroute.validation import run_validation

    report = run_validation(build_demo_network(), n_samples=args.samples)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "validation.md").write_text(report.to_markdown(), encoding="utf-8")
    (out / "validation.json").write_text(json.dumps(report.to_dict(), ensure_ascii=False,
                                                    indent=2), encoding="utf-8")
    print(report.to_markdown())
    print(f"Written to {out / 'validation.md'} and {out / 'validation.json'}")
    return 0


def cmd_decision_book(args) -> int:
    from resiroute.dissemination.decision_book import build_decision_book, decision_book_scenarios

    svc = _service(args)
    ids = args.scenarios or decision_book_scenarios(svc.library)
    if _unknown_scenarios(svc, ids):
        return 2
    briefs = []
    for sid in ids:
        run = svc.run(sid, ("flood",), max_moves=args.max_moves)
        briefs.append(run.brief())
        print(f"  computed {sid}")
    path = build_decision_book(briefs, Path(args.out) / "karar-kitabi.pdf", network=svc.network)
    print(f"Decision book with {len(briefs)} scenario pages: {path}")
    return 0


def cmd_export(args) -> int:
    from resiroute.dissemination.geojson import facilities_layer, links_layer

    if not args.approve_as or not args.approve_as.strip():
        print("Refusing to export: dissemination requires a named approving operator "
              "(--approve-as NAME).", file=sys.stderr)
        return 2
    from resiroute.decision.workflow import SYSTEM_ACTOR, DecisionError

    if args.approve_as.strip().casefold() == SYSTEM_ACTOR:
        print(f"Refusing to export: '{SYSTEM_ACTOR}' is the engine; a human operator must "
              "approve (--approve-as NAME).", file=sys.stderr)
        return 2
    requested = list(dict.fromkeys(args.approve or []))
    if requested and not args.run_fingerprint:
        print("Refusing to approve: recommendation ids are positional and change with the "
              "inputs and options. Run export without --approve, check the listing, and pass "
              "the printed fingerprint with --run-fingerprint HEX.", file=sys.stderr)
        return 2
    # The audit file (--audit-path) is extended only once the approvals below have passed
    # every check, so a refused or listing-only call leaves it, and the ids, unchanged.
    svc = _service(args, write_audit=False)
    if args.scenario and _unknown_scenarios(svc, [args.scenario]):
        return 2
    sel = svc.live_selection()
    run = svc.run(args.scenario or sel["selected"], ("flood", "field_reports"))
    rid = run.scenario_meta["run_id"]
    recs = svc.recommendations(rid)
    known = {r.rec_id for r in recs}
    fingerprint = svc.fingerprint(rid)
    unknown = [r for r in requested if r not in known]
    if unknown:
        print(f"Refusing to export: unknown recommendation id(s) {', '.join(unknown)} for run "
              f"{rid}. Run without --approve to list the proposals.", file=sys.stderr)
        return 2
    if requested and args.run_fingerprint.strip().lower() != fingerprint:
        print(f"Refusing to approve: run fingerprint is {fingerprint}, not "
              f"{args.run_fingerprint.strip()}. The recommendations differ from the listing "
              "(other inputs, --samples or --scenario); list them again and re-check the ids.",
              file=sys.stderr)
        return 2
    # Every approval needs a competent role (--role); all are checked before any is written.
    by_id = {r.rec_id: r for r in recs}
    roles_for = {}
    for rec_id in requested:
        competent = svc.approvers_of(by_id[rec_id])
        role = next((r for r in (args.role or []) if r in competent), None)
        if role is None:
            who = ", ".join(competent) or "nobody"
            print(f"Refusing to approve: {rec_id} needs one of the roles {who} "
                  "(--role ROLE ...). Nothing was written.", file=sys.stderr)
            return 2
        roles_for[rec_id] = role
    # No bulk approval: only the listed recommendations are approved, one audit entry each.
    try:
        for rec_id in requested:
            svc.decide(rec_id, True, args.approve_as, "approved via CLI export",
                       roles_for[rec_id])
    except DecisionError as exc:
        print(f"Refusing to export: {exc}. Nothing was written.", file=sys.stderr)
        return 2
    if requested:
        svc.register.audit.save()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for name, build in (("alert.cap.xml", lambda: svc.cap_xml(rid)),
                        ("waze-cifs.json", lambda: svc.waze(rid, "json")),
                        ("waze-cifs.xml", lambda: svc.waze(rid, "xml"))):
        try:
            text = build()
        except LookupError:
            continue  # nothing approved for this channel: the file is not written
        (out / name).write_text(text, encoding="utf-8")
        written.append(name)
    (out / "sms.json").write_text(json.dumps(svc.sms(rid), ensure_ascii=False, indent=2),
                                  encoding="utf-8")
    (out / "recommendations.json").write_text(
        json.dumps([r.to_dict() for r in svc.recommendations(rid)], ensure_ascii=False,
                   indent=2), encoding="utf-8")
    for v in ("car", "ambulance_2x4", "fire_high_water"):
        (out / f"links-{v}.geojson").write_text(
            json.dumps(links_layer(svc.network, run.passability, v), ensure_ascii=False),
            encoding="utf-8")
    cov = run.impacted["ambulance"]
    (out / "facilities.geojson").write_text(
        json.dumps(facilities_layer(svc.network, cov.covered, cov.times_s), ensure_ascii=False),
        encoding="utf-8")
    (out / "audit.json").write_text(json.dumps(svc.register.audit.to_list(), ensure_ascii=False,
                                               indent=2), encoding="utf-8")
    if not requested:
        print("Nothing approved: pass --approve REC_ID ... to approve recommendations. "
              "CAP and Waze files were not written; sms.json holds no public or closure text.",
              file=sys.stderr)
        print(f"Proposed recommendations for {rid}:")
        for r in recs:
            print(f"  {r.rec_id}  {r.kind.value:<18} {r.title_en}")
        print(f"Run fingerprint: {fingerprint}  (approve with --run-fingerprint {fingerprint} "
              "--approve REC_ID ...)")
    else:
        print(f"Approved by '{args.approve_as.strip()}': {', '.join(requested)} "
              f"(run fingerprint {fingerprint})")
    channels = ", ".join(written) or "no CAP/Waze output"
    print(f"Exported {rid} to {out} ({channels}; audit.json, sms.json, layers)")
    return 0


def cmd_static_demo(args) -> int:
    from resiroute.static_demo import WEB_DEMO_DIR, write_static_demo

    path = write_static_demo(args.out or WEB_DEMO_DIR, n_samples=args.samples)
    print(f"Static dashboard snapshot written to {path}")
    return 0


def cmd_live_forecast(args) -> int:
    from resiroute.feeds.open_meteo import fetch_forecast, read_gauges, to_csv

    stations = Path(args.stations) if args.stations else (
        Path(__file__).resolve().parent / "data" / "istanbul" / "rain_stations.csv")
    if not 1 <= args.hours <= 240:
        print("error: --hours must be between 1 and 240.", file=sys.stderr)
        return 2
    gauges = read_gauges(stations)
    try:
        result = fetch_forecast(gauges, timeout_s=args.timeout, horizon_h=args.hours)
    except (OSError, ValueError) as exc:
        print(f"error: live forecast not available ({exc}); nothing written.", file=sys.stderr)
        return 1
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(to_csv(result.rows), encoding="utf-8")
    print(f"Live forecast (ECMWF via Open-Meteo, labelled simulated) for {len(gauges)} gauges, "
          f"{args.hours} h from {result.issued_at:%Y-%m-%d %H:%M}Z: {len(result.rows)} rows -> {out}")
    if result.missing_hours:
        print("  missing hours (not written as 0 mm): "
              + ", ".join(f"{k} {v}" for k, v in sorted(result.missing_hours.items())))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="resiroute", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--version", action="version", version=f"resiroute {__version__}")
    p.add_argument("--samples", type=int, default=400, help="Monte Carlo samples (default 400)")
    sub = p.add_subparsers(dest="command", required=True)

    d = sub.add_parser("demo", help="run the demonstration replay")
    d.add_argument("--json", help="write the decision brief to this file")
    d.set_defaults(func=cmd_demo)

    s = sub.add_parser("serve", help="start API and dashboard")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8000)
    s.add_argument("--audit-path", help=AUDIT_PATH_HELP)
    s.set_defaults(func=cmd_serve)

    v = sub.add_parser("validate", help="run validation tests A-E (synthetic or --dataset)")
    v.add_argument("--out", default=str(DEFAULT_OUT))
    v.add_argument("--dataset", help="measured validation on this data set, e.g. "
                                     "istanbul-oct2026 (default: synthetic suite)")
    v.add_argument("--data-dir", help="directory with the event files and preregistration "
                                      "(default: the package data of the data set)")
    v.add_argument("--network", help="network JSON (optionally .gz); default: the data set's")
    v.add_argument("--draft", action="store_true",
                   help="allow an unfrozen preregistration; the report is labelled DRAFT")
    v.set_defaults(func=cmd_validate)

    b = sub.add_parser("decision-book", help="pre-compute the printed decision book")
    b.add_argument("--out", default=str(DEFAULT_OUT))
    b.add_argument("--max-moves", type=int, default=3)
    b.add_argument("--scenarios", nargs="*", help="scenario ids (default: the core set of the printed book)")
    b.set_defaults(func=cmd_decision_book)

    e = sub.add_parser("export", help="export approved CAP/Waze/GeoJSON/SMS outputs")
    e.add_argument("--approve-as", help="name of the approving human operator (required)")
    e.add_argument("--approve", nargs="+", metavar="REC_ID", default=[],
                   help="recommendation ids to approve (e.g. R0001 R0004); nothing is approved "
                        "without this option")
    e.add_argument("--role", nargs="+", metavar="ROLE", default=[],
                   help="the operator's role(s), e.g. valilik emniyet; required with --approve, "
                        "and each item is approved under the first role competent for it")
    e.add_argument("--run-fingerprint", metavar="HEX",
                   help="fingerprint printed by the listing; required with --approve, and the "
                        "export is refused if the recomputed recommendations differ")
    e.add_argument("--scenario")
    e.add_argument("--audit-path", help=AUDIT_PATH_HELP + " (written only when approvals "
                                                          "succeed)")
    e.add_argument("--out", default=str(DEFAULT_OUT / "export"))
    e.set_defaults(func=cmd_export)

    lf = sub.add_parser("live-forecast",
                        help="write today's ECMWF rain forecast for the gauges (needs internet)")
    lf.add_argument("--stations", help="rain_stations.csv (default: the Istanbul gauges)")
    lf.add_argument("--hours", type=int, default=48, help="forecast horizon in hours (default 48)")
    lf.add_argument("--timeout", type=float, default=15.0, help="request timeout in seconds")
    lf.add_argument("--out", default=str(DEFAULT_OUT / "live_forecast_hourly.csv"))
    lf.set_defaults(func=cmd_live_forecast)

    st = sub.add_parser("static-demo",
                        help="pre-compute the snapshot for the serverless dashboard")
    st.add_argument("--out", help="output directory (default: the package's web/demo)")
    st.set_defaults(func=cmd_static_demo)
    return p


def _tolerant_console() -> None:
    """Never crash on a character the console cannot encode.

    A Turkish-locale Windows console or a pipe uses cp1254, which has no "→" or "≥"; Python
    would raise UnicodeEncodeError mid-report. Unencodable characters print as "?" instead;
    files are always written as UTF-8 and are not affected.
    """
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(errors="replace")
            except (ValueError, OSError):  # pragma: no cover - detached or closed stream
                pass


def main(argv: list[str] | None = None) -> int:
    from resiroute.decision.audit import AuditChainError

    _tolerant_console()
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except AuditChainError as exc:
        print(f"error: {exc}; refusing to extend it.", file=sys.stderr)
        return 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
