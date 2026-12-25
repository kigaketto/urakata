"""📌 kigaketto-urakata のコマンドライン入口。"""

from __future__ import annotations

import argparse
import dataclasses
import json
import sys
from datetime import datetime
from pathlib import Path

from . import __version__
from . import api_diff as api_diff_mod
from . import convert as convert_mod
from . import cron_jp
from . import dep_risk
from . import detect as detect_mod
from . import env_diff as env_diff_mod
from . import log_summary
from . import password_gen
from . import release_notes
from . import watch as watch_mod
from . import webhook_sink


# 📌 各サブコマンドの処理
def _cmd_env_diff(args: argparse.Namespace) -> int:
    example = env_diff_mod.parse_env_file(args.example)
    actual = env_diff_mod.parse_env_file(args.actual)
    diff = env_diff_mod.diff_env(example, actual)
    if args.json:
        print(json.dumps(dataclasses.asdict(diff), ensure_ascii=False, indent=2))
    else:
        print(env_diff_mod.format_diff(diff))
    return 0 if diff.ok else 1


def _cmd_log_summary(args: argparse.Namespace) -> int:
    text = Path(args.file).read_text(encoding="utf-8", errors="replace")
    summary = log_summary.summarize_log(text, include_warn=args.warn)
    print(log_summary.format_summary(summary, top=args.top))
    return 0


def _cmd_cron(args: argparse.Namespace) -> int:
    start = None
    if args.from_time:
        start = datetime.fromisoformat(args.from_time)
        if start.tzinfo is None:
            from zoneinfo import ZoneInfo
            start = start.replace(tzinfo=ZoneInfo(args.tz))
    print(cron_jp.format_cron(args.expr, tz_name=args.tz, count=args.count, start=start))
    return 0


def _cmd_api_diff(args: argparse.Namespace) -> int:
    if args.url:
        if not args.snapshot:
            print("❌ --url には --snapshot が必要です", file=sys.stderr)
            return 2
        current = api_diff_mod.fetch_json(args.url, timeout=args.timeout)
        snapshot_path = Path(args.snapshot)
        if not snapshot_path.exists():
            snapshot_path.write_text(
                json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            print(f"💾 スナップショットを新規保存しました: {snapshot_path}")
            return 0
        old = api_diff_mod.load_json_file(snapshot_path)
        diff = api_diff_mod.diff_json(old, current, include_values=args.values)
        print(api_diff_mod.format_diff(diff))
        if args.update:
            snapshot_path.write_text(
                json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            print(f"💾 スナップショットを更新しました: {snapshot_path}")
        return 0 if diff.ok else 1
    if not args.old or not args.new:
        print("❌ 旧JSONと新JSON、または --url と --snapshot を指定してください",
              file=sys.stderr)
        return 2
    old = api_diff_mod.load_json_file(args.old)
    new = api_diff_mod.load_json_file(args.new)
    diff = api_diff_mod.diff_json(old, new, include_values=args.values)
    print(api_diff_mod.format_diff(diff))
    return 0 if diff.ok else 1


def _cmd_watch(args: argparse.Namespace) -> int:
    use_tls = None
    if args.tls:
        use_tls = True
    elif args.no_tls:
        use_tls = False
    result = watch_mod.check_host(args.host, port=args.port,
                                  timeout=args.timeout, use_tls=use_tls)
    print(watch_mod.format_result(result))
    return 0 if result.ok else 1


def _cmd_release_notes(args: argparse.Namespace) -> int:
    if args.input:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(
            encoding="utf-8", errors="replace")
        commits = release_notes.parse_commit_text(text)
    else:
        commits = release_notes.commits_from_git(args.repo, args.range or "")
    notes = release_notes.generate_notes(commits, version=args.version or "",
                                         date=args.date or "")
    if args.output:
        Path(args.output).write_text(notes, encoding="utf-8")
        print(f"💾 書き出しました: {args.output}")
    else:
        print(notes, end="")
    return 0


def _cmd_dep_risk(args: argparse.Namespace) -> int:
    old = dep_risk.parse_deps(args.old)
    new = dep_risk.parse_deps(args.new)
    print(dep_risk.format_report(dep_risk.compare_deps(old, new)))
    return 0


def _cmd_password(args: argparse.Namespace) -> int:
    for _ in range(args.count):
        if args.words:
            print(password_gen.generate_passphrase(
                words=args.words, separator=args.separator,
                capitalize=args.capitalize, digit=args.digit))
        else:
            print(password_gen.generate_password(length=args.length,
                                                 symbols=args.symbols))
    return 0


def _cmd_convert(args: argparse.Namespace) -> int:
    print(convert_mod.convert_value(" ".join(args.value)))
    return 0


def _cmd_webhook(args: argparse.Namespace) -> int:
    if args.action == "serve":
        webhook_sink.serve(args.host, args.port, args.dir)
        return 0
    if args.action == "list":
        print(webhook_sink.format_list(webhook_sink.list_records(args.dir)))
        return 0
    if args.action == "show":
        record = webhook_sink.load_record(args.dir, args.id)
        print(json.dumps(record, ensure_ascii=False, indent=2))
        return 0
    if args.action == "replay":
        if not args.to:
            print("❌ replay には --to URL が必要です", file=sys.stderr)
            return 2
        record = webhook_sink.load_record(args.dir, args.id)
        status, body = webhook_sink.replay_record(record, args.to)
        print(f"↩️ 再送結果: HTTP {status}")
        if body:
            print(body[:2000])
        return 0 if status < 400 else 1
    if args.action == "diff":
        first = webhook_sink.load_record(args.dir, args.id)
        second = webhook_sink.load_record(args.dir, args.id2)
        print(webhook_sink.diff_records(first, second))
        return 0
    return 2


def _cmd_detect(args: argparse.Namespace) -> int:
    # 💡 文字列引数・ファイル・標準入力（- または省略）の順に読む
    filename = ""
    if args.file:
        filename = args.file
        text = Path(args.file).read_text(encoding="utf-8", errors="replace")
    elif args.value and args.value != ["-"]:
        text = " ".join(args.value)
    else:
        text = sys.stdin.read()
    suggestions = detect_mod.detect(text, filename=filename)
    if args.json:
        payload = {
            "preview": detect_mod.preview(text),
            "secret_masked": detect_mod.contains_secret(text),
            "suggestions": [dataclasses.asdict(item) for item in suggestions],
            "all_tools": [tool for tool, _ in detect_mod.ALL_TOOLS],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(detect_mod.format_suggestions(text, suggestions))
    return 0


def build_parser() -> argparse.ArgumentParser:
    """📌 引数パーサーを構築する。"""
    parser = argparse.ArgumentParser(
        prog="kigaketto-urakata",
        description="きがけっと うらかた — 開発・運用向け小さな道具箱（気が利く道具を、ポケットに。標準ライブラリのみ）",
    )
    parser.add_argument("--version", action="version",
                        version=f"kigaketto-urakata {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("env-diff", help=".env差分チェック（値は表示しない）")
    p.add_argument("example", help=".env.example のパス")
    p.add_argument("actual", help=".env のパス")
    p.add_argument("--json", action="store_true", help="JSON形式で出力")
    p.set_defaults(func=_cmd_env_diff)

    p = sub.add_parser("log-summary", help="ログのエラー行を集約")
    p.add_argument("file", help="ログファイル")
    p.add_argument("--top", type=int, default=20, help="表示する種類数（既定20）")
    p.add_argument("--warn", action="store_true", help="WARN行も含める")
    p.set_defaults(func=_cmd_log_summary)

    p = sub.add_parser("cron", help="Cron式の日本語化と次回実行時刻")
    p.add_argument("expr", help="Cron式（例: '*/15 9-17 * * 1-5'）")
    p.add_argument("--tz", default="Asia/Tokyo", help="タイムゾーン（既定 Asia/Tokyo）")
    p.add_argument("--count", type=int, default=10, help="表示件数（既定10）")
    p.add_argument("--from", dest="from_time", default="",
                   help="基準時刻（ISO形式、省略時は現在）")
    p.set_defaults(func=_cmd_cron)

    p = sub.add_parser("api-diff", help="JSON/APIレスポンスの差分検出")
    p.add_argument("old", nargs="?", help="旧JSONファイル")
    p.add_argument("new", nargs="?", help="新JSONファイル")
    p.add_argument("--url", default="", help="取得先URL（--snapshotと併用）")
    p.add_argument("--snapshot", default="", help="スナップショットJSONのパス")
    p.add_argument("--update", action="store_true",
                   help="比較後にスナップショットを更新する")
    p.add_argument("--values", action="store_true", help="値の変化も表示する")
    p.add_argument("--timeout", type=float, default=10.0, help="取得タイムアウト秒")
    p.set_defaults(func=_cmd_api_diff)

    p = sub.add_parser("watch", help="DNS・TCP・TLS証明書期限の確認")
    p.add_argument("host", help="ホスト名")
    p.add_argument("--port", type=int, default=443, help="ポート（既定443）")
    p.add_argument("--timeout", type=float, default=5.0, help="タイムアウト秒")
    p.add_argument("--tls", action="store_true", help="TLS確認を強制する")
    p.add_argument("--no-tls", action="store_true", help="TLS確認をしない")
    p.set_defaults(func=_cmd_watch)

    p = sub.add_parser("release-notes", help="リリースノート下書き生成")
    p.add_argument("--repo", default=".", help="gitリポジトリのパス（既定 .）")
    p.add_argument("--range", default="", help="git logの範囲（例: v0.1.0..HEAD）")
    p.add_argument("--input", default="",
                   help="コミット一覧テキスト（1行1件、- で標準入力）")
    p.add_argument("--version", default="", help="見出しに入れるバージョン")
    p.add_argument("--date", default="", help="見出しに入れる日付")
    p.add_argument("--output", default="", help="出力先ファイル（省略時は標準出力）")
    p.set_defaults(func=_cmd_release_notes)

    p = sub.add_parser("dep-risk", help="依存更新リスク一覧")
    p.add_argument("old", help="旧 package.json / requirements.txt")
    p.add_argument("new", help="新 package.json / requirements.txt")
    p.set_defaults(func=_cmd_dep_risk)

    p = sub.add_parser("password", help="読み間違えないパスワード生成")
    p.add_argument("--length", type=int, default=16, help="長さ（既定16）")
    p.add_argument("--symbols", action="store_true", help="記号を含める")
    p.add_argument("--count", type=int, default=1, help="生成個数（既定1）")
    p.add_argument("--words", type=int, default=0,
                   help="単語組み合わせ方式の単語数（指定時のみ有効）")
    p.add_argument("--separator", default="-", help="単語の区切り文字（既定 -）")
    p.add_argument("--capitalize", action="store_true", help="単語の先頭を大文字化")
    p.add_argument("--digit", action="store_true", help="末尾に数字を1文字付ける")
    p.set_defaults(func=_cmd_password)

    p = sub.add_parser("convert", help="1入力なんでも変換")
    p.add_argument("value", nargs="+", help="変換したい値（例: 1700000000、#3a7bd5、150cm）")
    p.set_defaults(func=_cmd_convert)

    p = sub.add_parser("webhook", help="ローカルWebhook受け皿")
    p.add_argument("action", choices=["serve", "list", "show", "replay", "diff"],
                   help="操作")
    p.add_argument("id", nargs="?", default="", help="対象レコードID（前方一致可）")
    p.add_argument("id2", nargs="?", default="", help="diffの比較先ID")
    p.add_argument("--host", default="127.0.0.1", help="待ち受けホスト（既定127.0.0.1）")
    p.add_argument("--port", type=int, default=8765, help="待ち受けポート（既定8765）")
    p.add_argument("--dir", default=webhook_sink.DEFAULT_DIR,
                   help=f"保存先ディレクトリ（既定 {webhook_sink.DEFAULT_DIR}）")
    p.add_argument("--to", default="", help="replayの再送先URL")
    p.set_defaults(func=_cmd_webhook)

    p = sub.add_parser("detect", help="入力内容から候補道具を提案（自動実行なし）")
    p.add_argument("value", nargs="*", help="判定したい文字列（- または省略で標準入力）")
    p.add_argument("--file", default="", help="判定したいファイルのパス")
    p.add_argument("--json", action="store_true", help="JSON形式で出力")
    p.set_defaults(func=_cmd_detect)

    return parser


def main(argv: list[str] | None = None) -> int:
    """📌 CLIの入口。"""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except FileNotFoundError as exc:
        print(f"❌ ファイルが見つかりません: {exc.filename or exc}", file=sys.stderr)
        return 2
    except (ValueError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
