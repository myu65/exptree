import sys
sys.path.insert(0, "src")
from exptree.tree import Tree, Cost
from exptree.edit import update_node, remove_node
from exptree import ledger, history

T = "projects/wpu-adhesive-transfer/tree.yaml"
L = "projects/wpu-adhesive-transfer/ledger.jsonl"
tree = Tree.load(T)

# ---- 機構: 加水分解を反証して外し、CAUSE を AND（吸湿可塑化 × 界面剥離）に組み替え ----
tree.apply_lr("M_hydrolysis", 0.1, note="E-02: Mn低下 A2.9%/B4.0%（GPC反復変動±3%以内）、FTIRカルボニル比1.02/1.05、OH領域は乾燥で戻る → 加水分解は主機構でない")
ledger.record_experiment(L, project="wpu-adhesive-transfer", hypothesis_ids=["M_hydrolysis"],
                         design="lr update", verdict=tree.nodes["M_hydrolysis"].status, lr=0.1,
                         note="E-02: 加水分解反証（Mn・FTIRカルボニルに変化なし）")
remove_node(tree, "M_hydrolysis")
remove_node(tree, "OUT_CAUSE")
n = tree.nodes["CAUSE"]
n.logic = "AND"
n.claim = "湿熱強度低下の直接機構は「吸湿・可塑化（可逆部）」と「界面剥離（不可逆部）」の両方で説明できる"
n.rationale = ("E-02: 吸水率 A2.3% / B6.8%、Tg A -18.2→-21.1 / B -18.6→-27.4（乾燥戻しで -18.8/-20.1）、"
               "乾燥戻しの強度回復 A+0.24 / B+2.18 MPa（Bは4.96で7.0未満）、界面剥離率 湿熱 A12% / B64%（乾燥戻し後 B38%）。"
               "可逆部（吸湿・可塑化）と不可逆部（界面剥離）の両方が必要なので AND に変更。")

# ---- H_ion は洗剤残渣に統合（反証して外す） ----
tree.apply_lr("H_ion", 0.2, note="E-10 ICP-MS: イオンの正体はNa(22-24→49-68 mg/kg)とSi(2.8-3.0→8.9-14.2 mg/kg)で、ケイ酸ナトリウムを含む洗浄剤と整合 → H_contam に統合")
ledger.record_experiment(L, project="wpu-adhesive-transfer", hypothesis_ids=["H_ion"],
                         design="lr update", verdict=tree.nodes["H_ion"].status, lr=0.2,
                         note="E-10: 導電率上昇分は洗剤由来のNa/ケイ酸塩 → H_contamへ統合")
remove_node(tree, "H_ion")

# ---- H_contam を再開（ICP-MSで残渣の存在が確認された、耐久性への寄与はL3/P2湿熱で判定） ----
r = tree.apply_lr("H_contam", 8.0, note="判断更新: E-10 ICP-MSでNa/Siが洗剤組成と整合（新ラインでNa 3倍・Si 4-5倍）。すすぎで粗粒は変わらないため、界面劣化・吸水への寄与が残る論点。L3(Day15)・P2(Day17)の湿熱で判定")
ledger.record_experiment(L, project="wpu-adhesive-transfer", hypothesis_ids=["H_contam"],
                         design="lr update", verdict=r["status"], lr=8.0,
                         note=f"判断更新（E-10）: p {r['prior']:.3f}→{r['posterior']:.3f}")
update_node(tree, "H_contam",
    claim="洗剤残渣（ケイ酸ナトリウム・Na）が吸水と界面劣化を起こす",
    rationale="E-10 ICP-MS: 新ラインで Na 49–68 mg/kg（旧22–24）、Si 8.9–14.2（旧2.8–3.0）。洗浄剤はケイ酸ナトリウム含有アルカリ性。E-08 L3/E-09 P2（すすぎ3回）で導電率は1.25–1.26に下がるが粗粒は不変（0.8%/1.1%）。→ 残渣は粗粒の原因ではないが、吸水・界面劣化への寄与は L3（Day15）・P2（Day17）の湿熱結果で判定する。",
    falsification="すすぎ3回の試料（L3・P2）の湿熱後強度が 7.0 MPa 未満なら残渣は主因でない（反証）")

# ---- H_feed: 用量反応 L1(12分)0.9→L5(20分)0.6→L6(25分)0.4→L2(30分)0.3 ----
r = tree.apply_lr("H_feed", 3.0, note="E-11: 給水12/20/25/30分で粗粒 0.9/0.6/0.4/0.3%、PDI 0.17/0.15/0.13/0.13 の用量反応。P1/P3(30分)でも0.4/0.3%を再現")
ledger.record_experiment(L, project="wpu-adhesive-transfer", hypothesis_ids=["H_feed"],
                         design="lr update", verdict=r["status"], lr=3.0,
                         note=f"E-11 用量反応 / p {r['prior']:.3f}→{r['posterior']:.3f}")
update_node(tree, "H_feed",
    rationale="E-11: 給水12/20/25/30分 → 1µm超 0.9/0.6/0.4/0.3%、PDI 0.17/0.15/0.13/0.13、白色筋 あり/わずか/なし/ほぼなし。E-08 L1→L2、E-09 P1(0.4%)、E-12 P3(0.3%) で再現。判定基準（粗粒≤0.5%・PDI≤0.14）を満たす最短は25分。")
tree.nodes["H_feed"].falsification = "給水時間を12/20/25/30分で振った試作の1µm超画分の差が 0.3pt 未満なら反証"

# ---- 機構の更新 ----
r1 = tree.apply_lr("M_hydration", 60.0, note="E-02: 吸水率 A2.3±0.2 / B6.8±0.4%（3倍）、Tg B -18.6→-27.4℃、乾燥戻しで+2.18 MPa回復（可塑化の可逆部）")
ledger.record_experiment(L, project="wpu-adhesive-transfer", hypothesis_ids=["M_hydration"],
                         design="lr update", verdict=r1["status"], lr=60.0,
                         note=f"E-02 吸湿 / p {r1['prior']:.3f}→{r1['posterior']:.3f}")
r2 = tree.apply_lr("M_interface", 80.0, note="E-02: 界面剥離率 湿熱 B64% vs 常態7%（A 12% vs 5%）、乾燥戻し後も38%、強度は4.96 MPaで7.0未満")
ledger.record_experiment(L, project="wpu-adhesive-transfer", hypothesis_ids=["M_interface"],
                         design="lr update", verdict=r2["status"], lr=80.0,
                         note=f"E-02 界面剥離 / p {r2['prior']:.3f}→{r2['posterior']:.3f}")
update_node(tree, "M_interface",
    rationale="E-02: 界面剥離面積率 常態 A5%/B7% → 湿熱 A12%/B64% → 乾燥戻し A10%/B38%。Bは乾燥戻しでも7.0 MPaに届かず（4.96）、白濁が部分的に残る。",
    falsification="湿熱後の破壊モードが凝集破壊のまま（界面剥離率 20% 未満）なら反証")
update_node(tree, "M_hydration",
    rationale="E-02: 自由塗膜吸水率 A2.3% / B6.8%、Tg A -18.2→-21.1 / B -18.6→-27.4℃（乾燥戻しで -18.8/-20.1）、強度の乾燥戻し回復 B +2.18 MPa。Bの湿熱後塗膜は柔らかく伸びやすい。",
    falsification="湿熱後皮膜の吸水率が 1% 未満なら反証")
update_node(tree, "PRE", rationale="E-01: 自社再現 A-02 8.62→7.60 MPa（88.2%）、B-01 8.48→2.78 MPa（32.8%）、SD 0.13–0.19。顧客報告と一致、槽の温湿度逸脱なし。")
update_node(tree, "F_feed", claim="給水を25〜30分に設定する工程変更で湿熱後7.0MPa以上を達成")

pruned = tree.prune()
tree.settle()
tree.validate()
tree.save(T)
history.append_snapshot(tree, L)
print("H_feed", round(tree.nodes["H_feed"].prior,3), tree.nodes["H_feed"].status)
print("H_contam", round(tree.nodes["H_contam"].prior,3), tree.nodes["H_contam"].status)
print("M_hydration", round(tree.nodes["M_hydration"].prior,3), tree.nodes["M_hydration"].status)
print("M_interface", round(tree.nodes["M_interface"].prior,3), tree.nodes["M_interface"].status)
print("CAUSE", tree.nodes["CAUSE"].status, "pruned:", pruned)
print("root P:", round(tree.root_prob(), 4), "exp cost:", round(tree.expected_cost(), 2))
