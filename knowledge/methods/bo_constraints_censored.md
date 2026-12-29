# 手法カード: 制約付き BO・失敗観測・打ち切り

## 用途
- 収率だけでなく「純度 ≥ 99%」「粘度 ≤ 500 mPa·s」などの制約がある
- 反応しない（収率 0）・検出限界未満の観測がある
- 実施不可能な条件（禁止組合せ、装置上限）がある

## 制約の分類
| 種類 | 例 | 扱い |
|---|---|---|
| ハード制約 | 装置上限、危険物の組合せ、合計100% | 候補点生成で除外 |
| ソフト制約（観測可能） | 純度、粘度、不純物 | 制約用 GP + 実行可能確率 |
| 打ち切り | 収率 0、LOD 未満 | 打ち切り尤度 |

## 手順
1. 制約ごとに GP を当てる（`g_j(x) ≤ 0` の形に）
2. 実行可能確率 `P(feas) = Π Φ((0 − μ_j)/σ_j)`
3. 獲得関数: `CEI = EI × P(feas)`
4. 打ち切り観測: `P(y_obs | f) = Φ((LOD − f)/σ)`（下限）または `1 − Φ((UOD − f)/σ)`（上限）
5. 初期点は制約を満たす点から。満たす点が無いときは「制約違反量を最小化」するフェーズを先に

## 注意
- 失敗（収率0）を 0 として扱うと GP が歪む。打ち切り or 二段モデル（成功確率 × 成功時の値）
- ハード制約とソフト制約を混同しない。ハードは候補点から消す
- 制約が厳しいと実行可能領域が細い。探索は「制約境界」に集中しがちなので、初期点の被覆を確認

## 代表文献
- Gardner et al. (2014) Bayesian Optimization with Inequality Constraints
- Gelbart et al. (2014) Bayesian Optimization with Unknown Constraints
- Letham et al. (2019) Constrained BO with Noisy, Censored Observations
- 検索: `python scripts/search_lit.py "constrained Bayesian optimization"`
