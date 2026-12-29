"""Evaluate LLM-proposed intermediate variables on a CSV (safe formula eval + LOOCV).

Usage:
    PYTHONPATH=src python scripts/eval_llm_features.py \
        projects/surfactant-viscosity/data/doe_36runs.csv \
        projects/surfactant-viscosity/data/llm_features.json \
        --target viscosity_5C --exclude viscosity_20C
"""
from __future__ import annotations

import argparse
import ast
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import cheminfo as C  # noqa: E402
from exptree import ml as M  # noqa: E402
from exptree import select as S  # noqa: E402

_ALLOWED = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow,
            ast.USub, ast.UAdd, ast.Constant, ast.Name, ast.Load, ast.Call, ast.Attribute)
_FUNCS = {"abs": abs, "sqrt": math.sqrt, "log": math.log, "exp": math.exp}


def safe_eval(expr: str, env: dict[str, float]) -> float:
    tree = ast.parse(expr, mode="eval")
    for node in ast.walk(tree):
        if not isinstance(node, _ALLOWED):
            raise ValueError(f"unsupported expression: {expr}")
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in _FUNCS:
                raise ValueError(f"unsupported call in {expr}")
    return float(eval(compile(tree, "<formula>", "eval"), {"__builtins__": {}}, {**_FUNCS, **env}))


def add_features(rows: list[dict], specs: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        env = {k: float(v) for k, v in r.items() if k not in ("lot", "run_id") and v not in (None, "")}
        r2 = dict(r)
        for sp in specs:
            try:
                r2[sp["name"]] = safe_eval(sp["formula"], env)
            except Exception:  # noqa: BLE001
                r2[sp["name"]] = float("nan")
        out.append(r2)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("specs")
    ap.add_argument("--target", required=True)
    ap.add_argument("--exclude", default="")
    args = ap.parse_args()

    rows = C.load_table(args.csv)
    y = [float(r[args.target]) for r in rows]
    excl = [c.strip() for c in args.exclude.split(",") if c.strip()]
    specs = json.loads(Path(args.specs).read_text(encoding="utf-8"))

    X0, n0 = M.featurize(rows, args.target, exclude=excl)
    base = M.loocv(lambda: M.Ridge(0.1), X0, y)

    rows2 = add_features(rows, specs)
    X1, n1 = M.featurize(rows2, args.target, exclude=excl)
    aug = M.loocv(lambda: M.Ridge(0.1), X1, y)

    print(f"baseline: features={len(n0)}  LOOCV R2={base['r2']:.3f}  RMSE={base['rmse']:.4g}")
    print(f"+LLM    : features={len(n1)}  LOOCV R2={aug['r2']:.3f}  RMSE={aug['rmse']:.4g}")

    st = S.stability_selection(X1, y, n1, n_boot=60, seed=0)
    llm_names = {s["name"] for s in specs}
    print("stability top (LLM features marked *):")
    for d in st[:12]:
        mark = "*" if d["feature"] in llm_names else " "
        print(f"  {mark} {d['feature']:<28} freq={d['freq']:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
