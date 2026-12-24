"""📌 ログ要約（エラー行の抽出と重複集約）。"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# 🚨 エラーとみなすキーワード
_ERROR_RE = re.compile(
    r"\b(ERROR|FATAL|CRITICAL|SEVERE|PANIC|Exception|Traceback|FAILED|FAILURE)\b"
    r"|\[error\]|level=error|\"level\"\s*:\s*\"error\"",
    re.IGNORECASE,
)
# 🕒 行頭付近の日時らしき文字列
_TIMESTAMP_RE = re.compile(
    r"\d{4}[-/]\d{2}[-/]\d{2}[ T]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?(?:Z|[+-]\d{2}:?\d{2})?"
    r"|\d{2}:\d{2}:\d{2}(?:[.,]\d+)?"
)


@dataclass
class LogGroup:
    template: str
    count: int = 0
    first_seen: str = ""
    last_seen: str = ""
    first_line: int = 0
    last_line: int = 0


@dataclass
class LogSummary:
    total_lines: int = 0
    error_lines: int = 0
    groups: list[LogGroup] = field(default_factory=list)


def normalize(line: str) -> str:
    """📌 可変部分（日時・数値・ID等）を伏せて集約用テンプレートにする。"""
    text = _TIMESTAMP_RE.sub("<time>", line.strip())
    text = re.sub(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F-]{27,}\b", "<uuid>", text)
    text = re.sub(r"\b0x[0-9a-fA-F]+\b", "<hex>", text)
    text = re.sub(r"\b\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?\b", "<ip>", text)
    text = re.sub(r"\b\d+(?:\.\d+)?\b", "<num>", text)
    text = re.sub(r"\s+", " ", text)
    return text[:300]


def summarize_log(text: str, include_warn: bool = False) -> LogSummary:
    """📌 ログ本文からエラー行を抽出して集約する。"""
    pattern = _ERROR_RE
    if include_warn:
        pattern = re.compile(_ERROR_RE.pattern + r"|\b(WARN|WARNING)\b", re.IGNORECASE)
    summary = LogSummary()
    groups: dict[str, LogGroup] = {}
    for lineno, line in enumerate(text.splitlines(), start=1):
        summary.total_lines += 1
        if not pattern.search(line):
            continue
        summary.error_lines += 1
        ts_match = _TIMESTAMP_RE.search(line)
        stamp = ts_match.group(0) if ts_match else f"行{lineno}"
        template = normalize(line)
        group = groups.get(template)
        if group is None:
            group = LogGroup(template=template, first_seen=stamp, first_line=lineno)
            groups[template] = group
        group.count += 1
        group.last_seen = stamp
        group.last_line = lineno
    summary.groups = sorted(groups.values(), key=lambda g: (-g.count, g.first_line))
    return summary


def format_summary(summary: LogSummary, top: int = 20) -> str:
    """📌 要約を人間向けに整形する。"""
    lines = [
        f"📄 全{summary.total_lines}行中、エラー行は{summary.error_lines}行"
        f"（{len(summary.groups)}種類）"
    ]
    if not summary.groups:
        lines.append("✅ エラー行は見つかりませんでした。")
        return "\n".join(lines)
    for group in summary.groups[:top]:
        lines.append(
            f"  ×{group.count}  初回: {group.first_seen} / 最終: {group.last_seen}"
        )
        lines.append(f"      {group.template}")
    if len(summary.groups) > top:
        lines.append(f"  …他{len(summary.groups) - top}種類（--topで表示件数を変更）")
    return "\n".join(lines)
