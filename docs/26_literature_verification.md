# 26. 実装の文献検証（やってることの文献を集めて照合する）

ExpTree の各機能が、世の中のどの手法・文献に対応し、どこまで合っていて、どこが簡略化/未実装かを整理したみょ。
文献DB に検証用のシードを追加した（`scripts/add_seed_papers.py`、181件）みょ。

## 対応表

| 実装 | 手法 | 主な文献 | 判定 |
|---|---|---|---|
| 仮説ツリー（AND/OR ゲート） | FTA（フォールトツリー解析） | Vesely 1981 `P0179`、IEC 61025 `P0180`、Ruijters & Stoelinga 2015 `P0188` | ✅ 一致（確率的FTAそのもの）みょ |
| ゲートの確率伝播（noisy-AND/OR） | FTA の確率評価 | `P0179` | ⚠ 子の独立を仮定（leak あり）みょ |
| オッズ更新（LR） | ベイズの定理 / 尤度比 | 教科書（`P0024` など） | ✅ 一致（`LR=se/(1-sp)` は標準）みょ |
| BN 推論（sum-product、explaining away） | ベイズネットワーク | Pearl 1988 `P0177` | ✅ 木なので厳密（相関は未対応）みょ |
| 最小順（AND: C/(1−p)、OR: C/p） | 情報価値 / 最適実験計画 | Howard 1966 `P0186`、Chaloner & Verdinelli 1995 `P0043`、`P0066` | ⚠ 簡略化（DP のヒューリスティック、真の VOI 順位ではない）みょ |
| outside（Π(1−p_i)） | FTA の未展開事象・完全性 | IEC 61025 `P0180` | ⚠ 簡略化みょ |
| 魚骨（6M） | 特性要因図 | Ishikawa 1968 `P0181` | ✅ 一致みょ |
| QFD（品質の家） | 品質機能展開 | Akao 1990 `P0182`、Chan & Wu 2002 `P0187` | ❌ 別ツール（行列、未実装）みょ |
| FMEA | 故障モード・影響解析 | IEC 60812 `P0184` | ⚠ 部分（葉を故障モードに対応、RPN なし）みょ |
| DoE（n/arm、全因子） | 実験計画法 | `P0018`, `P0028`, `P0045`, `P0047` | ⚠ 簡略化（正規近似、ブロック・無作為化なし）みょ |
| BO（GP Matérn5/2、EI、LHS） | ベイズ最適化 | Jones 1998 `P0170`、Shahriari 2016 `P0037`、Rasmussen & Williams `P0012`、Snoek 2012 `P0040` | ⚠ 一致だが簡略（ARD・ハイパラ最適化・qEI/制約なし）みょ |
| 特徴量選択（MI/LASSO/stability/best subset） | スパース回帰・安定性選択 | Meinshausen & Bühlmann 2010 `P0185` | ⚠ 簡略（alpha 固定、PFER 制御なし）みょ |
| 説明可能性（permutation / Shapley / PDP） | XAI | Breiman 2001 `P0169`、Lundberg & Lee 2017 `P0189`、Friedman 2001 `P0168`、Ribeiro 2016 `P0167` | ✅ 一致（Shapley は p≤8 厳密、他は MC）みょ |
| LLM 中間変数 | 特徴量生成（探索的） | 09_ai_llm_agents の文献群 | ⚠ 探索的（LOOCV と stability で検証する運用）みょ |
| GEMD-lite 台帳 | GEMD | Citrine GEMD `P0183` | ⚠ 簡略（フラット JSONL、テンプレート/JSON-LD なし）みょ |
| サイクルレポート（目的→結論） | 8D / DMAIC の型 | `P0108` | ✅ 型として一致みょ |
| 差分履歴（snapshots） | 監査ログ / 来歴 | —（W3C PROV 等） | ⚠ 簡略（スナップショットのみ）みょ |

## 文献から見た主なギャップ（優先順）

1. **最小カットセットの列挙**（FTA、`P0179` `P0188`）— 「どの葉の組合せで頂上事象が起きるか」みょ
2. **真の VOI による順位付け**（`P0186` `P0043`）— 現在は DP のヒューリスティック＋VOI は参考値みょ
3. **GP のハイパラ最適化・ARD**（`P0012`）— いまは長さスケールのみグリッド探索みょ
4. **stability selection の選択確率・PFER 制御**（`P0185`）— alpha 固定・頻度表示のみみょ
5. **DoE のブロック・無作為化・検出力**（`P0028` `P0047`）みょ
6. **GEMD のテンプレート/JSON-LD 対応**（`P0183`）みょ
7. **QFD の行列**（`P0182`）— 別ツールとして割り切るか、対応するかみょ

## 検証の再現

```bash
python scripts/add_seed_papers.py      # 検証用シードを追加（済み）
python scripts/build_litdb.py          # DuckDB 再構築（DUCKDB_EXE 必要）
python scripts/search_lit.py "Fault tree analysis survey" --limit 3
python scripts/search_lit.py "Stability Selection" --limit 3
python scripts/search_lit.py "Shapley values model explanation" --limit 3
```
