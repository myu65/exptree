# 10. 仮説の出し方と可視化（DoE の前の工程）

DoE（実験計画法）は重い。重い設計を回す前に、「**どの仮説を疑うか**」「**どこから潰すか**」「**答えがこのツリーに無さそうか**」を決めるのが肝。
このドキュメントは、その工程の手順と、それを支えるコマンド（`viz`, `coverage`, `prioritize`, `advise`）をまとめる。

## 1. 手順（7ステップ）

| # | ステップ | やること | 道具 |
|---|---|---|---|
| 1 | 問題を現象で書く | 「冬場だけ粘度が 8,000 を超える」など、数値と条件で | `goal.claim` / `kpi` |
| 2 | 魚骨（6M）で候補を出す | 人・設備・原料・方法・測定・環境の6列で、思いつく限り出す（この時点では絞らない） | タグ `man/machine/material/method/measurement/environment` |
| 3 | メカニズムで絞る | 文献・原理で「効きそう」な理由を1行ずつ。理由が書けない候補は捨てるか保留 | `rationale` に文献 |
| 4 | 反証条件を先に書く | 「3点で差が 1,000 未満なら反証」など、数値で | `falsification` |
| 5 | AND / OR に分ける | 前提（測定系など）は AND、原因候補は OR | `logic` |
| 6 | コストを入れる | 現場で 1 日 = 1、試作 = 4 など | `cost` |
| 7 | 漏れの受け皿を置く | 「ツリーに無い原因」を OUT として追加（`outside: true`） | `outside_probability()` |

## 2. 可視化

```bash
# ツリーを HTML（SVG）に。ノードは状態で色分け、葉に最小順の順位、右に優先度表
PYTHONPATH=src python -m exptree.cli viz projects/<case>/tree.yaml --out projects/<case>/reports/tree.html

# 仮説空間のカバレッジ（OUT の有無、ORゲートの OUT 漏れ、6M タグの未カバー）
PYTHONPATH=src python -m exptree.cli coverage projects/<case>/tree.yaml

# 最小順と期待コスト
PYTHONPATH=src python -m exptree.cli prioritize projects/<case>/tree.yaml
```

- 色: 白=open、緑=supported、赤=refuted、黄=inconclusive、灰破線=pruned
- 葉の `#n` は最小順の順位（AND は `C/(1−p)` 昇順、OR は `C/p` 昇順）
- OUT ノードはランキングから除外（実験候補ではなく受け皿）

## 3. 「答えがツリーに無さそう」の検出

### 3.1 定義

- `outside_probability() = Π (1 − p_i)`（ツリー内の**原因葉**のどれも真でない確率。`assumption` と OUT は除く）
- 原因葉が反証されると `p_i → 0`、`(1−p_i) → 1` で、OUT の確率が 1 に近づく

### 3.2 判定（`advise`）

| 条件 | 判定 | メッセージ |
|---|---|---|
| `P(outside) ≥ threshold_hi`（既定 0.95） | `outside_tree` | ツリー内の原因仮説がすべて反証された。答えはこのツリーの仮説に無い。魚骨の別カテゴリで仮説を追加せよ |
| ルート未解決かつ open な葉が無い | `outside_tree` | 同上 |
| `P(outside) ≥ 0.5` | （警告）`outside_warning` | ツリー外の疑いが強い（まだ結論ではない） |

### 3.3 もっと早く気づくためのチェック（`coverage`）

- **OUT が無い OR ゲート**: 漏れを受け止められない → `or_gates_without_outside`
- **6M タグの未カバー**: 魚骨の列が抜けている（例: `man` が無い）→ `missing_categories`
- **葉の数と事前確率**: 葉が多いのに事前が全部 0.5 など、根拠のない確率は要注意

## 4. 例（`projects/surfactant-viscosity/`）

- 9 葉（うち assumption 1、OUT 1）。P(outside)=0.11 から開始
- 最小順: PRE → H_pH → H_salt → H_polymer → H_blend → H_store → H_lot → H_mix
- 7 つの原因を反証 → P(outside)=1.00 → `advise` = `outside_tree`
- coverage: 6M の `man` が未カバー（「人が原因」の候補を入れていない）と警告

## 5. チェックリスト

- [ ] 問題は数値と条件で書いたか（goal / kpi）
- [ ] 魚骨 6M の列を全部見たか（抜けはタグで検出される）
- [ ] 各葉に `rationale`（メカニズム）と `falsification`（数値）があるか
- [ ] 前提条件を AND に、原因候補を OR に置いたか
- [ ] コストは「現場で確認できる単位」で入れたか
- [ ] OUT（ツリー外）を置いたか
- [ ] `viz` で見て、説明できない枝・重複した枝が無いか
- [ ] `prioritize` の順位が直感と違うなら、事前確率かコストのどちらが原因か説明できるか
