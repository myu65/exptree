# 23. 仮説の置き方（lint でコーチする）

ドッグフーディングで分かったのは「**仮説の書き方**が難しい」ことだったみょ（例: 主張「テストが70件以上」→ 実測69件で反証）みょ。
そのためのチェック `exptree lint <tree>` を入れたみょ。

## ルール（lint が指摘する）

| コード | レベル | 内容 |
|---|---|---|
| `falsification_missing` | error | 反証条件が空みょ |
| `falsification_no_number` | warn | 反証条件に数値がない（ソフトウェアなら pass/fail の客観基準で）みょ |
| `claim_hedged` | warn | 「かも」「おそらく」「？」など曖昧な主張みょ |
| `claim_long` | info | 主張が長い（46字超）→ 1つの命題に分けるみょ |
| `prior_too_high` / `prior_too_low` | warn / info | prior が ≥0.90 / ≤0.05 みょ |
| `high_prior_high_cost` | info | 確信が高いのに高コストみょ |
| `no_6m_tag` | warn | 6M タグがないみょ |
| `no_cost` | error | コスト 0（ランキングできない）みょ |
| `duplicate_claim` | warn | 同じ主張の重複みょ |
| `or_many_children` | warn | OR の子が5個以上（確率が膨らむ）みょ。**例外**: 子が6Mの別カテゴリ（5個以上・重複なし）なら魚骨の形なので警告しないみょ |
| `and_single_child` | warn | AND の子が1つ（意味がない）みょ |

## 使い方

```bash
PYTHONPATH=src python -m exptree.cli lint projects/surfactant-viscosity/tree.yaml
PYTHONPATH=src python -m exptree.cli lint projects/exp-design-dev/tree.yaml --json
```

## 置き方のコツ（ドッグフーディングの教訓）

1. **葉は1つの検証可能な命題**（断定形・数字入り）みょ
   - 悪い: 「温度が原因かもしれない」→ 良い: 「5°C 粘度が NaCl 1.0% で最小になる（差 ≥1,000 mPa·s）」みょ
2. **反証条件は先に数値で**（または pass/fail の客観基準）みょ
3. **prior は控えめに**（未検証の葉は 0.1〜0.8、根拠があるなら rationale に書く）みょ
   - 高く置きすぎると、何も検証していないのに root P が 0.95 を超えて `stop` になるみょ
4. **AND は「全部必要」、OR は「どれか1つ」**みょ（「全部必要」を OR にしない）みょ
5. **OR の子は4個以下に**（多いと P が膨らむ → AND で分ける）みょ
6. **6M タグ**を付ける（魚骨・カバレッジ検査に使う）みょ
6b. **魚骨ルートの OR は prior を低めに**（独立仮定で確率が膨らみ、supported が1つ増えるだけで stop になりうる）みょ
7. **OUT（ツリー外）**を OR ごとに置くみょ
8. **粒度は「測れる単位」に**（「70件以上」ではなく実測に合わせる／足りなければテストを1本足す）みょ
