import sys
sys.path.insert(0, "src")
from exptree.tree import Tree, Cost
from exptree.edit import add_node, update_node
from exptree import ledger, history

T = "projects/wpu-adhesive-transfer/tree.yaml"
L = "projects/wpu-adhesive-transfer/ledger.jsonl"
tree = Tree.load(T)

# ---- goal / KPI: 顧客の合格基準は絶対強度 7.0 MPa ----
tree.goal["claim"] = "移管後水系PU接着剤の高温高湿接着強度低下の原因を特定し、湿熱後7.0 MPa以上の対策を期限内に確立できる"
tree.goal["kpi"] = ("湿熱後（85℃/85%RH×168h）引張せん断 ≥7.0 MPa（顧客合格基準、Al A5052/アルカリ脱脂/膜厚25µm/80℃×10min/23℃50%RH×48h養生）。"
                    "初期 ≥7.5 MPa。旧品 7.5〜7.7 MPa、移管品 2.8〜4.1 MPa、初期は両者 8.4〜8.7 MPa")

# ---- 保持率 → 絶対強度 (MPa) への言い換え ----
repl = [
    ("湿熱後保持率≥80%を満たす対策を確立できる", "湿熱後7.0 MPa以上を満たす対策を確立できる"),
    ("湿熱後保持率≥80%", "湿熱後7.0 MPa以上"),
    ("湿熱後保持率が 75% 以上なら反証", "湿熱後強度が 7.0 MPa 以上なら反証"),
    ("湿熱後保持率が 75% 未満なら反証", "湿熱後強度が 7.0 MPa 未満なら反証"),
    ("保持率 80% 以上なら反証", "7.0 MPa 以上なら反証"),
    ("保持率差が 5pt 未満なら反証", "強度差が 0.5 MPa 未満なら反証"),
    ("移管品の保持率差", "移管品の強度差"),
    ("保持率の改善が 10pt 未満なら反証", "強度の改善が 1.0 MPa 未満なら反証"),
    ("保持率改善が 10pt 未満なら反証", "強度改善が 1.0 MPa 未満なら反証"),
    ("純水で作った試作品の保持率が移管品より 10pt 未満しか改善しなければ反証",
     "純水で作った試作品の湿熱後強度が移管品より 0.7 MPa 未満しか改善しなければ反証"),
    ("冷蔵輸送ロットの保持率が 75% 以上なら反証", "冷蔵輸送ロットの湿熱後強度が 7.0 MPa 以上なら反証"),
]
for n in tree.nodes.values():
    for a, b in repl:
        n.claim = n.claim.replace(a, b)
        n.falsification = n.falsification.replace(a, b)
        n.rationale = n.rationale.replace(a, b)

# ---- 構造変更: H_qc を CH_ENV から出して独立の OR ゲート ESC に ----
esc = add_node(tree, parent="R", id="ESC", claim="検査・認定の盲点で不良が流出した（劣化の原因ではない）",
               logic="OR", prior=None, cost=0.5, kind="question", tags=["measurement"],
               rationale="E-00: 湿熱耐久は製品認定時と大きな設計変更時のみ。今回の移管は『配合変更を伴わない設備移管』として処理され湿熱再評価なし。出荷検査は固形分/pH/粘度/外観/初期強度7.5MPa以上のみ。",
               falsification="このゲートは流出経路の説明であり、支持されても劣化の原因ではない")
esc.cost = Cost(days=0.5, runs=0.0, money_jpy=0.0)
update_node(tree, "H_qc", parent="ESC")
out_esc = add_node(tree, parent="ESC", id="OUT_ESC", claim="上記以外の流出経路（検査のすり抜け・誤判定）",
                   prior=0.1, cost=0.5, tags=["outside"], outside=True,
                   rationale="受け皿。", falsification="該当なし（メタ仮説）")
out_esc.cost = Cost(days=0.5, runs=0.0, money_jpy=0.0)

# ---- 新規葉: 自動計量・供給への変更（添加速度） ----
feed = add_node(tree, parent="CH_MAN", id="H_feed",
                claim="自動計量・供給への変更（手動→自動・添加速度の数値規定なし）が構造を変える",
                prior=0.15, cost=2.0, tags=["man"],
                rationale="E-00: 原料供給が手動→自動計量・供給に変更、標準書に添加速度の数値規定なし。投入速度プロファイルが変わると粒子核生成・粒径・ゲル分が変わる。文献上この手の差は粒径に効く。",
                falsification="投入速度を2水準（1倍/2倍）で振った試作のD50差が ±5% 未満なら反証")
feed.cost = Cost(days=2.0, runs=1.0, money_jpy=0.0)

# ---- 文言・rationale の更新（E-00 / E-04 の観測を反映） ----
update_node(tree, "H_shear",
            claim="分散撹拌の実効条件（350→180rpm・翼変更・槽4倍）が粒子径を変える",
            rationale="E-00: 分散時回転数 350→180 rpm、撹拌翼 パドル→傾斜パドル、槽 500→2,000L、移送 ダイヤフラム→遠心ポンプ。設備メーカー協議の設定で標準逸脱ではないが実効せん断・混合は変わる。pH 7.76–7.81・粘度1,250–1,300・固形分40.0 は同一。DLS（Day2）とレーザー回折で判定。")
update_node(tree, "H_water",
            rationale="E-00: 用水がイオン交換水→RO処理水。受入は導電率のみで硬度・イオン記録なし。旧イオン交換水は別製品で稼働中・採水可（当時の保存サンプルなし）。硬度・導電率はDay2、必要ならICP-MS外注（1週間）。")
update_node(tree, "H_neutral",
            rationale="E-00: pH 7.80–7.85→7.76–7.81、固形分・粘度は同一。中和度の実測差は未確認。滴定（Day3）で理論中和度と実測を分けて評価。")
update_node(tree, "H_handover",
            rationale="E-00: 添加速度に標準書の数値規定なし、洗浄方法は設備構造に合わせ変更、旧熟練作業者は引き継ぎ不参加。ただし記録上の差分は設備起因が主で、暗黙手順の欠落を直接示す証拠はない。旧熟練者ヒアリング（E-06）で判定。")
update_node(tree, "H_contam",
            rationale="E-00: 洗浄方法は設備構造に合わせて変更。移管直後ロットでの残渣・油分・金属粉の有無が焦点。FTIR/EDXで比較する。")
update_node(tree, "H_shipping",
            rationale="E-00: 製品保管温度は旧20–25℃/新20–25℃で同一。輸送経路・外注倉庫の温度は未確認。")
update_node(tree, "H_customer",
            rationale="E-04: 顧客側に直近半年の変更なし（被着体購入先・表面処理剤・接着工程・評価条件）。旧品A-01〜03は同一条件で 7.5–7.7 MPa（合格≥7.0）。被着体ロット差のみ残る。")
update_node(tree, "H_qc",
            rationale="E-00: 出荷検査は固形分/pH/粘度/外観/初期強度7.5MPa以上のみ。湿熱耐久は認定時・大変更時のみで、今回の移管は設備移管として処理され再評価なし。E-04: 顧客は絶対強度7.0MPaで判定（保持率80%の要求は無い）。")
update_node(tree, "H_dry",
            rationale="E-00: 製造工程に乾燥炉は無い。乾燥は顧客工程（80℃×10min、顧客側変更なし）、社内評価用乾燥設備は移管前後で同一。")
update_node(tree, "F_dry",
            rationale="E-00: 乾燥は顧客工程で、顧客は工程変更を避けたい。乾燥戻し（E-02）は可逆性の診断であり対策ではない。")
update_node(tree, "PRE",
            rationale="E-04: 顧客実測で旧品 7.5–7.7 MPa / 移管品 2.8–4.1 MPa、初期強度は両者 8.4–8.7 MPa。E-01で自社再現を取る。")
update_node(tree, "CH_ENV", claim="環境・保管の変化が低下を生む")

# ---- LR 適用 ----
steps = [
    ("PRE", 30.0, "E-04: 顧客データで旧品は同条件合格(7.5-7.7MPa)、移管品のみ2.8-4.8MPa、初期強度は同等。低下は実在し評価系は妥当"),
    ("H_customer", 0.1, "E-04: 顧客側変更なし、旧品は同条件で合格。顧客条件変化では説明できない"),
    ("H_qc", 50.0, "E-00: 湿熱耐久は認定時のみ・移管は設備移管処理で再評価なし、出荷検査は初期強度のみ"),
    ("H_dry", 0.05, "E-00: 製造工程に乾燥炉なし（乾燥は顧客工程・変更なし）"),
    ("F_dry", 0.05, "E-00: 乾燥は顧客工程で変更不可（顧客は工程変更を避けたい）"),
    ("H_handover", 1.5, "E-00: 添加速度の数値規定なし・旧熟練者不参加はリスク兆候だが差分は設備起因。保留"),
    ("H_shear", 2.0, "判断更新（E-00）: 分散回転数350→180rpm・翼変更・槽4倍・遠心ポンプへ変更を確認"),
    ("H_water", 1.5, "判断更新（E-00）: 用水がイオン交換水→RO処理水、硬度・イオン記録なし"),
]
recs = []
for nid, lr, note in steps:
    r = tree.apply_lr(nid, lr, note=note)
    recs.append(r)
    ledger.record_experiment(L, project="wpu-adhesive-transfer", hypothesis_ids=[nid],
                             design="lr update", verdict=r["status"], lr=lr,
                             note=f"{note} / p {r['prior']:.3f}→{r['posterior']:.3f}")
pruned = tree.prune()
tree.settle()
tree.validate()
tree.save(T)
history.append_snapshot(tree, L)

print("pruned:", pruned)
for r in recs:
    print(f"{r['node']:<13} LR={r['lr']:<5} p {r['prior']:.3f}->{r['posterior']:.3f} {r['status']}")
print("root P:", round(tree.root_prob(), 4), "exp cost:", round(tree.expected_cost(), 2))
print("outside:", round(tree.outside_probability(), 4))
