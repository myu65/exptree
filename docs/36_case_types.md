# 36. ケース型でテンプレートを切り替える

`template --type auto --case procedure|mechanism` で、課題の型に応じてテンプレートを選ぶみょ（docs/35 の fastest は手順型にだけ効いたため）みょ。

| ケース型 | 見分け方 | テンプレート |
|---|---|---|
| `procedure`（手順・移管・工程変更型） | 拠点移管・設備入替・担当交代・手順変更など「何が変わったか」が疑わしい | **fastest**（PRE の方法論の葉つき） |
| `mechanism`（処方・材料・物理化学型） | 配合・材料・物理化学の相互作用が疑わしい | **fishbone**（6M 魚骨） |

```bash
exptree template --type auto --case procedure --effect "水系PU接着剤の耐湿強度低下" --out tree.yaml
exptree template --type auto --case mechanism --effect "AES洗剤の低温粘度上昇" --out tree.yaml
```

- `--case` が無いとエラー（`--type auto には --case procedure|mechanism が必要`）みょ
- 判定はエージェント（または人）が課題文を読んで行うみょ。迷ったら `mechanism` みょ

## 根拠（実測）

- fastest を全ケースに使うと、wpu（手順型）は 3/3 到達・審査4.3 と良かったが、surfactant（機構型）は審査 2.3（llm 5.3）、paint-adhesion は 5.3（llm 8.0）と悪化したみょ（v11）みょ
- つまり **型の一致が効く**みょ
