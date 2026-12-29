"""Day 44: E-12〜E-16（Batch 3 + EP-X 500h）を反映し、ツリーを更新する。"""
from pathlib import Path
from exptree.tree import Tree
from exptree import ledger as L
from exptree import history as H

ROOT = Path(__file__).resolve().parent
TREE = ROOT / "tree.yaml"
LEDGER = ROOT / "ledger.jsonl"
t = Tree.load(TREE)

def setn(nid, **kw):
    n = t.nodes[nid]
    for k, v in kw.items():
        setattr(n, k, v)

setn("R_dur",
     rationale="EP-X 500h ΔYI 2.16（168h 0.82）で不合格。S31 3.02 と同じく高Sは酸化で黄変。S25 0.71・Z05 0.86 は合格。精製 EP-X 168h 0.29、精製＋AO 0.12。",
     falsification="500h ΔYI が全処方で 1.0 超なら反証")
setn("Y_purify",
     rationale="E-14: 再沈精製で残留低分子S 0.180→0.031wt%、168h ΔYI 0.82→0.29、S=O 1.43→1.16。回収率 83%。",
     falsification="精製品の 168h ΔYI が 0.36（S25 実績 0.24 の 1.5 倍）超なら反証")
setn("Y_ao",
     rationale="E-14: 精製品＋ヒンダードフェノール 0.5wt% で 168h ΔYI 0.12、S=O 1.07。転化率 93.9% と最も低いのに ΔYI 最小＝転化率の交絡ではない。",
     falsification="酸化防止剤添加の 168h ΔYI 低減が 0.10 未満なら反証")
setn("M_new",
     rationale="E-12: EP-X2（S38.6wt%、官能基3.1）で n1.856・ν27.2・Tg127・T450 98.5。E-15: X-Z05 で n1.852・ν28.1。",
     falsification="試作組成の n が 1.83 未満 または ν が 25 未満なら反証")
setn("H_new_org",
     rationale="E-12: EP-X2 1.856/27.2（λ0 148nm 系）。n≥1.85・ν≥25 を有機単独で達成。",
     falsification="新規モノマーの実測で n<1.83 または ν<25 なら反証")
setn("H_new_particle",
     rationale="E-15: X-Z05（EP-X＋ZrO2 5vol%）で n1.852。T450 97.9 は散乱が主因（吸収 0.27・散乱 0.15 cm⁻¹）。",
     falsification="10vol% 添加での n 上昇が 0.025 未満なら反証")
setn("I_one",
     rationale="統合候補 INT-1（精製EP-X＋X-C1 二段階＋ZrO2 4-5vol%＋AO）の予測: n1.851-1.853・T450 98.3-98.6・haze 0.18-0.24・shrink 2.70-2.74・Δn 0.38-0.48・Tg 124-128・ΔYI500 予測 0.32。",
     falsification="同一処方で 12 項目のうち 1 項目でも未達なら反証")

t.apply_lr("Y_purify", 40.0)      # 0.35 -> 0.956 supported
t.apply_lr("Y_ao", 60.0)          # 0.25 -> 0.952 supported
t.apply_lr("M_new", 8.0)          # 0.727 -> 0.955 supported
t.apply_lr("H_new_particle", 12.0)  # 0.571 -> 0.941
t.apply_lr("H_new_org", 10.0)     # 0.667 -> 0.952 supported
t.apply_lr("I_one", 2.0)          # 0.35 -> 0.519

t.settle(); t.prune(); t.save(TREE)
print("root P =", round(t.root_prob(), 4), "leaves =", sum(1 for n in t.iter_nodes() if n.is_leaf))

recs = [
 dict(hypothesis_ids=["R_dur"],
      design="E-12 EP-X 耐湿熱 168h/500h",
      measurements=[{"property": "dYI_168h", "value": 0.82}, {"property": "dYI_500h", "value": 2.16},
                    {"property": "SO_ratio_500h", "value": 2.12}, {"property": "T450_500h", "value": 96.9}],
      verdict="refuted", lr=None,
      note="硫黄含有率からの外挿（ΔYI≈13）は大きく外れ 2.16。S 含有率だけでは黄変を説明できない。"),
 dict(hypothesis_ids=["P_two", "D_relax"],
      design="E-13 EP-X 二段階熱硬化（X-C1 60℃3h+120℃2h / X-C2 80℃2h+140℃2h）",
      measurements=[{"property": "n_d", "value": "1.837/1.842/1.845"},
                    {"property": "Tg_C", "value": "114/123/132"},
                    {"property": "shrink_pct", "value": "2.60/2.89/3.18"},
                    {"property": "biref_e-4", "value": "0.39/0.28/0.35"},
                    {"property": "T450_pct", "value": "98.7/98.6/98.1"}],
      verdict="supported", lr=10.0,
      note="X-C2 は 330-380nm に吸収増加（過硬化）。屈折率上昇の大部分は密度上昇（比屈折の変化 <0.6%）。"),
 dict(hypothesis_ids=["H_new_particle", "I_one"],
      design="E-15 EP-X＋ZrO2 3/5vol%（X-C1 硬化）",
      measurements=[{"property": "n_d", "value": "1.842/1.848/1.852"},
                    {"property": "T450_pct", "value": "98.6/98.3/97.9"},
                    {"property": "abs_cm-1", "value": "0.24/0.25/0.27"},
                    {"property": "scat_cm-1", "value": "0.04/0.09/0.15"}],
      verdict="supported", lr=10.0,
      note="X-Z05 は 9 物性中 8 達成（未達は T450 のみ）。損失増は吸収より散乱が主因。"),
 dict(hypothesis_ids=["Y_purify", "Y_ao"],
      design="E-14 EP-X 再沈精製＋ヒンダードフェノール 0.5wt%",
      measurements=[{"property": "residual_S_wt_pct", "value": "0.180/0.031/0.031"},
                    {"property": "dYI_168h", "value": "0.82/0.29/0.12"},
                    {"property": "SO_ratio", "value": "1.43/1.16/1.07"},
                    {"property": "Tg_C", "value": "114/116/112"}],
      verdict="supported", lr=40.0,
      note="精製で 0.82→0.29、AO で 0.12。LC-MS: 未反応チオール 48%、低分子ジスルフィド 27%。除去成分は空気中 60℃ で黄変、N2 では小。"),
 dict(hypothesis_ids=["M_new", "H_new_org"],
      design="E-12 第二世代モノマー EP-X2（S38.6wt%、官能基3.1、X-C1 二段階硬化）",
      measurements=[{"property": "n_d", "value": 1.856}, {"property": "abbe", "value": 27.2},
                    {"property": "Tg_C", "value": 127}, {"property": "T450_pct", "value": 98.5},
                    {"property": "rho", "value": 1.548}, {"property": "shrink_pct", "value": 3.14},
                    {"property": "biref_e-4", "value": 0.72}],
      verdict="supported", lr=10.0,
      note="9 物性中 8 達成、未達は収縮 3.14 のみ。硬化前密度 1.4994→1.5480（+3.2%）。"),
]
for r in recs:
    L.record_experiment(LEDGER, project="ar-highindex-resin", **r)
H.append_snapshot(t, LEDGER)
print("ledger records:", len(L.load(LEDGER)))
