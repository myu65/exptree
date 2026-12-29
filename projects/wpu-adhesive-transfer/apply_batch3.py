import sys
sys.path.insert(0, "src")
from exptree.tree import Tree, Cost
from exptree.edit import add_node, update_node
from exptree import ledger, history

T = "projects/wpu-adhesive-transfer/tree.yaml"
L = "projects/wpu-adhesive-transfer/ledger.jsonl"
tree = Tree.load(T)

# ---- 新規: 粗粒が湿熱破壊の起点になる（L2/P1の湿熱結果で判定） ----
agg = add_node(tree, parent="CH_PROC", id="H_agg",
    claim="1µm超の粗粒画分（凝集体）が湿熱破壊の起点・水みちになる",
    prior=0.35, cost=4.0, tags=["method"],
    rationale="E-05: 1µm超 A 0.2–0.3% / B 0.7–1.6% が湿熱後強度と6ロットで単調。E-08/E-09で給水12分→30分にすると粗粒が0.9→0.3%（ラボ）、1.20→0.4%（パイロット）に下がった。L2（Day15）とP1（Day16）の湿熱後強度が7.0 MPa以上なら支持。",
    falsification="給水30分で作った試料（粗粒≤0.4%）の湿熱後強度が 7.0 MPa 未満なら反証")
agg.cost = Cost(days=4.0, runs=2.0, money_jpy=0.0)

# ---- 文言・rationale 更新 ----
update_node(tree, "H_feed",
    rationale="E-08: L1(12分) 粗粒0.9%・PDI0.17 → L2(30分) 0.3%・PDI0.13、給水中の粘度上昇も「緩やか」で白色筋ほぼなし。E-09: P1(30.2分) 粗粒0.4%・PDI0.13 vs 新ライン平均 1.20%・0.173、導電率は不変(1.42)。2スケールで再現。湿熱後強度の確認はL2(Day15)/P1(Day16)。")
update_node(tree, "H_contam",
    claim="CIP＋水洗2回の洗剤残渣が導電率上昇と界面劣化を起こす",
    rationale="E-08 L3（すすぎ3回）: 導電率 1.36→1.25 に低下したが粗粒 0.8%（vs L1 0.9%）・PDI 0.16（vs 0.17）は不変、液の挙動もL1と同じ。E-09 P2: 導電率 1.26、粗粒 1.1%（vs 1.20%）で同様。→ 残渣は導電率の説明因子だが、粗粒形成・強度低下の主因ではない。界面劣化の有無はP2湿熱(Day17)で確認。")
update_node(tree, "H_lot_resin",
    rationale="E-08 L4（旧ポリオール1.8kg、他は新原料）: 粗粒0.9%・PDI0.17・導電率1.35でL1と同等、観察でも違いなし。→ 原料ロット差では説明できない。")
update_node(tree, "H_ion",
    claim="可溶性イオン成分の増加（導電率 1.25→1.4 mS/cm）が吸湿・凝集を起こす",
    rationale="E-08/E-09: 導電率はすすぎ回数で決まる（2回 1.24–1.46 / 3回 1.25・1.26）。粗粒との相関は r=0.58 で弱く、導入時から主因ではなさそう。L3（導電率1.25・粗粒0.8%）の湿熱後強度が低ければ、イオンは強度低下の主因ではないと確定する（Day15）。")
update_node(tree, "H_handover",
    rationale="E-06/E-08: 逸脱の実体は分散水の添加手順（旧: 液状態を見て手動・途中停止・25–40分／新: 自動一定12分）。H_feed に集約して検証中。すすぎ2回は導電率にのみ効き、粗粒には効かない（L3/P2）。")
update_node(tree, "H_shipping", rationale="E-00: 保管温度は旧新とも20–25℃。E-08/E-09: ラボ・パイロットの試作条件の違いだけで粗粒が 0.3%↔1.2% と変わる。輸送・保管での説明は不要。")

# ---- LR ----
steps = [
    ("H_feed", 30.0, "E-08/E-09: 給水12分→30分で粗粒 0.9→0.3%（ラボ）、1.20→0.4%（パイロット）、PDI 0.17→0.13 / 0.173→0.13。2スケールで再現（湿熱後強度はDay15-16）"),
    ("H_lot_resin", 0.1, "E-08 L4: 旧ポリオールで粗粒0.9%・PDI0.17、L1と同等"),
    ("H_contam", 0.15, "E-08 L3/E-09 P2: すすぎ3回で導電率は1.25-1.26に下がるが粗粒・PDIは不変（0.8%/0.16, 1.1%/0.18）→ 主因ではない"),
    ("F_feed", 1.5, "判断更新: P1（給水30分・20kg）の粗粒0.4%・PDI0.13を確認。湿熱後強度はDay16"),
]
for nid, lr, note in steps:
    r = tree.apply_lr(nid, lr, note=note)
    ledger.record_experiment(L, project="wpu-adhesive-transfer", hypothesis_ids=[nid],
                             design="lr update", verdict=r["status"], lr=lr,
                             note=f"{note} / p {r['prior']:.3f}→{r['posterior']:.3f}")
    print(f"{nid:<13} LR={lr:<5} p {r['prior']:.3f}->{r['posterior']:.3f} {r['status']}")
pruned = tree.prune()
tree.settle()
tree.validate()
tree.save(T)
history.append_snapshot(tree, L)
print("pruned:", pruned)
print("root P:", round(tree.root_prob(), 4), "exp cost:", round(tree.expected_cost(), 2))
