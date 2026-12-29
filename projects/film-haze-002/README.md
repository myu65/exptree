# film-haze-002 — 透明ポリエステルフィルムの保管白濁

## お題

- 透明ポリエステル系フィルム（膜厚 100µm、溶融押出、母材＋添加剤A＋添加剤B）。
- 製造直後ヘイズ **1.2%** → 25℃/60%RH で 7 日後 **8.6%**。目標 **7 日後 ≤ 2.0%**。開発期間 **30 日**。
- 原因は不明。まず白濁の直接機構を特定し、根本原因を押さえ、効く対策を 30 日以内に確立する。

## ツリーの構え（初期版）

- 根 R は **AND**: 測定系が正常（前提 PRE）× 原因を特定できる（CAUSE OR）× 効く対策がある（FIX OR）。
- CAUSE は 材料（添加剤 M_ADD / 樹脂 M_RESIN）・プロセス（M_PROC）・環境測定（M_ENV）の OR、各 OR に OUT 付き。
- FIX は 処方（F_ADD）・成形条件（F_PROC）・包装（F_PACK）の OR、各 OR に OUT 付き。
- コスト単位は「日 + 試料本数」（cost_unit days:1, runs:1）。7 日保管を伴う実験は 9〜12 units。
- 初期の計算値: root P 0.637 / 期待コスト 52.2 units / P(outside) 0.041。

## 使い方

```bash
cd "D:/へるみゅ/exp-design"
PYTHONPATH=src python -m exptree.cli show projects/film-haze-002/tree.yaml
PYTHONPATH=src python -m exptree.cli prioritize projects/film-haze-002/tree.yaml
PYTHONPATH=src python -m exptree.cli advise projects/film-haze-002/tree.yaml
PYTHONPATH=src python -m exptree.cli coverage projects/film-haze-002/tree.yaml
PYTHONPATH=src python -m exptree.cli lint projects/film-haze-002/tree.yaml
PYTHONPATH=src python -m exptree.cli viz projects/film-haze-002/tree.yaml --out projects/film-haze-002/reports/tree.html
PYTHONPATH=src python -m exptree.cli fishbone projects/film-haze-002/tree.yaml --out projects/film-haze-002/reports/fishbone.html
```

## 進捗

- day 0: 初期ツリー構築（27 葉、うち 10 OUT）。root P 0.637 / 期待コスト 52.2 / P(outside) 0.041。
- day 9（No.001 受領後）: E-00〜E-04 を反映。
  - 支持: PRE（測定系正常）。棄却: H_meas, H_cond, H_dispersion, H_quench, H_addA, H_addB, H_oligomer,
    H_fix_addB, H_fix_addA, H_fix_quench, H_fix_dry, H_fix_mix（判断更新）。
  - 保留: H_hydrolysis 0.47（乾燥密閉で -54%、ただし袋素材と交絡）, H_contam 0.14, H_add_rxn 0.06, H_cryst 0.06。
  - 追加: ROOT（ロット切替）OR — H_lot_resin 0.30 / H_lot_addB 0.25 / H_lot_bag 0.20 / OUT_ROOT 0.10、
    H_lot_maint 0.12（M_PROC 下）、H_fix_lot 0.35（F_ADD 下）。
  - 再計算: root P 0.319 / 期待コスト 30.52 / P(outside) 0.096 / 葉 33。lint 指摘なし。
  - 次の一手: E-05 ロット差し替え 2×2、E-06 包装×湿度の分離（2×2＋RH カーブ）、E-07 直接観察（TEM/DSC/FTIR/GPC/KF）、E-08 受入分析照会。
- day 18（No.002 受領後）: E-05〜E-08 を反映。
  - 支持: H_lot_swap 0.96（旧母材で 8.60→1.80%）、H_phase_sep 0.95（TEM 18→135nm、面積率 0.05→19.8%）、H_fix_lot 0.96。
  - 棄却: H_lot_addB, H_lot_bag, H_lot_maint, H_hydrolysis（化学的加水分解）, H_contam, H_cryst, H_add_rxn。
  - 新設: H_phase_sep（M_MAT 下）、H_lot_resin を AND 化（H_lot_swap × H_seq 0.50）、
    A_lotpath（AND: H_fix_lot × A_lot_supply 0.40）、H_fix_anneal 0.20、H_fix_cold 0.25。
  - CAUSE 支持→下位は prune。再計算: root P 0.414 / 期待コスト 8.86 / 葉 38。lint 指摘なし。
  - 次の一手: E-09 配列分布（13C NMR/DSC/TEM）、E-10 代替対策 7日保管（280℃押出・5℃保管）、
    E-11 メーカー供給照会、E-12 旧母材での実機確認ロット。
- day 27（No.003 受領後・最終）: E-09〜E-12 を反映。
  - 支持: H_seq 0.98（B 0.58 vs 1.00、P 連鎖長 5.57 vs 3.20）、H_phase_sep 0.98（変調 DSC 58.3℃ ΔCp 0.034）、
    H_fix_cold_dry 0.95（1.60%）、H_lot_swap / H_fix_lot 0.98（E-12 パイロット 1.80%）。
  - 棄却: H_fix_anneal 0.01（5.37%、Mn −12%、YI 4.7）、A_lot_supply 0.06（LT 21 日・発注未了）。
  - 保留: H_fix_cold 0.63（2.30%）。
  - 計算: root P 0.940、advise は stop（root supported）、葉 39、lint 指摘なし。
  - 最終: 機構＝配列分布のブロック性に由来するナノドメイン粗大化、原因＝新系列の重合プロセス、
    対策＝旧系列品（1.80%）／暫定 5℃＋乾燥（1.60%）。

## ブラインド試験の結果（day 27 終了・正解公開）

真因（主催者公開）: 回分式→連続式重合の変更・コモノマー後段投入・反応時間短縮 → 配列分布がブロック的
→ 組成の異なるナノドメイン → 吸湿による可塑化 → ドメイン粗大化 → 屈折率差による光散乱。

- 採点: 直接機構・ロット帰属・配列分布・重合プロセス・水分＝加速因子 すべて正解。初期ツリー外の真因発見＝成功。
- 研究期間 27/30 日、実験 ID 13 件、最良ヘイズ 1.60%、最終 root P 0.940。
- day 9 に root P が 0.637 → 0.319 まで落ちたが、ツリーを拡張して到達した（研究の進展と仮説の確からしさは別物）。
- 残った厳密性の穴: 58.3℃ の熱容量変化が X リッチ相の Tg である直接証明、開発3ロットの白濁確認、
  B≥0.9 の閾値妥当性、5℃＋乾燥の室温復帰後の品質、root P はモデル内確率。
- 改善点は docs/07_open_questions.md の Q21〜Q26 に記録。
