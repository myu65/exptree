import sys
sys.path.insert(0, "src")
from exptree.tree import Tree, Cost
from exptree.edit import update_node, remove_node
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

# 鎖延長剤の添加時間差: 記録で確認（18分→4分）＋ 低分子画分 23.1/17.6 vs 5.2%
upd("H_mono", 5.0, "E-20/E-21: 鎖延長剤投入 旧18分（細く手動）→新4分（自動計量）。水抽出 6.5/4.7% vs 1.8%、GPC低分子画分 23.1/17.6% vs 5.2%。標準書に添加時間の規定なし")
# 低温の循環戻りと添加の重複: B-01 4.0分/20.1℃(2.78), B-03 4.0/19.8(3.00), B-02 2.8/22.4(4.10)
upd("H_rxn", 2.5, "E-20: 外部循環戻り 18.7–22.4℃ と槽内32℃の差。重複時間 B-01 4.0分/B-03 4.0分/B-02 2.8分。混合時間 旧35秒→新95秒。B-02は重複最短・戻り最高で新ライン内最良(4.10MPa)")
# 連続N2は雰囲気安定化目的で反応工程の変更意図なし
upd("H_n2", 0.5, "E-20: 設備メーカーは連続N2を雰囲気安定化目的と回答、反応工程の変更意図なし。NMR平均組成も同じ")
# TOCは両者低く有機物は否定
upd("H_water_toc", 0.25, "E-21: TOC 旧0.18 / RO 0.24 mg/L で差なし。用水の有機物・コロイドは否定")
remove_node(tree, "H_water_toc")

update_node(tree, "H_mono",
    claim="鎖延長剤の添加時間が旧18分→新4分に短縮され重合が不均一になる",
    rationale=("E-20: 旧=手動で細く15–20分、新=自動計量・ポンプで4分。標準書に添加時間規定なし。"
               "E-21: 水抽出成分 A1.8/B6.5/L7 4.7%、GPC低分子画分 A5.2/B23.1/L7 17.6%、可溶分Mnは同じ。"
               "水抽出に親水ジオール・ウレタンオリゴマー・ウレア低分子。NMR平均組成は同じ。ラボで添加時間4–25分を振って検証。"),
    falsification="鎖延長剤の添加時間を18分に戻したL13の吸水率が L7 比 0.5pt 未満の低下かつ湿熱後強度が 7.0 MPa 未満なら反証")
update_node(tree, "H_rxn",
    claim="外部循環の低温戻り（18–22℃）が鎖延長中の槽内を局所冷却し重合が不均一になる",
    rationale=("E-20: 新ラインは外部循環冷却（120L/min）の戻り温度 18.7–22.4℃ が槽内代表 32℃ と大きく違う。"
               "B-01/B-03 は添加と4.0分重複（2.78/3.00 MPa）、B-02 は2.8分（22.4℃）で4.10 MPa。"
               "混合時間も旧35秒→新95秒。T2は製造記録に転記されていなかった。ラボで循環戻り20℃ vs 32℃を振って検証。"),
    falsification="循環戻りを32℃にしたL13の吸水率が L7 比 0.5pt 未満の低下かつ湿熱後強度が 7.0 MPa 未満なら反証")
update_node(tree, "H_n2",
    claim="連続N2供給（旧は開始時のみ）が反応組成・気液平衡を変える",
    rationale="E-20: 設備メーカーは雰囲気安定化目的と回答。E-21 NMR平均組成・Mnに差なし。prior 0.075に低下。",
)
update_node(tree, "F_root",
    claim="鎖延長剤の添加時間を18分に戻し循環戻りを常温にする工程変更で湿熱後7.0MPa以上を達成",
    rationale=("E-20/E-21: 低分子画分・水抽出成分が残差の実体。L7条件（給水30分+すすぎ3回）の上に鎖延長18分×循環戻り32℃の2×2で検証。"
               "処方変更なしで顧客再認定が不要。パイロットP6（Day39）は両方旧相当で実施。"),
    falsification="L13（鎖延長18分＋循環戻り32℃）の湿熱後強度が 7.0 MPa 未満なら反証")

pruned = tree.prune()
tree.settle()
tree.validate()
tree.save(T)
history.append_snapshot(tree, L)
print("pruned:", pruned)
print("root P:", round(tree.root_prob(), 4), "exp cost:", round(tree.expected_cost(), 2))
