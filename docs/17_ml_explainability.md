# 17. 任意モデル + 説明可能性（特徴量エンジニアリング込み）

## 何を入れたか（`src/exptree/ml.py`、stdlibのみ）

### 特徴量エンジニアリング `featurize()`
- 数値列: 生値、`log(x)`（全>0）、`sqrt(x)`（全≥0）、`1/x`（全≠0）
- カテゴリ列: one-hot（最大8水準）
- 交互作用: 上位6数値列のペア積 `a*b`
- 比率: 上位6数値列のペア商 `a/b`
- SMILES列: `cheminfo.descriptors()` の記述子（`sm:` 接頭辞）
- 標準化（平均0・分散1）

### モデル
- `Ridge(alpha)`（閉形式、標準化係数つき）
- `KNN(k)`（逆距離重み）
- **任意のモデル**: `fit(X, y)` / `predict(X)` を持つオブジェクトなら何でも（sklearn のモデルも可）みょ

### 説明可能性（モデル非依存が基本）
| 手法 | 内容 |
|---|---|
| 置換重要度 `permutation_importance` | 特徴をシャッフルしたときの R² 低下（n_repeats 回平均）みょ |
| Shapley値 `shapley_values` | p≤8 は**部分集合列挙で厳密**、p>8 は**置換サンプリング**（背景は学習データ）みょ。加法性 `phi_0 + Σ phi_i = f(x)` が成り立つみょ |
| 部分依存 `partial_dependence` | 1次元PDP（特徴をグリッド値に固定したときの平均予測）みょ |
| 係数 | Ridge の標準化係数（大きさ順）みょ |

### 評価
- LOOCV の R² / RMSE みょ（n-1 で再学習）

## 使い方

```bash
PYTHONPATH=src python -m exptree.cli ml projects/euv-resist/data/pag_naphthalimide.csv \
    --target phi_a_pct --smiles smiles --model ridge --alpha 1.0 --top 8
PYTHONPATH=src python -m exptree.cli ml data.csv --target y --model knn --k 3
```

出力: LOOCV → 置換重要度 → SHAP → PDP（上位特徴）→ Ridge係数 みょ。

## 注意（n が小さいとき）

- n=5 で特徴量41だと LOOCV R² は 0.19 程度（過学習）みょ。`--no-interactions` や列選択で減らすみょ
- 重要度・SHAPは「モデルがどう使っているか」であって「因果」ではないみょ（相関する特徴同士は重要度を分け合う）みょ
- サンプリングSHAPは `--n-samples` を増やすと安定するみょ（p≤8は厳密）みょ

## 未実装

- 分類（ロジスティック回帰など）・決定木・勾配ブースティングは未実装みょ（任意モデルを渡せば説明は同じ関数で使えるみょ）
- LIME、ICE、交互作用のPDP（2次元）は未実装みょ
- ハイパラ探索は `alpha` / `k` を手で振るだけみょ
