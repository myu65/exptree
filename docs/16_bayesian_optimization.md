# 16. ベイズ最適化（BO）

## 実装（stdlibのみ、numpy/scipy/torch不使用）

`src/exptree/bo.py` に GP サロゲート＋獲得関数を実装したみょ。

- **GP**: Matérn 5/2 カーネル、観測ノイズ、入力を [0,1] に正規化、y を標準化
- **長さスケール**: グリッド（0.12〜1.0）から**周辺尤度（LML）最大**を選択（`--lengthscale` で固定も可）
- **獲得関数**: `ei`（既定）/ `ucb`（`--beta`）/ `pi`
- **候補探索**: 一様ランダム + 最良点近傍の局所摂動（`--n-candidates`, `--local-frac`）
- **初期設計**: ラテン超方格（`bo init`）
- **最小化**: `--minimize`（内部で符号反転）

## 使い方

```bash
# 初期点（LHS）
PYTHONPATH=src python -m exptree.cli bo init --bounds "NaCl_pct=0.5,1.5;temp_C=5,40" --n 5

# 次の1点を提案（粘度を最小化したいので --minimize）
PYTHONPATH=src python -m exptree.cli bo suggest projects/surfactant-viscosity/data/bo_viscosity.csv \
    --x "NaCl_pct,temp_C" --y viscosity --bounds "NaCl_pct=0.5,1.5;temp_C=5,40" --minimize
```

実行例（8点の観測から）:

```
next: NaCl_pct=0.929, temp_C=20.58
acq=ei value=121.7 pred_mean=4015 pred_sd=433.8 (best so far=3900, ls=0.12)
```

## ループ

```
bo init（5点）→ 実験 → CSVに追記 → bo suggest → 実験 → … → 最適点付近で収束
```

- 観測点が増えたら CSV に追記するだけでよいみょ（モデルは毎回再学習）
- 提案点は `ledger.jsonl` に `record` しておくと、ツリーの仮説と紐づけて追えるみょ

## ツリーとの関係

- ツリー（`prioritize`）は「**どの仮説を次に潰すか**」を決めるみょ
- BO は「**仮説が絞れた後、その因子の最適条件を探す**」段階で使うみょ（例: 塩濃度・温度の最適点）
- 将来: `prioritize` の次の葉に対して BO の提案点を添える、`advise` に組み込む

## 制約・未実装

- カテゴリ因子、制約（CEI）、多目的（ParEGO/EHVI）、バッチ（qEI）は未実装みょ
- 観測点は〜100点程度まで（Cholesky が O(n³)）みょ
- ハイパラは長さスケールのみグリッド探索（ノイズ・信号分散は固定）みょ
