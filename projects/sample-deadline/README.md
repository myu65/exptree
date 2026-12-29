# sample-deadline — 締切前に性能未達のサンプルを規格内に戻す

## 状況（お題）

- 追加サンプルの納品締切が **1/8（金）**。残り稼働は 7 営業日。
- 現行バッチのせん断接着強度が **14.2 MPa** で、規格 **18.0 MPa** に **-3.8 MPa** 全然届いていない。
- 評価は 1 バッチ/日、再調整バッチ（スケールアップ後）は最大 2 回入れられる見込み。

## ツリーの構え

- 根 G0 は **AND**: 測定系が正常（前提）× 原因特定できる（OR）× 締切内に実装できる道がある（OR）。
- 原因は 材料（ロット・経時）／プロセス（硬化条件・分散）に分けた OR。
- 納品側は「1回の再調整で通る」「硬化剤 +10% の暫定対処で逃げる」の OR + OUT（スケジュール再交渉）。
- コスト単位は「日」。締切までの残り稼働が 7 日なので、最短反証順（AND: C/(1-p) 昇順）がそのまま日程案になる。

## 使い方

```bash
cd "D:/へるみゅ/exp-design"
PYTHONPATH=src python -m exptree.cli show projects/sample-deadline/tree.yaml
PYTHONPATH=src python -m exptree.cli prioritize projects/sample-deadline/tree.yaml
PYTHONPATH=src python -m exptree.cli viz projects/sample-deadline/tree.yaml --out projects/sample-deadline/reports/tree.html
PYTHONPATH=src python -m exptree.cli coverage projects/sample-deadline/tree.yaml
PYTHONPATH=src python -m exptree.cli lint projects/sample-deadline/tree.yaml
```
