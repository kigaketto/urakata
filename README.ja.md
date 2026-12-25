# きがけっと うらかた（Kigaketto Urakata）

[English](README.md) | [日本語](README.ja.md)

気が利く道具を、ポケットに。

開発・運用の「地味だけど困る」作業をまとめた、小さなCLI道具箱です。Python 3.12 の標準ライブラリのみで動作し、外部依存はありません。

## クイックスタート

プロジェクト直下で、モジュールとして実行します。

```bash
python -m kigaketto_urakata --help
python -m kigaketto_urakata --version
```

## 機能

### 1. .env差分チェッカー

`.env.example` と `.env` を比較し、欠落・空・余分のキーだけを表示します。**値は一切表示しません。** 差分があると終了コード1を返します（CI向け）。

```bash
python -m kigaketto_urakata env-diff .env.example .env
python -m kigaketto_urakata env-diff .env.example .env --json
```

### 2. ログ要約

エラー行（ERROR / FATAL / Exception など）を抽出し、日時や数値などの可変部分を伏せて重複集約します。初回・最終発生と件数順に表示します。

```bash
python -m kigaketto_urakata log-summary app.log
python -m kigaketto_urakata log-summary app.log --warn --top 10
```

### 3. Cron日本語変換

5フィールド形式（分 時 日 月 曜日）のCron式を日本語化し、次回実行時刻を表示します。日と曜日の両指定は標準CronのOR条件です。

```bash
python -m kigaketto_urakata cron '*/15 9-17 * * 1-5'
python -m kigaketto_urakata cron '0 0 29 2 *' --tz UTC --count 3
```

### 4. API差分モニター

JSONファイル同士、またはURL取得結果と保存スナップショットを比較し、キー増減・型変化を検出します。`--values` で値の変化も表示します。

```bash
python -m kigaketto_urakata api-diff old.json new.json
python -m kigaketto_urakata api-diff --url https://example.com/api --snapshot snap.json
python -m kigaketto_urakata api-diff --url https://example.com/api --snapshot snap.json --update
```

スナップショットが無い場合は初回として保存し、次回から比較します。

### 5. SSL・DNS・死活ウォッチャー

DNS解決、TCP接続（応答時間）、TLS証明書の期限と発行者を確認します。ポート443以外では `--tls` でTLS確認を強制、`--no-tls` で省略できます。

```bash
python -m kigaketto_urakata watch example.com
python -m kigaketto_urakata watch example.com --port 8443 --tls
```

### 6. GitHub Release下書き

`git log` またはコミット一覧テキストを Conventional Commits で分類し、Markdownのリリースノート下書きを生成します。破壊的変更（`!` や `BREAKING CHANGE`）は冒頭にまとめます。

```bash
python -m kigaketto_urakata release-notes --repo . --range v0.1.0..HEAD --version v0.2.0
git log --oneline | python -m kigaketto_urakata release-notes --input - --version v0.2.0
```

### 7. 依存更新リスク一覧

旧新2つの `package.json` / `requirements.txt` を比較し、メジャー／マイナー／パッチ更新などをリスク順に表示します。

```bash
python -m kigaketto_urakata dep-risk old/package.json package.json
python -m kigaketto_urakata dep-risk requirements-old.txt requirements.txt
```

### 8. 読み間違えないパスワード生成

`0/O`、`1/l/I` など紛らわしい文字を除外して生成します。単語組み合わせ方式（パスフレーズ）にも対応します。

```bash
python -m kigaketto_urakata password --length 20 --symbols --count 3
python -m kigaketto_urakata password --words 4 --digit
```

### 9. 1入力なんでも変換

入力を自動判定して、該当する変換をまとめて表示します。

```bash
python -m kigaketto_urakata convert 1700000000     # タイムスタンプ・進数・バイト
python -m kigaketto_urakata convert '#3a7bd5'      # HEX / RGB / HSL
python -m kigaketto_urakata convert 150cm          # 長さの単位換算
python -m kigaketto_urakata convert 500MB          # 容量の単位換算
python -m kigaketto_urakata convert '2026-01-01 12:00'  # 日時→タイムスタンプ
```

### 10. ローカルWebhook受け皿

ローカルHTTPサーバーでWebhookを受信・保存し、一覧・詳細・再送・差分ができます。

```bash
python -m kigaketto_urakata webhook serve --port 8765
python -m kigaketto_urakata webhook list
python -m kigaketto_urakata webhook show <ID>
python -m kigaketto_urakata webhook replay <ID> --to http://127.0.0.1:3000/hook
python -m kigaketto_urakata webhook diff <ID1> <ID2>
```

保存先は既定で `.kigaketto-webhooks/`（`--dir` で変更可）。IDは前方一致で指定できます。

### 11. 入力からの道具提案（detect）

入力の形（Cron式・.env形式・JSON・ログ行・URL・ホスト名など）を軽量判定し、候補道具と実行例コマンドを提示します。自動実行はせず、入力内容を外部送信・保存することもありません。秘密情報らしき部分は表示をマスクします。判定できない場合は全道具一覧（`--help`）へ誘導します。

```bash
python -m kigaketto_urakata detect '*/15 9-17 * * 1-5'
python -m kigaketto_urakata detect https://example.com/api/items
python -m kigaketto_urakata detect --file app.log
cat data.json | python -m kigaketto_urakata detect
python -m kigaketto_urakata detect example.com --json
```

考え方は、DevToysのSmart Detection（手元の内容から適合する道具を提案する仕組み）を参考にしました。文章・コード・素材の転用はありません。出典: https://github.com/DevToys-app/DevToys 、https://www.devtoys.app/doc/articles/extension-development/guidelines/UX/support-smart-detection.html

## 制限

- Cronは5フィールド形式のみ対応（秒フィールド、`@daily` などの別名は未対応）。タイムゾーンの夏時間で存在しない時刻は、壁時計時刻のまま表示します。
- ログ要約の集約は正規表現による簡易正規化です。複数行スタックトレースは行単位で扱います。
- 依存リスク判定はバージョン指定文字列の数値比較です。`^` や `>=` の解決結果（実際にインストールされる版）までは追いません。
- Webhook受け皿は開発用です。認証やTLSはないため、既定の `127.0.0.1` 待ち受けのまま使うことを推奨します。本文はテキストとして保存します。
- `detect` は形だけの軽量判定のため、提案が外れたり漏れたりすることがあります。マスクも簡易的なものなので、本物の秘密情報を貼り回らないでください。
- `watch` の証明書確認は標準の信頼ストアで検証します。自己署名証明書はTLS失敗として表示されます。

## 開発・テスト

```bash
python -m unittest discover -s tests -v
```

ネットワークを使うテストはローカルサーバーで代替しています。

## ライセンス

MIT License（`LICENSE` を参照）。
