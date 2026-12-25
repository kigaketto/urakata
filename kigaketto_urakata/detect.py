"""🔍 入力内容から候補道具を提案する（自動実行はしない）。

💡 入力の形だけを軽量判定し、外部送信・保存は一切しない。
💡 考え方は DevToys の Smart Detection を参考にした（文章・コードの転用なし）。
"""

from __future__ import annotations

import json
import re
import shlex
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit

from . import cron_jp

# 📌 全道具の一覧（判定不能時の誘導用）
ALL_TOOLS: list[tuple[str, str]] = [
    ("env-diff", ".env差分チェック（値は表示しない）"),
    ("log-summary", "ログのエラー行を集約"),
    ("cron", "Cron式の日本語化と次回実行時刻"),
    ("api-diff", "JSON/APIレスポンスの差分検出"),
    ("watch", "DNS・TCP・TLS証明書期限の確認"),
    ("release-notes", "リリースノート下書き生成"),
    ("dep-risk", "依存更新リスク一覧"),
    ("password", "読み間違えないパスワード生成"),
    ("convert", "1入力なんでも変換"),
    ("webhook", "ローカルWebhook受け皿"),
]

_BASE = "python -m kigaketto_urakata"

# 🔐 秘密情報らしきキー名
_SECRET_KEY = (
    r"(?:password|passwd|secret|token|api[_-]?key|access[_-]?key|"
    r"private[_-]?key|auth|credential|session|cookie)"
)
# 🔐 秘密情報らしき値の形
_SECRET_VALUE_PATTERNS = [
    re.compile(r"-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"),
    re.compile(r"(?i)\b(?:bearer|basic)\s+[A-Za-z0-9._~+/=-]{8,}"),
]


@dataclass
class Suggestion:
    """📌 候補道具1件。"""

    tool: str
    reason: str
    example: str
    score: int = 0


def contains_secret(text: str) -> bool:
    """🔐 秘密情報らしき文字列を含むか判定する。"""
    if any(pattern.search(text) for pattern in _SECRET_VALUE_PATTERNS):
        return True
    if re.search(rf"(?im)^\s*(?:export\s+)?[A-Z0-9_]*{_SECRET_KEY}[A-Z0-9_]*\s*=\s*\S+", text):
        return True
    if re.search(rf'(?i)"[^"]*{_SECRET_KEY}[^"]*"\s*:\s*"[^"]+"', text):
        return True
    # 💡 URLの認証情報・秘密らしきクエリも対象にする
    if re.search(r"://[^/\s:@]+:[^/\s@]+@", text):
        return True
    return bool(re.search(rf"(?i)[?&][^=&\s]*{_SECRET_KEY}[^=&\s]*=[^&\s]+", text))


def _mask_url(match: re.Match[str]) -> str:
    """🔐 URL内の認証情報と秘密らしきクエリ値を伏せる。"""
    url = match.group(0)
    try:
        parts = urlsplit(url)
    except ValueError:
        return "***"
    host = parts.hostname or ""
    if parts.port:
        host = f"{host}:{parts.port}"
    query = re.sub(
        rf"(?i)([^=&]*{_SECRET_KEY}[^=&]*=)[^&]*", r"\1***", parts.query
    )
    return urlunsplit((parts.scheme, host, parts.path, query, ""))


def mask_secrets(text: str) -> str:
    """🔐 表示用に秘密情報らしき部分を伏せる。"""
    masked = text
    # 💡 秘密鍵ブロックは全体を伏せる
    masked = re.sub(
        r"-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----.*?(?:-----END (?:[A-Z ]+ )?PRIVATE KEY-----|$)",
        "***（秘密鍵）",
        masked,
        flags=re.S,
    )
    masked = re.sub(r"https?://[^\s'\"]+", _mask_url, masked)
    # 💡 .env形式の値はキー名によらず伏せる（env-diffと同じ方針）
    masked = re.sub(
        r"(?m)^(\s*(?:export\s+)?[A-Za-z_][A-Za-z0-9_]*\s*=(?!=)\s*)\S.*$",
        r"\1***",
        masked,
    )
    # 💡 JSONの秘密らしきキー値は伏せる
    masked = re.sub(
        rf'(?i)("[^"]*{_SECRET_KEY}[^"]*"\s*:\s*)"[^"]*"',
        r'\1"***"',
        masked,
    )
    # 💡 Bearer等の値を先に伏せる（後段のキー名マスクで値が残らないように）
    for pattern in _SECRET_VALUE_PATTERNS[1:]:
        masked = pattern.sub("***", masked)
    masked = re.sub(
        rf"(?i)\b([A-Za-z0-9_-]*{_SECRET_KEY}[A-Za-z0-9_-]*\s*[:=]\s*)\S+",
        r"\1***",
        masked,
    )
    # 💡 長い16進文字列も鍵らしきものとして伏せる
    masked = re.sub(r"\b[0-9a-fA-F]{32,}\b", "***", masked)
    return masked


def preview(text: str, limit: int = 80) -> str:
    """📌 マスク済みの短いプレビューを作る。"""
    lines = [line.strip() for line in mask_secrets(text).splitlines() if line.strip()]
    if not lines:
        return "（空の入力）"
    head = lines[0]
    if len(head) > limit:
        head = head[:limit] + "…"
    if len(lines) > 1:
        head += f"（全{len(lines)}行）"
    return head


# 📌 各形式の軽量判定
def _is_cron(text: str) -> bool:
    """🕒 5フィールドCron式として読めるか判定する。"""
    if "\n" in text.strip():
        return False
    try:
        cron_jp.parse_cron(text.strip())
    except ValueError:
        return False
    # 💡 数字5個だけの並びはCron式と断定しない（区切り記号を含む場合のみ）
    return any(ch in text for ch in "*/,-") or text.strip().count("*") > 0


def _env_lines(text: str) -> int:
    """📌 .env形式らしい行数を数える。"""
    count = 0
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        # 💡 requirements.txtの == や >= を.env形式と誤判定しない
        if re.fullmatch(r"(?:export\s+)?[A-Za-z_][A-Za-z0-9_]*\s*=(?!=).*", stripped):
            count += 1
    return count


def _log_lines(text: str) -> int:
    """📌 ログ行らしい行数を数える。"""
    pattern = re.compile(
        r"(?i)\b(?:ERROR|FATAL|WARN(?:ING)?|INFO|DEBUG|TRACE|Exception|Traceback)\b"
        r"|\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}\b"
    )
    # 💡 DEBUG=true のような.env行はログ行と数えない
    return sum(
        1 for line in text.splitlines()
        if pattern.search(line)
        and not re.fullmatch(
            r"\s*(?:export\s+)?[A-Za-z_][A-Za-z0-9_]*\s*=(?!=).*", line)
    )


def _commit_lines(text: str) -> int:
    """📌 Conventional Commitsらしい行数を数える。"""
    pattern = re.compile(
        r"^(?:[0-9a-f]{7,40}\s+)?(?:feat|fix|docs|style|refactor|perf|test|"
        r"build|ci|chore|revert)(?:\([^)]*\))?!?:\s+\S",
        re.M,
    )
    return len(pattern.findall(text))


def _requirement_lines(text: str) -> int:
    """📌 requirements.txt形式らしい行数を数える。"""
    count = 0
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if re.fullmatch(
            r"[A-Za-z0-9_.-]+(?:\[[^\]]*\])?\s*(?:===?|>=?|<=?|~=|!=)\s*\S+",
            stripped,
        ):
            count += 1
    return count


_HOST_RE = re.compile(
    r"(?=.{1,253}$)(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+"
    r"[A-Za-z]{2,63}"
)
_IP_RE = re.compile(r"(?:\d{1,3}\.){3}\d{1,3}")


def detect(text: str, filename: str = "") -> list[Suggestion]:
    """🔍 入力の形から候補道具を点数順に返す（自動実行はしない）。"""
    stripped = text.strip()
    name = filename.replace("\\", "/").rsplit("/", 1)[-1].lower()
    found: dict[str, Suggestion] = {}

    def add(tool: str, reason: str, example: str, score: int) -> None:
        # 💡 同じ道具は最も確からしい提案だけ残す
        if tool not in found or score > found[tool].score:
            found[tool] = Suggestion(tool, reason, example, score)

    if not stripped and not name:
        return []

    # 📌 ファイル名からの判定
    if name == ".env" or name.startswith(".env."):
        add("env-diff", ".env形式のファイル名です",
            f"{_BASE} env-diff .env.example .env", 90)
    elif name.endswith(".log"):
        add("log-summary", "ログファイル名です",
            f"{_BASE} log-summary {shlex.quote(filename)}", 90)
    elif name == "package.json":
        add("dep-risk", "package.jsonです",
            f"{_BASE} dep-risk old/package.json package.json", 90)
    elif name.startswith("requirements") and name.endswith(".txt"):
        add("dep-risk", "requirements.txtです",
            f"{_BASE} dep-risk requirements-old.txt requirements.txt", 90)
    elif name.endswith(".json"):
        add("api-diff", "JSONファイル名です",
            f"{_BASE} api-diff old.json new.json", 70)

    # 🕒 Cron式
    if _is_cron(stripped):
        add("cron", "5フィールドのCron式として読めます",
            f"{_BASE} cron {shlex.quote(stripped)}", 95)

    # 🌐 URL
    url_match = re.fullmatch(r"https?://[^\s'\"]+", stripped)
    if url_match:
        safe_url = mask_secrets(stripped)
        host = urlsplit(stripped).hostname or ""
        if host:
            add("watch", "URLのホストのDNS・TCP・TLS期限を確認できます",
                f"{_BASE} watch {shlex.quote(host)}", 80)
        add("api-diff", "URL取得結果とスナップショットを比較できます",
            f"{_BASE} api-diff --url {shlex.quote(safe_url)} --snapshot snap.json",
            75 if re.search(r"(?i)/api\b|\.json\b", stripped) else 55)
        if re.search(r"(?i)webhook|/hook\b", stripped):
            add("webhook", "WebhookらしいURLです（受け皿はローカルで起動）",
                f"{_BASE} webhook serve --port 8765", 60)

    # 🖥️ ホスト名・IPアドレス
    host_candidate = stripped.split(":")[0] if re.fullmatch(r"[\w.-]+:\d+", stripped) else stripped
    if "\n" not in stripped and (_HOST_RE.fullmatch(host_candidate)
                                  or _IP_RE.fullmatch(host_candidate)):
        port = stripped.rsplit(":", 1)[1] if re.fullmatch(r"[\w.-]+:\d+", stripped) else ""
        example = f"{_BASE} watch {shlex.quote(host_candidate)}"
        if port:
            example += f" --port {port}"
        add("watch", "ホスト名・IPアドレスらしい入力です", example, 85)

    # 📦 JSON
    if stripped[:1] in "{[":
        try:
            parsed = json.loads(stripped)
        except (ValueError, RecursionError):
            parsed = None
        if parsed is not None:
            add("api-diff", "JSONとして読めます（キー増減・型変化の比較）",
                f"{_BASE} api-diff old.json new.json", 85)
            if isinstance(parsed, dict) and (
                "dependencies" in parsed or "devDependencies" in parsed
            ):
                add("dep-risk", "依存関係を含むJSON（package.jsonらしい形）です",
                    f"{_BASE} dep-risk old/package.json package.json", 92)
            if isinstance(parsed, dict) and any(
                key in parsed for key in ("event", "type", "payload", "webhook")
            ):
                add("webhook", "イベント通知らしいJSONです（受信の保存・再送）",
                    f"{_BASE} webhook list", 45)

    # 🔐 .env形式
    env_count = _env_lines(stripped)
    total_lines = len([line for line in stripped.splitlines() if line.strip()])
    if env_count >= 2 or (env_count == 1 and total_lines == 1
                          and re.search(r"[A-Z_]{2,}=", stripped)):
        add("env-diff", ".env形式（KEY=値）の行があります。値は表示されません",
            f"{_BASE} env-diff .env.example .env", 88)

    # 📦 requirements.txt形式
    if _requirement_lines(stripped) >= 1 and env_count == 0:
        add("dep-risk", "requirements.txt形式（名前とバージョン指定）です",
            f"{_BASE} dep-risk requirements-old.txt requirements.txt", 82)

    # 📜 ログ行
    log_count = _log_lines(stripped)
    if log_count >= 1 and (total_lines >= 2 or log_count >= 1
                           and re.search(r"(?i)\b(?:ERROR|FATAL|Exception|Traceback)\b",
                                         stripped)):
        example = f"{_BASE} log-summary {shlex.quote(filename or 'app.log')}"
        add("log-summary", "ログ行（レベル・日時・例外）らしい入力です",
            example, 84 if total_lines >= 2 else 72)

    # 📝 コミット一覧
    if _commit_lines(stripped) >= 1:
        add("release-notes", "Conventional Commitsらしい行があります",
            f"{_BASE} release-notes --input - --version v0.2.0", 86)

    # 🔄 数値・色・単位・日時（convertが扱う形）
    if "\n" not in stripped and re.fullmatch(
        r"[+-]?\d+(?:\.\d+)?|0[xXbBoO][0-9a-fA-F]+|#[0-9a-fA-F]{3,8}"
        r"|rgb\([^)]*\)|[+-]?\d+(?:\.\d+)?\s*[A-Za-z°]+"
        r"|\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2})?)?",
        stripped,
    ) and not _HOST_RE.fullmatch(stripped):
        add("convert", "数値・色・単位・日時として変換できます",
            f"{_BASE} convert {shlex.quote(stripped)}", 78)

    # 🔑 秘密情報らしき入力は、作り直し用に生成道具も添える
    if contains_secret(stripped):
        add("password", "秘密情報らしき入力です（表示はマスク済み。作り直し用）",
            f"{_BASE} password --length 20 --symbols", 40)

    return sorted(found.values(), key=lambda item: -item.score)


def format_suggestions(text: str, suggestions: list[Suggestion]) -> str:
    """📌 候補一覧を表示用に整形する。"""
    lines = [f"🔍 入力プレビュー: {preview(text)}"]
    if contains_secret(text):
        lines.append("🔐 秘密情報らしき部分はマスクして表示しています。"
                     "入力内容は外部送信・保存しません。")
    if not suggestions:
        lines.append("❓ 判定できませんでした。入力の形（Cron式・JSON・URL・"
                     "ホスト名・ログ行・.env形式など）を確認してください。")
        lines.append("🧰 全道具一覧（--help でも確認できます）:")
        for tool, description in ALL_TOOLS:
            lines.append(f"  {tool}: {description}")
        return "\n".join(lines)
    lines.append("🧰 候補道具（自動実行はしません。実行例を参考にどうぞ）:")
    for index, suggestion in enumerate(suggestions, 1):
        lines.append(f"{index}. {suggestion.tool} — {suggestion.reason}")
        lines.append(f"   例: {suggestion.example}")
    lines.append("💡 他の道具は --help の全道具一覧から確認できます。")
    return "\n".join(lines)
