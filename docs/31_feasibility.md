# 31. 実行可能性（feasible / blocker）—「いまは〜の理由でできない」を確率で表す

実験は「安いか」だけでなく「**できるか**」が要るみょ。できない実験は、無理に順位を下げるのではなく
**実施可能性 p_feasible（0〜1）** として持ち、期待コストを `C / p_feasible` に膨らませるみょ。

```yaml
- id: H_seq
  claim: 連続式重合の変更で配列分布がブロック的になった
  prior: 0.35
  cost: {days: 14}
  feasible: 0.1
  blocker: "13C NMR は外注で2週間／期限内に1回しか回せない"
```

- `feasible`（省略時 1.0）と `blocker`（理由の文字列）みょ
- `Tree.feasibility(node)` / `leaf_cost()` が `cost / max(0.05, feasible)` を返すみょ
- `show` は「実施不可(0.10): 13C NMR は外注で2週間…」と表示みょ
- lint: `feasible_without_reason`（理由なしで feasible<1）、`blocker_but_feasible`（blocker があるのに feasible=1）みょ

## シミュレータ側も実行可能性を持たせる

封印シートに `lab` ブロックを追加したみょ：

```json
"lab": {
  "equipment": ["ヘイズメーター", "DSC", "TEM", ...],
  "unavailable": {"13C NMR": "外注・2週間", "パイロット連続成形機": "20kg最小・2週間待ち"},
  "lead_time_days": {"7日保管": 7, "TEM": 3},
  "samples": "1条件あたり3本（フィルム残 12本）",
  "safety": "特になし",
  "precision": "ヘイズ ±0.05pt"
}
```

- 装置が無い・外注・試料不足・期間超過・安全上の問題 → ラボは `{"ok": false, "error": "実施不可: 理由"}` を返すみょ
- 実施できる依頼には `lead_time_days` と `precision` を付けて返すみょ

## パイロット（film-haze × 3アーム × 1回）

- 13C NMR を依頼 → 「実施不可: 13C NMR は外注・2週間待ち」（llm）
- SEM/EDS を依頼 → 「実施不可: 装置なし。TEM か TOF-SIMS で代替」（llm_review）
- 断られたあと、エージェントは代替実験に切り替えたみょ
