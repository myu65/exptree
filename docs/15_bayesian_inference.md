# 15. まじのベイズ（正確な推論と explaining away）

## 何が変わったか

これまでの `Tree.prob()` は**前向き計算**（葉の prior から親を計算）だけだったみょ。`exptree infer` は
ツリーを**ベイズネットワーク**として扱い、**証拠（evidence）を与えたときの事後確率**を全ノードについて計算するみょ。

- 葉: prior（独立）
- 内部ノード: ノイジーAND / ノイジーOR（`leak` つき）の CPT
- 各ノードの親はツリーの子 → **因子グラフが木**なので、sum-product（信念伝播）で**厳密**に解けるみょ

## 使い方

```bash
PYTHONPATH=src python -m exptree.cli infer projects/surfactant-viscosity/tree.yaml \
    --evidence "SOL=true,H_pH=true"
PYTHONPATH=src python -m exptree.cli infer projects/surfactant-viscosity/tree.yaml \
    --evidence "H_salt=false" --json
```

出力は「証拠なしの P（before）／証拠ありの P（after）」の表みょ。

## Explaining away（説明消去）の例

OR ゲート G ← A(0.5), B(0.5) のとき：

| 証拠 | P(A) | P(B) |
|---|---:|---:|
| なし | 0.500 | 0.500 |
| G=true | 0.667 | 0.667 |
| G=true, A=true | 1.000 | **0.500**（下がる＝説明消去） |

AES の例でも、`SOL=true` を観測すると `H_salt` は 0.45 → 0.498 に上がり、
さらに `H_pH=true` を観測すると 0.45 に戻る（H_pH で説明がついたので H_salt の疑いが下がる）みょ。

## まだやっていないこと

- **相関のある葉**: いまは葉が独立という仮定のままみょ。相関を入れるには共分散や条件付き確率の指定が要る（モデリング負荷が高い）みょ
- `update`（オッズ×LR でツリーを書き換える）は従来どおり。`infer` は**証拠を入れたときの事後**を見るコマンドで、ツリーを書き換えないみょ
- キャリブレーション（予測確率 vs 実績）は未実装みょ
