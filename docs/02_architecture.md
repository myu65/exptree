# 02. アーキテクチャ

## 1. 全体像

```
┌─────────────────────────────────────────────────────────────────────┐
│  Interface 層                                                        │
│  CLI (python -m exptree ...)   Python API   MCP server   Web UI      │
└───────────────────────────────┬─────────────────────────────────────┘
                                │
┌───────────────────────────────▼─────────────────────────────────────┐
│  Core 層（純Python + numpy/scipy）                                   │
│  tree.py      仮説ツリー・noisy AND/OR 伝播・剪定                     │
│  priority.py  VOI/エントロピー減少 ÷ コスト・最小順・停止規則          │
│  doe.py       計画生成・D最適・検出力・計画評価                        │
│  bo.py        GP回帰・獲得関数・制約・多目的・バッチ                   │
│  update.py    ベイズ更新・キャリブレーション・感応度                    │
│  ledger.py    実験台帳・再現性メタデータ・レポート生成                  │
│  litsearch.py 文献検索（DuckDB CLI/ドライバ）・引用紐付け              │
└───────────────────────────────┬─────────────────────────────────────┘
                                │
┌───────────────────────────────▼─────────────────────────────────────┐
│  Data 層（ファイルベース）                                            │
│  projects/<project>/tree.yaml      仮説ツリー                         │
│  projects/<project>/experiments/*.yaml  実験・結果                    │
│  projects/<project>/ledger.jsonl   監査ログ                           │
│  knowledge/methods/*.md            手法カード                         │
│  literature/catalog.jsonl          文献カタログ                       │
│  literature/literature.duckdb      全文検索DB                         │
│  literature/pdfs/<cat>/*.pdf       PDF原本                            │
│  literature/notes/<cat>/*.md       文献ノート（メタ+要約）              │
└─────────────────────────────────────────────────────────────────────┘
                                │
┌───────────────────────────────▼─────────────────────────────────────┐
│  AI アシスト層（任意・差し替え可能）                                   │
│  Local LLM (Strata) / Hermes / MCP 経由                              │
│  役割: 提案と説明のみ。採否は人間。提案は ledger に記録                 │
└─────────────────────────────────────────────────────────────────────┘
```

## 2. リポジトリ構成

```
exp-design/
├─ README.md
├─ pyproject.toml
├─ docs/                    設計書（00〜08）
├─ literature/
│  ├─ taxonomy.json         11分類のマスタ
│  ├─ queries.json          探索クエリ・シード文献
│  ├─ raw/                  API生データ・収集ログ
│  ├─ catalog.jsonl         キュレーション済みカタログ
│  ├─ literature.duckdb     全文検索DB
│  ├─ pdfs/<category>/      PDF原本
│  ├─ notes/<category>/     文献ノート（Markdown）
│  └─ summaries/            要約の索引（README等）
├─ knowledge/
│  └─ methods/              手法カード（DoE/BO/因果/リーン）
├─ projects/                案件ごとのデータ（サンプル同梱）
│  └─ _sample/
├─ scripts/                 収集・DB構築・検索スクリプト
├─ src/exptree/             コアライブラリ
│  ├─ tree.py
│  ├─ priority.py
│  ├─ doe.py
│  ├─ bo.py
│  ├─ update.py
│  ├─ ledger.py
│  ├─ litsearch.py
│  └─ cli.py
└─ tests/                   pytest
```

## 3. モジュール設計（Phase 1 以降）

### 3.1 `tree.py`
- `HypothesisTree`, `Node` データクラス
- `propagate_priors()`: 葉の事前確率 → ルート確率（noisy-AND / noisy-OR、leak パラメータ）
- `update(node_id, likelihood_ratio)`: 観測による事後更新（オッズ更新）
- `prune()`: 確定ノードの子孫を剪定
- `validate()`: 循環・孤立・反証条件欠落
- `to_mermaid()`, `from_yaml()`, `to_yaml()`

### 3.2 `priority.py`
- `entropy(p)`, `expected_entropy_after(node, experiment)`（2項近似）
- `voi(node)`: ルートのエントロピー減少の期待値
- `rank_experiments(tree)`: VOI/コスト 降順、AND/OR の反証優先則を加点
- `stop_rule(tree)`: 事後閾値・VOI<コスト
- `what_if(tree, node, outcome)`: 感応度

### 3.3 `doe.py`
- `Factor(name, kind, levels|range, unit, constraints)`
- 生成器: `full_factorial`, `fractional_factorial(res)`, `plackett_burman`, `definitive_screening`, `ccd`, `box_behnken`, `simplex_centroid`, `simplex_lattice`, `d_optimal(candidates, model, n_runs)`
- `evaluate(design, model)`: D効率、VIF、エイリアシング、検出力
- `power(...)`: 効果量→検出力
- 出力: `DesignMatrix` → CSV / Markdown / 台帳

### 3.4 `bo.py`
- `GaussianProcess`: カーネル（RBF, Matern52, カテゴリ混合）、Cholesky、ハイパーパラメータ最適化（周辺尤度、L-BFGS-B）
- `Acquisition`: EI(noisy), UCB, PI, qEI(近似), CEI, NEHVI(簡易), ParEGO
- `ConstrainedBO`: 制約GP、実行可能確率
- `MixedSpace`: 連続/整数/カテゴリ/順序のエンコード
- `suggest(model, n_batch)`, `observe(x, y)`
- `CensoredGP`: 打ち切り（下限/上限）尤度

### 3.5 `update.py`
- `bayes_update(prior, likelihood)`（ベータ・二項、正規・正規）
- `calibration(predictions, outcomes)`: ログスコア、Brier、ECE
- `sensitivity(tree, ...)`: パラメータ感応度

### 3.6 `ledger.py`
- `ExperimentRecord`（YAML）、`append_log()`（JSONL、追記のみ）
- `report(project)`: Markdown/HTML サイクルレポート

### 3.7 `litsearch.py`
- DuckDB 接続（`duckdb` Python パッケージがあれば直接、なければ `duckdb.exe` CLI を subprocess）
- `search(query, category=None, year_min=None, min_citations=None)`
- `get(paper_id)`, `cite(paper_id)`（ノード・計画への紐付け）

## 4. インターフェースの進化

| 段階 | 形 | 呼び出し |
|---|---|---|
| Phase 1-3 | CLI + Python API | `python -m exptree tree prioritize projects/x/tree.yaml` |
| Phase 5 | MCP サーバ（stdio） | Hermes / Claude から `tree_prioritize`, `doe_generate`, `bo_suggest` 等 |
| Phase 6 | Web UI（ローカル） | 127.0.0.1 で起動、静的HTML+薄いAPI、または Streamlit 不使用の素の構成 |
| Phase 7 | AI アシスト | ローカルLLM（Strata, OpenAI互換）で RAG・提案生成 |

### 4.1 MCP ツール草案

| ツール | 入力 | 出力 |
|---|---|---|
| `tree_create` / `tree_add_node` | project, parent_id, claim, logic, prior, cost | node_id |
| `tree_show` | project | Mermaid + サマリ |
| `tree_prioritize` | project | 順位付き実験候補＋理由 |
| `tree_update` | node_id, outcome, likelihood | 更新後の事後・剪定結果 |
| `doe_generate` | factors, model, n_runs, constraints | 計画表＋評価 |
| `bo_suggest` | project, space, constraints, n_batch | 次実験点＋獲得関数値 |
| `bo_observe` | experiment_id, x, y | 更新後モデル要約 |
| `lit_search` | query, filters | 論文リスト（ID・要約・PDFパス） |
| `lit_get` | paper_id | ノート全文 |
| `method_card` | method_name | 手法カード |

## 5. AI アシストの原則

1. **提案と決定の分離**: AI は候補・根拠・不確実性を出す。採用は人間が行い、`ledger.jsonl` に `proposed_by: ai`, `accepted_by: human` を残す。
2. **根拠の紐付け**: AI の主張には文献ID・ツリーノードID・計算結果IDを必ず添える。紐付けのない主張は「仮説」と明示。
3. **ローカル優先**: 文献RAG と提案生成は Strata のローカル LLM で実行可能。重い推論はクラウドに逃がせるが、送信データは明示。
4. **再現性**: 使用モデル・プロンプト・温度・シードを記録。
5. **過信防止**: キャリブレーション（過去の予測精度）を常に併記。

## 6. データフロー（1サイクル）

```mermaid
flowchart LR
  Q[問い・KPI] --> T[仮説ツリー]
  T --> P[優先度付け<br/>VOI/コスト]
  P --> E1[最小順の実験候補]
  E1 --> D[DoE 計画生成]
  E1 --> B[BO 次点提案]
  D --> X[実験実施]
  B --> X
  X --> R[結果・コスト・逸脱]
  R --> U[ベイズ更新]
  U --> T
  U --> L[台帳・レポート]
  LIT[文献DB] --> T
  LIT --> D
  LIT --> B
```

## 7. 技術選定の理由

| 選択 | 理由 |
|---|---|
| ファイルベース（YAML/JSONL） | バージョン管理・差分・監査が容易。DB 移行も可能 |
| DuckDB | 分析クエリと FTS が1ファイルで完結。CLI があるので Python 依存なしでも動く |
| numpy/scipy のみ | みゅうの軽量依存方針。GP は 200 点規模なら自前で十分 |
| MCP を Phase 5 に置く | コア計算が固まる前に API を晒すと破壊的変更が増える |
| Web UI を Phase 6 に置く | まず CLI でループを回し、UI は操作を置き換えるだけにする |
