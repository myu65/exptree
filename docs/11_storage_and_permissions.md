# 11. ストレージと権限（SQLite / DuckDB / Postgres / Snowflake / Databricks）

## 1. 原則: 「正」はファイル、SQLは写像

| 層 | 中身 | 置き場所 | git |
|---|---|---|---|
| 正（source of truth） | `tree.yaml`, `project.yaml`, `experiments/*.yaml`, `ledger.jsonl`, `knowledge/` | `projects/<case>/` | ○（公開可） |
| 文献メタデータ | `literature/catalog.jsonl`（abstract含む） | `literature/` | ○（要確認） |
| 派生・ローカル | PDF原本、API生データ、`*.duckdb`, `*.sqlite` | `literature/pdfs/`, `literature/raw/`, `data/` | × |
| SQLストア | 上記の写像（検索・ダッシュボード・共有用） | SQLite/DuckDB/Postgres/Snowflake/Databricks | × |

理由: 実験の記録は差分・レビュー・監査が効くテキストが正。SQLは集計と共有のため。

## 2. バックエンド

`src/exptree/store.py`、CLI は `exptree store init|sync|list|query`。

| backend | DSN例 | ドライバ | 状態 |
|---|---|---|---|
| sqlite | `data/exptree.sqlite` | stdlib `sqlite3` | ✅ テスト済み |
| duckdb | `data/exptree.duckdb` | `duckdb`（無ければ `DUCKDB_EXE` のCLI） | ✅ テスト済み（CLI経由） |
| postgres | `postgresql://user:pass@host:5432/db` | `psycopg` または `psycopg2` | 実装のみ（未検証） |
| snowflake | `snowflake://user:pass@account/db/schema` | `snowflake-connector-python` | 実装のみ（未検証） |
| databricks | `databricks://token:...@host:443/http_path` | `databricks-sql-connector` | 実装のみ（未検証） |

```bash
PYTHONPATH=src python -m exptree.cli store init  --backend sqlite --dsn data/exptree.sqlite
PYTHONPATH=src python -m exptree.cli store sync  --backend sqlite --dsn data/exptree.sqlite \
    projects/<case>/ledger.jsonl literature/catalog.jsonl
PYTHONPATH=src python -m exptree.cli store list  --backend sqlite --dsn data/exptree.sqlite
PYTHONPATH=src python -m exptree.cli store query --backend sqlite --dsn data/exptree.sqlite \
    "SELECT id, project, json_extract(outcome,'$.verdict') AS verdict FROM experiments"
```

## 3. スキーマ（2テーブル、JSON列はTEXT）

- `experiments (id PK, project, ts, hypothesis_ids, process, measurements, cost, provenance, links, outcome, note)`
- `literature (paper_id PK, title, authors, year, venue, doi, arxiv_id, url, citations, abstract, summary_ja, summary_status, tags, categories, pdf_path, note_path)`
- `reports (id PK, project, ts, title, tree_path, html, meta)` — 可視化レポートのHTML本文をDBに保持（`exptree report save/list/show`）

DDLは `exptree.store.ddl(backend)` が方言別に返す（`TEXT/VARCHAR/STRING`、`INTEGER/BIGINT/NUMBER`、`REAL/DOUBLE/FLOAT`）。
JSON列は移植性のため TEXT に JSON を入れる（Postgresなら `JSONB` にして `->>` を使うのが楽）。

## 4. 権限モデル（むずいところ）

### 4.1 ロール

| ロール | できること |
|---|---|
| viewer | 読み取り（自プロジェクトのみ） |
| editor | 実験・台帳・ツリーの追記・更新 |
| admin | スキーマ変更、権限付与、削除 |

### 4.2 バックエンド別の実装

- **SQLite / DuckDB**: ファイル権限のみ（単一ユーザー前提）。共有はしない。
- **Postgres**: ロール + 行レベルセキュリティ。
  ```sql
  CREATE ROLE exp_viewer; CREATE ROLE exp_editor;
  GRANT SELECT ON experiments, literature TO exp_viewer;
  GRANT SELECT, INSERT, UPDATE ON experiments TO exp_editor;
  ALTER TABLE experiments ENABLE ROW LEVEL SECURITY;
  CREATE POLICY p_project ON experiments USING (project = current_setting('app.project'));
  ```
- **Snowflake**: database/schema の USAGE + テーブル権限、行アクセスポリシー（`project` 列）でテナント分離。
  ```sql
  GRANT USAGE ON DATABASE exp TO ROLE exp_viewer;
  GRANT SELECT ON ALL TABLES IN SCHEMA exp.public TO ROLE exp_viewer;
  CREATE ROW ACCESS POLICY rap_project AS (project VARCHAR) RETURNS BOOLEAN ->
      project = CURRENT_ROLE_PROJECT();  -- 実装は要件に合わせて
  ALTER TABLE experiments ADD ROW ACCESS POLICY rap_project ON (project);
  ```
- **Databricks**: Unity Catalog の GRANT + 行フィルタ（`ROW FILTER ... ON (project)`）。
  ```sql
  GRANT SELECT ON TABLE main.exp.experiments TO `data-viewers`;
  ALTER TABLE main.exp.experiments SET ROW FILTER exp.project_filter ON (project);
  ```

### 4.3 秘密情報

- 接続情報は環境変数（`EXP_DSN` など）か `.env`。**リポジトリに書かない**。
- 台帳・ツリーに顧客名や個人名を入れない（`operator` はハンドル名）。
- 文献PDFは再配布しない（メタデータ＋DOIリンクのみ）。

## 5. 何をためて、どう見るか（運用）

- 日々: 実験したら `exptree record` → `ledger.jsonl`（git差分でレビュー）
- 週次: `exptree store sync` でSQLへ写像 → ダッシュボード/BI（Looker, Superset, Snowsight, Databricks SQL）
- 共有: プロジェクト単位で権限を分ける（viewerは自プロジェクトのみ）
- 監査: `ledger.jsonl` は追記専用、`git log` がそのまま監査ログ

## 6. 未実装・注意

- Postgres/Snowflake/Databricks は**実装のみで未検証**（ドライバ未インストール環境のため）。DSNと権限は環境依存。
- `store sync` は JSONL の `experiments` と `literature` のみ（ツリー・evidenceは未対応）。
- パラメータ化クエリは SQLite / Postgres系のみ。DuckDB CLI は値をインライン化する。
