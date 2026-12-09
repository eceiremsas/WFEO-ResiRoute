import tomllib
from pathlib import Path

import resiroute

ROOT = Path(__file__).resolve().parent.parent


def test_version_is_semantic():
    parts = resiroute.__version__.split(".")
    assert len(parts) == 3
    assert all(p.isdigit() for p in parts)


def test_every_package_data_pattern_matches_a_file():
    meta = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    package = ROOT / "src" / "resiroute"
    for pattern in meta["tool"]["setuptools"]["package-data"]["resiroute"]:
        assert any(p.is_file() for p in package.glob(pattern)), f"dead pattern {pattern!r}"
