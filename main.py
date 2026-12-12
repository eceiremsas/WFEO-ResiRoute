"""Start ResiRoute from the repository root.

    python main.py                  dashboard + API on http://127.0.0.1:8000 (opens the browser)
    python main.py demo             any other ``resiroute`` command works the same way
    python main.py --help           list every command

With no arguments this runs ``resiroute serve``. Any arguments are passed unchanged to the
``resiroute`` command line (src/resiroute/cli.py), so ``python main.py X`` == ``resiroute X``.
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
VENV_PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
REQUIRED = ("numpy", "networkx", "pydantic", "fastapi", "uvicorn", "reportlab")

# Make the package importable without ``pip install -e .`` (the dependencies are still needed).
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


def _in_project_venv() -> bool:
    try:
        return Path(sys.prefix).resolve() == VENV.resolve()
    except OSError:
        return False


def _missing_dependencies() -> list[str]:
    return [name for name in REQUIRED if importlib.util.find_spec(name) is None]


def _open_browser_later(url: str, delay: float = 2.0) -> None:
    timer = threading.Timer(delay, webbrowser.open, args=(url,))
    timer.daemon = True
    timer.start()


def run(argv: list[str]) -> int:
    missing = _missing_dependencies()
    if missing and not _in_project_venv() and VENV_PYTHON.exists():
        # Started with a Python that lacks the dependencies (e.g. the editor's Run button with
        # the system interpreter): rerun this file with the project's .venv interpreter.
        print(f"Using the project environment: {VENV_PYTHON}")
        try:
            return subprocess.call([str(VENV_PYTHON), str(Path(__file__).resolve()), *argv])
        except KeyboardInterrupt:
            return 130

    try:
        if missing:
            raise ModuleNotFoundError(name=missing[0])
        from resiroute.cli import main as cli_main
    except ModuleNotFoundError as exc:
        print(
            f"error: missing dependency '{exc.name}'. Install the project first:\n"
            "    python -m venv .venv\n"
            "    .venv\\Scripts\\activate        (macOS/Linux: source .venv/bin/activate)\n"
            '    pip install -e ".[dev]"',
            file=sys.stderr,
        )
        return 2

    if not argv:
        url = "http://127.0.0.1:8000"
        print(f"ResiRoute dashboard: {url}  (Ctrl+C to stop)")
        _open_browser_later(url)
        argv = ["serve"]
    return cli_main(argv)


if __name__ == "__main__":
    raise SystemExit(run(sys.argv[1:]))
