# 21. 人が指示してハーネスが直す（ツリー編集）＋ フルのフィッシュボーン図

## 1. 人が指示 → ハーネスが編集

葉を人が手で編集するのではなく、**人が指示してハーネス（Hermes / pi / Claude Code など）が tree.yaml を直す**ための CLI と MCP ツールを用意したみょ。

### CLI

```bash
# ノード追加（--write で保存）
exptree add-node projects/<case>/tree.yaml --parent B --id H_man_1 --claim "作業者の熟練度" \
    --prior 0.2 --cost 1 --tags man --rationale "6MのMan" --falsification "2名で差 <100 mPa·s" --write

# ノード更新
exptree set-node projects/<case>/tree.yaml --id H_man_1 --prior 0.35 --claim "作業者の熟練度（更新）" --write

# ノード削除（部分木ごと）
exptree rm-node projects/<case>/tree.yaml --id H_man_1 --write
```

### MCP ツール（ハーネスから呼ぶ）

| ツール | 内容 |
|---|---|
| `exptree_add_node(tree_path, parent, id, claim, logic?, prior?, cost?, rationale?, falsification?, tags?, outside?)` | ノード追加（保存まで）みょ |
| `exptree_update_node(tree_path, id, claim?, prior?, rationale?, falsification?, status?, tags?)` | フィールド更新（保存まで）みょ |
| `exptree_remove_node(tree_path, id)` | 部分木ごと削除（保存まで）みょ |

- ルートは削除不可、id 重複はエラーみょ
- 追加後は `coverage` / `prioritize` で確認する運用みょ（MCP からも呼べる）

## 2. フルのフィッシュボーン図（6M）

`exptree fishbone` で、ツリーの葉を6M（人・設備・原料・方法・測定・環境）に振り分けて魚骨図（SVG/HTML）を出すみょ。

```bash
exptree fishbone projects/surfactant-viscosity/tree.yaml \
    --out projects/surfactant-viscosity/reports/fishbone.html
```

- 頭（赤いボックス）= `goal.claim`・KPI・root P・ツリー外 P・葉の数みょ
- 骨 = 6M（カテゴリ色つきヘッダに件数）、各骨に**葉カード**を最大5件（残りは「…他 n 件」）みょ
  - カード: 状態の色バー（open/supported/refuted/inconclusive/pruned）・id・claim・P みょ
  - **ホバー（title）**で 根拠・反証・コスト・タグ の詳細が出るみょ
- タグのない葉は「その他」の骨へ、仮説がない骨は「（仮説なし）」みょ
- 葉のタグは `--tags man` など6M名で付けるみょ

## 3. 方法論のテンプレート

`exptree template` で、6MのORゲート＋各カテゴリに仮説プレースホルダ1つ＋OUT を持つ `tree.yaml` を出力するみょ。

```bash
exptree template --type fishbone --effect "冬場の粘度上昇" --out projects/<case>/tree.yaml
exptree coverage projects/<case>/tree.yaml   # 6M未カバーなし・OUTあり を確認
```

出力はすぐ `show` / `prioritize` / `viz` / `fishbone` に渡せるみょ。

## 注意

- ハーネスが編集した後は必ず `coverage`（OUT・6Mタグ）と `prioritize` を回して確認するみょ
- 葉の `falsification` は数値で書く（テンプレートは空欄）みょ
- MCP ツールは**保存まで行う**ので、`--write` に相当する確認は不要（呼んだら書かれる）みょ
