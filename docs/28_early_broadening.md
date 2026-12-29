# 28. 探索範囲を早期に広げる（broaden 合図）

## これまでの状態（late only）

`advise` が「ツリー外」と言うのは、**すべての葉が反証された**（`outside_probability() = Π(1−p_i) ≥ threshold_hi`）か、
未検証の葉がゼロになったときだけだったみょ。つまり **答えが見つからないと分かってから** で、遅いみょ。

`coverage()` は未カバーの 6M カテゴリや OUT の無い OR ゲートを出していたが、
`advise` の判定には使っていなかったみょ（表示だけ）みょ。

## 追加したもの: `Tree.broaden_signals()`

早期に「探索範囲を広げる」合図を返すみょ。

| code | level | 条件 | 意味 |
|---|---|---|---|
| `missing_category` | warn | 6M のうち未使用カテゴリがある | そのカテゴリの仮説を追加（例: `man` が抜けている） |
| `or_without_outside` | info | OUT の無い OR ゲートがある | 各 OR に `outside: true` の葉を置く |
| `stall` | warn | 反証が3件以上・supported なし・残りの葉の最大 P < 0.25 | 候補が弱った → 別カテゴリへ広げる |
| `low_root` | warn | root P < 0.30 かつ 残りの葉の最大 P < 0.20 | 同上（弱いまま） |
| `no_open_leaves` | warn | 未検証の葉がゼロ・root 未解決 | 仮説を追加（ツリー外の疑い） |

`advise()` は warn の合図があるとき `decision: "broaden"` を返すみょ（`next` には候補を残す）みょ。
stop（root supported）や outside_tree が先に立つ場合はそちらが優先みょ。

```bash
exptree advise projects/<case>/tree.yaml
# 探索範囲を広げる合図（早期）:
#   - [warn] missing_category: 魚骨カテゴリが未カバー: man → そのカテゴリの仮説を追加（--tags man）
# 判定: broaden
```

## 注意

- `missing_category` は「6M タグが1つでも付いている」ツリーでだけ出るみょ（タグを付けていないツリーは対象外）みょ
- `outside_probability()` の Π(1−p_i) は supported が増えると潰れるので、早期検出は上の合図で行うみょ（Q23 の簡易版）みょ
