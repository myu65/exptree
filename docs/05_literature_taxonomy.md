# 05. 文献分類と格納規約

## 1. 分類（11カテゴリ）

| ID | 日本語名 | スコープ | 代表的な問い |
|---|---|---|---|
| `01_doe_classical` | 実験計画法の基礎・古典 | 要因計画、部分実施要因、PB、DSD、CCD/BBD、混合物、最適計画、検出力 | 「何因子・何水準・何ランで回すか」 |
| `02_bayesian_optimization` | ベイズ最適化の基礎 | GP、EI/UCB/ES/KG、チュートリアル、高次元・多忠実度 | 「少ない実験で最適点へどう進むか」 |
| `03_bo_advanced` | ベイズ最適化の拡張 | 制約、多目的、バッチ、カテゴリ/混合、打ち切り、頑健 | 「実務の癖（制約・失敗・並列）をどう扱うか」 |
| `04_bayesian_experimental_design` | ベイズ実験計画・能動学習 | OED、情報量、VOI、逐次/適応設計、変分BED | 「どの実験が一番『知りたいこと』に効くか」 |
| `05_causal_inference` | 因果推論・因果グラフ | 潜在結果、DAG、do計算、因果探索、外部妥当性 | 「相関と因果をどう分けるか」 |
| `06_hypothesis_logic_tree` | 仮説思考・ロジックツリー | イシューツリー、MECE、Strong Inference、反証、アブダクション | 「問いをどう分解し、何から潰すか」 |
| `07_lean_experimentation` | リーン検証・継続的改善 | Lean Startup、MVP、BML、PDCA/A3/DMAIC、TPS | 「最小の実験で学びを最大化するには」 |
| `08_chemistry_materials_application` | 化学・材料・プロセス応用 | 反応最適化、自己駆動ラボ、自律実験、HTE、材料インフォ | 「化学の現場でどう使われているか」 |
| `09_ai_llm_agents` | LLMエージェント・AIサイエンティスト | 仮説生成、実験計画、自律実験、RAG、AI Scientist | 「AIにどこまで任せ、どう監査するか」 |
| `10_tools_software` | ツール・ライブラリ・ベンチマーク | BoTorch、Ax、Optuna、Olympus、Phoenics、Gryffin、EDBO、BayBE | 「実装と比較の参考はどれか」 |
| `11_japanese_literature` | 日本語文献 | 教科書、総説、規格、品質工学 | 「日本語で引ける根拠はあるか」 |

1論文は複数カテゴリに紐付く（例: BO × 化学 → `03` と `08`）。`primary_category` は分類順で最初のもの。

## 2. 収集パイプライン

```
literature/queries.json  ──▶  scripts/collect_literature.py  ──▶  literature/raw/<cat>.json
                                  │  OpenAlex search（発見）
                                  │  OpenAlex + Crossref（シード文献のタイトル解決）
                                  ▼
literature/candidates.jsonl  ──▶  scripts/curate_literature.py  ──▶  literature/catalog.jsonl
                                  │  重複排除（DOI / arXiv / タイトル）
                                  │  スコア = log(1+被引用) + シード加点 + 順位加点
                                  │  カテゴリごとに上位16件＋全シードを採用
                                  │  タグ付け（キーワード規則）
                                  │  curated_summaries.json の日本語要約を紐付け
                                  ▼
scripts/fetch_pdfs.py        ──▶  literature/pdfs/<cat>/<paper_id>_<arxiv_id>.pdf
scripts/build_litdb.py       ──▶  literature/notes/<cat>/<paper_id>.md
                                  literature/literature.duckdb（FTS: BM25）
```

補助スクリプト:
- `scripts/repair_seeds.py` — シードの誤マッチを外し、未解決シードを Crossref で再解決
- `literature/manual_classics.json` — API で解決できない古典書籍・日本語教科書の手動登録（`manual: true`、書誌は検索結果ベースで未検証）

### データソースの使い分け（実測に基づく）
| API | 実測 | 採用 |
|---|---|---|
| OpenAlex | 0.7 s/req、被引用数・abstract・arXivリンクあり | 主 |
| Crossref | 3–6 s/req、書籍に強い、abstractは欠落が多い | シードのフォールバック |
| arXiv API (search) | 13–30 s、429多発 | 使わない（id_list のみ将来利用） |
| Semantic Scholar | 常時 429 | 使わない |
| DBLP | HTTP 202（拒否） | 使わない |

被引用数は収集時点のスナップショット（OpenAlex / Crossref）。`null` は不明。

## 3. 格納規約

```
literature/
├─ taxonomy.json            11分類マスタ（id, name, name_ja, scope）
├─ queries.json             カテゴリ別クエリ＋シード文献
├─ curated_summaries.json   日本語要約（タイトル部分一致ルール）
├─ raw/<cat>.json           API生データ（再キュレーション用）
├─ raw/_collection_log.json 収集ログ（欠けたシード・エラー）
├─ candidates.jsonl         全候補（重複排除済み）
├─ catalog.jsonl / .json    採用カタログ（1行1論文）
├─ catalog_stats.json       件数サマリ
├─ pdf_manifest.json        PDF取得結果
├─ pdfs/<cat>/*.pdf         PDF原本（arXiv / OAのみ）
├─ notes/<cat>/<id>.md      文献ノート（メタ＋要約＋abstract）
├─ literature.duckdb        検索DB
└─ litdb_meta.json          DBビルド情報（FTS有無など）
```

### カタログのフィールド
`paper_id, title, authors, year, venue, type, doi, arxiv_id, url, citations, abstract, categories, primary_category, tags, summary_ja, summary_status, pdf_path, note_path, score, seed, source`

- `summary_status`: `curated`（日本語要約あり） / `abstract_only`（abstractのみ）
- `pdf_path`: 取得できたものだけ。出版社版は保存しない（DOIリンクのみ）

## 4. 検索

```bash
python scripts/search_lit.py "Bayesian optimization reaction"
python scripts/search_lit.py "constrained" --category 03_bo_advanced --limit 5
python scripts/search_lit.py "mixture" --year-min 2000 --min-citations 50
python scripts/search_lit.py --categories
python scripts/search_lit.py --show P0001
```

- DuckDB FTS（BM25、英語ステマー）で title / abstract / summary_ja を検索
- FTS が使えない環境では LIKE 検索に自動フォールバック
- 日本語クエリは将来 Lindera トークン化（`lindera-search`）を追加

## 5. 統計（キュレーション後）

<!-- STATS:START -->
- 論文数: **165**（うち手動登録 18 件）
- 日本語キュレーション要約あり: **23** 件
- abstract あり: **85** 件
- arXiv ID あり: **20** 件 / PDF 取得済み: **20** 件

| カテゴリ | 件数 |
|---|---:|
| `01_doe_classical` 実験計画法の基礎・古典 | 22 |
| `02_bayesian_optimization` ベイズ最適化の基礎 | 21 |
| `03_bo_advanced` ベイズ最適化の拡張 | 19 |
| `04_bayesian_experimental_design` ベイズ実験計画・能動学習 | 16 |
| `05_causal_inference` 因果推論・因果グラフ | 19 |
| `06_hypothesis_logic_tree` 仮説思考・ロジックツリー・強い推論 | 17 |
| `07_lean_experimentation` リーン検証・継続的改善 | 17 |
| `08_chemistry_materials_application` 化学・材料・プロセス応用 | 16 |
| `09_ai_llm_agents` LLMエージェント・AIサイエンティスト | 16 |
| `10_tools_software` ツール・ライブラリ・ベンチマーク | 16 |
| `11_japanese_literature` 日本語文献（教科書・総説・規格） | 14 |

収集ログ: `literature/raw/_collection_log.json`、シード修復ログ: `literature/raw/_seed_repair.json`
<!-- STATS:END -->

## 6. 既知の限界

- 被引用数は収集時点のスナップショット。更新は `collect_literature.py` 再実行
- OpenAlex は古典書籍（Kuhn, Toulmin, Minto など）の解決が弱い → Crossref フォールバックでも取れないものは `seeds_missing` に記録し、手法カード側で手動参照
- abstract は OpenAlex の inverted index 復元。欠落する論文もある
- PDF は arXiv のみ。出版社版は未保存
- 要約は主要文献のみ日本語キュレーション（`summary_status=curated`）。残りは abstract 原文
- 手動登録（`manual: true`）は書誌を検索結果ベースで入れており、出版年が `null` のものがある
- 被引用数は収集時点。OpenAlex の無料枠が尽きた場合（429）は Crossref にフォールバックする
