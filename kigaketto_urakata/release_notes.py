"""📌 Conventional Commits分類によるリリースノート下書き生成。"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

# 🏷️ 種別ごとの日本語見出し（表示順）
CATEGORIES: list[tuple[str, str]] = [
    ("feat", "✨ 新機能"),
    ("fix", "🐛 バグ修正"),
    ("perf", "⚡ パフォーマンス改善"),
    ("refactor", "♻️ リファクタリング"),
    ("docs", "📚 ドキュメント"),
    ("test", "🧪 テスト"),
    ("build", "🏗️ ビルド"),
    ("ci", "🤖 CI"),
    ("style", "🎨 スタイル"),
    ("chore", "🧹 その他作業"),
    ("revert", "⏪ 取り消し"),
]
_KNOWN = {name for name, _ in CATEGORIES}
_COMMIT_RE = re.compile(
    r"^(?P<type>[A-Za-z]+)(?:\((?P<scope>[^)]+)\))?(?P<bang>!)?:\s*(?P<subject>.+)$"
)
_HASH_RE = re.compile(r"^([0-9a-f]{7,40})[\s\t]+(.*)$")


@dataclass
class Commit:
    subject: str
    body: str = ""
    hash: str = ""


@dataclass
class Classified:
    category: str
    scope: str
    subject: str
    breaking: bool = False
    hash: str = ""


def classify(commit: Commit) -> Classified:
    """📌 1コミットをConventional Commitsとして分類する。"""
    subject = commit.subject.strip()
    commit_hash = commit.hash
    if not commit_hash:
        hash_match = _HASH_RE.match(subject)
        if hash_match:
            commit_hash, subject = hash_match.group(1)[:7], hash_match.group(2)
    match = _COMMIT_RE.match(subject)
    breaking = "BREAKING CHANGE" in commit.body or "BREAKING-CHANGE" in commit.body
    if match and match.group("type").lower() in _KNOWN:
        return Classified(
            category=match.group("type").lower(),
            scope=match.group("scope") or "",
            subject=match.group("subject").strip(),
            breaking=breaking or bool(match.group("bang")),
            hash=commit_hash,
        )
    return Classified(category="other", scope="", subject=subject,
                      breaking=breaking, hash=commit_hash)


def parse_commit_text(text: str) -> list[Commit]:
    """📌 1行1コミット形式のテキストを解析する。"""
    commits = []
    for line in text.splitlines():
        line = line.strip()
        if line:
            commits.append(Commit(subject=line))
    return commits


def commits_from_git(repo: str | Path = ".", rev_range: str = "") -> list[Commit]:
    """📌 git logからコミット一覧を取得する。"""
    command = ["git", "-C", str(repo), "log", "--no-merges",
               "--pretty=format:%h%x09%s%x09%b%x1e"]
    if rev_range:
        command.append(rev_range)
    completed = subprocess.run(command, capture_output=True, text=True, check=False)
    if completed.returncode != 0:
        raise RuntimeError(f"git logに失敗しました: {completed.stderr.strip()}")
    commits = []
    for record in completed.stdout.split("\x1e"):
        record = record.strip("\n")
        if not record.strip():
            continue
        parts = record.split("\t", 2)
        commits.append(Commit(
            hash=parts[0].strip(),
            subject=parts[1].strip() if len(parts) > 1 else "",
            body=parts[2] if len(parts) > 2 else "",
        ))
    return commits


def generate_notes(commits: list[Commit], version: str = "",
                   date: str = "") -> str:
    """📌 分類済みコミットからMarkdownのリリースノートを生成する。"""
    classified = [classify(c) for c in commits]
    title = f"## {version}" if version else "## リリースノート"
    if date:
        title += f"（{date}）"
    lines = [title, ""]
    breaking = [c for c in classified if c.breaking]
    if breaking:
        lines.append("### ⚠️ 破壊的変更")
        lines += [_format_line(c) for c in breaking]
        lines.append("")
    for category, heading in CATEGORIES + [("other", "📦 その他")]:
        items = [c for c in classified if c.category == category]
        if not items:
            continue
        lines.append(f"### {heading}")
        lines += [_format_line(c) for c in items]
        lines.append("")
    if not classified:
        lines.append("（対象コミットがありません）")
    return "\n".join(lines).rstrip() + "\n"


def _format_line(item: Classified) -> str:
    scope = f"**{item.scope}**: " if item.scope else ""
    suffix = f"（{item.hash}）" if item.hash else ""
    return f"- {scope}{item.subject}{suffix}"
