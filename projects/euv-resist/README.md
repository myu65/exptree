# ケース: EUV化学増幅レジストの RLS トレードオフ（公開文献ベース）

## 1. なぜこのケースか

- 半導体リソグラフィのレジスト材料は「感度（Sensitivity）・解像度（Resolution）・線幅粗さ（LWR）」の
  **RLSトレードオフ**が最大の課題で、仮説の分岐（材料を変える / 処方を変える / プロセスを変える）が明確。
- 公開文献に機構の記述（PAG・クエンチャー・酸拡散・PEB）が豊富で、仮説ツリーの根拠を文献に紐付けやすい。
- 実験コスト（EUV露光・CD-SEM測定）が高く、「最小順」の価値が出やすい。

## 2. ケース設定（仮置き）

| 項目 | 値 |
|---|---|
| ゴール | EUVレジストで **E-size ≤ 30 mJ/cm²** かつ **LWR ≤ 2.0 nm**（hp 20 nm 相当）を同時に達成できる |
| 材料 | 化学増幅型ポジレジスト（CAR）: 保護基付きポリマー + PAG + クエンチャー、膜厚60 nm、2.38 wt% TMAH 現像 |
| 代替案 | 金属酸化物レジスト（MOR）への切替 |
| コスト単位 | 1実験単位 = 20万円 / 7日 / 1ラン（`cost_unit`、仮置き） |
| 判定 | P≥0.95 で支持、P≤0.05 で反証（`threshold_hi/lo`） |
| VOIスケール | 1 nat = 100実験単位（プロジェクトの意思決定価値を約2,000万円と仮置き、`voi_value_units_per_nat`） |

> 事前確率・コスト・閾値はすべて**この練習用の仮置き**であり、社内実データではない。

## 3. 仮説ツリー

```
G0 (OR) EUVレジストで E-size ≤ 30 かつ LWR ≤ 2.0 を両立できる
├─ CAR (AND) 化学増幅レジストの処方最適化で両立できる
│  ├─ S (OR) 感度要件（E-size ≤ 30）を満たせる
│  │  ├─ S1 PAG濃度↑ → 酸発生量↑ → E-size ≤ 30   (p=0.55)
│  │  ├─ S2 PAGをナフタルイミド系に変更 → E-size ≤ 30 (p=0.45)
│  │  └─ S3 増感剤添加 → E-size ≤ 30            (p=0.40)
│  └─ L (OR) LWR ≤ 2.0 nm を満たせる
│     ├─ L1 クエンチャー濃度↑ → 酸拡散長↓ → LWR ≤ 2.0 (p=0.50)
│     ├─ L2 PEB温度↓（110→90°C） → 拡散抑制 → LWR ≤ 2.0 (p=0.40)
│     ├─ L3 PAG結合型レジン → 分布均一化 → LWR ≤ 2.0 (p=0.35)
│     └─ L4 膜厚60→40 nm → LWR ≤ 2.0             (p=0.45)
└─ MOR (leaf) 金属酸化物レジストに切替 → 両立できる (p=0.35)
```

各葉には反証条件（例: 「PAG 1.5倍で E-size 低下が 10% 未満なら反証」）とコストを持たせている。

## 4. 実行

```bash
# ツリー表示（Mermaid含む）
PYTHONPATH=src python -m exptree.cli show projects/euv-resist/tree.yaml

# 最小順の優先度付け＋レポート出力
PYTHONPATH=src python -m exptree.cli prioritize projects/euv-resist/tree.yaml \
    --report projects/euv-resist/reports/priority.md

# 結果が出た場合の感応度（保存しない）
PYTHONPATH=src python -m exptree.cli whatif projects/euv-resist/tree.yaml --node S1 --outcome true
PYTHONPATH=src python -m exptree.cli whatif projects/euv-resist/tree.yaml --node S1 --outcome false

# 実験結果の反映（LR指定、--save で保存）
PYTHONPATH=src python -m exptree.cli update projects/euv-resist/tree.yaml --node S1 --lr 6 --save

# 保留結果への推薦
PYTHONPATH=src python -m exptree.cli advise projects/euv-resist/tree.yaml --node S1 --lr 3
```

## 4.5 保留結果への推薦（advise）

```bash
# 例: S1 の結果が LR=3（弱い陽性）だった場合の推薦
PYTHONPATH=src python -m exptree.cli advise projects/euv-resist/tree.yaml --node S1 --lr 3
```

| 結果 | 診断 | 推薦 |
|---|---|---|
| LR=1.2（ほぼ情報なし, p=0.59） | `no_information` | `redesign_test`（テストを再設計）→ 代替として S2 |
| LR=3（弱い陽性, p=0.79） | `weak_evidence` | S が 0.94 に上がるので、AND の反証側 **L4** へ切替 |
| LR=6（p=0.88） | `near_supported` | 同じく **L4** |
| LR=0.4（弱い陰性, p=0.33） | `weak_evidence` | **S2** へ |
| S1 陽性 → L1 陽性 | root supported | `stop`（レポート） |

判定は「保留ノードの LR が 0.8〜1.25 なら同じテストは繰り返さない」「それ以外は最小順の再計算に従う」の2段構え。

## 5. 結果（初期状態）

- ルート確率 **P=0.844**、解決までの期待コスト **12.42 単位**（≈ 12実験分）
- 最小順: **S1 → S2 → S3 → L4 → L1 → L2 → L3 → MOR**
- 理由:
  - OR ノード S の子は `C/p` 昇順 → S1 (5.45) → S2 (6.67) → S3 (8.57)
  - OR ノード L の子は `C/p` 昇順 → L4 (5.48) → L1 (6.00) → L2 (6.16) → L3 (20.0)
  - AND ノード CAR の子は `C/(1−p)` 昇順 → S (35.0) を先に、L (55.4) を後に
  - ルート OR は CAR (13.5) → MOR (25.7)
- 感応度:
  - S1 陽性 → S 確定、S2/S3 を剪定、ルート P=0.930、次は **L4**
  - S1 陰性 → S1 反証、ルート P=0.739、次は **S2**

## 6. モデルの限界（この結果を読むときの注意）

1. **OR ノードは子の独立を仮定**するため、子が多いと確率が高めに出る（L は4子で 0.89）。
   相関が強い仮説はまとめるか、ノードに直接 prior を置いて整合性警告を見る。
2. **E-size と LWR は同じウェハから同時に測れる**が、DP は1葉=1実験コストで数える。
   実コストは共有されるため、期待コストは上振れ（安全側）に見積もられる。
3. 事前確率は文献からの個人推定であり、キャリブレーション未実施。
4. 不完全テスト（Se/Sp）は式だけ実装（`apply_outcome --se --sp`）、既定は完全テスト。
5. 混合（S と L が逆方向に効く）は明示的にモデル化していない。クエンチャー↑は L↑ だが S↓ という
   トレードオフは、各葉の反証条件と「同一実験で両応答を測る」運用で扱う想定。
