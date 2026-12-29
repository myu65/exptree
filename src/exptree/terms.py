"""Vocabulary styles: the same tree can be described as a hypothesis tree,
a fault tree (FTA), a fishbone, etc. This module keeps the term mapping in one place.

Usage (CLI):
    exptree terms              # default: hypothesis
    exptree terms --style fta  # FTA (頂上事象 / 基本事象 / AND・ORゲート ...)
"""
from __future__ import annotations

STYLES: dict[str, dict[str, str]] = {
    "hypothesis": {
        "label": "仮説ツリー（既定）",
        "root": "ゴール / 主張",
        "leaf": "仮説（葉）",
        "gate_and": "AND（全部必要）",
        "gate_or": "OR（どれか1つ）",
        "prior": "事前確率 prior",
        "falsification": "反証条件",
        "status": "状態（open/supported/refuted/…）",
        "outside": "ツリー外（OUT）",
        "update": "LR によるオッズ更新",
    },
    "fta": {
        "label": "FTA（フォールトツリー解析）",
        "root": "頂上事象 (top event)",
        "leaf": "基本事象 (basic event)",
        "gate_and": "AND ゲート",
        "gate_or": "OR ゲート",
        "prior": "発生確率",
        "falsification": "発生の判定基準",
        "status": "状態（発生 / 未発生 / 未確認）",
        "outside": "未展開事象",
        "update": "証拠による確率更新",
    },
    "fmea": {
        "label": "FMEA（故障モード・影響解析）",
        "root": "影響（システムへの影響）",
        "leaf": "故障モード / 原因",
        "gate_and": "AND（複合原因）",
        "gate_or": "OR（代替原因）",
        "prior": "発生頻度の確率",
        "falsification": "検出・確認の判定基準",
        "status": "状態（確認済み / 否定 / 未確認）",
        "outside": "未列挙モード",
        "update": "証拠による確率更新",
    },
    "fishbone": {
        "label": "フィッシュボーン（6M / 特性要因図）",
        "root": "特性（問題・効果）",
        "leaf": "要因（6M の枝）",
        "gate_and": "（AND/OR は持たない）",
        "gate_or": "（AND/OR は持たない）",
        "prior": "要因の確からしさ",
        "falsification": "確認方法",
        "status": "状態",
        "outside": "その他",
        "update": "証拠による更新",
    },
    "qfd": {
        "label": "QFD（品質機能展開 / 品質の家）※別ツール",
        "root": "要求品質 → 品質特性の行列",
        "leaf": "品質特性 / 機能",
        "gate_and": "（行列の重み）",
        "gate_or": "（行列の重み）",
        "prior": "重要度",
        "falsification": "（該当なし）",
        "status": "（該当なし）",
        "outside": "（該当なし）",
        "update": "（該当なし）",
    },
}


def render_terms(style: str = "hypothesis") -> str:
    if style not in STYLES:
        raise SystemExit(f"unknown style: {style} (choose from {', '.join(STYLES)})")
    t = STYLES[style]
    lines = [f"用語: {t['label']}", ""]
    for k in ("root", "leaf", "gate_and", "gate_or", "prior", "falsification", "status", "outside", "update"):
        lines.append(f"  {k:<14} {t[k]}")
    return "\n".join(lines)
