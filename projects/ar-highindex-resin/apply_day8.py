"""Day 8: 正式仕様への変更を反映し、E-01〜E-05 の結果でツリーを更新する。"""
import sys, json
from pathlib import Path
from exptree.tree import Tree
from exptree import ledger as L
from exptree import history as H

ROOT = Path(__file__).resolve().parent
TREE = ROOT / "tree.yaml"
LEDGER = ROOT / "ledger.jsonl"

t = Tree.load(TREE)

# ---------------- goal / KPI ----------------
t.goal["claim"] = "90日以内にARグラス導波路用透明樹脂で正式仕様（n≥1.85・ν≥25・ρ≤2.0）を満たせる"
t.goal["kpi"] = ("n_d≥1.85 / ν_d≥25 / 450nm内部透過率≥98% / 550nm≥99% / haze≤0.3% / Tg≥120℃ / "
                 "ρ≤2.0 / 体積収縮≤3.0% / Δn≤1e-4 / 85℃85%RH×500h ΔYI≤1.0（0.5mm 試験片、589nm・23℃）"
                 "／参考: 粘度・密着・吸水")

def setn(nid, **kw):
    n = t.nodes[nid]
    for k, v in kw.items():
        setattr(n, k, v)

# ---------------- PRE ----------------
setn("PRE",
     claim="正式仕様12項目と測定法が確定し標準試料で再現性を確認できる",
     falsification="標準試料の n_d 反復 SD>0.002、または仕様項目に数値・測定法の欠落があれば反証",
     rationale="E-01: SD(n)=0.00031, SD(haze)=0.008pt, SD(ν)=0.24, Δn ゼロ点 0.08e-4。装置異常なし。判定幅の 1/6 以下。")

# ---------------- FEAS ----------------
setn("H_feas_s",
     claim="既存の有機S系5材で n≥1.85・ν≥25 に届く",
     falsification="参考値5材の最大が n1.816/ν19.4 で n≥1.85・ν≥25 を満たすものが 0 件なら反証",
     rationale="E-02: 1.702/34.1, 1.735/29.2, 1.748/32.5, 1.792/23.8, 1.816/19.4。n↑ とともに ν↓。単一振動子モデルで n1.85/ν25 は λ0≈157nm 必要、既存材は λ0 135-176nm。")
setn("H_feas_nano",
     claim="既存粒子との複合で n≥1.85・ν≥25・ρ≤2.0 に届く",
     falsification="実測実効屈折率2.05・密度5.68のZrO2で ρ≤2.0 の最大 n が 1.85 未満なら反証",
     rationale="E-05 実測から n_eff=2.04-2.07（コア2.15）、ν_eff≈29、密度はコア5.68 相当。ρ≤2.0 の充填上限 11-15vol% で最大 n 1.80-1.84（ν 20-27）。TiO2 は n は届くが ν 16-19。")
setn("H_feas_ext",
     kind="question", logic="OR",
     claim="新規化学・新規粒子・仕様緩和のいずれかで n≥1.85 に届く",
     rationale="既存材料の同時成立は計算上 0 件（n・ν・ρ のスクイーズ）。ただし λ0≤157nm の新規有機、n_p≥2.2 の新規粒子、または ρ/ν/n の緩和で届く余地は残る。")

# ---------------- MAT ----------------
setn("M_thiolene",
     claim="高Sチオール-エンが n≥1.85 と他仕様を満たす",
     falsification="S31wt% で n1.763 のとき、n≥1.85 に必要な S が 42wt% 超なら反証",
     rationale="E-04: S25/28/31 で n1.714/1.739/1.763、ν32.4/29.8/26.1、Tg96/112/128、Δn0.62/0.85/1.35e-4、収縮2.8/3.1/3.5%。傾き 0.0082/wt% で n1.85 は S≈42wt%、そのとき ν≈15・Δn≈3e-4・T450≈95%。")
setn("M_episulfide",
     claim="エピスルフィド/チオウレタン系が n≥1.85・ν≥25 を満たす",
     falsification="試作組成の n が 1.82 未満 または ν が 25 未満なら反証",
     rationale="E-02 参考値 1.748/32.5, 1.792/23.8（λ0 138-160nm）。n1.85 には +0.06 必要で、ν を保つには λ0≤157nm の設計が要る。")
setn("MAT",
     rationale="E-04 で M_thiolene、E-05 で M_hybrid が反証（snapshot に残る）。残るのはエピスルフィド系と新規材料。")

# ---------------- TRADE ----------------
setn("D_net",
     claim="段階成長ネットワークで Δn≤1e-4・収縮≤3%・Tg≥120 を両立",
     falsification="S25/28/31 のいずれでも Δn≤1e-4・収縮≤3.0%・Tg≥120℃ が同時に成立しなければ反証",
     rationale="E-04: S25 Δn0.62○ 収縮2.8○ Tg96×、S28 Δn0.85○ 収縮3.1× Tg112×、S31 Tg128○ Δn1.35× 収縮3.5×。3 条件を同時に満たす組成なし。")

# ---------------- REL ----------------
setn("R_dur",
     claim="85℃/85%RH×500h で ΔYI≤1.0 に留まる",
     falsification="168h で ΔYI>1.0 なら反証",
     rationale="E-03: R04 は 168h ΔYI 1.9、500h 3.8（過去記録）で仕様外。S25/28/31・Z05/Z10 は Day 8 投入、168h Day 15 / 500h Day 29 判定。")

# ---------------- 葉の LR 適用（E-01〜E-05） ----------------
t.apply_lr("PRE", 20.0)          # 0.85 -> 0.991 supported
t.apply_lr("H_feas_s", 0.03)     # 0.60 -> 0.043 refuted
t.apply_lr("H_feas_nano", 0.05)  # 0.25 -> 0.016 refuted
t.apply_lr("M_thiolene", 0.05)   # 0.45 -> 0.039 refuted
t.apply_lr("D_net", 0.05)        # 0.50 -> 0.048 refuted
t.apply_lr("M_hybrid", 0.05)     # 0.35 -> 0.026 refuted (このあと削除)

# 判断更新（測定 LR ではなく仕様変更に伴う prior の見直し）
t.nodes["M_episulfide"].prior = 0.10
t.nodes["R_dur"].prior = 0.50

# ---------------- 構造の更新 ----------------
def add(parent, nid, claim, prior, falsification, rationale, tags, cost=(1, 0), outside=False):
    from exptree.edit import add_node
    add_node(t, parent=parent, id=nid, claim=claim, prior=prior,
             cost=1.0, rationale=rationale, falsification=falsification, tags=tags,
             outside=outside, kind="question" if outside else "claim")
    n = t.nodes[nid]
    n.cost.days = float(cost[0]); n.cost.runs = float(cost[1])

# H_feas_ext の下に 3 つの拡張ルート
add("H_feas_ext", "H_spec",
    "仕様緩和（ρ≤2.5 か ν≤15 か n≤1.80）の合意が得られる", 0.35,
    "顧客が n・ν・ρ の 3 制約すべてを譲れないと回答したら反証",
    "計算: ρ≤2.5 なら ZrO2 34vol%+1.792 エピスルフィドで n1.85/ν25.8/ρ2.48。ν≤15 なら TiO2 21.5vol% で n1.85/ρ1.80。n≤1.80 なら ZrO2+S31 で到達。",
    ["method"], cost=(2, 0))
add("H_feas_ext", "H_new_org",
    "新規高S有機（λ0≤157nm 設計）で n≥1.85・ν≥25 が届く", 0.25,
    "新規モノマーの実測で n<1.83 または ν<25 なら反証",
    "単一振動子モデル: n1.85/ν25 は λ0≈157nm で足りる。エピスルフィドは λ0 138nm（n1.748/ν32.5）で余裕があり、芳香環を減らし S 密度を上げる設計が候補。",
    ["material"], cost=(14, 1))
add("H_feas_ext", "H_new_particle",
    "高n粒子または高nシェルで複合の n 上限が 1.85 に届く", 0.25,
    "10vol% 添加での n 上昇が 0.025 未満なら反証",
    "E-05 の実効 n_eff 2.05 はシェル込みの値。n=1.85 には ZrO2 で n_eff 2.30-2.48、Nb2O5 で 2.16-2.34 が必要。高nシェル/薄シェル/高n粒子で到達しうる。",
    ["material"], cost=(5, 2))
add("H_feas_ext", "OUT_EXT",
    "上記以外の拡張先（別原理・別材料クラス）", 0.10,
    "該当なし（メタ仮説）", "受け皿。", ["outside"], cost=(5, 1), outside=True)

# MAT: M_hybrid を削除し、新規材料の葉を追加
from exptree.edit import remove_node
remove_node(t, "M_hybrid")
add("MAT", "M_new",
    "新規高Sモノマー/新規粒子の組合せが n≥1.85・ν≥25 を満たす", 0.40,
    "試作組成の n が 1.83 未満 または ν が 25 未満なら反証",
    "E-02 の 5 材は最大 1.816。λ0≤157nm の新規有機または n_p≥2.2 の新規粒子が候補。新規モノマー合成 14 日/種、表面修飾 5 日/種。",
    ["material"], cost=(14, 2))

# TRADE: D_hyb を D_relax に置換
remove_node(t, "D_hyb")
add("TRADE", "D_relax",
    "後硬化/アニールで Δn を 1e-4 以下に緩和できる", 0.45,
    "後硬化 120℃×2h 後も Δn が 1.5e-4 超なら反証",
    "E-04: S31 は UV 直後 2.8e-4 → 24h 後 1.35e-4。照射中の発熱大。応力緩和・暗反応で複屈折が抜ける。",
    ["method"], cost=(5, 2))

# PROC: 二段階硬化を追加
add("PROC", "P_two",
    "二段階硬化（UV プリキュア＋熱後硬化）で Δn・収縮を仕様内に収める", 0.45,
    "二段階硬化で Δn>1e-4 または 収縮>3.0% なら反証",
    "仕様で二段階硬化が明示的に許容。低照度 UV でゲル化を遅らせ、熱後硬化で残存応力を緩和。",
    ["method"], cost=(5, 2))

# REL: 密着は参考項目になったので R_adh を外す
remove_node(t, "R_adh")
t.nodes["REL"].rationale = "密着・吸水は参考項目に格下げ（仕様変更）。残る必須は ΔYI と再現性。"

# ---------------- settle / prune / save ----------------
t.settle()
t.prune()
t.save(TREE)
print("root P =", round(t.root_prob(), 4))

# ---------------- ledger ----------------
recs = [
    dict(hypothesis_ids=["PRE"],
         design="E-01 顧客仕様確定と測定再現性（標準試料5回反復）",
         conditions={"spec": "n>=1.85, nu>=25, 0.5mm, T450>=98%, T550>=99%, haze<=0.3%, Tg>=120, rho<=2.0, shrink<=3.0%, dn<=1e-4, dYI500<=1.0"},
         measurements=[{"property": "n_d", "value": 1.7998, "sd": 0.00031},
                       {"property": "haze_pct", "value": 0.102, "sd": 0.008},
                       {"property": "abbe", "value": 32.1, "sd": 0.24},
                       {"property": "biref_zero_e-4", "value": 0.08, "sd": 0.03}],
         verdict="supported", lr=20.0,
         note="正式仕様へ変更（n>=1.85, ν>=25, 0.5mm, T450>=98%, T550>=99%, haze<=0.3%, ρ<=2.0, 収縮<=3.0%, ΔYI<=1.0）。粘度・密着・吸水は参考項目。SD(n)=0.00031 は判定幅 0.002 の 1/6。"),
    dict(hypothesis_ids=["H_feas_s", "H_feas_nano"],
         design="E-02 原理上限の机上計算と材料情報（メーカー参考値）",
         measurements=[{"property": "org_max_n", "value": 1.816},
                       {"property": "org_nu_at_max_n", "value": 19.4},
                       {"property": "ZrO2_nd", "value": 2.150},
                       {"property": "TiO2_nd", "value": 2.500},
                       {"property": "Nb2O5_nd", "value": 2.300}],
         verdict="refuted", lr=0.03,
         note="参考値5材は n1.702/34.1, 1.735/29.2, 1.748/32.5, 1.792/23.8, 1.816/19.4。複合は ρ<=2.0 の充填上限で n<=1.84、TiO2 は ν<=19。"),
    dict(hypothesis_ids=["PRE"],
         design="E-03 現行試作品 R04 のベースライン測定（3 枚平均）",
         measurements=[{"property": "n_d", "value": 1.810},
                       {"property": "abbe", "value": 22.1},
                       {"property": "T450_pct", "value": 94.2},
                       {"property": "T550_pct", "value": 98.1},
                       {"property": "haze_pct", "value": 1.40},
                       {"property": "Tg_C", "value": 108},
                       {"property": "rho", "value": 1.92},
                       {"property": "shrink_pct", "value": 4.8},
                       {"property": "biref_e-4", "value": 4.2},
                       {"property": "DLS_nm", "value": 8.2},
                       {"property": "TEM_agg_nm", "value": "30-80"},
                       {"property": "dYI_168h", "value": 1.9},
                       {"property": "dYI_500h_past", "value": 3.8}],
         verdict="supported", lr=None,
         note="R04 は n1.810 と目標に近いが ν22.1・haze1.40・Tg108・収縮4.8・Δn4.2e-4 で複数仕様外。TEM で 30-80nm の凝集。"),
    dict(hypothesis_ids=["M_thiolene", "D_net"],
         design="E-04 高Sチオール-エン 3 組成（500µm 試験片）",
         conditions={"S_wt_pct": "25/28/31"},
         measurements=[{"property": "n_d", "value": "1.714/1.739/1.763"},
                       {"property": "abbe", "value": "32.4/29.8/26.1"},
                       {"property": "Tg_C", "value": "96/112/128"},
                       {"property": "biref_e-4", "value": "0.62/0.85/1.35"},
                       {"property": "shrink_pct", "value": "2.8/3.1/3.5"},
                       {"property": "haze_pct", "value": "0.08/0.10/0.12"},
                       {"property": "T450_pct", "value": "99.1/98.5/97.2"}],
         verdict="refuted", lr=0.05,
         note="n の傾き 0.0082/wt% で n1.85 は S≈42wt%。そのとき ν≈15・Δn≈3e-4・T450≈95%。S31 は UV 直後 Δn2.8e-4 → 24h 後 1.35e-4。"),
    dict(hypothesis_ids=["M_hybrid", "H_feas_nano"],
         design="E-05 ZrO2 ハイブリッド分散膜（5nm、5/10vol%）",
         conditions={"ZrO2_vol_pct": "5/10", "primary_nm": 5},
         measurements=[{"property": "n_d", "value": "1.651/1.671/1.688"},
                       {"property": "abbe", "value": "36.2/35.8/35.1"},
                       {"property": "rho", "value": "1.29/1.51/1.73"},
                       {"property": "haze500_pct", "value": "0.07/0.24/0.71"},
                       {"property": "cure_depth_um", "value": "410/320/210"},
                       {"property": "DLS_nm", "value": "7.1/7.8"},
                       {"property": "TEM_agg_nm", "value": "12-18 / 25-40"}],
         verdict="refuted", lr=0.05,
         note="実効 n_eff 2.04-2.07（コア 2.15）、ν_eff≈29、密度はコア 5.68 相当と fit。10vol% で TEM 凝集 25-40nm、haze 0.71%。"),
]
for r in recs:
    L.record_experiment(LEDGER, project="ar-highindex-resin", **r)

H.append_snapshot(t, LEDGER)
print("ledger records:", len(L.load(LEDGER)))
