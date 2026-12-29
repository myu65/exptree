"""Day 67: E-16〜E-21（INT-1/INT-2・収縮・酸化促進・耐湿熱中間・ロット変動）を反映。"""
from pathlib import Path
from exptree.tree import Tree
from exptree import ledger as L
from exptree import history as H
from exptree.edit import add_node

ROOT = Path(__file__).resolve().parent
TREE = ROOT / "tree.yaml"
LEDGER = ROOT / "ledger.jsonl"
t = Tree.load(TREE)

def setn(nid, **kw):
    n = t.nodes[nid]
    for k, v in kw.items():
        setattr(n, k, v)

setn("I_one",
     rationale="E-16: INT-1B（精製EP-X＋X-C1＋ZrO2 5vol%＋AO 0.3wt%）が初期9物性を初めて全達成（n1.851・Tg121・haze0.26・T450 98.2・収縮2.65・Δn0.51）。ΔYI 336h 0.34。",
     falsification="同一処方で 12 項目のうち 1 項目でも未達なら反証")
setn("R_dur",
     rationale="E-20: INT-1B 336h ΔYI 0.34（168h 0.14）、3 モデルの 500h 予測 0.49-0.57。INT-2 は 336h 0.68、予測 1.00-1.07。",
     falsification="500h ΔYI が全処方で 1.0 超なら反証")
setn("S_shrink",
     rationale="E-16/E-18: INT-1B 2.65。EP-X2 は転化率 94.1% で 2.94 だが 7 日で 3.00 に進行（室温ドリフト）。",
     falsification="得られた処方の最小収縮が 3.0% 超なら反証")
setn("R_rep",
     rationale="E-21: 同一バッチ内 n 範囲 0.0015（INT-1B）。別ロット B はモノマー n が −0.003 低い。独立バッチは未検証。",
     falsification="同一処方 3 バッチで n_d の範囲が 0.006 超、または Δn が 2 倍超にばらつくなら反証")

# AO と硬化の相互作用、ロット変動 — INTEG の AND 子に追加
add_node(t, parent="INTEG", id="X_ao",
         claim="酸化防止剤の硬化遅延（Tg −7℃）を織り込んで予測できる", prior=0.50, cost=1.0,
         rationale="E-16: INT-1B の Tg は予測 128 に対し実測 121（−7℃）。DSC で AO 添加系は反応開始温度 +6℃、後半速度低下。",
         falsification="AO 添加系の Tg 低下が 3℃ 未満なら反証", tags=["material"], kind="claim")
n = t.nodes["X_ao"]; n.cost.days = 1.0; n.cost.runs = 0.0
t.apply_lr("X_ao", 20.0)   # 0.50 -> 0.952 supported

add_node(t, parent="INTEG", id="X_lot",
         claim="原料ロット変動（モノマー n ±0.003）を吸収して n≥1.850 を満たす", prior=0.40, cost=1.0,
         rationale="E-21: ロット A 1.791 / B 1.788 / C 1.793、S 37.2/37.0/37.4wt%、水分 180/260/140ppm。INT-1B の n 余裕は 0.001 でロット B の −0.003 を吸収できない。",
         falsification="ロット B 相当のモノマーで硬化樹脂 n が 1.850 未満なら反証", tags=["material"], kind="claim")
n = t.nodes["X_lot"]; n.cost.days = 3.0; n.cost.runs = 1.0

t.apply_lr("I_one", 5.0)      # 0.519 -> 0.844
t.apply_lr("R_dur", 2.0)      # 0.889 -> 0.942
t.apply_lr("S_shrink", 2.0)   # 0.889 -> 0.942

t.settle(); t.prune(); t.save(TREE)
print("root P =", round(t.root_prob(), 4), "leaves =", sum(1 for x in t.iter_nodes() if x.is_leaf))

recs = [
 dict(hypothesis_ids=["I_one", "R_dur"],
      design="E-16 統合処方 INT-1A/1B（精製EP-X + X-C1 + ZrO2 4/5vol% + AO 0.3wt%）",
      measurements=[{"property": "n_d", "value": "1.849/1.851"},
                    {"property": "Tg_C", "value": "119/121"},
                    {"property": "haze_pct", "value": "0.19/0.26"},
                    {"property": "T450_pct", "value": "98.5/98.2"},
                    {"property": "shrink_pct", "value": "2.68/2.65"},
                    {"property": "biref_e-4", "value": "0.42/0.51"}],
      verdict="supported", lr=5.0,
      note="INT-1B が初期9物性を初達成。余裕は n+0.001、Tg+1℃、haze+0.04pt。Tg は予測 128 に対し 121（−7℃）。"),
 dict(hypothesis_ids=["I_one"],
      design="E-17 INT-2（精製EP-X2 + ZrO2 5vol% + X-C1）",
      measurements=[{"property": "n_d", "value": 1.866}, {"property": "Tg_C", "value": 131},
                    {"property": "shrink_pct", "value": 2.96}, {"property": "biref_e-4", "value": 0.89},
                    {"property": "T450_pct", "value": 98.2}, {"property": "haze_pct", "value": 0.21}],
      verdict="inconclusive", lr=None,
      note="初期9物性を全達成。ただし外周の複屈折が最大 1.08e-4 で超過。"),
 dict(hypothesis_ids=["S_shrink"],
      design="E-18 EP-X2 の転化率と収縮（94.1/96.2/98.4%）",
      measurements=[{"property": "shrink_pct", "value": "2.94/3.04/3.14"},
                    {"property": "Tg_C", "value": "116/122/127"},
                    {"property": "n_d", "value": "1.849/1.852/1.856"},
                    {"property": "drift_7d_shrink", "value": "2.94->3.00"}],
      verdict="inconclusive", lr=None,
      note="転化率で収縮は動くが、3 条件が重なる領域はない。低転化率は室温で進行し長期安定性に懸念。"),
 dict(hypothesis_ids=["Y_purify", "Y_ao"],
      design="E-19 100℃×72h 酸化促進（転化率 94.6±0.2% に統一）",
      measurements=[{"property": "dYI_air", "value": "1.42/0.46/0.19"},
                    {"property": "dYI_N2", "value": "0.17/0.11/0.09"},
                    {"property": "addback_dYI", "value": "0/0.05/0.10/0.15wt% -> 0.46/0.72/1.03/1.37"}],
      verdict="supported", lr=10.0,
      note="同一転化率でも精製・AO の効果。除去成分の再添加で黄変が増加（用量依存）。"),
 dict(hypothesis_ids=["R_dur"],
      design="E-20 耐湿熱 168h/336h（INT-1B / INT-2）",
      measurements=[{"property": "dYI_168h", "value": "0.14/0.31"},
                    {"property": "dYI_336h", "value": "0.34/0.68"},
                    {"property": "pred_500h", "value": "0.49-0.57 / 1.00-1.07"},
                    {"property": "dhaze_336h", "value": "0.16/0.05"}],
      verdict="inconclusive", lr=2.0,
      note="INT-1B は余裕、INT-2 は境界。500h は Day 71。"),
 dict(hypothesis_ids=["R_rep", "X_lot"],
      design="E-21 同一バッチ内ばらつきと原料ロット変動",
      measurements=[{"property": "within_batch_n_range", "value": "0.0015/0.0014"},
                    {"property": "lot_monomer_n", "value": "1.791/1.788/1.793"},
                    {"property": "lot_S_wt_pct", "value": "37.2/37.0/37.4"},
                    {"property": "biref_max_e-4", "value": "0.59/1.08"}],
      verdict="inconclusive", lr=None,
      note="ロット B はモノマー n −0.003。INT-2 は外周複屈折 1.08e-4。"),
]
for r in recs:
    L.record_experiment(LEDGER, project="ar-highindex-resin", **r)
H.append_snapshot(t, LEDGER)
print("ledger records:", len(L.load(LEDGER)))
