# exp-design — 実験計画補助システム（ExpTree）

> **目的**: 曖昧な人間の要件から、問題解決・開発を最速で進めるための実験計画補助システム（要件→検証可能な仮説ツリー→安く反証できる順に実験→結果で更新）みょ。
>
> **English**: ExpTree is a local, stdlib-only experiment-planning assistant for chemistry / materials / process labs:
> hypothesis logic trees (AND/OR) → minimal-order experiment ranking (exact DP) → DoE/BO helpers →
> GEMD-lite experiment ledger → coverage check ("is the answer even in this tree?") → HTML/SVG visualisation.
> Files (YAML/JSONL) are the source of truth; SQL backends (SQLite, DuckDB tested; Postgres, Snowflake, Databricks adapters provided, unverified)
> are a projection. Interface: CLI, Python API, MCP server. No torch, no RDKit, no PyYAML required.
> Docs are in Japanese (docs/00-12). License: MIT.

化学・材料・プロセス実験のための「仮説ロジックツリー → 最小順の実験 → DoE → ベイズ最適化 → リーン検証」を1つの台帳で回すローカルツール。

- 設計書: [`docs/00_vision.md`](docs/00_vision.md) から
- 要件: [`docs/01_requirements.md`](docs/01_requirements.md)
- アーキテクチャ: [`docs/02_architecture.md`](docs/02_architecture.md)
- データモデル: [`docs/03_data_model.md`](docs/03_data_model.md)
- 方法論（最小順・DoE・BO）: [`docs/04_methodology.md`](docs/04_methodology.md)
- 文献分類: [`docs/05_literature_taxonomy.md`](docs/05_literature_taxonomy.md)
- ロードマップ: [`docs/06_roadmap.md`](docs/06_roadmap.md)
- 未決事項: [`docs/07_open_questions.md`](docs/07_open_questions.md)
- 設計判断: [`docs/08_decisions.md`](docs/08_decisions.md)
- 少量データの特徴量探索（cheminfo-lite）: [`docs/09_cheminfo.md`](docs/09_cheminfo.md)
- 仮説の出し方と可視化: [`docs/10_hypothesis_generation.md`](docs/10_hypothesis_generation.md)
- ストレージと権限: [`docs/11_storage_and_permissions.md`](docs/11_storage_and_permissions.md)
- 公開リリース手順: [`docs/12_public_release.md`](docs/12_public_release.md)
- ファイルの置き場所（S3 / Snowflakeステージ / BLOB）: [`docs/13_files_and_blobs.md`](docs/13_files_and_blobs.md)
- 概念レベルの使い方（1サイクル）: [`docs/14_usage_concept.md`](docs/14_usage_concept.md)
- まじのベイズ（正確な推論）: [`docs/15_bayesian_inference.md`](docs/15_bayesian_inference.md)
- ベイズ最適化: [`docs/16_bayesian_optimization.md`](docs/16_bayesian_optimization.md)
- 任意モデル＋説明可能性: [`docs/17_ml_explainability.md`](docs/17_ml_explainability.md)
- 説明変数を見つける（特徴選択）: [`docs/18_feature_selection.md`](docs/18_feature_selection.md)
- LLMが中間変数を作る: [`docs/19_llm_features.md`](docs/19_llm_features.md)
- データ解析→ツリーの補助: [`docs/20_data_to_tree.md`](docs/20_data_to_tree.md)
- ハーネスがツリーを直す＋フィッシュボーン: [`docs/21_agent_edits_and_fishbone.md`](docs/21_agent_edits_and_fishbone.md)
- サイクルレポート（目的→結論）: [`docs/22_cycle_report.md`](docs/22_cycle_report.md)
- 仮説の置き方（lint）: [`docs/23_hypothesis_lint.md`](docs/23_hypothesis_lint.md)
- 仮説更新の差分（snapshot/diff）: [`docs/24_diff_history.md`](docs/24_diff_history.md)
- 手法の対応表（FTA/QFD/FMEA/魚骨）: [`docs/25_methods_mapping.md`](docs/25_methods_mapping.md)
- 実装の文献検証: [`docs/26_literature_verification.md`](docs/26_literature_verification.md)

## 現状（Phase 0–1 ＋ 追加機能）

- [x] 設計書一式
- [x] 文献カタログ（12分類、186件、OpenAlex + Crossref + 手動、日本語キュレーション要約31件）
- [x] PDF原本（arXiv 20件）
- [x] DuckDB 全文検索（BM25）
- [x] Phase 1（部分）: 仮説ツリー＋最小順エンジン（`tree.py`, `priority.py`, `cli.py`, `yamlite.py`）
- [x] 練習ケース: `projects/euv-resist/`（EUVレジストの RLS トレードオフ）
- [x] 練習ケース2: `projects/paper-helicopter/`（Box 1991 紙ヘリコプター、16ラン部分実施要因・答え隠し）
- [x] 練習ケース3: `projects/surfactant-viscosity/`（AES系洗剤の低温粘度上昇、魚骨→ツリー→可視化→ツリー外検出）
- [x] 可視化 `viz`（HTML/SVG）とカバレッジ検査 `coverage`、`outside_tree` 判定
- [x] cheminfo-lite: SMILES記述子＋少量データの特徴量探索（`cheminfo.py`, docs/09）
- [x] Phase 2（部分）: DoE-lite（`doe.py`: 必要n・全因子表）
- [x] BO（`bo.py`: GP Matérn5/2 + EI/UCB/PI、LHS）／BN 正確推論（`bn.py`: sum-product）
- [x] 特徴量選択（`select.py`: MI/LASSO/stability/best subset）／ML+説明可能性（`ml.py`: permutation/Shapley/PDP）
- [x] 台帳（`ledger.py`: GEMD-lite）／SQLストア（`store.py`）／blob（`blob.py`）／レポートDB（`report`）
- [x] 魚骨（`fishbone.py`）／ハーネス編集（`edit.py`）／サイクルレポート（`cycle.py`）／差分履歴（`history.py`）／lint（`lint.py`）

## クイックスタート

```bash
# 文献検索
python scripts/search_lit.py "Bayesian optimization reaction"

# カテゴリ一覧
python scripts/search_lit.py --categories

# 仮説ツリー（Phase 1）— Windows は scripts\exptree.cmd でも可
PYTHONPATH=src python -m exptree.cli show projects/euv-resist/tree.yaml
PYTHONPATH=src python -m exptree.cli prioritize projects/euv-resist/tree.yaml
PYTHONPATH=src python -m exptree.cli whatif projects/euv-resist/tree.yaml --node S1 --outcome true
PYTHONPATH=src python -m exptree.cli update projects/euv-resist/tree.yaml --node S1 --lr 6 --save
PYTHONPATH=src python -m exptree.cli coverage projects/surfactant-viscosity/tree.yaml
PYTHONPATH=src python -m exptree.cli viz projects/surfactant-viscosity/tree.yaml --out projects/surfactant-viscosity/reports/tree.html

# カタログ再構築（収集 → シード修復 → キュレーション → PDF → DB）
python scripts/collect_literature.py
python scripts/repair_seeds.py
python scripts/curate_literature.py
python scripts/fetch_pdfs.py
python scripts/build_litdb.py
```

## 依存

- Python 3.13+（標準ライブラリのみで文献パイプラインが動く）
- コア実装（Phase 1〜）: numpy, scipy
- DuckDB: `literature/duckdb.exe`（`lindera-search` からコピー）または Python の `duckdb` パッケージ

## ディレクトリ

```
docs/         設計書
literature/   文献（taxonomy, queries, raw, catalog, pdfs, notes, duckdb）
knowledge/    手法カード（Phase 1〜）
projects/     案件データ（Phase 1〜）
scripts/      収集・DB・検索
src/exptree/  コアライブラリ（tree.py, priority.py, cli.py, yamlite.py）
tests/        pytest
```

## ライセンス

MIT（[`LICENSE`](LICENSE)）。文献PDFは再配布せず、`literature/pdfs/` と `literature/raw/` は git 管理外です。
公開用のサニタイズ済みコピーは `python scripts/export_public.py <dest>` で作れます（履歴を含まない新規ツリー）。

```bash
# レポートをDBに保存（reportsテーブル）
PYTHONPATH=src python -m exptree.cli report save projects/<case>/tree.yaml --backend sqlite --dsn data/exptree.sqlite
PYTHONPATH=src python -m exptree.cli report list --backend sqlite --dsn data/exptree.sqlite
PYTHONPATH=src python -m exptree.cli report show R-001 --backend sqlite --dsn data/exptree.sqlite --out reports/r1.html

# ファイル（blob）
PYTHONPATH=src python -m exptree.cli blob put data/raw/run1.csv

# DoE-lite（必要n・全因子計画）
PYTHONPATH=src python -m exptree.cli doe --effect 1000 --sd 800
PYTHONPATH=src python -m exptree.cli doe --factorial "NaCl=0.5,1.5; pH=7.5,8.5"

# update と同時に台帳へ1行
PYTHONPATH=src python -m exptree.cli update projects/<case>/tree.yaml --node H_pH --lr 0.05 --save \
    --ledger projects/<case>/ledger.jsonl --note "pH 8.0 で正常"
```
