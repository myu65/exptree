# 25. 手法の対応表（FTA・QFD・FMEA・魚骨・ロジックツリー）

「これって世の中の手法でいうと何？」への回答と、**表現（用語）を分ける**ための対応表をまとめたみょ。
`exptree terms --style fta` で用語を切り替えて表示できるみょ。

## 本ツリーのコアは FTA（フォールトツリー解析）

AND/OR ゲート＋事象の確率＋頂上事象、という構造は **FTA（Fault Tree Analysis, フォールトツリー解析）** そのものだみょ。
（「品質機能分解図」はたぶん **QFD（品質機能展開）／品質の家** のことだと思うけど、あれは要求×特性の**行列**なので別物だみょ）

| 本ツリーの用語 | FTA | FMEA | 魚骨（6M） | QFD（品質の家）※別ツール |
|---|---|---|---|---|
| root（ゴール） | 頂上事象 (top event) | 影響 | 特性（問題） | 要求品質 → 品質特性の行列 |
| 葉（仮説） | 基本事象 (basic event) | 故障モード / 原因 | 要因（6Mの枝） | 品質特性 |
| AND | AND ゲート | 複合原因 | （なし） | 行列の重み |
| OR | OR ゲート | 代替原因 | （なし） | 行列の重み |
| prior | 発生確率 | 発生頻度の確率 | 要因の確からしさ | 重要度 |
| falsification | 発生の判定基準 | 検出・確認の基準 | 確認方法 | （なし） |
| update | 証拠による確率更新 | 証拠による確率更新 | 証拠による更新 | （なし） |
| outside（OUT） | 未展開事象 | 未列挙モード | その他 | （なし） |

## ほかの手法との関係

| 手法 | 本ツリーでの扱い |
|---|---|
| **ロジックツリー / イシューツリー / MECE** | 同じ木構造。そこに確率・コスト・反証条件を足したのが本ツリーみょ |
| **5Why / なぜなぜ分析** | 直列の Why（1子の AND 連鎖）として表現できるみょ（lint は AND 1子を警告するので、Why 連鎖を書くときは警告を承知で）みょ |
| **FMEA** | 葉を故障モード・原因に、ゲートを影響の構造に対応させるみょ（RPN の代わりに prior×コストで順位付け）みょ |
| **8D / DMAIC** | プロセス全体。本ツリーはその中の「原因仮説の絞り込み（D4 / Analyze）」で使うみょ |
| **DoE / 回帰 / ベイズ最適化** | 検証の設計と解析（`doe` / `select` / `ml` / `bo`）みょ |
| **QFD** | 要求×特性の行列は扱わないみょ（要求を root に、品質特性を葉に置く形で近似はできる）みょ |

## 使い方（表現を分ける）

```bash
PYTHONPATH=src python -m exptree.cli terms                 # 仮説ツリー用語（既定）
PYTHONPATH=src python -m exptree.cli terms --style fta     # 頂上事象 / 基本事象 / AND・ORゲート
PYTHONPATH=src python -m exptree.cli terms --style fmea
PYTHONPATH=src python -m exptree.cli terms --style fishbone
PYTHONPATH=src python -m exptree.cli terms --style qfd
```

## 未実装（FTA の残り）

- **最小カットセット**の列挙（「この葉の組合せが起きれば頂上事象が起きる」の最小集合）みょ
- FTA の記号（家形の AND / 楕円の基本事象）での作図（いまは角丸の箱）みょ
- QFD の行列、FMEA の RPN 計算みょ
