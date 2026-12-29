# 06. ロードマップ

各フェーズは「動く成果物＋受け入れテスト」で区切る。依存は軽量（Python 3.13+、numpy/scipy、DuckDB CLI）に固定。

## Phase 0 — 土台（本セッション）

- [x] リポジトリ `exp-design`（git init）
- [x] GitHub private repo 作成・初回プッシュ
- [x] 設計書 `docs/00`〜`08`
- [x] 文献カタログ（11分類、Crossref + arXiv、catalog.jsonl）
- [x] 文献 PDF 原本（取得可能な arXiv 分）
- [x] 文献ノート（メタ＋要約、主要文献は日本語キュレーション）
- [x] DuckDB 全文検索 DB + `scripts/search_lit.py`
- [x] 収集パイプライン（`collect_literature.py` / `curate_literature.py` / `fetch_pdfs.py` / `build_litdb.py`）

受け入れ: `python scripts/search_lit.py "Bayesian optimization"` が結果を返す。catalog に 11 カテゴリ・100 件以上。

## Phase 1 — 仮説ツリーと最小順（`tree.py`, `priority.py`）

- [x] データクラス、YAML 入出力、Mermaid 出力（`yamlite.py` の最小YAMLパーサ使用）
- [x] noisy-AND/OR 伝播、オッズ更新、剪定、整合性警告（`settle()` で status を伝播）
- [x] `resolve` DP による厳密な最小順、VOI 補助、停止規則、what-if
- [x] CLI: `show | prioritize | whatif | update | advise`（`python -m exptree.cli`）
- [x] テスト: `tests/test_tree_priority.py` 9件パス
- [x] サンプル案件 `projects/euv-resist/`（公開文献ベースの練習ケース）
- [x] 練習ケース2 `projects/paper-helicopter/`（Box 1991 紙ヘリコプター、16ラン解像度IV、答え隠し→手順→答え合わせ）
- [x] `advise` による保留結果の推薦、プログラムレベルのリーン停止
- [x] cheminfo-lite（`cheminfo.py`）: SMILES記述子＋少量データの特徴量探索（docs/09）
- [x] `viz`（HTML/SVG ツリー可視化）、`coverage`（6Mタグ・OUT漏れ検査）、`outside_tree` 判定（docs/10）
- [x] 練習ケース3 `projects/surfactant-viscosity/`（AES系洗剤の低温粘度、魚骨→ツリー→可視化）

受け入れ: サンプルツリーで `prioritize` が順位と理由を出し、`update` で事後が更新され剪定される。

## Phase 2 — DoE（`doe.py`）

- 因子定義・制約・計画生成（full, fractional, PB, DSD, CCD, BBD, simplex-centroid/lattice, D-optimal）
- 評価（D効率、VIF、エイリアシング、検出力）、CSV/Markdown 出力
- テスト: 既知の計画のラン数・直交性・D効率

受け入れ: 3因子 CCD が 15 ラン（中心3）を生成し、D効率と検出力を返す。

## Phase 3 — ベイズ最適化（`bo.py`）

- GP（Matérn 5/2, ARD, ノイズ, 周辺尤度最適化）
- 獲得関数 EI/UCB/PI、CEI、qEI 近似、ParEGO
- 混合変数、打ち切り尤度、バッチ
- テスト: Branin / Hartmann3 で既知最適解に収束、化学風の混合空間で動作
- ベンチマーク: 反復回数 vs 最良値、既存手法（ランダム、格子）比較

受け入れ: 合成関数で 30 回評価以内に最適値の 5% 以内、CEI が制約違反率を下げる。

## Phase 4 — 台帳とレポート（`ledger.py`, `update.py`）

- 実験 YAML、追記専用 ledger、キャリブレーション（ログスコア、Brier、ECE）
- Markdown/HTML サイクルレポート
- サンプル案件の通し実行（tree → prioritize → doe/bo → 結果 → update → report）

受け入れ: `projects/_sample` で1サイクルが最後まで走り、レポートが出る。

## Phase 5 — MCP サーバ

- stdio MCP、ツール: `tree_*`, `doe_generate`, `bo_suggest/observe`, `lit_search/get`, `method_card`
- Hermes から呼び出し確認

## Phase 6 — Web UI

- ローカル起動、ツリー編集（Mermaid/表）、計画表、結果入力、文献ブラウザ
- 依存を増やさない（素の HTML + 薄い API、または軽量フレームワーク1つ）

## Phase 7 — AI アシスト

- 文献RAG（DuckDB FTS + ローカル LLM Strata）
- ツリーのドラフト生成・MECE チェック・反証条件提案
- 計画提案・結果解釈・次実験提案（提案のみ、採否は人間、ledger 記録）
- Hermes skill 化

## 継続運用

- 文献の新着収集（cron、月次）
- キャリブレーションの定期レビュー
- 手法カードの拡充
