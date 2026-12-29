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
    print(f"{nid:<11} LR={lr:<5} p {r['prior']:.3f}->{r['posterior']:.3f} {r['status']}")

upd("H_two", 0.04, "E-16 L7 6.40 / E-17 P5 6.12 MPa：給水30分＋すすぎ3回の併施でも7.0未満（事前反証条件）")
upd("F_combo", 0.05, "E-16 L7 6.40 / E-17 P5 6.12 MPa（7.0未満）")
upd("F_add", 0.08, "E-16 L9 6.82 MPa（12分・すすぎ2回＋カルボジイミド3wt%、1/5本合格、24hで粘度+12%）→ 単独条件では反証")

# 反証済み葉を整理（記録は台帳とスナップショットに残る）
for nid in ("H_two", "H_contam", "H_shear", "H_lot_resin", "H_neutral", "F_combo", "F_feed"):
    remove_node(tree, nid)

# ---- 第3因子（残差 ~1 MPa）の候補: 反応工程の実効差 ----
def leaf(parent, nid, claim, prior, days, runs, fals, ratio, tags):
    n = add_node(tree, parent=parent, id=nid, claim=claim, prior=prior, cost=days,
                 tags=tags, rationale=ratio, falsification=fals)
    n.cost = Cost(days=days, runs=runs, money_jpy=0.0)
    return n

leaf("CH_PROC", "H_rxn",
     "2,000L槽の混合・温度むらの実効差（傾斜パドル・外部循環・温度計1点）が反応を不均一にする",
     0.35, 4.0, 2.0,
     "反応撹拌・温度条件を変えた試作の吸水率が L7 比 0.5pt 未満しか変わらず、湿熱後強度差も 0.3 MPa 未満なら反証",
     "E-00: 槽 500→2,000L、撹拌翼 パドル→45°傾斜パドル、冷却 ジャケット→ジャケット＋外部循環、温度は代表温度計1点のみ。E-16: L7は粗粒0.3%・導電率1.25・界面剥離24%まで改善したが6.40 MPa、吸水率はL2で4.9%（A 2.3%）と塗膜の親水構造の差が残る。反応の不均一（分子量分布・ウレア副反応・残存NCO）が候補。",
     ["machine"])
leaf("CH_PROC", "H_n2",
     "連続N2供給（旧は開始時のみ）が反応組成・気液平衡を変える",
     0.15, 4.0, 2.0,
     "N2供給をバッチ開始時のみに変えた試作の吸水率・湿熱後強度が L7 と差 0.5pt / 0.3 MPa 未満なら反証",
     "E-00: 窒素置換がバッチ開始時→連続供給。連続バブリングは揮発成分の除去・溶解ガスの差・気液界面の蒸発冷却を起こし、反応組成や中和剤の挙動を変えうる。",
     ["machine"])
leaf("CH_PROC", "H_mono",
     "自動計量による原料投入速度・順序の差（イソシアネート・鎖延長剤・中和剤）が構造を変える",
     0.20, 4.0, 2.0,
     "イソシアネート投入時間を2倍にした試作の吸水率・湿熱後強度が L7 と差 0.5pt / 0.3 MPa 未満なら反証",
     "E-00: 原料供給が手動→自動計量・供給に変更。標準書には添加速度の数値規定がない。鎖延長剤（ジアミン）はNCOと速く反応するため、投入速度はウレア配列と網目構造に効く。",
     ["method"])
leaf("CH_MAT", "H_water_toc",
     "RO水の非イオン性成分（有機物・コロイド）が親水化・凝集を起こす",
     0.10, 3.0, 1.0,
     "旧イオン交換水で作った試料の吸水率が L7 比 0.5pt 未満の差なら反証",
     "E-05: イオン（Na・硬度）の寄与は上限見積で5%未満と反証済み。ただしTOC・コロイドは未測定。RO膜は有機物を完全には除去しない。",
     ["material"])
leaf("FIX", "F_root",
     "第3因子（反応工程の実効差）を旧条件に戻すことで湿熱後7.0MPa以上を達成",
     0.40, 8.0, 3.0,
     "反応工程の変更を加えた試作品の湿熱後強度が 7.0 MPa 未満なら反証",
     "E-16/E-17: 工程2因子の併施で6.40（ラボ）・6.12（20kg）。残差 ~0.9 MPa と吸水率の差は反応側に残る。F_root はH_rxn/H_n2/H_mono の検証と兼用。",
     ["method"])
leaf("FIX", "F_add_opt",
     "架橋剤の添加条件を最適化（併施条件への追加・添加量変更）すれば湿熱後7.0MPa以上",
     0.35, 8.0, 3.0,
     "併施条件＋架橋剤の試作品の湿熱後強度が 7.0 MPa 未満なら反証",
     "E-16 L9（12分・すすぎ2回＋カルボジイミド3wt%）で6.82 MPaと最も近い。ただし24hで粘度+12%・貯蔵安定性未評価、処方変更は顧客再認定が必要。",
     ["material"])

update_node(tree, "CH_PROC", claim="反応・分散工程の実効条件の差が残差を生む")
update_node(tree, "FIX", rationale="E-16/E-17: 工程2因子の併施でも 6.40 / 6.12 MPa で不足。残差は反応工程の実効差（第3因子）と、架橋剤の条件最適化の2方向で狙う。処方変更は顧客再認定が必要なので工程側を優先。")
update_node(tree, "M_hydration",
    rationale="E-16/自由塗膜: 吸水率 A2.3 / B6.8 / L2 4.9 / L3 6.1%、湿熱後Tg A-21.1 / B-27.4 / L2-24.6 / L3-26.5℃。粗粒・導電率を旧品水準にしても吸水率はAの2倍以上で、粒径・導電率で説明できない親水構造の差が残る。")

pruned = tree.prune()
tree.settle()
tree.validate()
tree.save(T)
history.append_snapshot(tree, L)
print("pruned:", pruned)
print("root P:", round(tree.root_prob(), 4), "exp cost:", round(tree.expected_cost(), 2))
