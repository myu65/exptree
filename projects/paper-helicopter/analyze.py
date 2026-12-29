#!/usr/bin/env python3
"""Paper-helicopter screening: main effects -> LR -> tree update -> conclusion.

Data: Box (1991) "Teaching Engineers Experimental Design with a Paper Helicopter"
16-run 1/16 fraction of a 2^8 design (8 factors, flight time in seconds).

Usage:
    PYTHONPATH=src python projects/paper-helicopter/analyze.py
"""
from __future__ import annotations

import csv
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from exptree import priority as P  # noqa: E402
from exptree.tree import Tree  # noqa: E402

HERE = Path(__file__).resolve().parent
CSV = HERE / "data" / "helicopter_16runs.csv"
TREE = HERE / "tree.yaml"
REPORT = HERE / "reports" / "screening.md"

FACTORS = ["P", "W", "L", "B", "C", "F", "T", "M"]
NODE = {f: f"H_{f}" for f in FACTORS}
# main effects printed in Box (1991) Figure 2
PUBLISHED = {"P": 0.13, "W": 0.77, "L": -0.40, "B": 0.02, "C": 0.05, "F": -0.10, "T": -0.15, "M": 0.17}


def load():
    with open(CSV, encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        for f in FACTORS:
            r[f] = 1.0 if r[f] == "+" else -1.0
        r["flight_time"] = float(r["flight_time"])
    return rows


def main() -> int:
    rows = load()
    n = len(rows)
    y = [r["flight_time"] for r in rows]
    grand = sum(y) / n
    effects = {}
    for f in FACTORS:
        plus = [r["flight_time"] for r in rows if r[f] > 0]
        minus = [r["flight_time"] for r in rows if r[f] < 0]
        effects[f] = sum(plus) / len(plus) - sum(minus) / len(minus)

    # main-effects model residuals -> sigma
    b = {f: effects[f] / 2 for f in FACTORS}
    fitted = [grand + sum(b[f] * r[f] for f in FACTORS) for r in rows]
    resid = [yi - fi for yi, fi in zip(y, fitted)]
    df = n - 1 - len(FACTORS)
    sigma = math.sqrt(sum(e * e for e in resid) / df)
    se_effect = sigma * math.sqrt(2 / (n / 2))  # mean+ - mean-, 8 runs each

    print(f"n={n} runs, grand mean={grand:.3f} s, residual sigma={sigma:.3f} s (df={df}), se(effect)={se_effect:.3f}")
    print()
    print(f"{'factor':<7}{'effect':>8}{'paper':>8}{'t':>7}{'LR':>12}  node")
    updates = []
    for f in FACTORS:
        t = effects[f] / se_effect
        lr = min(math.exp(0.5 * t * t), 1e6)
        print(f"{f:<7}{effects[f]:>+8.3f}{PUBLISHED[f]:>+8.2f}{t:>7.2f}{lr:>12.1f}  {NODE[f]}")
        updates.append((NODE[f], lr, f))

    print()
    tree = Tree.load(TREE)
    print(f"before: root P={tree.root_prob():.3f}")
    for nid, lr, f in updates:
        out = tree.apply_lr(nid, lr)
        print(f"  {nid:<4} prior {out['prior']:.3f} -> posterior {out['posterior']:.3f} ({out['status']})")
    pruned = tree.prune()
    print(f"after:  root P={tree.root_prob():.3f}  status={tree.nodes[tree.root_id].status}")
    print(f"pruned: {', '.join(pruned) if pruned else '(none)'}")
    print()
    print(P.format_advice(P.advise(tree)))

    # corner means (W x L)
    corners = {}
    for ws in (+1.0, -1.0):
        for ls in (+1.0, -1.0):
            vals = [r["flight_time"] for r in rows if r["W"] == ws and r["L"] == ls]
            corners[(ws, ls)] = sum(vals) / len(vals)
    best = max(corners.items(), key=lambda kv: kv[1])
    print()
    print("corners (W, L):")
    for (ws, ls), m in corners.items():
        tag = " <-- best" if (ws, ls) == best[0] else ""
        print(f"  W{'+' if ws > 0 else '-'} L{'+' if ls > 0 else '-'}: {m:.2f} s{tag}")

    # report
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# 紙ヘリコプター 16ラン・スクリーニング結果",
        "",
        f"- 全体平均: {grand:.3f} s / 残差σ: {sigma:.3f} s / se(効果): {se_effect:.3f} s",
        "",
        "| 因子 | 効果 (s) | 文献値 | t | LR | ノード |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for f in FACTORS:
        t = effects[f] / se_effect
        lr = min(math.exp(0.5 * t * t), 1e6)
        lines.append(f"| {f} | {effects[f]:+.3f} | {PUBLISHED[f]:+.2f} | {t:.2f} | {lr:.2f} | {NODE[f]} |")
    lines += ["", f"- 更新後: root P={tree.root_prob():.3f}, status={tree.nodes[tree.root_id].status}", ""]
    lines += ["## 4隅の平均（W × L）", "", "| 隅 | 平均 (s) |", "|---|---:|"]
    for (ws, ls), m in corners.items():
        lines.append(f"| W{'+' if ws > 0 else '-'} L{'+' if ls > 0 else '-'} | {m:.2f} |")
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nreport: {REPORT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
