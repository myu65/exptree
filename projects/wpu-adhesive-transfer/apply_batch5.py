import sys
sys.path.insert(0, "src")
from exptree.tree import Tree, Cost
from exptree.edit import add_node, update_node, remove_node
from exptree import ledger, history

T = "projects/wpu-adhesive-transfer/tree.yaml"
L = "projects/wpu-adhesive-transfer/ledger.jsonl"
tree = Tree.load(T)

def upd(nid, lr, note):
    r = tree.apply_lr(nid, lr, note=note)
    ledger.record_experiment(L, project="wpu-adhesive-transfer", hypothesis_ids=[nid],
                             design="lr update", verdict=r["status"], lr=lr,
                             note=f"{note} / p {r['prior']:.3f}→{r['posterior']:.3f}")
    print(f"{nid:<12} LR={lr:<5} p {r['prior']:.3f}->{r['posterior']:.3f} {r['status']}")

# ---- 単独では合格に届かず、事前反証条件を満たした ----
upd("H_agg", 0.08, "E-08/E-09/E-11: 給水30分で粗粒を下げても L2 6.00 / P1 5.60 / L6 5.70 MPa で7.0未満（事前反証条件）")
upd("H_contam", 0.1, "E-08 L3 5.20 / E-09 P2 4.82 MPa（すすぎ3回で導電率は下がるが7.0未満）→ 残渣単独では主因でない")
upd("F_feed", 0.05, "E-09 P1 5.60 MPa（給水30分の20kg品が7.0未満）→ 給水変更単独では対策として不足")
upd("F_neutral", 0.1, "E-08 L4 旧ポリオール 3.60 MPa（L1 3.48 と同等）→ 原料・中和度系の変更では直らない")

remove_node(tree, "F_neutral")
remove_node(tree, "H_agg")

# ---- 2因子のAND的構造を明示する新規葉 ----
two = add_node(tree, parent="CH_PROC", id="H_two",
    claim="給水速度とすすぎ回数の2因子が独立に寄与し、両方を旧条件に戻す必要がある",
    prior=0.55, cost=6.0, tags=["method"],
    rationale=("E-08/E-09: 給水30分のみ L2 6.00 / P1 5.60、すすぎ3回のみ L3 5.20 / P2 4.82、どちらも7.0未満。"
               "13試料の重回帰で 強度 = 17.02 − 2.70×粗粒% − 7.49×導電率 (R²=0.86)。"
               "7.0以上は 粗粒≤0.3% かつ 導電率≤1.27 の旧品水準を両方満たすA-01〜A-03のみ。組合せはL7で検証。"),
    falsification="給水30分＋すすぎ3回のラボ試料L7の湿熱後強度が 7.0 MPa 未満なら反証")
two.cost = Cost(days=6.0, runs=3.0, money_jpy=0.0)
update_node(tree, "H_contam",
    rationale="E-08 L3（すすぎ3回）: 導電率1.25・界面剥離31%・強度5.20 MPa、E-09 P2: 導電率1.26・界面剥離35%・強度4.82 MPa。単独では7.0未満だが、界面剥離を下げる寄与は確認（L1 59%→L3 31%）。")

combo = add_node(tree, parent="FIX", id="F_combo",
    claim="給水30分×すすぎ3回の工程変更（処方変更なし）で湿熱後7.0MPa以上を達成",
    prior=0.45, cost=12.0, tags=["method"],
    rationale=("E-08/E-09: 給水変更は +2.5 MPa（L1 3.48→L2 6.00）、すすぎ追加は +1.7 MPa（L1 3.48→L3 5.20）。"
               "加法なら 7.7 MPa で合格見込み。処方変更を伴わないので顧客の再認定が不要。ラボL7（Day19-20→湿熱Day28-29）と20kgパイロットP5（Day21→Day29-30）で検証。"),
    falsification="給水30分＋すすぎ3回のラボ試料L7の湿熱後強度が 7.0 MPa 未満なら反証")
combo.cost = Cost(days=12.0, runs=4.0, money_jpy=0.0)

# 既存葉の文言更新
update_node(tree, "F_add", claim="架橋剤（カルボジイミド等）の後添加で湿熱後7.0MPa以上を達成")
update_node(tree, "F_feed", claim="給水25〜30分への変更単独で湿熱後7.0MPa以上を達成")
update_node(tree, "FIX", rationale="E-08/E-09/E-11: 単独の工程変更（給水 or すすぎ）では 5.2〜6.0 MPa で不足。2因子を併施する工程変更（F_combo）が本命、処方変更が必要な場合の保険が架橋剤（F_add）。")

pruned = tree.prune()
tree.settle()
tree.validate()
tree.save(T)
history.append_snapshot(tree, L)
print("pruned:", pruned)
print("root P:", round(tree.root_prob(), 4), "exp cost:", round(tree.expected_cost(), 2))
