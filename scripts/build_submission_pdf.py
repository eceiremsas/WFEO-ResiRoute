"""Build the written submission: one PDF from JURY_BRIEF.md, TECHNICAL_DESIGN.md and FEASIBILITY.md.

    python scripts/build_submission_pdf.py               # draft: warns about [TO BE FILLED]
    python scripts/build_submission_pdf.py --final       # refuses while a placeholder remains

Needs pandoc and Chrome/Chromium; mermaid-cli (mmdc) draws the Mermaid diagram when present
(otherwise the diagram's source is printed as code). Output: outputs/ResiRoute_WFEO2027_Challenge4.pdf

The PDF has a cover page (team, challenge, repository, live demo), the brief for the jury (so a
reader who stops after a few pages has the whole case), part 1 (Technical Design) and part 2
(Feasibility Study). Links between these become links inside the PDF; links to other
repository files point to the file on GitHub.
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUB = ROOT / "docs" / "submission"
REPO = "https://github.com/eceiremsas/WFEO-ResiRoute"
DEMO = "https://eceiremsas.github.io/WFEO-ResiRoute/#lang=en"
BRIEF = ("jb", "JURY_BRIEF.md")
PARTS = (("td", "TECHNICAL_DESIGN.md"), ("fs", "FEASIBILITY.md"))
DOCS = (BRIEF, *PARTS)
PLACEHOLDER = re.compile(r"\[TO BE FILLED[^\]]*\]")
OUT = ROOT / "outputs" / "ResiRoute_WFEO2027_Challenge4.pdf"

CSS = """
@page { size: A4; margin: 18mm 17mm 18mm 17mm; }
html { font-family: "Fira Sans", "Helvetica Neue", Arial, sans-serif; font-size: 10.5pt;
       line-height: 1.42; color: #14202b; }
body { margin: 0; }
h1 { font-size: 20pt; color: #14324a; margin: 0 0 8pt; }
h2 { font-size: 14pt; color: #14324a; margin: 16pt 0 6pt; page-break-after: avoid; }
h3 { font-size: 11.5pt; color: #14324a; margin: 12pt 0 4pt; page-break-after: avoid; }
h4 { font-size: 10.5pt; margin: 10pt 0 4pt; page-break-after: avoid; }
p, li { orphans: 3; widows: 3; }
a { color: #1f5f8b; text-decoration: none; word-break: break-word; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0 10pt; font-size: 9pt;
        page-break-inside: auto; }
tr { page-break-inside: avoid; }
th, td { border: 0.5pt solid #b9c4cc; padding: 3pt 4pt; vertical-align: top; text-align: left;
         overflow-wrap: anywhere; min-width: 5.5em; }
a, code { overflow-wrap: anywhere; }
body { max-width: 100%; overflow-x: hidden; }
th { background: #eef2f5; }
code { font-family: "DejaVu Sans Mono", monospace; font-size: 8.8pt; background: #f3f5f7;
       padding: 0 2pt; }
pre { background: #f3f5f7; padding: 6pt; font-size: 8.5pt; white-space: pre-wrap;
      page-break-inside: avoid; }
pre code { background: none; padding: 0; }
img, svg { max-width: 100%; height: auto; }
.mermaid-figure img { max-width: 100%; max-height: 235mm; width: auto; height: auto; }
figure { margin: 8pt 0; page-break-inside: avoid; }
figcaption { font-size: 9pt; color: #4a5a66; }
blockquote { border-left: 3pt solid #c8d2da; margin: 6pt 0; padding: 2pt 8pt; color: #33434f; }
.mermaid-figure { text-align: center; page-break-inside: avoid; }
.cover { height: 250mm; display: flex; flex-direction: column; justify-content: center; }
.cover h1 { page-break-before: avoid; font-size: 30pt; margin-bottom: 4pt; }
.cover .sub { font-size: 14pt; color: #33434f; margin: 0 0 18pt; }
.cover table { font-size: 11pt; width: auto; min-width: 70%; }
.cover th { width: 34%; }
.cover .todo { background: #fff3c4; }
.cover .note { font-size: 9.5pt; color: #4a5a66; margin-top: 18pt; }
.part-title { page-break-before: always; font-size: 11pt; color: #4a5a66;
              text-transform: uppercase; letter-spacing: 0.06em; margin: 0; }
"""


def _cover_fields(md: str) -> list[tuple[str, str]]:
    """The 'Field | Entry' table at the top of TECHNICAL_DESIGN.md."""
    rows = []
    for line in md.splitlines()[2:20]:
        if not line.startswith("|") or set(line) <= {"|", "-", " "}:
            if rows:
                break
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) == 2 and cells[0] != "Field":
            rows.append((cells[0], cells[1]))
    return rows


def _strip_cover_table(md: str) -> str:
    """Drop the title and the field table: the cover page shows them once."""
    lines = md.splitlines()
    out, i = [], 0
    while i < len(lines) and not lines[i].startswith("|"):
        out.append(lines[i])
        i += 1
    while i < len(lines) and lines[i].startswith("|"):
        i += 1
    return "\n".join(out + lines[i:])


def _render_mermaid(md: str, tmp: Path) -> str:
    mmdc = shutil.which("mmdc")
    chrome = _chrome()
    if not mmdc or not chrome:
        return md
    cfg = tmp / "puppeteer.json"
    cfg.write_text(json.dumps({"executablePath": chrome, "args": ["--no-sandbox"]}),
                   encoding="utf-8")
    # Wider label wrapping: the labels carry their own <br/> breaks, and Mermaid's default
    # wrapping (200 px) makes the diagram tall and narrow, so it prints too small to read.
    mcfg = tmp / "mermaid.json"
    mcfg.write_text(json.dumps({"flowchart": {"wrappingWidth": 420, "nodeSpacing": 30,
                                              "rankSpacing": 40},
                                "themeVariables": {"fontSize": "18px"}}), encoding="utf-8")

    def draw(m: re.Match) -> str:
        # PNG, not SVG: Mermaid's SVG labels overflow the page and Chrome then shrinks every page.
        n = len(list(tmp.glob("mermaid-*.mmd")))
        src, png = tmp / f"mermaid-{n}.mmd", tmp / f"mermaid-{n}.png"
        src.write_text(m.group(1), encoding="utf-8")
        r = subprocess.run([mmdc, "-i", str(src), "-o", str(png), "-p", str(cfg), "-c", str(mcfg),
                            "-b", "white",
                            "-s", "3"], capture_output=True, text=True, timeout=180)
        if r.returncode != 0 or not png.exists():
            print(f"warning: Mermaid diagram {n} not drawn; printed as code", file=sys.stderr)
            return m.group(0)
        data = base64.b64encode(png.read_bytes()).decode()
        return (f'\n<div class="mermaid-figure"><img alt="Diagram {n}" '
                f'src="data:image/png;base64,{data}"></div>\n')

    return re.sub(r"```mermaid\n(.*?)```", draw, md, flags=re.S)


def _chrome() -> str | None:
    import os
    if os.environ.get("CHROME") and Path(os.environ["CHROME"]).exists():
        return os.environ["CHROME"]
    for name in ("google-chrome", "chromium", "chromium-browser", "chrome"):
        path = shutil.which(name)
        if path:
            return path
    # Windows and macOS install Chrome outside PATH.
    for base in (os.environ.get("PROGRAMFILES"), os.environ.get("PROGRAMFILES(X86)"),
                 os.environ.get("LOCALAPPDATA")):
        if base and (Path(base) / "Google/Chrome/Application/chrome.exe").exists():
            return str(Path(base) / "Google/Chrome/Application/chrome.exe")
    mac = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    return str(mac) if mac.exists() else None


def _fix_links(body: str, prefix: str) -> str:
    """Links between the two parts stay inside the PDF; other repo files go to GitHub."""
    targets = {f: p for p, f in DOCS}

    def repl(m: re.Match) -> str:
        url = html.unescape(m.group(1))
        if re.match(r"^[a-z]+:", url):
            return m.group(0)
        if url.startswith("#"):
            return f'href="#{prefix}-{url[1:]}"'
        path, _, frag = url.partition("#")
        if path in targets:
            p = targets[path]
            return f'href="#{p}-{frag}"' if frag else f'href="#{p}-top"'
        resolved = (SUB / path).resolve()
        try:
            rel = resolved.relative_to(ROOT).as_posix()
        except ValueError:
            return m.group(0)
        kind = "tree" if resolved.is_dir() else "blob"
        return f'href="{REPO}/{kind}/main/{rel}' + (f"#{frag}" if frag else "") + '"'

    return re.sub(r'href="([^"]*)"', repl, body)


def _part_html(md: str, prefix: str, tmp: Path, strip_cover: bool = True) -> str:
    md = _render_mermaid(_strip_cover_table(md) if strip_cover else md, tmp)
    src = tmp / f"{prefix}.md"
    src.write_text(md, encoding="utf-8")
    r = subprocess.run(
        ["pandoc", str(src), "-f", "gfm+gfm_auto_identifiers", "-t", "html5",
         f"--id-prefix={prefix}-", f"--resource-path={SUB}", "--wrap=none"],
        capture_output=True, text=True, check=True, cwd=SUB)
    body = _fix_links(r.stdout, prefix)
    # Images by absolute file URL so Chrome finds them from the temporary directory.
    body = re.sub(r'src="(?!data:|https?:)([^"]+)"',
                  lambda m: f'src="{(SUB / m.group(1)).resolve().as_uri()}"', body)
    return body


def build(final: bool, out: Path) -> int:
    for tool in ("pandoc",):
        if not shutil.which(tool):
            print(f"error: {tool} not found", file=sys.stderr)
            return 2
    chrome = _chrome()
    if not chrome:
        print("error: Chrome or Chromium not found", file=sys.stderr)
        return 2
    texts = {f: (SUB / f).read_text(encoding="utf-8") for _, f in DOCS}
    left = {f: PLACEHOLDER.findall(t) for f, t in texts.items() if PLACEHOLDER.search(t)}
    if left:
        n = sum(len(v) for v in left.values())
        msg = f"{n} [TO BE FILLED] placeholder(s) left: " + ", ".join(
            f"{f} ({len(v)})" for f, v in left.items())
        if final:
            print(f"error: {msg}; fill them (PENDING_INPUTS G1-G3) before --final.",
                  file=sys.stderr)
            return 1
        print(f"warning: {msg}; this PDF is a DRAFT.", file=sys.stderr)

    fields = _cover_fields(texts["TECHNICAL_DESIGN.md"])
    def cell(v: str) -> str:
        v = v[1:-1] if v.startswith("<") and v.endswith(">") else v   # <url> autolinks
        return html.escape(v)

    rows = "".join(
        f'<tr{" class=todo" if PLACEHOLDER.search(v) else ""}><th>{html.escape(k)}</th>'
        f"<td>{cell(v)}</td></tr>" for k, v in fields)
    draft = "" if not left else '<p class="note"><strong>DRAFT</strong>: team fields not filled yet.</p>'
    cover = (
        '<section class="cover"><h1>ResiRoute</h1>'
        '<p class="sub">Open-data decision support for multi-vehicle transport access during '
        "disasters</p>"
        "<p><strong>WFEO Hackathon 2027 on Sustainable Transport Engineering</strong><br>"
        "Challenge 4: Resilient Urban and Territorial Transport Systems<br>Written submission</p>"
        f"<table>{rows}</table>"
        '<p class="note">Brief for the jury · Part 1: Technical Design · Part 2: Feasibility '
        'Study. The prototype is the '
        f'live demo and the repository above.</p>{draft}</section>'
    )
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        # The brief has no cover table to strip; it starts on its own page.
        brief = (f'<p class="part-title" id="{BRIEF[0]}-top">Brief for the jury</p>'
                 + _part_html(texts[BRIEF[1]], BRIEF[0], tmp, strip_cover=False))
        parts = brief + "".join(
            f'<p class="part-title" id="{p}-top">Part {i}</p>' + _part_html(texts[f], p, tmp)
            for i, (p, f) in enumerate(PARTS, start=1))
        fonts = (ROOT / "src" / "resiroute" / "web" / "vendor" / "fonts" / "fonts.css").resolve()
        doc = (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
               f"<title>ResiRoute — WFEO Hackathon 2027, Challenge 4</title>"
               f'<link rel="stylesheet" href="{fonts.as_uri()}"><style>{CSS}</style></head>'
               f"<body>{cover}{parts}</body></html>")
        page = tmp / "submission.html"
        page.write_text(doc, encoding="utf-8")
        out.parent.mkdir(parents=True, exist_ok=True)
        r = subprocess.run(
            [chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--allow-file-access-from-files",
             "--no-pdf-header-footer", f"--print-to-pdf={out.resolve()}", page.as_uri()],
            capture_output=True, text=True, timeout=300)
        if r.returncode != 0 or not out.exists():
            print(r.stderr[-2000:], file=sys.stderr)
            return 1
    print(f"Submission PDF written to {out}" + (" (DRAFT)" if left else ""))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--final", action="store_true",
                    help="refuse to build while a [TO BE FILLED] placeholder remains")
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args(argv)
    return build(args.final, Path(args.out))


if __name__ == "__main__":
    raise SystemExit(main())
