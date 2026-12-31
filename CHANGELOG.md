# 変更履歴

## [Unreleased]

- ドキュメントを日本語正本へ統一した: `CONTRIBUTING.md` は日本語版を正本ファイル名、英語版を `.en.md` とし、言語切替・参照リンクを更新した（旧 `.ja.md` は廃止）

- READMEを日本語正本へ統一した（日本語: `README.md`、英語: `README.en.md`）。

- 依存関係の安定化として、実行時依存なしのままビルド依存setuptoolsを84.2.1へ固定し、`requirements.lock.txt`と一致検査（`scripts/check_dependencies.py`）を追加した。CIにロック導入と`pip-audit`によるロック監査を追加し、Dependabotは週次・minor/patchグループ化（majorは個別）へそろえ、更新・戻し手順をCONTRIBUTINGへ明記した。

- `detect`: 入力内容（文字列引数・ファイル・標準入力）から候補道具と実行例を提案するサブコマンドを追加し、版をv0.2.0へ上げた。Cron式・.env形式・JSON・ログ行・URL・ホスト名等を軽量判定し、自動実行はしない。秘密情報らしき入力は表示をマスクし、入力内容は外部送信・保存しない。判定不能時は全道具一覧へ誘導する。考え方はDevToysのSmart Detectionを参考にした（出典: https://github.com/DevToys-app/DevToys 、https://www.devtoys.app/doc/articles/extension-development/guidelines/UX/support-smart-detection.html 。文章・コード・素材の転用なし）。

- イシュー・プルリクエスト運用を全リポジトリ共通の形へ統一した（小さい話題ごとにイシューを一つ作成し、節目ごとにメモコメントを残す。イシューテンプレート3種、PRテンプレート、ラベル体系、CONTRIBUTINGの明記）。

- READMEを英日二本立てにした（README.md / README.ja.md）。

- CIに最小権限・同時実行制御（キャンセルはPRのみ）・タイムアウト、テスト0件素通り防止、秘密情報とブランド表記の混入スキャン（検出値はログへ出さない）、Dependabot（週次）を追加。
- Releaseはタグ形式とタグrefへの限定、チェックアウト先とタグの一致、版表記の追随とCHANGELOG節の事前確認、成果物欠落時の失敗、既存Releaseの上書き禁止、同時実行制御とタイムアウトを追加。
- Python 3.12／3.13／3.14で検証し、全ファイルの構文確認を追加。

## v0.1.0（2026-12-24）

きがけっと うらかた（Kigaketto Urakata）の初回リリース。
気が利く道具を、ポケットに。

- `env-diff`: .env差分チェッカー（値は表示しない）
- `log-summary`: ログのエラー行抽出と重複集約
- `cron`: Cron式の日本語化と次回実行時刻の計算
- `api-diff`: JSON/APIレスポンスのキー増減・型変化検出
- `watch`: DNS・TCP・TLS証明書期限の確認
- `release-notes`: Conventional Commits分類によるリリースノート下書き生成
- `dep-risk`: package.json / requirements.txt の依存更新リスク一覧
- `password`: 読み間違えないパスワード・パスフレーズ生成
- `convert`: タイムスタンプ・色・進数・単位の1入力変換
- `webhook`: ローカルWebhook受け皿（受信・保存・一覧・再送・差分）
- Python 3.12 標準ライブラリのみ、外部依存なし
