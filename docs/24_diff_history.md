# 24. 仮説更新の差分（スナップショット＋`exptree diff`）

「やってみて仮説が更新された」記録を**差分で見る**ための仕組みを入れたみょ。

## 仕組み

- `update --save --ledger <ledger.jsonl>` のたびに、更新後のツリー全体を **`kind: "tree_snapshot"`** として ledger に追記するみょ
- `exptree diff <tree> --ledger <ledger>` は**直前のスナップショット → 現在**の変更（status / prior / claim / 追加・削除）を表示するみょ
- `--timeline` で**全スナップショット間の差分**を時系列に並べるみょ

## 使い方

```bash
# 直前の更新で何が変わったか
PYTHONPATH=src python -m exptree.cli diff projects/exp-design-dev/tree.yaml \
    --ledger projects/exp-design-dev/ledger.jsonl

# 更新の履歴（全ステップ）
PYTHONPATH=src python -m exptree.cli diff projects/exp-design-dev/tree.yaml \
    --ledger projects/exp-design-dev/ledger.jsonl --timeline
```

実行例:

```
--- 前回のスナップショット（2026-12-29T21:03:08+0900）→ 現在 ---
diff: 8 件の変更
  ~ OUT_C        status: open → pruned
  ~ F1           status: open → supported
  ~ H_history    status: open → supported
  ~ H_history    prior: 0.5 → 0.999999
  ~ H_mcp_cycle  status: open → pruned
  ~ H_lit        status: open → pruned
```

- 1ステップ分（`~` 変更、`+` 追加、`-` 削除）が読めるみょ
- スナップショットは ledger に残るので、**git の差分とは別に「仮説の更新履歴」**として追えるみょ

## 注意

- `update` に `--save --ledger` を両方付けたときだけスナップショットが増えるみょ
- ツリーを手で（`add-node` などで）変えた場合は、次の `update --save --ledger` か `history.append_snapshot()` で記録されるみょ
- スナップショットはツリー全体なので ledger が大きくなる（数十ノードなら気にならない）みょ
