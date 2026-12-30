"""template --type auto --case procedure|mechanism maps to fastest / fishbone."""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree.tree import Tree  # noqa: E402


def _run(args: list[str]) -> subprocess.CompletedProcess:
    env = {"PYTHONPATH": str(ROOT / "src"), "PATH": ""}
    return subprocess.run([sys.executable, "-m", "exptree.cli", *args], capture_output=True, text=True, env=env)


def test_auto_procedure_gives_fastest() -> None:
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "t.yaml"
        r = _run(["template", "--type", "auto", "--case", "procedure", "--effect", "x", "--out", str(out)])
        assert r.returncode == 0, r.stderr
        t = Tree.load(out)
        assert "P_hear" in t.nodes and "P_record" in t.nodes


def test_auto_mechanism_gives_fishbone() -> None:
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "t.yaml"
        r = _run(["template", "--type", "auto", "--case", "mechanism", "--effect", "x", "--out", str(out)])
        assert r.returncode == 0, r.stderr
        t = Tree.load(out)
        assert "P_hear" not in t.nodes
        assert any(n.startswith("G_") for n in t.nodes)


def test_auto_requires_case() -> None:
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "t.yaml"
        r = _run(["template", "--type", "auto", "--effect", "x", "--out", str(out)])
        assert r.returncode == 2


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
