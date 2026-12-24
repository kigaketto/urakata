"""📌 .env差分チェッカー（値は一切保持・表示しない）。"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

# 🔐 キー名として認める形式
_KEY_RE = re.compile(r"^(?:export\s+)?([A-Za-z_][A-Za-z0-9_.-]*)\s*=(.*)$")


@dataclass
class EnvFile:
    # 💡 値そのものは持たず、空かどうかだけを持つ
    keys: dict[str, bool] = field(default_factory=dict)  # 💡 キー名 → 空ならTrue
    duplicates: list[str] = field(default_factory=list)
    invalid_lines: list[int] = field(default_factory=list)


@dataclass
class EnvDiff:
    missing: list[str] = field(default_factory=list)   # 💡 exampleにあるが実ファイルにない
    empty: list[str] = field(default_factory=list)     # 💡 実ファイルで値が空
    extra: list[str] = field(default_factory=list)     # 💡 実ファイルにだけある
    duplicates: list[str] = field(default_factory=list)
    invalid_lines: list[int] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not (self.missing or self.empty or self.extra or self.duplicates)


def parse_env_text(text: str) -> EnvFile:
    """📌 .env形式のテキストを解析する。値は空判定にだけ使い、保持しない。"""
    result = EnvFile()
    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        match = _KEY_RE.match(line)
        if not match:
            result.invalid_lines.append(lineno)
            continue
        key, value = match.group(1), match.group(2).strip()
        # 💡 クォートだけの値も空として扱う
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1].strip()
        # 💡 インラインコメントは値の一部として扱い、空判定には影響させない
        if key in result.keys and key not in result.duplicates:
            result.duplicates.append(key)
        result.keys[key] = value == ""
    return result


def parse_env_file(path: str | Path) -> EnvFile:
    return parse_env_text(Path(path).read_text(encoding="utf-8", errors="replace"))


def diff_env(example: EnvFile, actual: EnvFile) -> EnvDiff:
    """📌 exampleと実ファイルを比較する。"""
    return EnvDiff(
        missing=sorted(set(example.keys) - set(actual.keys)),
        empty=sorted(k for k, is_empty in actual.keys.items() if is_empty),
        extra=sorted(set(actual.keys) - set(example.keys)),
        duplicates=sorted(set(example.duplicates) | set(actual.duplicates)),
        invalid_lines=sorted(set(example.invalid_lines) | set(actual.invalid_lines)),
    )


def format_diff(diff: EnvDiff) -> str:
    """📌 差分を人間向けに整形する（キー名のみ）。"""
    lines: list[str] = []
    if diff.ok and not diff.invalid_lines:
        return "✅ 差分なし: 必要なキーはすべて揃っていて、空の値もありません。"
    if diff.missing:
        lines.append(f"❌ 欠落（{len(diff.missing)}件）: " + ", ".join(diff.missing))
    if diff.empty:
        lines.append(f"⚠️ 空の値（{len(diff.empty)}件）: " + ", ".join(diff.empty))
    if diff.extra:
        lines.append(f"➕ 余分（{len(diff.extra)}件）: " + ", ".join(diff.extra))
    if diff.duplicates:
        lines.append(f"🔁 重複定義（{len(diff.duplicates)}件）: " + ", ".join(diff.duplicates))
    if diff.invalid_lines:
        nums = ", ".join(str(n) for n in diff.invalid_lines)
        lines.append(f"❓ 解析できない行: {nums}")
    return "\n".join(lines)
