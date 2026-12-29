# film-haze-002 — 最小順レポート

**ゴール**: 30日以内に白濁の直接機構を特定し、7日後ヘイズ≤2.0%を満たす対策を確立できる

**KPI**: 7日後ヘイズ ≤ 2.0%（現状 8.6%、製造直後 1.2%、25℃/60%RH 保管、膜厚 100µm）

- ルート確率: **0.414**
- 期待コスト（解決まで）: **8.86 units**
- 停止規則: 継続（未解決）

## 最小順（docs/04 §4.2.1）

| # | ノード | P | コスト | 判定スコア | VOI (nat) | ゲート | 主張 |
|---:|---|---:|---:|---:|---:|---|---|
| 1 | `H_seq` | 0.50 | 4.00 | 8.00 | 0.238 | AND | 新母材は配列分布がブロック的で、水分で相分離ドメインを作りやすい |
| 2 | `A_lot_supply` | 0.40 | 1.00 | 1.67 | 0.015 | AND | 旧系列品の量産供給が確保できる（手元は4.2kgのみ） |
| 3 | `H_fix_cold` | 0.25 | 10.00 | 40.00 | 0.009 | OR | 低温保管（5℃）でドメイン粗大化を止め7日後ヘイズ≤2.0% |
| 4 | `H_fix_anneal` | 0.20 | 11.00 | 55.00 | 0.007 | OR | 高温押出（280℃・滞留時間増）で配列をランダム化し7日後ヘイズ≤2.0% |

## ルール

- `H_seq`: AND: C/(1-p) 昇順（安く反証できる子から）（score 8.00）→ 新母材は配列分布がブロック的で、水分で相分離ドメインを作りやすい
- `A_lot_supply`: AND: C/(1-p) 昇順（安く反証できる子から）（score 1.67）→ 旧系列品の量産供給が確保できる（手元は4.2kgのみ）
- `H_fix_cold`: OR: C/p 昇順（安く確認できる子から）（score 40.00）→ 低温保管（5℃）でドメイン粗大化を止め7日後ヘイズ≤2.0%

## ツリー

```mermaid
graph TD
  R["R<br/>白濁の直接機構を特定し7日後ヘイズ≤2.0%の対策を3…<br/>[AND]<br/>P=0.41"]
  R --> PRE
  R --> CAUSE
  R --> FIX
  R --> ROOT
  PRE["PRE<br/>ヘイズ測定系は正常（校正・測定条件・前処理が統一）<br/>P=0.99 · supported"]
  CAUSE["CAUSE<br/>白濁の直接的な物理・化学的機構を特定できる<br/>[OR]<br/>P=0.98 · supported"]
  CAUSE --> M_MAT
  CAUSE --> M_PROC
  CAUSE --> M_ENV
  CAUSE --> OUT_CAUSE
  M_MAT["M_MAT<br/>配合（添加剤A/B・樹脂）由来の機構である<br/>[OR]<br/>P=0.97 · supported"]
  M_MAT --> M_ADD
  M_MAT --> M_RESIN
  M_MAT --> OUT_MAT
  M_MAT --> H_phase_sep
  M_ADD["M_ADD<br/>添加剤（AまたはB）の析出・ブルーム・反応が機構である<br/>[OR]<br/>P=0.14 · pruned"]
  M_ADD --> H_addB
  M_ADD --> H_addA
  M_ADD --> H_add_rxn
  M_ADD --> OUT_ADD
  H_addB["H_addB<br/>添加剤Bが保管中に過飽和で析出・微結晶化し内部散乱する<br/>P=0.03 · refuted"]
  H_addA["H_addA<br/>添加剤Aが表面へブルームし表面粗さ・析出物で散乱する<br/>P=0.01 · refuted"]
  H_add_rxn["H_add_rxn<br/>添加剤AとBが反応し不溶な複合体微粒子を生成する<br/>P=0.01 · refuted"]
  OUT_ADD["OUT_ADD<br/>添加剤の想定外の分解物・劣化（酸化生成物など）<br/>P=0.10 · pruned"]
  M_RESIN["M_RESIN<br/>樹脂自身の構造変化（オリゴマー・加水分解・結晶化）が機構<br/>[OR]<br/>P=0.18 · pruned"]
  M_RESIN --> H_oligomer
  M_RESIN --> H_hydrolysis
  M_RESIN --> H_cryst
  M_RESIN --> OUT_RESIN
  H_oligomer["H_oligomer<br/>ポリエステル環状オリゴマーが表面へ析出し白濁する<br/>P=0.04 · refuted"]
  H_hydrolysis["H_hydrolysis<br/>吸湿が散乱を増やす（加水分解・可塑化・膨潤のいずれか）<br/>P=0.04 · refuted"]
  H_cryst["H_cryst<br/>樹脂の冷結晶化・二次結晶化が保管中に進行し散乱する<br/>P=0.01 · refuted"]
  OUT_RESIN["OUT_RESIN<br/>樹脂の想定外の劣化（触媒残渣・異物混入など）<br/>P=0.10 · pruned"]
  OUT_MAT["OUT_MAT<br/>配合由来だが上記に当てはまらない機構<br/>P=0.08 · pruned"]
  H_phase_sep["H_phase_sep<br/>新母材に元々ある18nmの不均一ドメインが吸湿で粗大化…<br/>P=0.95 · supported"]
  M_PROC["M_PROC<br/>成形プロセス（分散・冷却）に起因する<br/>[OR]<br/>P=0.14 · pruned"]
  M_PROC --> H_dispersion
  M_PROC --> H_quench
  M_PROC --> OUT_PROC
  M_PROC --> H_lot_maint
  H_dispersion["H_dispersion<br/>添加剤の分散不良凝集体が保管中に界面剥離・空洞化する<br/>P=0.02 · refuted"]
  H_quench["H_quench<br/>冷却不足で残った微結晶・密度むらが保管中に成長する<br/>P=0.01 · refuted"]
  OUT_PROC["OUT_PROC<br/>成形プロセスの他の要因（スクリュー摩耗・異物・巻取り応…<br/>P=0.10 · pruned"]
  H_lot_maint["H_lot_maint<br/>押出機定期保全（清掃剤・油・摩耗粉）が散乱源・起点を残す<br/>P=0.01 · refuted"]
  M_ENV["M_ENV<br/>保管環境・測定・外部汚染に起因する<br/>[OR]<br/>P=0.11 · pruned"]
  M_ENV --> H_meas
  M_ENV --> H_cond
  M_ENV --> H_contam
  M_ENV --> OUT_ENV
  H_meas["H_meas<br/>測定系のドリフト・表面吸湿による見かけのヘイズ増加<br/>P=0.01 · refuted"]
  H_cond["H_cond<br/>保管中の温度低下で表面結露が生じ水滴痕・白濁する<br/>P=0.00 · refuted"]
  H_contam["H_contam<br/>外部汚染（ダスト・可塑剤・包装材の移行）が表面を曇らせる<br/>P=0.01 · refuted"]
  OUT_ENV["OUT_ENV<br/>環境・測定の他の要因（光酸化・静電気吸着など）<br/>P=0.10 · pruned"]
  OUT_CAUSE["OUT_CAUSE<br/>ツリーに無い原因（原料ロット差・設備由来の異物など）<br/>P=0.10 · pruned"]
  FIX["FIX<br/>7日後ヘイズ≤2.0%を満たす対策が30日以内に確立で…<br/>[OR]<br/>P=0.78"]
  FIX --> F_ADD
  FIX --> F_PROC
  FIX --> F_PACK
  FIX --> OUT_FIX
  F_ADD["F_ADD<br/>処方の変更で7日後ヘイズ≤2.0%を達成できる<br/>[OR]<br/>P=0.46"]
  F_ADD --> H_fix_addB
  F_ADD --> H_fix_addA
  F_ADD --> OUT_F_ADD
  F_ADD --> A_lotpath
  H_fix_addB["H_fix_addB<br/>添加剤Bの減量か高溶解性グレード化で7日後ヘイズ≤2.…<br/>P=0.02 · refuted"]
  H_fix_addA["H_fix_addA<br/>添加剤Aの減量か高相容性グレード化で7日後ヘイズ≤2.…<br/>P=0.01 · refuted"]
  OUT_F_ADD["OUT_F_ADD<br/>処方の他の打ち手（相溶化剤・核剤変更など）<br/>P=0.10"]
  A_lotpath["A_lotpath<br/>旧系列品の母材を使い続けることで7日後ヘイズ≤2.0%…<br/>[AND]<br/>P=0.38"]
  A_lotpath --> H_fix_lot
  A_lotpath --> A_lot_supply
  H_fix_lot["H_fix_lot<br/>母材または添加剤Bを旧ロットに戻すことで7日後ヘイズ≤…<br/>P=0.96 · supported"]
  A_lot_supply["A_lot_supply<br/>旧系列品の量産供給が確保できる（手元は4.2kgのみ）<br/>P=0.40"]
  F_PROC["F_PROC<br/>成形条件の変更で7日後ヘイズ≤2.0%を達成できる<br/>[OR]<br/>P=0.32"]
  F_PROC --> H_fix_quench
  F_PROC --> H_fix_mix
  F_PROC --> OUT_F_PROC
  F_PROC --> H_fix_anneal
  H_fix_quench["H_fix_quench<br/>冷却強化（チルロール -10℃）で7日後ヘイズ≤2.0…<br/>P=0.01 · refuted"]
  H_fix_mix["H_fix_mix<br/>混練強化（回転数増・滞留時間増）で7日後ヘイズ≤2.0%<br/>P=0.04 · refuted"]
  OUT_F_PROC["OUT_F_PROC<br/>成形条件の他の打ち手（延伸・アニールなど）<br/>P=0.10"]
  H_fix_anneal["H_fix_anneal<br/>高温押出（280℃・滞留時間増）で配列をランダム化し7…<br/>P=0.20"]
  F_PACK["F_PACK<br/>包装・保管の変更で7日後ヘイズ≤2.0%を達成できる<br/>[OR]<br/>P=0.35"]
  F_PACK --> H_fix_dry
  F_PACK --> OUT_F_PACK
  F_PACK --> H_fix_cold
  H_fix_dry["H_fix_dry<br/>乾燥剤入りアルミ包装で7日後ヘイズ≤2.0%を達成<br/>P=0.03 · refuted"]
  OUT_F_PACK["OUT_F_PACK<br/>包装・保管の他の打ち手（低温保管・遮光など）<br/>P=0.10"]
  H_fix_cold["H_fix_cold<br/>低温保管（5℃）でドメイン粗大化を止め7日後ヘイズ≤2…<br/>P=0.25"]
  OUT_FIX["OUT_FIX<br/>どの対策も30日以内に効かない（規格・用途の再検討）<br/>P=0.10"]
  ROOT["ROOT<br/>根本原因（L04以降だけ白濁する理由）を特定できる<br/>[OR]<br/>P=0.54"]
  ROOT --> H_lot_resin
  ROOT --> H_lot_addB
  ROOT --> H_lot_bag
  ROOT --> OUT_ROOT
  H_lot_resin["H_lot_resin<br/>新母材ロットの分子鎖レベルの差（配列分布・局所構造）が…<br/>[AND]<br/>P=0.48"]
  H_lot_resin --> H_lot_swap
  H_lot_resin --> H_seq
  H_lot_swap["H_lot_swap<br/>旧母材ロットに替えると7日後ヘイズが2.0%以下に戻る<br/>P=0.96 · supported"]
  H_seq["H_seq<br/>新母材は配列分布がブロック的で、水分で相分離ドメインを…<br/>P=0.50"]
  H_lot_addB["H_lot_addB<br/>新添加剤Bロット（EBS）の粒子径・結晶形・純度の差が…<br/>P=0.02 · refuted"]
  H_lot_bag["H_lot_bag<br/>新包装袋ロット（PE袋）の滑剤・添加物移行が白濁を増幅<br/>P=0.00 · refuted"]
  OUT_ROOT["OUT_ROOT<br/>上記以外のロット要因（受入検査では見えない差）<br/>P=0.10"]
```

## 警告

- H_lot_resin: stated prior 0.30 differs from children (0.48)
