# 30. ツリーの3回見直し（review コマンド）

「ツリーを作った」で終わらせず、**1ループの中で3回見直してから実験に進む**ための仕組みみょ。

## 使い方

```bash
exptree review projects/<case>/tree.yaml --round 1 --record --ledger ledger.jsonl
# → 指摘と「? 質問」が Pass 1/2/3 に分かれて出る
# → 質問に答えて tree.yaml を直し、round 2, round 3 と繰り返す
```

- `--record` で `ledger.jsonl` に `tree_review` レコード（round ごとの件数）が残るみょ
- 3回の記録が残るので、あとから「見直したか」を確認できるみょ

## 3つのパス

| Pass | 見るもの | 主な指摘コード |
|---|---|---|
| **1 分解の妥当性** | MECE・6M・OUT・重複・ゲートの形 | `missing_category`, `or_without_outside`, `duplicate_claim`, `no_6m_tag`, `and_single_child`, `or_many_children` |
| **2 検証可能性** | 反証条件に数値があるか、1命題1文か、曖昧語、コスト | `falsification_missing`, `falsification_no_number`, `claim_long`, `claim_hedged`, `no_cost` |
| **3 重みと順序** | prior の根拠、依存、適用範囲、代理指標 | `prior_without_rationale`, `prior_too_low`, `prior_too_high`, `high_prior_high_cost`, `requires_unknown`, `requires_unmet`, `same_object_scope_mismatch`, `surrogate_supported` |

各指摘には「? 質問」が付くみょ（例: 「この6Mカテゴリを検討したか？」「この prior の根拠は何か」）みょ。

## 背景

A/B 試験（6問×2条件×5回）で exptree 条件のツリーが甘かった（反証条件に数値なし 160件、prior 根拠なし、supported 1.3/葉12.7）→ llm 条件とほぼ同じ総当たり探索になっていたみょ。
プロンプトに「3回 review してから実験」を入れ、`review` コマンドを追加したみょ。

## スモーク結果（film-static, exptree, 1回）

- round 1: 指摘 6件（すべて Pass 3 = prior の根拠）
- round 2: 0件
- round 3: 0件
- 実験依頼 11回・112秒で完了みょ
