# ケース: ExpTree 本体の開発（ドッグフーディング）

このリポジトリ自身の開発を、ExpTree のツリーで回す例みょ。

- ゴール: 「第三者が MCP/CLI で実験計画を回せる状態で ExpTree を公開する」みょ
- 構造: G0 (AND) → P1（動く）／ C（入口: CLI・MCP・pip）／ D（わかる: docs・quickstart・demo）／ Q（品質: tests・CI・レビュー）みょ
- 各 OR ゲートに OUT（想定外）を置いているみょ

## 回した流れ

1. `prioritize` → 最初の一手は **P1（テスト全パス）**（AND の安い反証から）みょ
2. テスト17ファイル69件パス → `update --node P1 --lr 20` → 次の一手は H_cli / H_quick … みょ
3. CLI 25コマンド・README 6コマンド・demo・docs 23本・MCP 15ツール・pip install を実際に確認 → それぞれ supported みょ
4. `advise` → H_tests（69件パス）→ H_ci（CI success）→ **stop（root supported）** みょ

## ドッグフーディングで見つかったこと

- prior を高く置きすぎると、何も検証していないのに root P が 0.95 を超えて **stop** になるみょ（→ prior は控えめに置く）みょ
- OR ゲートは子が多いと P が高く出るので、AND で「全部必要」を表すのが大事みょ（例: 入口 AND わかる AND 品質）みょ
- `set-node` で parent を変えるとき children リストの付け替えが漏れるバグがあった → 修正済みみょ

## コマンド

```bash
PYTHONPATH=src python -m exptree.cli show projects/exp-design-dev/tree.yaml
PYTHONPATH=src python -m exptree.cli prioritize projects/exp-design-dev/tree.yaml
PYTHONPATH=src python -m exptree.cli cycle projects/exp-design-dev/tree.yaml \
    --ledger projects/exp-design-dev/ledger.jsonl --out projects/exp-design-dev/reports/cycle.html
PYTHONPATH=src python -m exptree.cli fishbone projects/exp-design-dev/tree.yaml \
    --out projects/exp-design-dev/reports/fishbone.html
```
