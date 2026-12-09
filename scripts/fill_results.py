"""Fill measured-validation results into the documentation.

Replaces every ``{{RESULT:<key>}}`` placeholder in the submission documents, docs/VALIDATION.md,
docs/DATA_AND_LIMITATIONS.md and README.md with a value read from the measured report JSON
(``MeasuredValidationReport.to_dict()``, default ``docs/validation/istanbul-oct2026.json``).
No value is ever typed by hand: a placeholder that cannot be resolved is reported and the files
are left unchanged.

Keys are dotted paths into ``to_dict()``. The prefixes ``A.``, ``B.``, ``C.`` and ``D.`` stand for
``A_model.``, ``B_decision.``, ``C_dem_correction.`` and ``D_sensitivity.``. Dict keys may contain
dots themselves (``A.recall_at_share.0.05``); each step takes the longest run of segments that is
an actual key. Special keys: ``freeze_commit`` (last commit touching the preregistration file,
accepted only if that file's SHA-256 is the report's), ``hypothesis_supported``
(``A_model.hypothesis.supported``), ``A.missed_points`` and ``A.sensitivity`` (compact lists).
``A.missed_by_reason`` is rendered as ``2 below cut-off, 1 not on network``.

Formatting: p-values as ``p = 0.031`` (``p < 0.001``; ``n/a`` when the rule has none), ``alpha``
as ``0.05``, fractions as whole percentages (``43 %``), ``ci95`` as ``a–b %``, differences of
fractions as signed percentage points, counts as integers, ``mean_jaccard`` with two decimals,
millimetres with one decimal, lists joined with commas. A key under a test that did not run
(``status: not_run_*``) is rendered as ``n/a (<status>)``.

A report whose ``labels.status`` is not ``frozen`` (a ``--draft`` run) is refused unless
``--allow-draft`` is given, so draft numbers cannot reach the submission by accident.

Usage::

    python scripts/fill_results.py --check     # list unresolved placeholders, exit 1 if any
    python scripts/fill_results.py --dry-run   # print every replacement, write nothing
    python scripts/fill_results.py             # replace in place (all or nothing)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REPORT = Path("docs/validation/istanbul-oct2026.json")
PREREG = Path("src/resiroute/data/istanbul/preregistration.json")
DOC_GLOBS = ("docs/submission/*.md", "docs/submission/*.srt", "docs/VALIDATION.md",
             "docs/DATA_AND_LIMITATIONS.md", "README.md")

# A placeholder, optionally wrapped in a code span; the backticks go when it is replaced.
PLACEHOLDER = re.compile(r"(`)?\{\{RESULT:([^{}\n]*)\}\}(?(1)`)")
VALID_KEY = re.compile(r"^[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+)*$")

SECTIONS = {"A": "A_model", "B": "B_decision", "C": "C_dem_correction", "D": "D_sensitivity",
            "E": "E_transfer"}
SIGNED_POINTS = {"protected_coverage", "contribution", "difference"}
TWO_DECIMALS = {"mean_jaccard"}
P_VALUES = {"p_one_sided", "mcnemar_p_one_sided"}
REASON_LABELS = {
    "below_cutoff": "below cut-off",
    "not_on_network": "not on network",
    "not_low_point": "not a modelled low point",
    "not_inventoried": "underpass not inventoried",
    "no_hydrology": "no hydrological data",
}
SENSITIVITY_LABELS = {"drainage=pump_failure": "pump failure", "soil=dry": "dry soil"}


class Unresolved(Exception):
    """The placeholder key has no value in the report."""


# --------------------------------------------------------------------------------- formatting
def pct(value: float) -> str:
    return f"{math.floor(value * 100 + 0.5):d} %"


def signed_points(value: float) -> str:
    n = math.floor(value * 100 + 0.5)
    return f"{n:+d} percentage points"


def p_value(value: float | None) -> str:
    """A probability as a p-value, never as a percentage (``p = 0.031``, ``p < 0.001``)."""
    if value is None:
        return "n/a"
    return "p < 0.001" if value < 0.0005 else f"p = {value:.3f}"


def interval(values: Sequence[float]) -> str:
    lo, hi = values
    return f"{math.floor(lo * 100 + 0.5):d}–{math.floor(hi * 100 + 0.5):d} %"


def format_value(path: Sequence[str], value: object) -> str:
    """Format a resolved value; ``path`` is the list of dict keys that led to it."""
    leaf = path[-1] if path else ""
    if leaf in P_VALUES:
        return p_value(value)  # type: ignore[arg-type]
    if leaf == "alpha" and isinstance(value, float):
        return f"{value:g}"
    if isinstance(value, bool):
        if leaf == "supported":
            return "supported" if value else "not supported"
        return "yes" if value else "no"
    if leaf == "ci95":
        return interval(value)
    if leaf == "difference_ci95":
        if not value:
            return "n/a"
        lo, hi = (math.floor(v * 100 + 0.5) for v in value)
        return f"{lo:+d} to {hi:+d} percentage points"
    if leaf == "missed_by_reason" and isinstance(value, Mapping):
        if not value:
            return "none"
        return ", ".join(f"{n} {REASON_LABELS.get(code, code.replace('_', ' '))}"
                         for code, n in sorted(value.items(), key=lambda kv: (-kv[1], kv[0])))
    if isinstance(value, Mapping):
        if "recall" in value:  # recall_at_share entries: {"k": ..., "recall": ...}
            return format_value([*path, "recall"], value["recall"])
        raise Unresolved(f"{'.'.join(path)} is a table, not a value")
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if any(p.endswith("_mm") for p in path):
            return f"{value:.1f} mm"
        if leaf in TWO_DECIMALS:
            return f"{value:.2f}"
        if leaf in SIGNED_POINTS:
            return signed_points(value)
        return pct(value)
    if isinstance(value, list):
        if not value:
            return "none"
        if all(isinstance(v, str | int) for v in value):
            return ", ".join(str(v) for v in value)
        raise Unresolved(f"{'.'.join(path)} is a list of tables, not a value")
    if isinstance(value, str):
        return value
    raise Unresolved(f"{'.'.join(path)}: cannot format {type(value).__name__}")


# --------------------------------------------------------------------------------- resolution
def walk(data: object, segments: Sequence[str]) -> tuple[list[str], object]:
    """Follow ``segments`` greedily: at each level take the longest run that is a key."""
    path: list[str] = []
    i = 0
    while i < len(segments):
        if isinstance(data, Mapping):
            for j in range(len(segments), i, -1):
                key = ".".join(segments[i:j])
                if key in data:
                    data, i = data[key], j
                    path.append(key)
                    break
            else:
                raise Unresolved(f"no key {'.'.join(segments[i:])!r} under "
                                 f"{'.'.join(path) or 'the report'}")
        elif isinstance(data, list) and segments[i].isdigit() and int(segments[i]) < len(data):
            data = data[int(segments[i])]
            path.append(segments[i])
            i += 1
        else:
            raise Unresolved(f"{'.'.join(path)} has no element {segments[i]!r}")
    return path, data


def git_freeze_commit(root: Path = ROOT, prereg: Path = PREREG) -> str:
    """Short hash of the last commit that touched the preregistration file."""
    try:
        out = subprocess.run(["git", "-C", str(root), "log", "-1", "--format=%h", "--",
                              prereg.as_posix()], capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise Unresolved(f"freeze_commit: git failed ({exc})") from exc
    commit = out.stdout.strip()
    if not commit:
        raise Unresolved(f"freeze_commit: {prereg.as_posix()} has no commit")
    return commit


@dataclass
class Resolver:
    report: Mapping
    prereg_bytes: bytes | None = None
    freeze_commit: Callable[[], str] = git_freeze_commit
    notes: list[str] = field(default_factory=list)

    def _section(self, name: str) -> Mapping:
        return self.report.get(SECTIONS[name], {})

    def _special(self, key: str) -> str | None:
        a = self.report.get("A_model", {})
        if key == "freeze_commit":
            # The commit is the freeze only if the file it touched is the one that was scored.
            if self.prereg_bytes is None:
                raise Unresolved("freeze_commit: preregistration file not found")
            digest = hashlib.sha256(self.prereg_bytes).hexdigest()
            if digest != self.report.get("preregistration_sha256"):
                raise Unresolved("freeze_commit: the preregistration file's SHA-256 differs from "
                                 "the report's preregistration_sha256")
            return self.freeze_commit()
        if key == "hypothesis_supported":
            path, value = walk(self.report, ["A_model", "hypothesis", "supported"])
            return format_value(path, value)
        if key == "A.missed_points":
            if "missed" not in a:
                raise Unresolved("A.missed missing")
            return "; ".join(f"{m['id']} {m['name']} ({m['kind']}): {m['reason']}"
                             for m in a["missed"]) or "none"
        if key == "A.sensitivity":
            if "sensitivity" not in a:
                raise Unresolved("A.sensitivity missing")
            parts = []
            for name, run in a["sensitivity"].items():
                label = SENSITIVITY_LABELS.get(name, name.replace("=", " ").replace("_", " "))
                text = f"{label}: {pct(run['recall_at_k0'])}"
                if "recall_at_share" in run:
                    text += f" (top share {pct(run['recall_at_share'])})"
                parts.append(text)
            return "; ".join(parts) or "none"
        return None

    def resolve(self, key: str) -> str:
        if not VALID_KEY.match(key):
            raise Unresolved(f"malformed key {key!r}")
        special = self._special(key)
        if special is not None:
            return special
        segments = key.split(".")
        if segments[0] in SECTIONS:
            section = self._section(segments[0])
            try:
                path, value = walk(section, segments[1:])
            except Unresolved:
                status = str(section.get("status", ""))
                if status.startswith("not_run"):
                    self.notes.append(f"{key}: test not run ({status})")
                    return f"n/a ({status})"
                raise
            return format_value([SECTIONS[segments[0]], *path], value)
        path, value = walk(self.report, segments)
        return format_value(path, value)


# --------------------------------------------------------------------------------- files
@dataclass
class Placeholder:
    file: Path
    line: int
    key: str
    value: str | None = None
    error: str | None = None


def doc_files(root: Path) -> list[Path]:
    files: set[Path] = set()
    for pattern in DOC_GLOBS:
        files.update(p for p in root.glob(pattern) if p.is_file())
    return sorted(files)


def fill_text(text: str, resolver: Resolver | None, file: Path,
              found: list[Placeholder]) -> str:
    """Replace placeholders in ``text``; every placeholder is appended to ``found``."""
    def repl(m: re.Match) -> str:
        key = m.group(2).strip()
        ph = Placeholder(file, text.count("\n", 0, m.start()) + 1, key)
        found.append(ph)
        if resolver is None:
            ph.error = "no report"
            return m.group(0)
        try:
            ph.value = resolver.resolve(key)
        except Unresolved as exc:
            ph.error = str(exc)
            return m.group(0)
        return ph.value
    return PLACEHOLDER.sub(repl, text)


def run(root: Path, report_path: Path | None, *, check: bool = False, dry_run: bool = False,
        allow_draft: bool = False, freeze_commit: Callable[[], str] | None = None,
        prereg: Path = PREREG, out=None) -> int:
    out = sys.stdout if out is None else out
    resolver = None
    if report_path is not None and report_path.is_file():
        report = json.loads(report_path.read_text(encoding="utf-8"))
        status = report.get("labels", {}).get("status")
        if status != "frozen":
            print(f"report status: {status or 'not stated'} (not a frozen run)", file=out)
            if status is not None and not allow_draft and not (check or dry_run):
                print("nothing written: draft report (use --allow-draft for a test fill)",
                      file=out)
                return 1
        prereg_path = prereg if prereg.is_absolute() else root / prereg
        resolver = Resolver(
            report,
            prereg_path.read_bytes() if prereg_path.is_file() else None,
            freeze_commit or (lambda: git_freeze_commit(root, prereg)),
        )
    else:
        print(f"report not found: {report_path}; every placeholder is unresolved", file=out)

    found: list[Placeholder] = []
    new_texts: dict[Path, str] = {}
    for f in doc_files(root):
        text = f.read_text(encoding="utf-8")
        new = fill_text(text, resolver, f, found)
        if new != text:
            new_texts[f] = new

    unresolved = [p for p in found if p.error]
    rel = {p.file: p.file.relative_to(root).as_posix() for p in found}
    if check or dry_run:
        for p in found:
            if p.error:
                print(f"UNRESOLVED {rel[p.file]}:{p.line}: {p.key} ({p.error})", file=out)
            elif dry_run:
                print(f"{rel[p.file]}:{p.line}: {p.key} -> {p.value}", file=out)
    else:
        for p in unresolved:
            print(f"UNRESOLVED {rel[p.file]}:{p.line}: {p.key} ({p.error})", file=out)
    if resolver is not None:
        for note in dict.fromkeys(resolver.notes):
            print(f"note: {note}", file=out)
    print(f"{len(found)} placeholders in {len({p.file for p in found})} files, "
          f"{len(unresolved)} unresolved", file=out)
    if unresolved:
        if not (check or dry_run):
            print("nothing written: fix the unresolved placeholders first", file=out)
        return 1
    if not (check or dry_run):
        for f, text in new_texts.items():
            f.write_text(text, encoding="utf-8", newline="")
        print(f"written: {', '.join(rel[f] for f in new_texts) or 'nothing'}", file=out)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--report", type=Path, default=DEFAULT_REPORT,
                   help=f"measured report JSON (default {DEFAULT_REPORT.as_posix()})")
    p.add_argument("--root", type=Path, default=ROOT, help="repository root")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true",
                      help="list unresolved placeholders; exit 1 if any")
    mode.add_argument("--dry-run", action="store_true", help="print replacements, write nothing")
    p.add_argument("--allow-draft", action="store_true",
                   help="fill from a report labelled DRAFT (never for the submission)")
    return p


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    root = args.root.resolve()
    report = args.report if args.report.is_absolute() else root / args.report
    return run(root, report, check=args.check, dry_run=args.dry_run, allow_draft=args.allow_draft)


if __name__ == "__main__":
    raise SystemExit(main())
