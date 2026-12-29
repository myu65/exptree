# 19. LLMが中間変数（特徴量）を作る

## 結論

**ある程度は作れる**みょ。pi（glm-5.3-flash）に列の意味だけ渡して「中間変数を JSON で提案して」と頼んだら、
ドメインらしい式（アレニウス型 `1/(T+273.15)`、塩の放物線 `NaCl*(2-NaCl)`、`xanthan**2`、`mix_rpm*xanthan_pct` など）を8個返したみょ。
ただし**提案は仮説**なので、LOOCV と stability selection で検証してから使うみょ。

## 手順

1. LLM に「列の意味」と「式の制約（列名と四則・`**`・括弧のみ、lotは使わない）」を渡して JSON 配列で提案させる
   → `projects/surfactant-viscosity/data/llm_features.json`
2. `scripts/eval_llm_features.py` が **AST ホワイトリスト**で式を安全に評価し、列を追加みょ
3. ベースライン（`featurize` のみ）と LLM追加後で **LOOCV R²** を比較、stability selection で選ばれるか見るみょ

```bash
PYTHONPATH=src python scripts/eval_llm_features.py \
    projects/surfactant-viscosity/data/doe_36runs.csv \
    projects/surfactant-viscosity/data/llm_features.json \
    --target viscosity_5C --exclude viscosity_20C
```

## 結果（合成36ラン、真のモデルは README 参照）

| | 特徴量数 | LOOCV R² | RMSE |
|---|---:|---:|---:|
| baseline | 78 | 0.925 | 472 |
| + LLM | 118 | **0.994** | **133** |

- LLM の `salt_curve = NaCl_pct*(2-NaCl_pct)` は真の放物線 `1-(NaCl-1)^2` と同型で、stability でも選ばれたみょ
- `poly_nonlin`（xanthan²）・`shear_x_poly`（攪拌×キサンタン）も上位に入ったみょ
- `ph_salt_balance` など効かない提案も混ざる（検証で落ちる）みょ

## ガードレール

- 式は**許可した AST ノードのみ**（`abs/sqrt/log/exp` と四則・`**`・括弧）みょ。任意コードは実行しないみょ
- `lot` や `run_id` など**リークしやすい列**は渡さない／除外するみょ
- 目的変数から作った式は絶対に渡さないみょ
- 特徴量が増えると n が小さいとき過学習するので、**LOOCV の改善**と**stability の頻度**で採否を決めるみょ
- LLM の提案は「ドメイン知識の言語化」であって因果の証明ではないみょ
