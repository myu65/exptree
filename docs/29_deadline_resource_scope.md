# 29. 前提条件・期限・リソース・適用範囲・同一対象 AND・ツリー分割（AR スレッドの改良案）

ARグラス高屈折率樹脂（ar-highindex-resin, Day 90 完了）の評価で出た「ツール側で補正した判断」を実装したみょ。

## 1. 実験の前提条件 `requires:`（Q29）

最終処方が無いのに再現性試験（R_rep）が DP 上位に来る問題みょ。

```yaml
- id: R_rep
  requires: [I_one]      # I_one が supported になるまで候補にしない
```

- `Tree.ready(nid)`: `requires` がすべて supported なら真みょ
- `ranking()` は ready でない葉を候補から外すみょ
- `Tree.blocked_leaves()` が「待ち」を返すみょ
- lint: `requires_unknown`（存在しない ID）、`requires_unmet`（前提未解決のまま supported）みょ

## 2. 期限付き計画 `plan`（Q30）

結果が返る前に次の実験を始める必要がある問題みょ。

```bash
exptree plan projects/<case>/tree.yaml --deadline 90
```

- 葉のリードタイム = 実験の `lead_time_days`（experiments.jsonl）、無ければ `cost.days` みょ
- 最小順に並べ、`start_by_day = 期限 − 後ろからの残リードタイム` を出すみょ

## 3. リソース予算 `resources:`（Q31）

耐湿熱試験枠の二重計上問題みょ。

```yaml
resources:
  wet_slot: 6
...
- id: R_dur
  resource: {wet_slot: 2}
```

- `plan` が使用量を集計し、容量超過を `resources_over` に出すみょ

## 4. 適用範囲 `scope:` と同一対象 AND `same_object`（Q32/Q33）

「同一ロット内の再現性」と「ロット間の再現性」の混同、「別処方の合格物性を寄せ集める」問題みょ。

```yaml
- id: INTEG
  logic: AND
  same_object: true      # 子は同じ処方・同じロットで支持されている必要がある
...
- id: R_rep
  scope: between_lot     # within_lot | between_lot
```

- lint: `same_object_scope_mismatch`（同一対象 AND なのに子の scope が混在）みょ

## 5. ツリーの分割・移管 `split`（Q34）

開発ツリーと量産ツリーの分離みょ。

```bash
exptree split projects/<case>/tree.yaml --node PROD --to projects/<case>/tree-production.yaml [--keep-pointer]
```

- サブツリーを別ファイルのツリーに移し、元ツリーからは削除（`--keep-pointer` で移管メモを残す）みょ

## 未実装（相互作用 Q35）

- AO による黄変改善と硬化阻害（Tg −7℃）のような**相互作用**は予測層（BO / ML / doe.py の交互作用項）の仕事として残すみょ
