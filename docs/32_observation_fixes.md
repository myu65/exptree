# 32. 観察セッションから直したもの（設備チェック・空応答・停止判定・round別 review）

wpu の exptree セッションを1ターンずつ手で回して観察した記録（`sim-lab/obs/wpu.log`, `wpu_report.html`）から、
ツール側の穴を直したみょ。

## 直したこと

| # | 観察 | 対応 |
|---|---|---|
| 1 | ラボの断り文が「指定できる条件」として真因の因子（鎖延長剤添加時間 4分/18分、外部循環戻り温度 20℃/32℃）を列挙 | SYS プロンプトで**断り文に条件の値を書かない**（装置・試料・期間だけ）。実装: `sim-lab/llm_lab.py` |
| 2 | 依頼前の設備チェックがない（水分計なしで1回無駄） | `equipment:`（tree）と `needs:`（葉）を追加、`exptree lab` コマンド、lint `needs_unavailable` |
| 3 | 空応答（observations 空）でも update が記録される | `update --obs "haze=3.97;sd=0.1"` で観測値を必須化。空なら警告して記録しない |
| 4 | root P 0.86・実験4回で advise が `stop_lean` | `lean_stop` は root P がほぼ決まったとき（≥0.8 / ≤0.2 / 閾値）だけ |
| 5 | review の round2・3 が0件（3回見直しが1回で終わる） | `review --round N` で**観点別に1パスずつ**（1=分解 / 2=検証可能性 / 3=重み） |
| 6 | 低 prior の葉（0.04）から実験が始まる | `prioritize` が先頭葉の prior < 0.10 を警告 |
| 7 | ラボの JSON が壊れて `ok=false`（内部エラー） | 1回だけ JSON 修復リトライ。駄目なら「言い換えて再送」を促す |

## HTML レポート

`sim-lab/obs_report.py` が観察ログ（`obs/<case>.log`）から
「ターンごとの依頼とラボの返答（実施／実施不可／内部エラー）＋ここでこれができてれば」の1ページ HTML を作るみょ。
`sim-lab/obs/wpu_report.html` が実物みょ。
