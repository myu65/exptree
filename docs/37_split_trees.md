# 37. 原因追求と対策を別ツリーにし、行動は統合する

`template --type split` で **原因追求（cause）** と **対策（fix）** を別ツリーにし、実験選択は `prioritize` で**横断統合**するみょ。

```bash
exptree template --type split --effect "水系PU接着剤の耐湿強度低下" --out projects/<case>/
# -> tree-cause.yaml / tree-fix.yaml

exptree prioritize tree-cause.yaml tree-fix.yaml
```

## 構造

| ツリー | 根 | 中身 |
|---|---|---|
| `tree-cause.yaml` | `G0 (AND) = PRE × CAUSE` | PRE = 評価系 / 記録突合 / ヒアリング / 二分対照、CAUSE = 6M の6ゲート + OUT |
| `tree-fix.yaml` | `F0 (OR)` | F_proc（工程条件の試作）/ F_mat（材料・処方）/ F_env（環境・保管）/ OUT |

## 統合の並び（例）

```
 #  tree   node         p   cost    score   VOI   claim
 1  cause  P_hear     0.60    1.0     2.50 0.137  ヒアリング
 2  cause  P_meas     0.80    1.0     5.00 0.058  評価系
 3  cause  P_record   0.70    2.0     6.67 0.094  記録突合
 4  fix    F_proc     0.40    3.0     7.50 0.197  工程条件を振る試作
 5  cause  P_split    0.70    3.0    10.00 0.094  二分対照
 ...
```

- 横断の並びは **score = C/p の昇順**（ツリー内の順序は DP の最小順）みょ
- 1ツリーのときは従来どおり（`prioritize tree.yaml`）みょ
- `--json` は両ツリーの行を配列で返すみょ

## なぜ分けるか

- 原因追求の葉（分析・確認）と対策の葉（試作・条件変更）は**問いの型が違う**ので、同じ AND/OR ツリーに押し込むと、prioritize が対策側に引っ張られて機構の同定が後回しになる（v12 の film-haze で typed は試作・対策 11件 / 機構分析 13件、llm は 2件 / 17件）みょ
- 分けても**行動は1本の順序**（横断の score 順）にすれば、次にやる実験は1つに決まるみょ
- 記録は同じ `ledger.jsonl` に追記し、該当する方のツリーに `update --node ID ... --save` するみょ
