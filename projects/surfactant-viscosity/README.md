# ケース: AES系液体洗剤の低温粘度上昇（界面活性剤・増粘ポリマー）

品質管理の現場でありがちな「冬場だけ粘度が上がって注ぎにくい」問題を、**仮説の出し方 → 可視化 → 最小順**で進める例。
DoE は重いので、まず「どの仮説を疑うか」「どこから潰すか」をツリーで決めるところが主役。

## 1. 問題

- 製品: AES（ポリオキシエチレンアルキルエーテル硫酸塩）系の液体洗剤。増粘ポリマーにキサンタンガム。
- 20°C の規格は 3,000–5,000 mPa·s。**冬場（5°C）に 8,000 mPa·s を超えて注ぎにくい**。
- 目標: 5°C でも ≤ 5,000 mPa·s、20°C で規格内。

## 2. 文献のメカニズム（仮説の種）

| 文献 | 使った事実 |
|---|---|
| Jin et al., *ACS Omega* 2023, PMC10568579 "Parabolic Viscosity Behavior of NaCl-Thickened Surfactant Systems upon Temperature Change" | NaCl 増粘は塩濃度・温度に対して**放物線**。低温で粘度が急上昇。AES（エトキシル化アニオン）はパラボラ、LAS（非エトキシ）は単調。塩分（salinity）のバランスが水和親和性を決める。 |
| PMC11354169 "QbD Approach in Cosmetic Cleansers Research" | キサンタンガム（ゲル化ポリマー）比はゲル物性に正、界面活性剤濃度は負、ポリオールは泡持ちに負。最適処方 0.45% キサンタン / 26.19% 界面活性剤 / 2.16% ポリオール。 |

## 3. 仮説の出し方（魚骨 → ツリー）

1. **魚骨（6M）で候補を漏れなく出す**: 人 / 設備 / 原料 / 方法 / 測定 / 環境
   - 方法: 塩濃度、pH、界面活性剤ブレンド（AES/LAS）
   - 原料: キサンタン量、AES ロットのエトキシレート分布
   - 設備: 攪拌（泡混入）
   - 環境: 冬場の保管温度
   - 測定: 粘度計の校正・測定温度（**前提条件**として AND に置く）
2. **メカニズムで絞る**: 文献のパラボラ（塩・温度・AES 比）→ 仮説の根拠を `rationale` に書く
3. **反証条件を先に書く**: 「3点で粘度差 1,000 mPa·s 未満なら反証」など
4. **AND / OR に分ける**:
   - 前提（計測系正常）は **AND**（偽なら全体が無意味 → 最初に安く確認）
   - 原因候補は **OR**（どれかが真なら解決）
5. **漏れの受け皿 OUT を置く**: 「ツリーに無い原因」を葉として追加（`outside: true`）
6. **コストを入れる**: 1 = 現場で 1 日で確認できる、4 = ブレンド試作が必要、など
7. **可視化して最小順を出す**:

```bash
PYTHONPATH=src python -m exptree.cli coverage projects/surfactant-viscosity/tree.yaml
PYTHONPATH=src python -m exptree.cli prioritize projects/surfactant-viscosity/tree.yaml
PYTHONPATH=src python -m exptree.cli viz projects/surfactant-viscosity/tree.yaml \
    --out projects/surfactant-viscosity/reports/tree.html
```

## 4. 結果（初期状態）

- ルート P = 0.813 / 期待コスト 6.90 units
- 最小順: **PRE（計測系）→ H_pH → H_salt → H_polymer → H_blend → H_store → H_lot → H_mix**
  - AND の前提（計測系）は `C/(1−p)=10.0` で最初に来る（安く反証できる）
  - 配合ルート A は `C/p` 昇順: pH(4.0) → 塩(4.44) → キサンタン(6.67) → ブレンド(13.3)
  - 非配合ルート B: 保管温度(6.67) → ロット(12.0) → 攪拌(13.3)
- coverage: OUT あり / P(outside)=0.11 / ORゲートの OUT 漏れなし / 魚骨カテゴリ未カバー: **man**（人が原因の候補が無い、という警告）

## 5. 「答えがツリーに無さそう」の検出

7 つの原因仮説をすべて反証（LR=0.05）すると:

- `outside_probability()`（ツリー内のどの原因も真でない確率）= **1.00**
- `advise` の判定 = **`outside_tree`**: 「ツリー内の原因仮説がすべて反証され、ツリー外の確率が P=1.00 になった。答えはこのツリーの仮説に無い。魚骨の別カテゴリで仮説を追加せよ」
- 途中（4 つ反証した時点）でも P(outside)=0.54 になり、`outside_warning` が立つ

## 6. 注意

- 事前確率・コストは仮置き（練習用）
- 「放物線」の文献は実測値ではなく傾向の記述。数値は仮
- OUT の確率は「ツリー内の原因葉（assumption を除く）のどれも真でない確率」= Π(1−p_i) で計算している
- 魚骨カテゴリのタグ（man/machine/material/method/measurement/environment）を葉に付けると、未カバーの警告が出る

## 7. 合成データ `data/doe_36runs.csv`（手法の検証用）

36ランの擬似実験データ（**合成**、真のモデルは下記）みょ。`select` / `ml` / `bo` の検証用みょ。

```
viscosity_5C = 4000 + 900*((NaCl-1.0)/0.3)^2 + 700*((xanthan-0.3)/0.1)
               - 40*(temp-20) + 250*(pH-8.0)
               - 300*((NaCl-1.0)/0.3)*((temp-20)/10) + lot_eff(A:+150,B:-100,C:0) + N(0,60)
AES_ratio, mix_rpm は無効（ノイズ）
```

```bash
exptree select data/doe_36runs.csv --target viscosity_5C --exclude viscosity_20C --method stability
exptree ml     data/doe_36runs.csv --target viscosity_5C --exclude viscosity_20C --no-interactions
exptree bo suggest data/doe_36runs.csv --x "NaCl_pct,xanthan_pct,temp_C,pH" --y viscosity_5C \
    --bounds "NaCl_pct=0.4,1.6;xanthan_pct=0.1,0.5;temp_C=5,40;pH=7.2,8.8" --minimize
```
