# ケース: はんだブリッジ不良（pi が初見で作成）

このツリーは、**このリポジトリを何も知らない pi（pi-coding-agent + OpenRouter glm-5.3-flash）** に
「README と docs を自分で読んで、ツールを使って実験計画を立てて」と頼んで作ったものだみょ（手直しなし）みょ。

- 要件: 「基板のはんだ付け工程で、ブリッジ不良が週に1回ほど発生。原因候補を洗い出し、最短で原因にたどり着く順を決めたい」
- 使ったコマンド: `template --type fishbone` → 編集 → `show` / `prioritize` / `coverage` / `lint` / `advise` / `viz` / `fishbone` みょ
- 16葉・6M全カテゴリ＋OUT、root P 0.909、期待コスト 7.15 units みょ
- 最初の3つ: H_method_aperture / H_method_profile / H_man_shift（同率 score 6.67）みょ

## 初見のエージェントが使って分かったこと

- README と docs/14・21・23 だけで回せた（使い方の説明は足りている）みょ
- lint の「反証条件に数値」警告が効いた（粗い反証条件を数値に直した）みょ
- 6Mテンプレートの G0 は子が7個（6カテゴリ＋OUT）で `or_many_children` 警告が出ていた → 6M 形は lint の対象外にしたみょ
- 残る info は `claim_long`（1命題1文にすると更によい）みょ
