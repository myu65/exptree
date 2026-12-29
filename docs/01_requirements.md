# 01. 要件定義

## 1. 前提（確認済み）

| 項目 | 決定 |
|---|---|
| ドメイン | 化学・材料・プロセス実験（wet lab、化学メーカーでの実務） |
| リポジトリ | `exp-design` ＋ GitHub private repo |
| MVP順序 | 設計書＋文献DB（Markdown/PDF＋DuckDB検索）を先に |
| 実装 | Python（numpy/scipy 程度の軽量依存、torch 等は使わない） |
| 文献 | 英語論文中心（Crossref/arXiv/DOI）＋日本語の教科書・総説も一部。PDF原本＋メタデータ＋要約を分類格納 |
| 利用形態 | 個人利用が起点。将来チーム共有・MCP/UI化 |

## 2. 機能要件

### 2.1 仮説ロジックツリー（FR-T）

| ID | 要件 | 優先 |
|---|---|---|
| FR-T01 | 問い（goal）と仮説ノードを木構造で作成・編集できる（claim / assumption / question / experiment の種別） | Must |
| FR-T02 | 各ノードに 主張・根拠・反証条件・事前確率・コスト（金額/日数/ラン数）・担当・状態 を持てる | Must |
| FR-T03 | 親子の論理（AND / OR）を明示し、子から親への確率伝播（noisy-AND / noisy-OR）を計算できる | Must |
| FR-T04 | 木の妥当性チェック: 循環、孤立ノード、MECE の粗さ（重複・漏れのフラグ）、反証条件の欠落 | Should |
| FR-T05 | ツリーを Mermaid / Graphviz / Markdown で書き出せる | Must |
| FR-T06 | 因果グラフ（DAG）をノードに添付し、交絡・媒介のメモを持てる | Could |
| FR-T07 | ツリーのバージョン管理（変更履歴、差分） | Should |

### 2.2 最小順の優先度付け（FR-P）

| ID | 要件 | 優先 |
|---|---|---|
| FR-P01 | 各葉ノードの実験候補に「情報価値（ルート結論のエントロピー減少の期待値）÷ コスト」を計算 | Must |
| FR-P02 | 推奨実験順（最小順）を上位から出力し、理由（どの枝を剪定できるか）を添える | Must |
| FR-P03 | AND ノードは「安い反証」を、OR ノードは「安い確認」を先に評価する反証優先則を実装 | Must |
| FR-P04 | 停止規則: 事後確率が閾値（既定 0.95 / 0.05）を超えたら枝を剪定し、VOI < コストなら打ち切り | Must |
| FR-P05 | コスト・リードタイム・装置キャパの制約下で、次に実施する実験の集合（バッチ）を選べる | Should |
| FR-P06 | 「もし結果がこうなら次はこう」の感応度（what-if）を表示 | Should |

### 2.3 実験計画（DoE）（FR-D）

| ID | 要件 | 優先 |
|---|---|---|
| FR-D01 | 因子定義: 連続 / カテゴリ / 順序 / 混合成分、単位、範囲、水準、制約（線形・非線形・禁止組合せ） | Must |
| FR-D02 | 計画生成: 完全実施要因、部分実施要因（解像度指定）、Plackett-Burman、Definitive Screening Design、CCD、Box-Behnken、混合物（simplex-centroid / simplex-lattice / 制約付き） | Must |
| FR-D03 | D-optimal / I-optimal の計画生成（Fedorov 交換法、座標交換、候補点集合から選択） | Should |
| FR-D04 | ブロック化・反復・中心点・ランダム化の指定と、計画の評価（D効率、検出力、VIF、エイリアシング） | Must |
| FR-D05 | 検出力・サンプルサイズ計算（効果量、ノイズσ、反復数、有意水準） | Should |
| FR-D06 | 計画を CSV / Markdown 表 / 実験台帳レコードに出力 | Must |
| FR-D07 | 混合制約・工程制約（例: 合計100%、温度>時間に比例）を計画生成に反映 | Should |

### 2.4 ベイズ最適化（FR-B）

| ID | 要件 | 優先 |
|---|---|---|
| FR-B01 | GP 回帰（RBF / Matérn 5/2、観測ノイズル、正規化）を numpy/scipy で実装 | Must |
| FR-B02 | 獲得関数: EI（noisy対応）、UCB、PI、qEI（近似）、NEHVI（簡易） | Must |
| FR-B03 | 制約付き BO（不等式制約の GP、CEI / 実行可能確率） | Should |
| FR-B04 | 多目的 BO（ParEGO、ハイパーボリューム改善） | Should |
| FR-B05 | 混合変数（カテゴリ one-hot / カテゴリカーネル、整数、順序） | Should |
| FR-B06 | 打ち切り・失敗観測（censored likelihood、失敗を別モデルで） | Should |
| FR-B07 | バッチ提案（定数リプライ、qEI の貪欲近似、多様性ペナルティ） | Could |
| FR-B08 | 探索履歴の可視化（1D/2D スライス、収束曲線、パレート面） | Should |

### 2.5 学習・検証（FR-L）

| ID | 要件 | 優先 |
|---|---|---|
| FR-L01 | 実験台帳: 実験ID、仮説ID、計画、実績条件、結果、コスト、実施日、担当、装置、ロット | Must |
| FR-L02 | 事前予測と結果の比較（キャリブレーション: ログスコア、Brier、信頼区間カバレッジ） | Should |
| FR-L03 | 結果によるノード事後確率の更新と、ツリーの剪定・確定の記録 | Must |
| FR-L04 | 再現性メタデータ（装置、ロット、試薬、手順、逸脱、生データパス） | Should |
| FR-L05 | サイクルレポート（HTML/Markdown）の自動生成 | Should |
| FR-L06 | 実験の失敗・中止理由の分類と再利用（負の知識の蓄積） | Could |

### 2.6 文献・ナレッジ（FR-K）

| ID | 要件 | 優先 |
|---|---|---|
| FR-K01 | 文献メタデータ（タイトル、著者、年、会議/誌、DOI、arXiv、被引用数、要約）を分類格納 | Must |
| FR-K02 | PDF原本を取得可能な範囲で保存し、パスをカタログに紐付け | Must |
| FR-K03 | カテゴリ分類（11分類）とタグ、本システムへの示唆（summary_ja） | Must |
| FR-K04 | DuckDB 全文検索（BM25）＋カテゴリ/年/被引用数フィルタ | Must |
| FR-K05 | 手法カード（method cards）: 手法の用途・前提・手順・注意・代表文献 | Should |
| FR-K06 | 設計時の根拠として文献を引用（ノード/計画に文献IDを紐付け） | Should |
| FR-K07 | 定期的な新着収集（cron）と差分追加 | Could |

### 2.7 インターフェース（FR-I）

| ID | 要件 | 優先 |
|---|---|---|
| FR-I01 | CLI: `tree`, `prioritize`, `doe`, `bo`, `ledger`, `lit` サブコマンド | Must |
| FR-I02 | Python API（ライブラリとして import 可能） | Must |
| FR-I03 | MCP サーバ（Hermes/Claude からツールとして呼べる） | Could |
| FR-I04 | Web UI（ツリー編集、計画表、結果入力、文献ブラウザ） | Could |
| FR-I05 | 日本語 UI・日本語レポート出力 | Should |

### 2.8 AI アシスト（FR-A）

| ID | 要件 | 優先 |
|---|---|---|
| FR-A01 | 文献RAG（DuckDB FTS + ローカルLLM）で根拠付き回答 | Should |
| FR-A02 | 仮説ツリーのドラフト生成・MECE チェック・反証条件の提案 | Should |
| FR-A03 | 実験計画の提案と説明（なぜこの計画か、何が分かるか） | Should |
| FR-A04 | 結果の解釈と次実験の提案（人間が採否を決める） | Should |
| FR-A05 | すべての AI 提案を監査ログに記録（提案・根拠文献・採否） | Must |

## 3. 非機能要件

| ID | 要件 |
|---|---|
| NFR-01 | ローカル完結。外部送信は文献API取得のみ。データは `exp-design` 配下 |
| NFR-02 | 依存は Python 3.13+ 標準ライブラリ＋ numpy / scipy のみ（Phase 1-3）。torch 不使用 |
| NFR-03 | Windows 11 + git-bash で動作。パスは UTF-8、日本語ファイル名可 |
| NFR-04 | 再現性: 乱数シード固定、計画・結果・モデル設定を YAML/JSON で保存 |
| NFR-05 | 性能: 20因子・200ラン程度の計画生成と GP 計算が数秒以内（CPU） |
| NFR-06 | 可読性: 1モジュール 500行以内、型ヒント、ユニットテスト必須 |
| NFR-07 | 監査性: 誰が（人間/AI）何を提案し何を採用したかを追跡可能 |
| NFR-08 | 拡張性: 将来 Snowflake / SAP HANA の実績データと結合できるスキーマ |

## 4. 受け入れ基準（Phase 0）

1. `docs/00`〜`08` が存在し、相互参照が通っている
2. `literature/literature.duckdb` が存在し、`python scripts/search_lit.py "Bayesian optimization"` が結果を返す
3. 文献カタログに 11 カテゴリすべてのエントリがあり、各カテゴリ最低 8 件、合計 100 件以上
4. 主要文献に summary_ja と PDF パス（取得可能なもの）がある
5. GitHub private repo に初回プッシュ済み
