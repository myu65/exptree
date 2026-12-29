# 12. 公開リリースの手順

## 1. 公開してよいもの / だめなもの

| 種類 | 公開 | 備考 |
|---|---|---|
| `src/`, `docs/`, `scripts/`, `tests/`, `knowledge/` | ○ | コードと設計 |
| `projects/<case>/`（練習ケース） | ○ | 公開文献ベース。個人・社内データを含まない |
| `literature/catalog.jsonl`（メタデータ） | △ | abstract は著作権に注意。要なら要約・タイトルのみに削る |
| `literature/pdfs/` | × | 出版社PDFの再配布になる。`.gitignore` 済み |
| `literature/raw/`（API生データ） | × | 再取得可能。`.gitignore` 済み |
| `*.duckdb`, `*.sqlite`, `ledger.jsonl`（実データ） | × | ローカル。サンプルは `projects/_sample/` のみ |
| 個人パス・ハンドル・社名 | × | 公開前に置換（下記） |

## 2. 公開前チェックリスト

- [x] LICENSE（MIT）、CONTRIBUTING、SECURITY を置いた
- [x] 個人パス（`D:\...`）と社名を汎用表現に置換
- [x] `.gitignore` に PDF・raw・DB を追加
- [x] `scripts/export_public.py` で**履歴を含まない**公開用ツリーを作れる（private履歴にはPDFが残っているため）
- [x] GitHub Actions（`.github/workflows/tests.yml`）で stdlib テストを回す
- [ ] 公開用リポジトリを新規作成し、`export_public.py` の出力を push（要確認）
- [ ] README に English summary と Quickstart を載せる（下記）

## 3. 手順

```bash
# 1) 公開用のサニタイズ済みコピーを作る（履歴なし・PDFなし・個人情報置換）
python scripts/export_public.py ../exp-design-public

# 2) 中身を確認してから新しいリポジトリとして push
cd ../exp-design-public
git init -b main
git add -A && git commit -m "ExpTree: initial public release"
gh repo create <your-name>/exptree --public --source=. --push
```

## 4. 公開後にやること

- Issues/Discussions のテンプレート
- バージョンタグ（`v0.1.0`）と CHANGELOG
- 文献カタログの再配布方針（abstractを外すか）を決める
- コントリビュータ向けに `docs/06_roadmap.md` の未実装項目を Good first issue 化
