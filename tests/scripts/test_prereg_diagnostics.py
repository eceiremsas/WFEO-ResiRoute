"""scripts/prereg_diagnostics.py on the fixture data set; run in a subprocess because the script
guards ``open`` for the whole process."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from resiroute.network.demo import build_demo_network

REPO = Path(__file__).resolve().parents[2]
FIX = REPO / "tests" / "fixtures" / "istanbul"
SCRIPT = REPO / "scripts" / "prereg_diagnostics.py"


def _run(*args, cwd):
    env = {**os.environ, "PYTHONPATH": str(REPO / "src"), "PYTHONIOENCODING": "utf-8"}
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True,
                          encoding="utf-8", env=env, cwd=cwd, timeout=300)


def _setup(tmp_path):
    data = tmp_path / "data"
    shutil.copytree(FIX, data)
    net = tmp_path / "network.json"
    net.write_text(json.dumps(build_demo_network().to_dict()), encoding="utf-8")
    return data, net


def test_prints_diagnostics_for_each_configuration(tmp_path):
    data, net = _setup(tmp_path)
    out_json = tmp_path / "diag.json"
    fast = "monte_carlo.n_samples=20"
    proc = _run("--data-dir", str(data), "--network", str(net), "--json", str(out_json),
                "--config", f"base:{fast}",
                "--config", f"half:{fast},rainfall.peak_rule=fixed_share,rainfall.peak_share=0.5",
                cwd=tmp_path)
    assert proc.returncode == 0, proc.stderr
    assert "Flooded points: not read." in proc.stdout
    assert "## base" in proc.stdout and "## half" in proc.stdout
    assert "| Kind | Links | P > 0 | P >= 0.5 | Model top | B1 top |" in proc.stdout
    results = json.loads(out_json.read_text(encoding="utf-8"))
    assert [r["name"] for r in results] == ["base", "half"]
    assert results[1]["changes"]["rainfall.peak_share"] == 0.5
    assert all(r["diagnostics"]["computed_without_points"] for r in results)
    # More rain in three hours cannot lower the number of links that may close.
    gt0 = [sum(r["diagnostics"]["p_exceed_gt_0"].values()) for r in results]
    assert gt0[1] >= gt0[0]


def test_works_without_the_flooded_points_file(tmp_path):
    data, net = _setup(tmp_path)
    (data / "flooded_points.geojson").unlink()
    proc = _run("--data-dir", str(data), "--network", str(net),
                "--config", "x:monte_carlo.n_samples=10", cwd=tmp_path)
    assert proc.returncode == 0, proc.stderr


def test_guard_refuses_to_open_the_flooded_points(tmp_path):
    code = (
        "import importlib.util, sys\n"
        f"spec = importlib.util.spec_from_file_location('d', {str(SCRIPT)!r})\n"
        "m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)\n"
        "m.install_guard()\n"
        f"from pathlib import Path\n"
        f"p = Path({str(FIX / 'flooded_points.geojson')!r})\n"
        "for read in (p.read_text, p.read_bytes, lambda: open(p)):\n"
        "    try:\n"
        "        read()\n"
        "    except m.OutcomeDataAccess:\n"
        "        pass\n"
        "    else:\n"
        "        sys.exit('not refused')\n"
        "try:\n"
        "    m.assert_not_opened()\n"
        "except m.OutcomeDataAccess:\n"
        "    print('guarded')\n"
    )
    env = {**os.environ, "PYTHONPATH": str(REPO / "src")}
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env,
                          timeout=120)
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert proc.stdout.strip() == "guarded"


def test_config_parsing():
    import importlib.util

    spec = importlib.util.spec_from_file_location("prereg_diagnostics_mod", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # importing does not install the guard
    name, changes = mod.parse_config("e:rainfall.peak_share=0.5,scenario.drainage=pump_failure")
    assert name == "e" and changes == {"rainfall.peak_share": 0.5,
                                       "scenario.drainage": "pump_failure"}
    merged = mod.apply_changes({"scenario": {"drainage": "working", "soil": "wet"}}, changes)
    assert merged == {"scenario": {"drainage": "pump_failure", "soil": "wet"},
                      "rainfall": {"peak_share": 0.5}}
    assert mod.parse_config("a:") == ("a", {})
    assert len(mod.STANDARD) == 6
