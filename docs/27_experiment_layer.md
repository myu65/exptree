# 27. 実験レイヤー・停止レイヤー・LR範囲・関係の型（Q21/Q22/Q25/Q26/Q27）

ブラインド試験（film-haze-002）と水系ウレタン（wpu-adhesive-transfer）のレビューから出た改善点を実装したみょ。

## 1. 実験レイヤー（Q21/Q22）: `experiments.jsonl`

実験を仮説（葉）から切り離し、**1つの実験が複数の仮説を同時に検証できる**ようにしたみょ。

```json
{"id": "X-001", "title": "湿熱168h 引張せん断（L11-L14）", "cost": 10.0, "lead_time_days": 9.0,
 "work_hours": 6.0, "tests": ["H_mono", "H_rxn"], "evidence_id": "E-059", "outcome": "supported", "note": ""}
```

- 葉は `experiment_ids: [X-001]` で参照するみょ
- **共有実験のコストは参照している葉で等分**（10 → 各5）→ DP は実験コストを1回しか数えないみょ
- `lead_time_days`（待ち時間込み）と `work_hours`（手作業）を分けて記録、`exp list` は
  **並列時のリードタイム = max** と **直列時 = sum** の両方を出すみょ（Q22）
- `tests` が2件以上の実験は `shared` として集計（Q24 の「同じ証拠を二重に数えない」の入口）みょ

```bash
exptree exp add projects/<case>/tree.yaml --title "湿熱168h" --cost 10 --lead 9 --work 6 --tests H_mono,H_rxn --evidence E-059
exptree exp link projects/<case>/tree.yaml --id X-001 --tests F_root
exptree exp list projects/<case>/tree.yaml
```

## 2. 停止レイヤー（Q26）: `layers:`

`root supported` で止めず、**技術・実用・保証**を別々に判定するみょ。

```yaml
layers:
  tech: R
  practical: P_PRAC
  assurance: A_ASSURE
```

- すべてのレイヤーが supported/refuted になるまで `stop_reason()` は None みょ
- `summary` にレイヤーカードが出るみょ
- `layers:` が無いツリーは従来どおり（root の状態で停止）みょ

## 3. LR の範囲（Q25）: `--lr 20:100`

```bash
exptree update projects/<case>/tree.yaml --node H_mono --lr 20:100 --save --ledger ledger.jsonl
```

- 点推定は範囲の**幾何平均**（√(20×100)=44.7）みょ
- 事後 p の区間 `[p(lo), p(hi)]` を `node.lr_range` に保存し、`update` の出力にも出すみょ

## 4. 関係の型（Q27）: `relation:`

葉に「必要条件 / 十分条件 / 増幅条件 / 代理指標」を持たせるみょ（事業部長の問いをそのまま書ける）。

```yaml
- id: H_feed
  relation: amplifier     # necessary | sufficient | amplifier | surrogate
```

- lint: `relation: surrogate` の葉が `supported` だと警告（代理指標で supported にしない）みょ
- ツリー・魚骨のホバーに表示みょ

## 5. サマリ（1ページ）

```bash
exptree summary projects/<case>/tree.yaml --ledger projects/<case>/ledger.jsonl
# → projects/<case>/reports/summary.html
```

goal / KPI / root P / 停止レイヤー / root P の推移（スナップショットから）/ 次の実験 / 実験タイムライン を1枚にまとめるみょ。
