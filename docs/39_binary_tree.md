# 39. 2分岐・判断可能・優先度順のツリー（binarize）

`exptree binarize <tree> [--out out.yaml]` で、人が読みやすい**2分岐だけのツリー**に変換するみょ。

```bash
exptree binarize projects/<case>/tree.yaml --out projects/<case>/tree-binary.yaml
exptree binarize projects/<case>/tree.yaml          # 変換結果を上位だけ表示
```

## 3つのルール

1. **必ず2分岐** — OR/AND の3子以上を、同じ論理の入れ子に畳む（独立仮定の下で確率は不変）みょ
   - **逐次折り**：`子1 か？（Yes→子1 / No→残り）` を繰り返す形にするみょ。どの枝も「試せばどっちか決まる」みょ
   - 合成ゲートの claim は「**残り（人・方法・原料） 他3件**」のように、**6M タグで概念的にまとめて**名指しするみょ（「その他」の連発を避ける）みょ
   - 並びは **判断可能 → 行動が付いている（needs / experiment_ids）→ 優先度（score）** の順みょ。「試せば判断できる枝」が上に来るみょ
   - 子が1つだけ残ったゲートは畳んで子を繰り上げるみょ
2. **判断不能な枝は下へ** — 次のいずれかに当たる葉は「判断不能」とみなし、**消さずに下の方へ寄せる**みょ
   - `status` が open / inconclusive でない
   - 反証条件に**数値がない**
   - `feasible` が 0.2 未満（実施できない）
   - 実装：`feasible` を 0.01 に落として `blocker: 判断不能（反証条件に数値がない／実施不可）` を付け、並びの最後に回すみょ（スコアが 50〜200 に膨らむので優先度が下がる）みょ
   - `--drop-undecidable` で完全に落とすこともできるみょ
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
