# 08. 設計判断の記録（ADR）

## D-001 リポジトリは `exp-design` ＋ GitHub private
- 理由: 既存の作業領域 `~` 配下に集約する方針。private で文献PDFを含めても外部公開リスクを抑える。
- 影響: 文献PDFは著作権上、public化する場合は除外が必要。

## D-002 文献検索は DuckDB（1ファイル）＋ CLI フォールバック
- 理由: 分析クエリと FTS が1ファイルで完結。`duckdb.exe` が既にローカルにある（`lindera-search`）。
- 影響: Python の duckdb パッケージが無くても `duckdb.exe` 経由で動くようにする。

## D-003 依存は Python 標準ライブラリ＋ numpy / scipy のみ
- 理由: みゅうの軽量依存方針（torch 等は使わない）。
- 影響: GP は自前実装（200点規模なら十分）。GPy/BoTorch は使わない。ベンチマーク比較は任意で別環境。

## D-004 案件データは YAML / JSONL のファイルベース
- 理由: git で差分・履歴・レビューができる。監査ログは追記専用 JSONL。
- 影響: 同時編集は想定しない。共有時に DB 移行可能なスキーマを維持。

## D-005 「最小順」は完全テストの厳密解（resolve_cost DP）を既定
- 理由: 閉形式で説明可能、テストしやすい。VOI は補助とタイブレークに使う。
- 影響: 不完全テスト・連続応答は拡張（4.2.2、4.2.3）で段階的に。

## D-006 AI は提案のみ、決定は人間。提案は監査ログへ
- 理由: 実験の安全性・コスト・責任は人間側。AI の過信を防ぐ。
- 影響: ledger に `proposed_by`, `accepted_by`, `prompt_hash`, `model` を必須化。

## D-007 文献収集は Crossref を主、arXiv を副
- 理由: このネットワークでは Semantic Scholar / OpenAlex / DBLP がレート制限。Crossref は安定（ただし遅いので並列化）、arXiv は id_list が速い。
- 影響: 被引用数は Crossref の `is-referenced-by-count` を使用。arXiv のみの論文は citations=null。

## D-008 PDF は arXiv / オープンアクセスのみ保存
- 理由: 著作権。出版社版は DOI リンクとメタデータのみ。
- 影響: `pdf_path` は null 可。ノートには常に URL を残す。

## D-009 カテゴリは11分類（taxonomy.json）をマスタにし、1論文を複数カテゴリに紐付け
- 理由: 学際領域（例: BO × 化学）が多いため。

## D-010 要約は「curated」と「abstract_only」を区別
- 理由: 全件を人手で読み切ったふりをしない。品質状態を明示する。
- 影響: `summary_status` でフィルタ可能。

## D-011 インターフェースは CLI → Python API → MCP → Web UI の順
- 理由: コア計算の仕様が固まる前に API/UI を晒すと破壊的変更が増える。
