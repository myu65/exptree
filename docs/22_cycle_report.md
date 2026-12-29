# 22. サイクルレポート（目的 → 結論が必ず出る）

実験をやったら**目的**と**結論**が必ず出るフレームを入れたみょ（`src/exptree/cycle.py`、CLI `cycle`）みょ。

## 6節（すべて必ず出力、空なら「（未記入）」）

| # | 節 | 内容 |
|---|---|---|
| 1 | **目的（実験の目的）** | ツリーのどの仮説を検証するか（次の一手 or 直近の実験の仮説）・反証条件・なぜ今これか（score）・コスト・現在のP。ゴールとKPIは文脈として下に小さく出すみょ |
| 2 | 仮説 | 葉の一覧: id / 主張 / P / 状態 / 反証条件みょ |
| 3 | 実験 | `ledger.jsonl` の実験: id / 日時 / 仮説 / 設計 / 測定 / 判定 / LR / メモみょ |
| 4 | 結果 | root P / 期待コスト / ツリー外 P / 支持・反証・未解決の数みょ |
| 5 | **結論** | `advise` の判定を必ず出す（解決 / ツリー外 / 停止 / 未解決＋次の一手）みょ |
| 6 | 次のアクション | 次の葉の反証条件・コスト・スコア、または「なし（結論が出ている）」みょ |

## 使い方

```bash
PYTHONPATH=src python -m exptree.cli cycle projects/surfactant-viscosity/tree.yaml \
    --ledger projects/surfactant-viscosity/ledger.jsonl \
    --out projects/surfactant-viscosity/reports/cycle.html
```

- `--out` で HTML、同時に短いテキスト要約（目的 / KPI / 実験 / 結論）を標準出力に出すみょ
- `--backend sqlite --dsn data/exptree.sqlite` を付けると `reports` テーブルにも保存するみょ

実行例（AESの例）:

```
目的: 冬場（5°C）でも注ぎやすい粘度（≤5,000 mPa·s）を保てる
KPI : 5°C 粘度 ≤ 5,000 mPa·s / 20°C 3,000–5,000 mPa·s
実験: 3 件
  E-001 [PRE] -> supported (LR=20.0)
  E-002 [H_pH] -> refuted (LR=0.05)
  E-003 [H_salt] -> supported (LR=30.0)
結論: 未解決 / root P=0.813 / ツリー外 P=0.11 / 次: PRE
```

## フィッシュボーンの階層化（同ターン）

- `fishbone` は **サブゲート**（例: `▸ 配合の調整で下がる`）を出して、6M → サブ原因 → 葉 の階層を表示するみょ
- `template` は各6Mカテゴリに**仮説プレースホルダ3つ**（`H_<cat>_1..3`）を置くので、分岐が増えるみょ
- 見出しの件数は葉の合計、行は最大8行（残りは「…他 n 行」）みょ
