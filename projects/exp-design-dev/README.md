# ケース: ExpTree 本体の開発（ドッグフーディング）

> 仮説は「**この構成で目的を達成できるか？**」の形で書いてあるみょ（例: 「この構成で、MCP 経由で1サイクル回せるか？」）みょ。

このリポジトリ自身の開発を ExpTree のツリーで回す例みょ（第3ラウンド＝作り直し版）みょ。

## ツリーの構造（第3ラウンド）

```
G0 (AND) 公開して使える状態
├─ P1 動く（テスト76件・CI）              supported
├─ C (OR) 入口: H_cli / H_mcp / H_pip     supported
├─ D (OR) わかる: H_docs / H_quick / H_demo supported
├─ Q (AND) 品質: H_tests / H_ci / H_lint supported, H_review open
└─ F (AND) 機能: F1 (OR) H_history / H_mcp_cycle / H_lit / OUT_F1, F2 (OR) H_ui / OUT_F2
```

## 仮説の更新履歴（差分）

```bash
exptree diff projects/exp-design-dev/tree.yaml --ledger projects/exp-design-dev/ledger.jsonl
exptree diff projects/exp-design-dev/tree.yaml --ledger projects/exp-design-dev/ledger.jsonl --timeline
```

- `update --save --ledger` のたびにスナップショットが ledger に追記されるみょ
- 今回: H_history（diff 機能）を実装 → supported → F1 が supported になり、H_mcp_cycle / H_lit / OUT_F1 は pruned みょ
- 次の一手は **H_ui（Web UI）** みょ

## ラウンド1・2の教訓

- prior を高く置きすぎると未検証で stop になるみょ（控えめに）
- 「全部必要」は AND で表すみょ（OR は子が多いと P が膨らむ）
- 主張は数値まで正確に（「70件以上」が69件で反証された）みょ → `exptree lint` で検査みょ
