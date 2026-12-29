# 03. データモデル

すべての案件データは `projects/<project>/` 配下の YAML / JSONL に置く。DB（DuckDB）は文献検索用。

## 1. エンティティ関係

```mermaid
erDiagram
  PROJECT ||--o{ HYPOTHESIS : has
  PROJECT ||--o{ EXPERIMENT : has
  HYPOTHESIS ||--o{ HYPOTHESIS : "parent of"
  HYPOTHESIS ||--o{ EVIDENCE : "supported/refuted by"
  EXPERIMENT ||--o{ OBSERVATION : yields
  EXPERIMENT }o--o{ HYPOTHESIS : tests
  EVIDENCE }o--|| EXPERIMENT : comes_from
  EVIDENCE }o--o| PAPER : cites
  EXPERIMENT ||--|| DESIGN_SPEC : planned_as
```

## 2. 仮説ノード（`tree.yaml`）

```yaml
project: sample-reaction-yield
version: 1
goal:
  id: G0
  claim: "反応収率 85% 以上を 3 か月以内に達成できる"
  kpi: {name: yield, unit: "%", target: 85, direction: ">="}
nodes:
  - id: H1
    parent: G0
    logic: OR            # このノードの子の結合: AND | OR
    kind: claim          # claim | assumption | question | experiment
    claim: "触媒の種類を変えれば収率が上がる"
    rationale: "社内の別品目で Pt 触媒が有効だった"
    falsification: "触媒3種のスクリーニングで収率差が 3pt 未満"
    prior: 0.35          # 0-1
    prior_basis: "専門家見積り (2026-12-20)"
    cost: {money_jpy: 0, days: 0, runs: 0}
    status: open         # open | testing | supported | refuted | inconclusive | pruned
    evidence: []
    literature: [lit:10.1126/science.abl8285]
    tags: [catalyst]
  - id: H1a
    parent: H1
    logic: AND
    kind: claim
    claim: "Pt 触媒は現行 Ni 触媒より転化率が高い"
    falsification: "同一条件で転化率差 < 2pt"
    prior: 0.5
    cost: {money_jpy: 150000, days: 10, runs: 6}
    experiment_ids: [E-001]
  - id: H1b
    parent: H1
    logic: AND
    kind: assumption
    claim: "Pt 触媒はこの温度域で失活しない"
    falsification: "4 時間リサイクル後に活性 20% 低下"
    prior: 0.6
    cost: {money_jpy: 80000, days: 7, runs: 3}
```

### 2.1 確率伝播の規約

- 葉ノード: 事前確率 `prior` をそのまま使う。
- AND ノード（子がすべて真なら親が真）:
  `P(parent) = Π P(child_i) + leak * (1 - Π P(child_i))`（leak 既定 0.0）
- OR ノード（子のどれかが真なら親が真）:
  `P(parent) = 1 - Π (1 - P(child_i)) * (1 - leak)`（leak 既定 0.0）
- 葉の事後更新はオッズ更新: `post_odds = prior_odds * LR`。
  LR は実験の尤度（感度・特異度、または連続測定の正規尤度）から計算。

## 3. 実験（`experiments/E-001.yaml`）

```yaml
id: E-001
project: sample-reaction-yield
hypothesis_ids: [H1a]
status: done            # planned | running | done | failed | cancelled
design:
  type: dsd             # full_factorial | fractional_factorial | plackett_burman | dsd | ccd | bbd | mixture | d_optimal | custom
  model: quadratic      # linear | interaction | quadratic | mixture
  factors:
    - {name: catalyst, kind: categorical, levels: [Ni, Pt, Pd]}
    - {name: temp_C, kind: continuous, range: [60, 120], unit: "C"}
    - {name: time_h, kind: continuous, range: [1, 6], unit: "h"}
    - {name: cat_loading_pct, kind: continuous, range: [0.5, 2.0], unit: "%"}
  responses:
    - {name: yield, unit: "%", target: 85, direction: ">=", noise_sd: 1.2}
    - {name: purity, unit: "%", direction: ">="}
  n_runs: 13
  replicates: 2
  blocks: 1
  seed: 20261229
  constraints:
    - "temp_C <= 100 if catalyst == Ni"
    - "time_h >= 1.5"
  runs:
    - {run: 1, catalyst: Pt, temp_C: 90, time_h: 3, cat_loading_pct: 1.0}
    # ...
cost: {money_jpy: 150000, days: 10}
execution:
  started: 2026-12-29
  finished: 2027-01-10
  operator: myuu
  equipment: [autoclave-A, HPLC-2]
  lot: {catalyst: 2026-11-L2, solvent: 2026-12-S1}
  deviations: "run 4 で温度が 3C 上振れ"
results:
  - {run: 1, yield: 78.2, purity: 99.1}
  # ...
raw_data: "projects/sample-reaction-yield/data/E-001.csv"
conclusion: "Pt は Ni より転化率高 (p<0.01)、但し H1b は未検証"
decision: {outcome: supported, evidence_id: EV-003, decided_by: human, date: 2027-01-11}
```

## 4. エビデンス・監査ログ（`ledger.jsonl`、追記専用）

```json
{"ts":"2027-01-11T10:00:00+09:00","type":"evidence","id":"EV-003","experiment_id":"E-001","hypothesis_id":"H1a","lr":8.0,"prior":0.5,"posterior":0.889,"note":"転化率差 12pt"}
{"ts":"2027-01-11T10:05:00+09:00","type":"ai_proposal","id":"AP-001","model":"local/qwen4","prompt_hash":"...","proposal":"次は H1b を 3 ランで検証","accepted":true,"accepted_by":"human"}
{"ts":"2027-01-11T10:06:00+09:00","type":"decision","id":"D-001","hypothesis_id":"H1a","decision":"supported","reason":"EV-003"}
```

## 5. 文献カタログ（`literature/catalog.jsonl`）

```json
{
  "paper_id": "P0001",
  "title": "Bayesian reaction optimization as a tool for chemical synthesis",
  "authors": ["Shields, B. J.", "..."],
  "year": 2021,
  "venue": "Nature",
  "type": "journal-article",
  "doi": "10.1038/s41586-021-03213-y",
  "arxiv_id": null,
  "url": "https://doi.org/...",
  "citations": 420,
  "abstract": "...",
  "categories": ["03_bo_advanced", "08_chemistry_materials_application"],
  "tags": ["reaction-optimization", "BO", "HTE"],
  "summary_ja": "…（要点・方法・本システムへの示唆・限界）",
  "summary_status": "curated",   // curated | abstract_only
  "pdf_path": "literature/pdfs/08_chemistry_materials_application/....pdf",
  "note_path": "literature/notes/08_chemistry_materials_application/P0001.md",
  "score": 12.3,
  "seed": "Bayesian reaction optimization as a tool for chemical synthesis Shields"
}
```

## 6. DuckDB スキーマ（文献）

```sql
CREATE TABLE papers (
  paper_id VARCHAR PRIMARY KEY,
  title VARCHAR,
  authors VARCHAR,
  year INTEGER,
  venue VARCHAR,
  type VARCHAR,
  doi VARCHAR,
  arxiv_id VARCHAR,
  url VARCHAR,
  citations INTEGER,
  abstract VARCHAR,
  summary_ja VARCHAR,
  summary_status VARCHAR,
  tags VARCHAR,
  pdf_path VARCHAR,
  note_path VARCHAR,
  score DOUBLE,
  added_at TIMESTAMP
);
CREATE TABLE paper_categories (
  paper_id VARCHAR,
  category VARCHAR,
  PRIMARY KEY (paper_id, category)
);
CREATE TABLE categories (
  category VARCHAR PRIMARY KEY,
  name VARCHAR,
  name_ja VARCHAR,
  scope VARCHAR,
  n_papers INTEGER
);
```

全文検索は DuckDB FTS（`PRAGMA create_fts_index('papers', 'paper_id', 'title', 'abstract', 'summary_ja', stemmer='english')`）。
日本語クエリは Lindera トークン化（`lindera-search` の資産を流用可能）を将来追加。

## 7. 案件ディレクトリ規約

```
projects/<project>/
├─ project.yaml        # 名前、目的、KPI、期間、担当
├─ tree.yaml           # 仮説ツリー
├─ experiments/*.yaml  # 1実験1ファイル
├─ data/               # 生データ（CSV等）
├─ models/             # 保存したGP等（npz/json）
├─ ledger.jsonl        # 監査ログ（追記のみ）
└─ reports/            # サイクルレポート
```
