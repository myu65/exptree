"""Day 29: E-06〜E-11（Batch 2 + 耐湿熱）を反映し、ツリーを更新する。"""
from pathlib import Path
from exptree.tree import Tree
from exptree import ledger as L
from exptree import history as H
from exptree.edit import add_node, remove_node, update_node

ROOT = Path(__file__).resolve().parent
TREE = ROOT / "tree.yaml"
LEDGER = ROOT / "ledger.jsonl"
t = Tree.load(TREE)

def setn(nid, **kw):
    n = t.nodes[nid]
    for k, v in kw.items():
        setattr(n, k, v)

# ---------------- 主張・根拠の更新 ----------------
setn("H_spec",
     rationale="E-06: 顧客は n1.85・ν25・ρ2.0・0.5mm すべて緩和不可（視野角・色収差・重量予算）。組成・成形法・コストは制約なし。",
     falsification="顧客が n・ν・ρ の 3 制約すべてを譲れないと回答したら反証")
setn("H_new_org",
     rationale="E-10: EP-X は S37.2wt%・n1.837・ν28.4・ρ1.51・λ0=148nm（S31 の 153nm より低い）。n は目標まで 0.013。",
     falsification="新規モノマーの実測で n<1.83 または ν<25 なら反証")
setn("H_new_particle",
     rationale="E-07/E-08: Nb2O5 15vol% で n1.846（EP-H 母材）、10vol% で +0.037（L-0）/+0.052（L-H）。ただし 10vol% で T450 が 2.0pt 落ちる。",
     falsification="10vol% 添加での n 上昇が 0.025 未満なら反証")
setn("M_episulfide",
     rationale="E-07: EP-H（高S芳香族エピスルフィド）は n1.791・ν23.9・ρ1.490 で n・ν とも不足。",
     falsification="試作組成の n が 1.82 未満 または ν が 25 未満なら反証")
setn("M_new",
     rationale="E-07/E-10: EP-X 1.837/28.4（有機単独）、N-E15 1.846/22.9（Nb2O5 15vol%）。n と ν の両立は EP-X が最良。",
     falsification="試作組成の n が 1.83 未満 または ν が 25 未満なら反証")
setn("D_relax",
     rationale="E-09: 二段階硬化で Δn が S28 0.85→0.31、S31 1.35→0.48。7 日後も維持。UV 中の最高温度 87→42℃。拘束下では低下しない（応力支配）。",
     falsification="後硬化 120℃×2h 後も Δn が 1.5e-4 超なら反証")
setn("P_two",
     claim="二段階硬化で Δn≤1e-4 と Tg≥120℃ を達成する",
     rationale="E-09: S28 Tg112→124・Δn0.85→0.31、S31 Tg128→139・Δn1.35→0.48、転化率 97.6→99.1 / 96.8→99.3。収縮は改善せず（3.1→3.2、3.5→3.7）なので別葉に分離。",
     falsification="二段階硬化で Tg<120℃ または Δn>1e-4 なら反証")
setn("R_dur",
     claim="500h ΔYI≤1.0 を満たす処方がある",
     rationale="E-11: 500h で S25 0.71○、Z05 0.86○、Z10 1.12×、S28 1.34×、S31 3.02×。S31 は乾燥で 3.02→2.91（回復せず）S=O 2.8 倍＝酸化。Z10 は haze 1.65→0.98 に部分回復＝吸湿。",
     falsification="500h ΔYI が全処方で 1.0 超なら反証")

# ---------------- LR 適用 ----------------
t.apply_lr("H_spec", 0.08)          # 0.35 -> 0.041 refuted
t.apply_lr("H_new_org", 6.0)        # 0.25 -> 0.667
t.apply_lr("H_new_particle", 4.0)   # 0.25 -> 0.571
t.apply_lr("M_episulfide", 0.05)    # 0.10 -> 0.0055 refuted
t.apply_lr("M_new", 4.0)            # 0.40 -> 0.727
t.apply_lr("D_relax", 25.0)         # 0.45 -> 0.953 supported
t.apply_lr("P_two", 20.0)           # 0.45 -> 0.943 supported
t.apply_lr("R_dur", 8.0)            # 0.50 -> 0.889

# ---------------- 新規ノード ----------------
def add(parent, nid, claim, prior, falsification, rationale, tags, cost=(1, 0), outside=False, logic=None):
    add_node(t, parent=parent, id=nid, claim=claim, prior=prior,
             cost=1.0, rationale=rationale, falsification=falsification, tags=tags,
             outside=outside, kind="question" if (outside or logic) else "claim", logic=logic)
    n = t.nodes[nid]
    n.cost.days = float(cost[0]); n.cost.runs = float(cost[1])
    return n

# 収縮（二段階硬化で改善しなかったので独立葉に）
add("R", "S_shrink", "体積収縮 ≤3.0% を満たす処方がある", 0.50,
    "得られた処方の最小収縮が 3.0% 超なら反証",
    "E-04/E-07/E-10: S25 2.8%、EP-X 2.6%、N-E15 3.0%、N-S15 3.0%。二段階硬化では改善せず（S28 3.2、S31 3.7）。",
    ["method"], cost=(3, 1))
t.apply_lr("S_shrink", 8.0)         # 0.50 -> 0.889

# 黄変（n と ΔYI の両立）
add("R", "YEL", "n≥1.85 と 500h ΔYI≤1.0 を両立する打ち手がある", None,
    "該当なし（ゲート）", "E-11: ΔYI は S 含有率とともに増大（S25 0.71→S31 3.02、ln 傾き 0.241/wt%）。S31 は乾燥で回復せず S=O 2.8 倍＝酸化、Z10 は haze が部分回復＝吸湿。",
    ["material"], cost=(1, 0), logic="OR")
add("YEL", "Y_purify", "残留低分子Sの除去＋後硬化で EP-X の 500h ΔYI≤1.0 を満たす", 0.35,
    "精製品の 168h ΔYI が 0.36（S25 実績 0.24 の 1.5 倍）超なら反証",
    "EP-X の残留低分子硫黄 0.18wt%、未硬化モノマーが 7 日で黄変、330nm に吸収肩。精製と後硬化（転化率 94.6%）で酸化源を減らす。",
    ["material"], cost=(7, 2))
add("YEL", "Y_ao", "酸化防止剤で高S処方の 500h ΔYI≤1.0 を満たす", 0.25,
    "酸化防止剤添加の 168h ΔYI 低減が 0.10 未満なら反証",
    "酸化機構（S=O 2.8 倍、乾燥で回復せず）なのでラジカル捕捉剤が効く可能性。ヒンダードフェノール/ホスファイト 1 水準。",
    ["material"], cost=(7, 2))
add("YEL", "Y_lowS", "S≤30wt%＋粒子で n≥1.85 と ΔYI≤1.0 を両立する", 0.25,
    "S≤30wt%＋粒子 10vol% で n≥1.85 に届かないなら反証",
    "S25（25wt%）は ΔYI 0.71 で合格。S≤30wt% の母材（n≈1.74-1.79）＋ ZrO2 10vol%（+0.027）では n 1.77-1.82 で不足の見込み。",
    ["material"], cost=(7, 2))
add("YEL", "OUT_YEL", "上記以外の黄変対策（酸素バリア・封止・添加剤）", 0.10,
    "該当なし（メタ仮説）", "受け皿。", ["outside"], cost=(5, 1), outside=True)

# 統合（同一処方・同一工程）— 別処方の寄せ集めで AND を支持しないためのゲート
add("R", "INTEG", "同一処方・同一工程で全 12 項目を満たす", None,
    "該当なし（ゲート）", "E-06〜E-10 は別処方の寄せ集め（S31 で Δn、EP-X で n、S25 で ΔYI）。同一処方で 12 項目を満たすことを明示的に要求する。",
    ["method"], cost=(1, 0), logic="AND")
add("INTEG", "I_one", "同一処方・同一工程で 12 項目すべてを満たす試料が得られる", 0.35,
    "同一処方で 12 項目のうち 1 項目でも未達なら反証",
    "現時点の最良は EP-X（n1.837・Tg114 の 2 項目のみ未達、ΔYI 未測定）。後硬化で Tg、2 世モノマーで n を埋める。",
    ["method"], cost=(10, 3))
update_node(t, "R_rep", parent="INTEG")
remove_node(t, "REL")

t.settle(); t.prune(); t.save(TREE)
print("root P =", round(t.root_prob(), 4), "leaves =", sum(1 for n in t.iter_nodes() if n.is_leaf))

# ---------------- ledger ----------------
recs = [
 dict(hypothesis_ids=["H_spec"],
      design="E-06 顧客への仕様緩和の確認",
      measurements=[{"property": "relax_n", "value": "no"}, {"property": "relax_nu", "value": "no"},
                    {"property": "relax_rho", "value": "no"}, {"property": "relax_thickness", "value": "no"}],
      verdict="refuted", lr=0.08,
      note="n1.85・ν25・ρ2.0・0.5mm すべて緩和不可。組成・成形法・コストは制約なし。"),
 dict(hypothesis_ids=["M_new", "H_new_particle"],
      design="E-07 Nb2O5 5nm 分散（既存 L-0、10/15vol%、S31 と EP-H）",
      measurements=[{"property": "n_d", "value": "1.800/1.821/1.846"},
                    {"property": "abbe", "value": "24.9/24.1/22.9"},
                    {"property": "rho", "value": "1.756/1.914/1.957"},
                    {"property": "haze_pct", "value": "0.27/0.63/0.91"},
                    {"property": "T450_pct", "value": "97.0/96.1/94.7"},
                    {"property": "SAXS_Rg_nm", "value": "4.1->11.8 (硬化前後)"}],
      verdict="inconclusive", lr=4.0,
      note="N-E15 で n1.846/ρ1.957。ν22.9・haze0.91・T450 94.7 が不足。SAXS で硬化中に Rg 4.1→11.8nm（凝集は硬化中に進行）。"),
 dict(hypothesis_ids=["H_new_particle"],
      design="E-08 高屈折表面修飾剤 L-H（S31 母材、10vol%）",
      measurements=[{"property": "n_d", "value": "Z-L0 1.790 / Z-LH 1.798 / N-L0 1.800 / N-LH 1.815"},
                    {"property": "haze_pct", "value": "0.22/0.49/0.27/0.68"},
                    {"property": "SAXS_Rg_nm", "value": "Z-LH 12.6 / N-LH 18.4"},
                    {"property": "coverage_pct", "value": "L-0 94 / L-H 72"}],
      verdict="inconclusive", lr=4.0,
      note="L-H は n を +0.008/+0.015 上げるが被覆率 72%・haze 倍増・耐熱 192℃。高n化と分散安定化の両立は未達。"),
 dict(hypothesis_ids=["D_relax", "P_two"],
      design="E-09 二段階硬化（低照度 UV + 120℃×2h）S28/S31",
      measurements=[{"property": "Tg_C", "value": "S28 112->124 / S31 128->139"},
                    {"property": "biref_e-4", "value": "S28 0.85->0.31 / S31 1.35->0.48"},
                    {"property": "shrink_pct", "value": "S28 3.1->3.2 / S31 3.5->3.7"},
                    {"property": "conversion_pct", "value": "97.6->99.1 / 96.8->99.3"}],
      verdict="supported", lr=25.0,
      note="Δn と Tg は改善、収縮は悪化。UV 中最高温度 87→42℃。拘束下では Δn が下がらない＝応力支配。"),
 dict(hypothesis_ids=["H_new_org", "M_new"],
      design="E-10 新規高Sエピスルフィドモノマー EP-X（熱硬化 0.5mm）",
      measurements=[{"property": "n_d", "value": 1.837}, {"property": "abbe", "value": 28.4},
                    {"property": "rho", "value": 1.51}, {"property": "Tg_C", "value": 114},
                    {"property": "haze_pct", "value": 0.08}, {"property": "T450_pct", "value": 98.7},
                    {"property": "shrink_pct", "value": 2.6}, {"property": "biref_e-4", "value": 0.39},
                    {"property": "S_wt_pct", "value": 37.2}, {"property": "conversion_pct", "value": 94.6},
                    {"property": "residual_heat_Jg", "value": 8.2}],
      verdict="inconclusive", lr=6.0,
      note="λ0=148nm。n は 1.85 まで 0.013、Tg は 120 まで 6℃。他は全合格。500h 耐湿熱は Day 44 判定。"),
 dict(hypothesis_ids=["R_dur"],
      design="E-11 耐湿熱 168h/500h（S25/S28/S31/Z05/Z10）",
      measurements=[{"property": "dYI_500h", "value": "S25 0.71 / S28 1.34 / S31 3.02 / Z05 0.86 / Z10 1.12"},
                    {"property": "dhaze_500h", "value": "0.03/0.05/0.08/0.38/0.94"},
                    {"property": "SO_ratio", "value": "S31 2.8 / Z10 1.4"},
                    {"property": "dry_recovery_dYI", "value": "S31 2.91 / Z10 1.05"}],
      verdict="supported", lr=8.0,
      note="S25 0.71・Z05 0.86 が合格。黄変は酸化（乾燥で回復せず S=O 2.8 倍）、Z10 の haze は吸湿（部分回復）。"),
]
for r in recs:
    L.record_experiment(LEDGER, project="ar-highindex-resin", **r)
H.append_snapshot(t, LEDGER)
print("ledger records:", len(L.load(LEDGER)))
