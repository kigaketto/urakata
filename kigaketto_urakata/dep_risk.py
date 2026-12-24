"""📌 依存パッケージ更新のリスク分類。"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class DepChange:
    name: str
    old: str
    new: str
    kind: str  # 💡 major/minor/patch/prerelease/downgrade/added/removed/spec/unchanged

    @property
    def risk(self) -> str:
        return {
            "major": "🔴 高", "downgrade": "🔴 高",
            "minor": "🟡 中", "removed": "🟡 中", "spec": "🟡 中",
            "patch": "🟢 低", "prerelease": "🟢 低", "added": "🟢 低",
        }.get(self.kind, "⚪ なし")


@dataclass
class DepReport:
    changes: list[DepChange] = field(default_factory=list)
    unchanged: int = 0


def _parse_version(spec: str) -> tuple[int, ...] | None:
    """📌 バージョン指定から数値部分を取り出す。"""
    match = re.search(r"(\d+(?:\.\d+){0,3})", spec)
    if not match:
        return None
    return tuple(int(part) for part in match.group(1).split("."))


def classify_change(old: str, new: str) -> str:
    """📌 旧新バージョン指定から更新種別を判定する。"""
    if old == new:
        return "unchanged"
    old_v, new_v = _parse_version(old), _parse_version(new)
    if old_v is None or new_v is None:
        return "spec"
    padded_old = old_v + (0,) * (3 - len(old_v))
    padded_new = new_v + (0,) * (3 - len(new_v))
    if padded_new < padded_old:
        return "downgrade"
    if padded_new[0] != padded_old[0]:
        return "major"
    if padded_new[1] != padded_old[1]:
        return "minor"
    if padded_new[2] != padded_old[2]:
        return "patch"
    return "prerelease"  # 💡 数値が同じで表記だけ違う場合


def parse_package_json(text: str) -> dict[str, str]:
    """📌 package.jsonの依存関係を名前→バージョン指定で返す。"""
    data = json.loads(text)
    deps: dict[str, str] = {}
    for section in ("dependencies", "devDependencies", "peerDependencies",
                    "optionalDependencies"):
        for name, spec in (data.get(section) or {}).items():
            deps[name] = str(spec)
    return deps


def parse_requirements(text: str) -> dict[str, str]:
    """📌 requirements.txtの依存関係を名前→バージョン指定で返す。"""
    deps: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or line.startswith("-"):
            continue
        line = line.split(";", 1)[0].strip()  # 💡 環境マーカーを除く
        match = re.match(r"^([A-Za-z0-9_.-]+)(?:\[[^\]]*\])?\s*(.*)$", line)
        if match:
            name = re.sub(r"[-_.]+", "-", match.group(1)).lower()
            deps[name] = match.group(2).strip() or "(指定なし)"
    return deps


def parse_deps(path: str | Path) -> dict[str, str]:
    """📌 ファイル名から形式を判定して依存関係を読む。"""
    path = Path(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    if path.name == "package.json" or text.lstrip().startswith("{"):
        return parse_package_json(text)
    return parse_requirements(text)


def compare_deps(old: dict[str, str], new: dict[str, str]) -> DepReport:
    """📌 旧新の依存関係を比較する。"""
    report = DepReport()
    order = {"major": 0, "downgrade": 1, "minor": 2, "removed": 3,
             "spec": 4, "patch": 5, "prerelease": 6, "added": 7}
    for name in sorted(set(old) | set(new)):
        if name not in old:
            report.changes.append(DepChange(name, "-", new[name], "added"))
        elif name not in new:
            report.changes.append(DepChange(name, old[name], "-", "removed"))
        else:
            kind = classify_change(old[name], new[name])
            if kind == "unchanged":
                report.unchanged += 1
            else:
                report.changes.append(DepChange(name, old[name], new[name], kind))
    report.changes.sort(key=lambda c: (order.get(c.kind, 9), c.name))
    return report


def format_report(report: DepReport) -> str:
    """📌 比較結果を人間向けに整形する。"""
    if not report.changes:
        return f"✅ 依存関係に変化なし（{report.unchanged}件が同一）。"
    lines = [f"📦 変化{len(report.changes)}件 / 変化なし{report.unchanged}件"]
    kind_jp = {"major": "メジャー", "minor": "マイナー", "patch": "パッチ",
               "prerelease": "表記変更", "downgrade": "ダウングレード",
               "added": "追加", "removed": "削除", "spec": "指定変更"}
    for change in report.changes:
        lines.append(
            f"  {change.risk} {change.name}: {change.old} → {change.new}"
            f"（{kind_jp.get(change.kind, change.kind)}）"
        )
    return "\n".join(lines)
