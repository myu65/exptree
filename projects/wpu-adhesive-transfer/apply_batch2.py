import sys
sys.path.insert(0, "src")
from exptree.tree import Tree, Cost
from exptree.edit import add_node, update_node, remove_node
from exptree import ledger, history

T = "projects/wpu-adhesive-transfer/tree.yaml"
L = "projects/wpu-adhesive-transfer/ledger.jsonl"
tree = Tree.load(T)

# ---- 反証済みで説明が済んだノードを外す（OR 4子を守る） ----
for nid in ("H_dry", "F_dry"):
    if nid in tree.nodes:
        remove_node(tree, nid)

# ---- 新規: 導電率上昇（イオン性不純物） ----
ion = add_node(tree, parent="CH_MAT", id="H_ion",
    claim="可溶性イオン成分の増加（導電率 1.25→1.4 mS/cm）が吸湿・凝集を起こす",
    prior=0.15, cost=3.0, tags=["material"],
    rationale="E-03: 導電率 A 1.24–1.27 / B 1.35–1.46 mS/cm。中和度・pH は同一なので中和剤由来ではない。用水の寄与は最大+7µS/cm（実測+150〜200µS/cm）で説明できない。CIP洗剤残渣・金属イオン・原料由来の電解質が候補。ICP-MSはDay 4発注でDay 10-12。",
    falsification="透析・ろ過で導電率を 1.27 mS/cm 以下に下げた試料の湿熱後強度が移管品比 +1.0 MPa 未満なら反証")
ion.cost = Cost(days=3.0, runs=1.0, money_jpy=0.0)

# ---- 新規: 工程側の対策（給水条件を旧に戻す） ----
ffe = add_node(tree, parent="FIX", id="F_feed",
    claim="給水を旧条件（25〜40分・液状態で調整）に戻す工程変更で湿熱後7.0MPa以上を達成",
    prior=0.4, cost=6.0, tags=["method"],
    rationale="E-06: 旧は手動で液状態を見ながら25–40分・途中停止あり、新は自動一定12分。H_feed が真なら給水時間の復元だけで直る。設備側のプログラム変更のみで処方・顧客工程は変えずに済む。H_feed の検証と兼用。",
    falsification="給水30分に変更した20kgパイロット品の湿熱後強度が 7.0 MPa 未満なら反証")
ffe.cost = Cost(days=6.0, runs=2.0, money_jpy=0.0)

# ---- 文言・rationale 更新 ----
update_node(tree, "H_feed",
    claim="分散水の自動供給12分が旧の手動25–40分より速く粗粒を生む",
    rationale="E-06: 旧=手動・液状態を見て調整25–40分・途中停止あり、新=自動一定流量11.8–14.6分。B-02は14.6分（給水圧低下）で粗粒0.7%・湿熱後4.1MPaと新ライン内で最良、B-01 11.8分は粗粒1.6%・2.8MPa。E-03/E-05: 1µm超画分A 0.2–0.3% / B 0.7–1.6%。相転換（水分散化）の希釈水投入速度は粒径・凝集に効く。Day 4–5ラボで12分/30分の2水準、Day 6–7パイロットで30分を検証。",
    falsification="給水時間を12分/30分で振った試作の1µm超画分の差が 0.3pt 未満なら反証")
update_node(tree, "H_handover",
    claim="暗黙手順（水添加の様子見・途中停止・すすぎ）の引き継ぎ漏れが実効条件を変えた",
    rationale="E-06: 旧熟練者は液の重さを見てバルブを調整し、泡が落ち着くまで待っていた。新ラインは自動一定流量・途中停止なしで、標準書に数値規定なし。すすぎも水洗3回→CIP+水洗2回。手順差分は確認された（H_handoverの反証条件は不成立）。",
    falsification="移管前後の作業標準書・日報・バッチ記録の手順項目差分が 0 件なら反証")
update_node(tree, "H_contam",
    claim="CIP＋水洗2回の洗浄残渣（洗剤・イオン）が凝集と界面劣化を起こす",
    rationale="E-06: 洗浄が水洗3回→自動CIP＋水洗2回に変更。E-03: 新ラインの導電率が+0.10〜0.19 mS/cm高い。洗剤残渣なら導電率上昇・親水基残留・凝集を同時に説明できる。パイロットP2（すすぎ3回）とラボL4で検証。",
    falsification="すすぎ3回に戻した試作の導電率が 1.27 mS/cm 以下かつ1µm超 0.3% 以下なら支持方向／湿熱後強度の改善が 1.0 MPa 未満なら反証")
update_node(tree, "H_shipping", rationale="E-00: 保管温度は旧新とも20–25℃。E-05: 粗粒はロット間でB-01 1.6%/B-02 0.7%/B-03 1.3%と変動し、B-02は給水時間が長かった日。輸送・保管より製造日条件で説明がつく。")
update_node(tree, "H_lot_resin", rationale="E-03: 粒径・中和度・pH・粘度・FTIRに旧新の明確な差はないが、原料ロット差は排除できない。旧ポリオール1.8kgが保存されておりラボL3（旧ポリオール差し替え）で検証可能。")
test = tree.nodes["H_shear"]
test.rationale = "E-05: D50 A 0.13–0.14 / B 0.14–0.15 µm（±15%以内）、1µm超 0.2–0.3% / 0.7–1.6%（2%未満）→ 事前反証条件を満たす。E-06: 翼先端速度 7.70 vs 7.16 m/s でほぼ同一（設備メーカーは先端速度一致方針）。ただし翼形状は平→45°傾斜でせん断場は変わる可能性は残る。"

# ---- LR ----
steps = [
    ("H_neutral", 0.1, "E-03: 見かけ中和度 A89.2-90.1 / B89.9-90.8（理論90%、測定不確かさ±2）で差なし。FTIRも差なし"),
    ("H_shear", 0.1, "E-05: D50±15%以内・1µm超2%未満で事前反証条件を満たす。E-06: 翼先端速度 7.70 vs 7.16 m/s でほぼ同一"),
    ("H_water", 0.15, "E-05: 用水イオン寄与の上限見積 <5%（+7µS/cm vs 実測+150〜200µS/cm）。硬度は両者規格内"),
    ("H_handover", 2.5, "E-06: 給水の様子見・途中停止・すすぎ回数の手順差分を確認（反証条件は差分0件）"),
    ("H_feed", 3.0, "E-06/E-05: 給水12分 vs 旧25–40分、B-02(14.6分)で粗粒最小・強度最高。方向支持"),
    ("H_contam", 2.5, "判断更新（E-06/E-03）: すすぎ3回→2回、導電率+0.10〜0.19 mS/cmの未説明差"),
]
recs = []
for nid, lr, note in steps:
    r = tree.apply_lr(nid, lr, note=note)
    recs.append(r)
    ledger.record_experiment(L, project="wpu-adhesive-transfer", hypothesis_ids=[nid],
                             design="lr update", verdict=r["status"], lr=lr,
                             note=f"{note} / p {r['prior']:.3f}→{r['posterior']:.3f}")
# H_water は反証後に木から外す
if "H_water" in tree.nodes:
    remove_node(tree, "H_water")
pruned = tree.prune()
tree.settle()
tree.validate()
tree.save(T)
history.append_snapshot(tree, L)

for r in recs:
    print(f"{r['node']:<13} LR={r['lr']:<5} p {r['prior']:.3f}->{r['posterior']:.3f} {r['status']}")
print("pruned:", pruned)
print("root P:", round(tree.root_prob(), 4), "exp cost:", round(tree.expected_cost(), 2))
print("outside:", round(tree.outside_probability(), 5))
