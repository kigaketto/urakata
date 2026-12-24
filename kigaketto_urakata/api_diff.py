"""📌 JSON/APIレスポンスの差分検出。"""

from __future__ import annotations

import json
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


def type_name(value: Any) -> str:
    """📌 JSON値の型名を返す。"""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


@dataclass
class JsonDiff:
    added: list[str] = field(default_factory=list)        # 💡 新側にだけあるパス
    removed: list[str] = field(default_factory=list)      # 💡 旧側にだけあるパス
    type_changed: list[str] = field(default_factory=list)
    value_changed: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not (self.added or self.removed or self.type_changed or self.value_changed)


def diff_json(old: Any, new: Any, path: str = "$",
              include_values: bool = False, diff: JsonDiff | None = None) -> JsonDiff:
    """📌 2つのJSON値を再帰比較する。"""
    if diff is None:
        diff = JsonDiff()
    old_type, new_type = type_name(old), type_name(new)
    if old_type != new_type:
        diff.type_changed.append(f"{path}: {old_type} → {new_type}")
        return diff
    if isinstance(old, dict):
        for key in sorted(set(new) - set(old)):
            diff.added.append(f"{path}.{key}（{type_name(new[key])}）")
        for key in sorted(set(old) - set(new)):
            diff.removed.append(f"{path}.{key}（{type_name(old[key])}）")
        for key in sorted(set(old) & set(new)):
            diff_json(old[key], new[key], f"{path}.{key}", include_values, diff)
    elif isinstance(old, list):
        if len(old) != len(new):
            diff.value_changed.append(f"{path}: 要素数 {len(old)} → {len(new)}")
        for index, (old_item, new_item) in enumerate(zip(old, new)):
            diff_json(old_item, new_item, f"{path}[{index}]", include_values, diff)
    elif include_values and old != new:
        diff.value_changed.append(f"{path}: {old!r} → {new!r}")
    return diff


def format_diff(diff: JsonDiff) -> str:
    """📌 差分を人間向けに整形する。"""
    if diff.ok:
        return "✅ 差分なし: キー構成と型は一致しています。"
    lines: list[str] = []
    if diff.added:
        lines.append(f"➕ 追加キー（{len(diff.added)}件）:")
        lines += [f"  {item}" for item in diff.added]
    if diff.removed:
        lines.append(f"➖ 削除キー（{len(diff.removed)}件）:")
        lines += [f"  {item}" for item in diff.removed]
    if diff.type_changed:
        lines.append(f"🔀 型変化（{len(diff.type_changed)}件）:")
        lines += [f"  {item}" for item in diff.type_changed]
    if diff.value_changed:
        lines.append(f"✏️ 値・要素数の変化（{len(diff.value_changed)}件）:")
        lines += [f"  {item}" for item in diff.value_changed]
    return "\n".join(lines)


def load_json_file(path: str | Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def fetch_json(url: str, timeout: float = 10.0) -> Any:
    """📌 URLからJSONを取得する。"""
    request = urllib.request.Request(
        url, headers={"Accept": "application/json", "User-Agent": "kigaketto-urakata/0.1.0"}
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8", errors="replace"))
