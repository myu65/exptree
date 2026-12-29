# 13. ファイル（PDF・装置データ・画像）の置き場所

## 結論（推奨）

**バイトはオブジェクトストレージ、DBはメタデータ＋ポインタ**が筋がいいみょ。

```
DB（experiments / literature）         オブジェクトストレージ（S3 / GCS / ADLS / MinIO）
┌───────────────────────────────┐       ┌─────────────────────────────────────────┐
│ files: [{uri, sha256, bytes,   │ ───▶ │ s3://<bucket>/exptree/<project>/<kind>/  │
│         mime, name}]          │       │     <sha256>.<ext>                       │
└───────────────────────────────┘       └─────────────────────────────────────────┘
```

## 3択の比較

| 置き場所 | 向く場面 | 注意 |
|---|---|---|
| **S3 等＋Snowflake外部ステージ** | 複数ツール（Python/BI/Databricks/Snowflake）から同じファイルを見る。チーム運用 | IAMロール／Storage Integration の設定が要る。Snowflake側は「外部ステージ」でディレクトリ表から一覧・メタデータ参照できる |
| Snowflake 内部ステージ | Snowflakeだけで完結させたい、小規模 | Snowflakeに閉じる（他のツールからは取り出しにくい）。ストレージ費用はSnowflake側 |
| DBの BINARY / VARBINARY / BLOB 列 | 小さなファイル（〜1MB程度）、メタデータとのトランザクション整合性が最優先、単一DBで完結 | 大きいPDFを入れるとバックアップ・復元・コスト・ツール相性が悪い。**大量のPDFには不向き** |

- **PDF（文献）**: 再配布しない。原本はS3/ローカル、DBにはメタデータとハッシュだけ。Snowflakeのステージに置く場合も社内限定。
- **装置データ（CSV, 画像）**: S3＋メタデータ。大きいものはParquetにしてS3（Snowflake/Databricksから直接読む）。
- **レポートHTML**: `reports` テーブルにHTML本文（TEXT）としてDBに保持する（`exptree report save` / `list` / `show`）。ファイルは必要なら `--out` で書き出す。

## このリポジトリの実装（ローカル）

`src/exptree/blob.py` が**content-addressed**（内容のsha256で名前が決まる）ローカルストアを持つみょ。

```bash
PYTHONPATH=src python -m exptree.cli blob put path/to/file.pdf --root data/blobs
# -> {"uri": "blob://<sha256>.pdf", "sha256": "...", "bytes": 123, "mime": "application/pdf"}

PYTHONPATH=src python -m exptree.cli blob path blob://<sha256>.pdf --root data/blobs

# 実験記録にファイルを添付（自動でblobにコピーされ、filesにURIが入る）
PYTHONPATH=src python -m exptree.cli record projects/<case>/ledger.jsonl --hyp H1 \
    --measure "viscosity=4800 mPa·s" --verdict supported --lr 30 --file data/raw/run1.csv
```

- `blob://<sha256>[.ext]` → `data/blobs/<sha[:2]>/<sha>.<ext>` に保存
- `s3://` / `gs://` / `abfs://` のURIは**そのまま記録**（ローカルにはコピーしない）みょ
- 台帳レコードの `files` に `{uri, sha256, bytes, mime, name}` が入るみょ

## S3 + Snowflake に上げる場合の形

```
s3://<bucket>/exptree/<project>/<kind>/<sha256>.<ext>
  例: s3://lab-exp/exptree/surfactant-viscosity/raw/9f2c….csv
```

```sql
-- Snowflake: 外部ステージ（S3）
CREATE STORAGE INTEGRATION exp_s3
  TYPE = EXTERNAL_STAGE STORAGE_PROVIDER = 'S3'
  ENABLED = TRUE STORAGE_AWS_ROLE_ARN = 'arn:aws:iam::…:role/exp-s3'
  STORAGE_ALLOWED_LOCATIONS = ('s3://lab-exp/exptree/');
CREATE STAGE exp_raw URL = 's3://lab-exp/exptree/'
  STORAGE_INTEGRATION = exp_s3 DIRECTORY = (ENABLE = TRUE);
-- ファイル一覧はディレクトリ表で
SELECT * FROM DIRECTORY(@exp_raw);
```

- 権限: バケットは非公開。閲覧は**署名付きURL**（短期限）か、IAMロール経由のみ。Snowflakeは Storage Integration で読み取り専用。
- 台帳の `files[].uri` は `s3://…` に置き換えるだけで、DBスキーマは変えなくてよいみょ。

## 注意

- 文献PDFは著作権上、公開リポジトリ・公開バケットに置かないみょ
- 大きいファイルは `data/blobs/` を git 管理外にする（`.gitignore` 済み）みょ
- ハッシュで重複排除されるので、同じファイルを何度putしても1つしか増えないみょ
