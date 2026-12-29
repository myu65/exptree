# 14. 概念レベルの使い方（1サイクルの回し方）

## 全体像

ExpTree は「実験の前に仮説をツリーにし、**安く反証できる順**に実験を並べ、結果でツリーを更新する」ための道具だみょ。
1サイクルはこう回すみょ：

```
① 仮説ツリーを書く        projects/<case>/tree.yaml   （6M魚骨 → メカニズム → 反証条件 → AND/OR → コスト → OUT）
② 次にやる実験を決める     exptree prioritize / advise
③ 実験する                現場・試作・測定
④ 結果を入れる             exptree update --lr … --ledger …  （葉の status が supported/refuted/inconclusive に）
⑤ ツリーが更新される       親へ伝播（AND/OR）→ 解決した枝は pruned（やらなくていい）
⑥ 判定を見る               advise → next / repeat / redesign_test / outside_tree / stop
⑦ 記録とレポート           ledger.jsonl（GEMD-lite）→ store sync → report save（HTMLをDBへ）
```

## 概念のキモ（3つ）

1. **実験でわかるのは葉だけ**。内部ノードは AND/OR の論理ゲートだみょ
   - AND: 全部 supported で確定／1つでも refuted で反証
   - OR: 1つでも supported で確定／全部 refuted で反証
   - 解決したノードの子孫は **pruned**（実験しなくていい）
2. **最小順**は「安く反証できる順」だみょ
   - AND の子は `C/(1−p)` 昇順（前提・計測系が最初に来やすい）
   - OR の子は `C/p` 昇順（安く確認できる子から）
   - VOI（nats）は補助・タイブレーク
3. **答えがツリーに無さそう**を検出するみょ
   - `P(outside) = Π(1−p_i)`（原因葉のどれも真でない確率）
   - 0.95 以上（または未解決で葉が残らない）→ `outside_tree`「魚骨の別カテゴリで仮説を追加せよ」
   - 0.5 以上で警告、`coverage` で OUT漏れ・6Mタグ未カバーも警告

## コマンドの役割（いつ何を使うか）

| 場面 | コマンド | する事 |
|---|---|---|
| ツリーを確認 | `show <tree>` | ツリー・確率・mermaid |
| 次を決める | `prioritize <tree>` | 最小順のランキング＋期待コスト |
| 結果を入れる | `update <tree> --node X --lr 6 --save --ledger ledger.jsonl` | 事後更新＋剪定＋台帳に1行 |
| 迷ったら | `advise <tree> [--node X]` | next / repeat / redesign_test / outside_tree / stop |
| もし〜なら | `whatif <tree> --node X --outcome true` | ツリーを変えずに予測 |
| 漏れの検査 | `coverage <tree>` | OUTの有無・6Mタグ・ORゲート |
| 見せる | `viz <tree> --out reports/tree.html` | 自己完結HTML（判定バナー・NEXT・確率の濃淡） |
| 少量データの特徴 | `cheminfo data.csv --target y` | SMILES記述子＋単変量/permutation |
| 次の実験の設計 | `doe --effect 1000 --sd 800` / `--factorial "A=0.5,1.5;B=7.5,8.5"` | 必要n・全因子表 |
| 実験の記録 | `record ledger.jsonl --hyp X --measure "y=1 u" --verdict supported --lr 30 --file run.csv` | GEMD-lite JSONL＋blob |
| 台帳の確認 | `ledger ledger.jsonl` | 記録の一覧 |
| SQLへ写像 | `store sync --backend sqlite --dsn data/exptree.sqlite ledger.jsonl` | 検索・BI用 |
| レポート保存 | `report save <tree> --backend sqlite --dsn data/exptree.sqlite` | HTMLを `reports` テーブルへ |

## 3つの入口（同じエンジン）

1. **CLI**: `PYTHONPATH=src python -m exptree.cli <cmd>`（Windowsは `scripts\exptree.cmd`）
2. **MCP**: `PYTHONPATH=src python -m exptree.mcp_server`（7ツール: show / prioritize / advise / coverage / viz / record / ledger）
3. **Python API**: `from exptree.tree import Tree; from exptree import priority`

## 他のハーネスから使う（MCP）

MCP サーバーは**どのMCPクライアントからも同じ7ツール**で呼べるみょ。

```bash
# pi (pi-coding-agent)
pi mcp add exptree --cwd <repo> --env "PYTHONPATH=<repo>/src" -- python -m exptree.mcp_server
pi mcp list
pi -p --no-session "MCPのexptreeツールだけで projects/<case>/tree.yaml の次の実験トップ3を教えて"

# Claude Code
claude mcp add exptree -e PYTHONPATH=<repo>/src -- python -m exptree.mcp_server

# Hermes（config.yaml の mcp_servers）— 済み
# 注意: Hermesのstdio環境はPATHを絞るので python は絶対パスで指定する
```

### 実際に試した結果（pi + OpenRouter, glm-5.3-flash）

`pi mcp list` → `exptree: connected, 7 tools`。プロンプト「MCPのexptreeツールだけを使って…」に対し、pi は `exptree_prioritize` と `exptree_coverage` を呼び、正しく返したみょ：

- 次の実験トップ3: PRE（score 10.0）→ H_pH（4.0）→ H_salt（4.44）※表示順は基準による
- root P = 0.813 / 期待コスト 5.91 units
- ツリー外の確率 0.11、6Mの `man` が未カバー

## データの流れ

```
tree.yaml ──(update)──▶ tree.yaml（確率・status）
   │                        │
   │                        └─(record / update --ledger)─▶ ledger.jsonl（GEMD-lite）
   │                                                          │
   └─(report save)─▶ reports テーブル（HTML）        (store sync)─▶ SQL（sqlite/duckdb/…）
```

- **正**はファイル（YAML/JSONL）。SQLは写像（検索・BI・共有）みょ
- ファイル（PDF・装置データ）は `blob://`（ローカル）か `s3://` 等のポインタを台帳に持つみょ

## 最初の一歩（最短）

```bash
cd <repo>
PYTHONPATH=src python -m exptree.cli show projects/surfactant-viscosity/tree.yaml
PYTHONPATH=src python -m exptree.cli prioritize projects/surfactant-viscosity/tree.yaml
PYTHONPATH=src python -m exptree.cli viz projects/surfactant-viscosity/tree.yaml --out projects/surfactant-viscosity/reports/tree.html
# 結果が返ってきたら
PYTHONPATH=src python -m exptree.cli update projects/surfactant-viscosity/tree.yaml --node H_pH --lr 0.05 --save --ledger projects/surfactant-viscosity/ledger.jsonl --note "pH 8.0 で正常"
```
