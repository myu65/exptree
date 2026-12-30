# 39. 2分岐・判断可能・優先度順のツリー（binarize）

`exptree binarize <tree> [--out out.yaml]` で、人が読みやすい**2分岐だけのツリー**に変換するみょ。

```bash
exptree binarize projects/<case>/tree.yaml --out projects/<case>/tree-binary.yaml
exptree binarize projects/<case>/tree.yaml          # 変換結果を上位だけ表示
```

## 3つのルール

1. **必ず2分岐** — OR/AND の3子以上を、同じ論理の入れ子に畳む（独立仮定の下で確率は不変）
   - 3子 → `[子1, [子2, 子3]]` ではなく**均衡分割**（`[fold(前半), fold(後半)]`）にして深さを log に保つみょ
   - 子が1つだけ残ったゲートは畳んで子を繰り上げるみょ
2. **判断可能な分岐のみ** — 葉は次のすべてを満たすものだけ残すみょ
   - `status` が open / inconclusive
   - 反証条件に**数値がある**（`差が 5% 未満なら反証` など）
   - `feasible` が 0.2 未満でない（実施できない枝を落とす）
3. **優先度が高いのが上（左）** — 部分木の最小 score（C/p、小さいほど優先）で昇順に並べるみょ

## 出力

```
$ exptree binarize projects/wpu-adhesive-transfer/tree-fastest.yaml --out wpu_bin.yaml
2分岐: OK / 葉 17 / ゲート 16
root P 0.150 -> 0.207
wrote wpu_bin.yaml
```

- `2分岐: OK` は全ゲートが2子であることの確認みょ
- root P が変わるのは、判断不能な葉（反証条件なし・実施不可）を落としたためみょ
- `--keep-undecidable` で落とさず残すこともできるみょ

## 使いどころ

- **人に見せる**とき（`show` や `viz` の前に `binarize` を通す）
- 分岐が多すぎて読めないとき（6M 魚骨の OR が7子以上になるのを2分岐に均す）
- 「判断できない枝」を落として、**実験できる候補だけ**を残す
