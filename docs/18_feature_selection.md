# 18. 説明変数を見つける（特徴選択・小標本向け）

「任意モデルを説明する（SHAP）」より前に、**どの変数が y を説明するのか**を見つけるための道具を入れたみょ。
`src/exptree/select.py`（stdlibのみ）みょ。

## 手法

| 手法 | コマンド | 内容 |
|---|---|---|
| 相互情報量 `mi` | `--method mi` | 分位ビン（既定4）でのMI（nats）で単変量スクリーニングみょ |
| LASSO `lasso` | `--method lasso` | 座標降下法。`alpha_max` の割合（1.0→0.05）でパスを表示みょ |
| 安定性選択 `stability` | `--method stability` | 部分サンプル（70%）＋LASSO を `--n-boot` 回、**選択頻度**を出すみょ |
| 全部分集合 `best` | `--method best --max-k 3` | 特徴数≤12で全組み合わせ、LOOCV R² 最大の組を出すみょ |
| 前進選択 `forward` | `--method forward` | 既存の `cheminfo.forward_select` みょ |

特徴量は `ml.featurize()` と同じ（数値変換・one-hot・SMILES記述子）。`--interactions` で交互作用・比率も追加、`--no-transforms` で生値のみみょ。

## 使い方

```bash
# 安定性選択（既定）
PYTHONPATH=src python -m exptree.cli select projects/euv-resist/data/pag_naphthalimide.csv \
    --target phi_a_pct --smiles smiles --method stability --n-boot 40

# 全部分集合（k=1..3）
PYTHONPATH=src python -m exptree.cli select data.csv --target y --method best --max-k 3

# 相互情報量
PYTHONPATH=src python -m exptree.cli select data.csv --target y --method mi
```

## 小標本の注意

- n が小さいと選択頻度は安定しない（n=5 では freq 0.2〜0.35 程度に散る）みょ。**n≥20〜30** が目安みょ
- `best` は特徴数≤12（`max_p`）のみ（組み合わせ爆発のため）みょ。それ以上は `mi` → `stability` で絞ってからみょ
- 選択された変数は**因果**ではない（相関する変数同士は取り合う）みょ
- `alpha` は `alpha_max` の割合で自動（`--alpha` で絶対値指定も可）みょ

## 位置づけ（ツリーとの関係）

```
prioritize（どの仮説を潰すか）→ 実験 → 説明変数の発見（select）→ 最適条件の探索（bo）→ 記録（record）
```

- 仮説の葉（例: 「塩濃度が最適域から外れている」）を**特徴量の水準**に落とし、`select` で効く変数を絞るみょ
- 絞った変数で `bo` の探索次元を減らすみょ
