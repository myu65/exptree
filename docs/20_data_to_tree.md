# 20. データ解析 → ツリーの補助（`exptree draft`）

データ側の解析（`select` / `ml` / LLM特徴量）は、ツリーの**仮説出しと重み付け**を助けるみょ。

## 2つの向き

| 向き | やること |
|---|---|
| データ → ツリー | `draft`：stability/MI の上位を**候補の葉**として OR ゲートにぶら下げる（prior は選択頻度から）みょ |
| ツリー → データ | 葉の仮説（例:「塩濃度が最適域から外れている」）を特徴量に落として `select` / `ml` / `bo` で検証みょ |

## 使い方

```bash
PYTHONPATH=src python -m exptree.cli draft projects/surfactant-viscosity/data/doe_36runs.csv \
    --target viscosity_5C --exclude viscosity_20C \
    --tree projects/surfactant-viscosity/tree.yaml --parent A --top 4
# 確認してから --write で保存
```

実行例:

```
candidates (stability):
  temp_C       freq=1.00  prior=0.90
  xanthan_pct  freq=1.00  prior=0.90
  pH           freq=1.00  prior=0.90
  NaCl_pct     freq=0.93  prior=0.84
attached 3 leaves under A: H_temp_C, H_xanthan_pct, H_NaCl_pct
(dry run; pass --write to save)
```

- 葉の id は `H_<列名>`、既存の id と衝突する葉はスキップ（例: `H_pH` は既存なので追加されない）みょ
- `rationale` に `select(stability freq=...)` が入るみょ
- `prior = 0.1 + 0.8 × freq`（0.1〜0.9 にクリップ）みょ
- `falsification` は空欄（人間が数値で書く）みょ

## 注意

- データ示唆は**相関**であって因果ではないみょ。葉を足したら `rationale` と `falsification` を人が直すみょ
- 追加後は `coverage`（OUT/6Mタグ）と `prioritize` で順位を確認するみょ
- 既存の葉と重複する候補は自動でスキップされるが、似た意味の別名（`H_salt` と `H_NaCl_pct`）は手で統合するみょ
