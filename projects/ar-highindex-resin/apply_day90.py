"""Day 90: 最終判定。開発成功 root を supported にし、量産リスクを別ツリーへ分離する。"""
from pathlib import Path
from exptree.tree import Tree
from exptree import ledger as L
from exptree import history as H
from exptree.edit import remove_node

ROOT = Path(__file__).resolve().parent
TREE = ROOT / "tree.yaml"
LEDGER = ROOT / "ledger.jsonl"
t = Tree.load(TREE)

# 量産リスク（X_lot / X_ao）を開発 root から外し、別ツリーへ移す
remove_node(t, "X_lot")
remove_node(t, "X_ao")

def setn(nid, **kw):
    n = t.nodes[nid]
    for k, v in kw.items():
        setattr(n, k, v)

setn("I_one",
     rationale="Day 90: INT-1B（精製EP-X＋X-C1＋ZrO2 5vol%＋AO 0.3wt%）の独立3バッチ B1/B2/B3 が全10項目合格。n 最小 1.8501/1.8510/1.8502、ΔYI 0.56/0.49/0.78。")
setn("R_rep",
     rationale="Day 90: 独立3バッチ B1/B2/B3 が全項目合格。バッチ平均 n の範囲 0.0011（≤0.006）、15/15 測定点合格。ロット A 内。")
setn("R_dur",
     rationale="Day 90: 500h ΔYI B1 0.56 / B2 0.49 / B3 0.78（全合格）。参考: haze 0.49/0.43/0.57、T450 97.1/97.4/96.8（正式仕様外の参考値）。")
setn("S_shrink",
     rationale="Day 90: 独立3バッチ 2.65/2.71/2.68 で全合格。")
setn("P_two",
     rationale="Day 90: 独立3バッチ Tg 121.0/122.4/120.6 で全合格。二段階熱硬化（60℃3h＋120℃2h）。")

t.apply_lr("I_one", 5.0)     # 0.844 -> 0.964 supported
t.apply_lr("R_rep", 10.0)    # 0.70  -> 0.959 supported
t.apply_lr("R_dur", 3.0)     # 0.942 -> 0.980 supported
t.apply_lr("S_shrink", 3.0)  # 0.942 -> 0.980 supported
t.apply_lr("P_two", 3.0)     # 0.942 -> 0.980 supported

t.settle(); t.prune(); t.save(TREE)
print("DEV root P =", round(t.root_prob(), 4), "status =", t.nodes[t.root_id].status,
      "stop =", t.stop_reason())

# ---------------- 量産リスク用の別ツリー ----------------
prod = Tree({}, "PR", name="ar-highindex-resin-production")
prod.goal = {
    "id": "PR",
    "claim": "INT-1B を量産へ移管できる（別ロット・工程能力・長期信頼性）",
    "kpi": "別ロット3バッチ合格 / n・Tg・haze の Cpk≥1.33 / 耐湿熱後 haze 機構解明 / 長期耐久 OK",
}
prod.cost_unit = {"days": 1, "runs": 1}
prod.threshold_hi = 0.95
prod.threshold_lo = 0.05
from exptree.tree import Node
from exptree.tree import Cost

def add(parent, nid, claim, prior, fals, rat, tags, kind="claim", logic=None, outside=False, cost=(5, 1)):
    n = Node(id=nid, claim=claim, kind=kind, logic=logic, prior=prior, cost=Cost(runs=float(cost[1])),
             falsification=fals, rationale=rat, tags=list(tags), outside=outside)
    n.cost.days = float(cost[0])
    n.parent = parent
    prod.nodes[nid] = n
    if parent and parent in prod.nodes:
        prod.nodes[parent].children.append(nid)

prod.nodes["PR"] = Node(id="PR", claim="INT-1B を量産へ移管できる", kind="question", logic="AND",
                        rationale="開発（tree.yaml）は Day 90 に supported。ここは開発で残った量産リスクだけを扱う別 root。",
                        children=[])
prod.root_id = "PR"

add("PR", "P_lot", "別原料ロット3バッチでも全10項目合格", 0.25,
    "別ロットで n<1.850 または ΔYI>1.0 が出たら反証",
    "X_lot はロット A 内の 3 バッチ合格のみ。ロット B はモノマー n −0.003 で INT-1B の余裕 0.001 を超える。", ["material"])
add("PR", "P_capa", "n・Tg・haze の工程能力 Cpk≥1.33", 0.15,
    "Cpk<1.33 なら反証",
    "n 最小 1.8501 対 規格 1.850、測定 SD 0.00031 → Cpk=(1.8501-1.850)/(3*0.00031)=0.11。Tg 120.6/120、haze 0.28/0.30 も同様に余裕が小さい。", ["method"])
add("PR", "P_haze", "耐湿熱後 haze 増加の機構を説明し抑制できる", 0.35,
    "500h で haze 増加 >0.2pt の機構が説明できなければ反証",
    "Day 90: 500h haze 0.49/0.43/0.57（初期 0.26/0.24/0.28）。T450 97.1/97.4/96.8。正式仕様外だが量産では課題。", ["environment"])
add("PR", "P_long", "長期光照射・熱サイクルで劣化しない", 0.30,
    "光照射 500h で ΔYI>1.0 なら反証",
    "未実施。", ["environment"])
add("PR", "P_wait", "混合後待機時間の影響を管理できる", 0.35,
    "待機 30 分超で ΔYI が +0.3 以上なら反証",
    "B3 は待機 34 分で 500h ΔYI 0.78（B1 18分 0.56、B2 15分 0.49）。3 バッチのみで因果は未確定。", ["method"])
add("PR", "P_area", "大面積成形の反り・複屈折が仕様内", 0.30,
    "大面積で Δn 最大 >1e-4 なら反証",
    "実機は 2 試料のみ。反り 31/38µm、Δn 最大 0.59/0.71。", ["machine"])
add("PR", "OUT_PROD", "上記以外の量産リスク（コスト・収率・装置）", 0.10,
    "該当なし（メタ仮説）", "受け皿。", ["outside"], kind="question", outside=True)

prod.settle(); prod.prune(); prod.save(ROOT / "tree-production.yaml")
print("PROD root P =", round(prod.root_prob(), 4), "status =", prod.nodes[prod.root_id].status)

# ---------------- ledger ----------------
recs = [
 dict(hypothesis_ids=["PRE"],
      design="Day 68 顧客回答と原料受入検査",
      measurements=[{"property": "biref_position", "value": "5点最大"},
                    {"property": "lotA_monomer_n", "value": 1.7912},
                    {"property": "lotA_S_wt_pct", "value": 37.21},
                    {"property": "lotA_residual_S_wt_pct", "value": 0.032}],
      verdict="supported", lr=5.0,
      note="複屈折は有効光学領域5点の最大値、n は5点すべて1.850以上、耐湿熱必須は ΔYI≤1.0 のみ。規格からの僅少逸脱は不合格。"),
 dict(hypothesis_ids=["I_one", "R_rep"],
      design="E-20 INT-1B 独立3バッチ（B1/B2/B3、ロットA）",
      measurements=[{"property": "n_min", "value": "1.8501/1.8510/1.8502"},
                    {"property": "Tg_C", "value": "121.0/122.4/120.6"},
                    {"property": "haze_pct", "value": "0.26/0.24/0.28"},
                    {"property": "shrink_pct", "value": "2.65/2.71/2.68"},
                    {"property": "biref_max_e-4", "value": "0.59/0.64/0.71"},
                    {"property": "batch_n_range", "value": 0.0011}],
      verdict="supported", lr=10.0,
      note="独立3バッチすべてが初期9物性合格。15/15測定点合格。バッチ平均 n 範囲 0.0011。"),
 dict(hypothesis_ids=["R_dur"],
      design="Day 71 先行 500h（INT-1B B1 / INT-2）",
      measurements=[{"property": "dYI_500h", "value": "0.56/1.13"},
                    {"property": "haze_500h", "value": "0.49/0.29"},
                    {"property": "T450_500h", "value": "97.1/97.6"}],
      verdict="supported", lr=3.0,
      note="INT-1B 合格、INT-2 不合格（1.13）。INT-1B 選択は妥当。"),
 dict(hypothesis_ids=["I_one"],
      design="E-21/E-22 実機導光板評価（B1, B3）",
      measurements=[{"property": "FOV_deg", "value": "52.1/51.9"},
                    {"property": "efficiency_rel", "value": "94.8/93.1"},
                    {"property": "weight_rel", "value": "47.8/47.9"},
                    {"property": "warp_um", "value": "31/38"}],
      verdict="supported", lr=5.0,
      note="2 試料で 7/7 合格。重量 47.8%（ガラス比）。"),
 dict(hypothesis_ids=["R_dur"],
      design="Day 90 独立3バッチ 500h 最終",
      measurements=[{"property": "dYI_500h", "value": "0.56/0.49/0.78"},
                    {"property": "haze_500h", "value": "0.49/0.43/0.57"},
                    {"property": "T450_500h", "value": "97.1/97.4/96.8"},
                    {"property": "mass_gain_pct", "value": "0.63/0.58/0.71"}],
      verdict="supported", lr=3.0,
      note="3 バッチすべて ΔYI≤1.0 合格。haze・T450 は正式仕様外の参考値で、初期規格維持なら 3 バッチとも不合格。"),
]
for r in recs:
    L.record_experiment(LEDGER, project="ar-highindex-resin", **r)
H.append_snapshot(t, LEDGER)
print("ledger records:", len(L.load(LEDGER)))
