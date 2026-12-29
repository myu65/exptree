# ケース: ExpTree 本体の開発（ドッグフーディング・実験ベース）

仮説は**実験で検証できる形**で書くみょ。1つの結論に決め打ちせず、**競合する仮説**（どれかで回せればよい）を並べるみょ。

## ツリーの構造（第4ラウンド）

```
G0 (AND) 公開できる
├─ P1 前提: テストと CI が通る                        supported
├─ R (OR) 入口のどれかで1サイクル回せる（競合する仮説）
│   ├─ H_cli  CLI だけで回せる（新規 venv で README 6コマンド）    supported
│   ├─ H_mcp  MCP だけで回せる（ハーネスに MCP ツールだけ渡す）   supported
│   └─ H_pip  pip install した exptree で回せる               supported
├─ T (OR) 伝わる方法のどれかがある
│   ├─ H_quick  README の最短手順だけで回せる                  supported
│   ├─ H_docs   docs だけで回せる                            supported
│   └─ H_handson 初見の人に1サイクル回してもらえる（ハンズオン）   open ← 次の一手
├─ Q (AND) 品質: H_tests / H_ci / H_lint supported, H_review open
└─ F (AND) 機能: F1(OR) H_history supported / H_mcp_cycle / H_lit, F2(OR) H_ui
```

## 回し方

```bash
exptree advise projects/exp-design-dev/tree.yaml
exptree cycle  projects/exp-design-dev/tree.yaml --ledger projects/exp-design-dev/ledger.jsonl \
    --out projects/exp-design-dev/reports/cycle.html
exptree diff   projects/exp-design-dev/tree.yaml --ledger projects/exp-design-dev/ledger.jsonl
```

- 次の一手は **H_handson（初見の人に README だけ渡して1サイクル回してもらう）** みょ
- 各葉は「実験: …」を rationale に持ち、反証条件で判定できるようにしてあるみょ
