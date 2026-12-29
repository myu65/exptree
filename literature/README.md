# literature — 文献DB

11分類の文献カタログ＋PDF原本＋ノート＋DuckDB検索。

- 分類と規約: [`../docs/05_literature_taxonomy.md`](../docs/05_literature_taxonomy.md)
- 検索: `python scripts/search_lit.py "query"`
- 再構築: `scripts/run_pipeline.cmd` または個別に
  ```
  python scripts/collect_literature.py
  python scripts/curate_literature.py
  python scripts/fetch_pdfs.py
  python scripts/build_litdb.py
  ```

## ファイル
| パス | 内容 |
|---|---|
| `taxonomy.json` | 分類マスタ |
| `queries.json` | 探索クエリ・シード文献 |
| `curated_summaries.json` | 日本語要約（タイトル部分一致） |
| `raw/` | API生データ・収集ログ |
| `candidates.jsonl` | 全候補 |
| `catalog.jsonl` | 採用カタログ |
| `catalog_stats.json` | 件数サマリ |
| `pdfs/<cat>/` | PDF原本（arXiv/OA） |
| `notes/<cat>/` | 文献ノート（Markdown） |
| `literature.duckdb` | 検索DB（FTS: BM25） |
| `pdf_manifest.json` | PDF取得結果 |
| `litdb_meta.json` | DBビルド情報 |
