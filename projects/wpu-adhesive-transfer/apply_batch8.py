import sys
sys.path.insert(0, "src")
from exptree.tree import Tree, Cost
from exptree.edit import add_node, update_node
from exptree import ledger, history

T = "projects/wpu-adhesive-transfer/tree.yaml"
L = "projects/wpu-adhesive-transfer/ledger.jsonl"
tree = Tree.load(T)

def upd(nid, lr, note):
    r = tree.apply_lr(nid, lr, note=note)
    ledger.record_experiment(L, project="wpu-adhesive-transfer", hypothesis_ids=[nid],
                             design="lr update", verdict=r["status"], lr=lr,
                             note=f"{note} / p {r['prior']:.3f}→{r['posterior']:.3f}")
    print(f"{nid:<11} LR={lr:<5} p {r['prior']:.3f}->{r['posterior']:.3f} {r['status']}")

upd("H_mono", 30.0, "E-24: 添加18分のL12 7.22 / L13 7.60 / L14 7.54（4分のL7 6.40）。水抽出 4.7→1.8-2.2%、低分子画分 17.6→5.4-7.2%")
upd("H_rxn", 20.0, "E-24: 戻り32℃のL11 7.12 / L13 7.60 / L14 7.54（低温のL7 6.40）。界面剥離 24→11-13%")
upd("F_root", 40.0, "E-24 L13 7.60 / L14 7.54 / E-25 P6 7.50（20kg、5/5合格、処方変更なし）")

# ---- 最小限の必要対策条件（QA・製造部長の確認事項）を新しい AND 子として追加 ----
mn = add_node(tree, parent="R", id="MIN",
    claim="最小限の必要対策条件（変更項目の絞り込み）を特定できる",
    kind="question", logic="OR", cost=1.0, tags=["method"],
    rationale=("QA/製造部長の要求: 給水30分(+18分)・すすぎ3回(排水増)・鎖延長18分・戻り32℃のうち、どれが必須かを区別する。"
               "E-24: 給水30分＋すすぎ3回の上では、鎖延長の変更は添加時間だけ（L11 7.12）でも戻り温度だけ（L12 7.22）でも合格。"
               "鎖延長だけを直して給水12分・すすぎ2回のまま合格するかは未検証。Day 50-51のラボ2条件で検証。"),
    falsification="このゲートは絞り込みの結果を扱う")
mn.cost = Cost(days=1.0, runs=0.0, money_jpy=0.0)

m1 = add_node(tree, parent="MIN", id="F_min_chain",
    claim="鎖延長条件の修正のみ（給水12分・すすぎ2回のまま）で湿熱後7.0MPa以上",
    prior=0.30, cost=11.0, tags=["method"],
    rationale="給水12分・すすぎ2回は粗粒1.2%・導電率1.4にもなる（B平均で2.78-3.00 MPa）。鎖延長を直しても粗粒・イオンの寄与が残るかを直接見る。",
    falsification="給水12分・すすぎ2回＋鎖延長18分/32℃の試作の湿熱後強度が 7.0 MPa 未満なら反証")
m1.cost = Cost(days=11.0, runs=2.0, money_jpy=0.0)

m2 = add_node(tree, parent="MIN", id="F_min_feed",
    claim="給水30分＋鎖延長修正（すすぎ2回のまま）で湿熱後7.0MPa以上",
    prior=0.35, cost=11.0, tags=["method"],
    rationale="すすぎ3回の排水増を避けられるかを判定する。給水30分は粗粒を旧並みにし、鎖延長修正で低分子を下げる組合せ。",
    falsification="給水30分・すすぎ2回＋鎖延長18分/32℃の試作の湿熱後強度が 7.0 MPa 未満なら反証")
m2.cost = Cost(days=11.0, runs=2.0, money_jpy=0.0)

out = add_node(tree, parent="MIN", id="OUT_MIN",
    claim="上記以外の最小構成（すすぎ3回維持で給水12分など）",
    prior=0.10, cost=11.0, tags=["outside"], outside=True,
    rationale="受け皿。", falsification="該当なし（メタ仮説）")
out.cost = Cost(days=11.0, runs=2.0, money_jpy=0.0)

pruned = tree.prune()
tree.settle()
tree.validate()
tree.save(T)
history.append_snapshot(tree, L)
print("pruned:", pruned)
print("root P:", round(tree.root_prob(), 4), "exp cost:", round(tree.expected_cost(), 2))
print("R status:", tree.nodes["R"].status)
