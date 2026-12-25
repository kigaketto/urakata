# 変更履歴

## [Unreleased]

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
