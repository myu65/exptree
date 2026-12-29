# 09. 少量データの特徴量探索（cheminfo-lite）

「中途半端な情報」（数件の実験、論文の表、n=5〜30）から、効きそうな特徴量を見つけるための軽量モジュール。
`src/exptree/cheminfo.py`。追加依存なし（stdlib のみ）。

## 1. 何をするか

| 段階 | 内容 |
|---|---|
| SMILES → 記述子 | 自前の SMILES サブセットパーサで分子記述子を計算（MW、原子数 C/O/N/S/F/ハロゲン、環数、芳香族原子数、回転可能結合、HBD/HBA、fsp3、正味電荷） |
| 混合特徴量 | 数値列＋カテゴリ列（one-hot）＋SMILES記述子を1つの行列に。欠損は列平均で補完 |
| 1変量スクリーニング | Pearson / Spearman 相関＋置換検定 p 値（seed 固定） |
| 多変量 | 標準化リッジ回帰、LOOCV で α 選択、前進選択（LOOCV R² 基準） |
| 警告 | n が小さい・特徴量が多いときは明示的に警告（過学習、偶然の相関） |

## 2. 使い方

```bash
PYTHONPATH=src python -m exptree.cli cheminfo projects/euv-resist/data/pag_naphthalimide.csv \
    --target phi_a_pct --exclude phi_p_pct,ebl_dose_uC_cm2,dose_254_min
```

CSV は `name, smiles, <特徴量列...>, <目的変数列>` の形。`--smiles` で SMILES 列名を指定（既定 `smiles`）、
`--exclude` で他のアウトカム（リーク）を除く。`--json` で機械可読出力。

## 3. デモ: ナフタルイミド系PAG 5分子（文献 Table 1）

データ: `projects/euv-resist/data/pag_naphthalimide.csv`
出典: Zhuang et al., *Ind. Chem. Mater.* 2026, 4, 517（DOI 10.1039/d5im00286a）Table 1 の PAG 1a–1e。
Φa（酸発生量子収率, %）: 1a 8.7 / 1b 7.4 / 1c 6.2 / 1d 17.6 / 1e 10.1。
SMILES は本文の合成経路（4-アリールチオ-1,8-ナフタルイミド N-ベンゼンスルホネート）から構成したもの。

結果（n=5, 特徴量13）:

| 特徴量 | Spearman ρ | permutation p |
|---|---:|---:|
| `desc_n_rotatable` | +0.95 | 0.13 |
| `R1=OMe` | +0.87 | 0.20 |
| `R2=Me` | −0.87 | 0.11 |
| `desc_mw` | +0.70 | 0.046（Pearson 0.85） |
| `desc_n_O` / `desc_n_hba` | +0.79 | 0.45 |

- リッジ LOOCV R² は負（過学習）、前進選択は `desc_mw` + `desc_n_C` で R² 0.61 だが n=5 では偶然と区別できない
- 警告: 「特徴量13に対して n=5」「|ρ|>0.9 でも p<0.05 になりにくい」

**読み方**: n=5 では「回転可能結合数が多いほど Φa が高い」ように見えるが、p=0.13 で偶然を排除できない。
これは「仮説の候補」であって結論ではない。次の一手は (a) 同じ骨格の R1/R2 を増やして n を増やす、
(b) Φa と相関しやすい物理量（吸収断面積、LUMO/能隙、双極子モーメントなど）を特徴量に追加する、
(c) 1d だけが CF3 という「1点の外れ値」に依存していないか確認する（leave-one-out で 1d を抜く）こと。

## 4. 限界

- SMILES パーサはサブセット（有機元素・芳香族・分岐・環閉鎖・電荷・H数）。ニトロ/スルホキシドの電荷分離、
  同位体、多成分塩の扱いは簡易的。RDKit の代わりではなく、RDKit が無い環境での近似。
- 記述子は 2D の粗いもの。3D・電子状態・Hammett 定数などは未実装（CSV に列として足せば使える）。
- 統計は「探索」用。多重比較補正（BH）は未実装、permutation p は Pearson 基準。
- 欠損は列平均補完（ペアワイズ削除ではない）。
- カテゴリ列は最大 8 水準まで one-hot（それ以上は無視）。
- 因果ではない。相関の候補出しまで。

## 5. 次に足すなら

- BH 補正と「n を増やすと p がどう変わるか」の検出力計算
- leave-one-out 感応度（1点を抜いたときの順位変動）
- Hammett σ / Taft / 分子体積などの置換基定数テーブル
- RDKit があれば RDKit 記述子に切替（任意依存）
- 実験計画（DoE/BO）の因子として、見つけた特徴量を渡す導線
