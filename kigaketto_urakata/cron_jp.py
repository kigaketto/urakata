"""📌 Cron式の日本語化と次回実行時刻の計算。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

_MONTH_NAMES = {
    "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
    "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12,
}
_DOW_NAMES = {"SUN": 0, "MON": 1, "TUE": 2, "WED": 3, "THU": 4, "FRI": 5, "SAT": 6}
_DOW_JP = ["日", "月", "火", "水", "木", "金", "土"]  # 💡 0=日曜


@dataclass
class CronExpr:
    minutes: set[int]
    hours: set[int]
    days: set[int]      # 💡 日（1-31）
    months: set[int]
    weekdays: set[int]  # 💡 曜日（0-6、0=日曜）
    day_restricted: bool
    weekday_restricted: bool
    raw: str


def _parse_field(
    field: str, lo: int, hi: int, names: dict[str, int] | None = None
) -> set[int]:
    """📌 1フィールド（*/n、a-b、a-b/n、a,b 形式）を値の集合にする。"""
    names = names or {}
    values: set[int] = set()

    def to_int(token: str) -> int:
        upper = token.upper()
        if upper in names:
            return names[upper]
        try:
            return int(token)
        except ValueError:
            raise ValueError(f"Cron式の値が不正です: {token}") from None

    for part in field.split(","):
        part = part.strip()
        if not part:
            raise ValueError(f"Cron式のフィールドが空です: {field}")
        step = 1
        base = part
        if "/" in part:
            base, step_text = part.split("/", 1)
            step = to_int(step_text)
            if step <= 0:
                raise ValueError(f"Cron式のステップが不正です: {part}")
        if base in ("*", "?"):
            start, end = lo, hi
        elif "-" in base:
            start_text, end_text = base.split("-", 1)
            start, end = to_int(start_text), to_int(end_text)
        else:
            start = end = to_int(base)
            if "/" in part:
                end = hi  # 💡 「5/15」は5から上限まで15ごと
        if not (lo <= start <= hi and lo <= end <= hi) or start > end:
            raise ValueError(f"Cron式の範囲が不正です: {part}（{lo}-{hi}）")
        values.update(range(start, end + 1, step))
    return values


def parse_cron(expr: str) -> CronExpr:
    """📌 5フィールド形式（分 時 日 月 曜日）のCron式を解析する。"""
    fields = expr.strip().split()
    if len(fields) != 5:
        raise ValueError(
            f"Cron式は5フィールド（分 時 日 月 曜日）で指定してください: {expr!r}"
        )
    minute_f, hour_f, day_f, month_f, dow_f = fields
    weekdays = _parse_field(dow_f, 0, 7, _DOW_NAMES)
    weekdays = {0 if d == 7 else d for d in weekdays}  # 💡 7も日曜
    return CronExpr(
        minutes=_parse_field(minute_f, 0, 59),
        hours=_parse_field(hour_f, 0, 23),
        days=_parse_field(day_f, 1, 31),
        months=_parse_field(month_f, 1, 12, _MONTH_NAMES),
        weekdays=weekdays,
        day_restricted=day_f not in ("*", "?"),
        weekday_restricted=dow_f not in ("*", "?"),
        raw=expr.strip(),
    )


def _describe_values(values: set[int], unit: str, full: set[int]) -> str:
    """📌 値の集合を短い日本語にする。"""
    if values == full:
        return f"毎{unit}"
    ordered = sorted(values)
    # 💡 等間隔なら「n分ごと」形式にする
    if len(ordered) >= 3:
        diffs = {b - a for a, b in zip(ordered, ordered[1:])}
        if len(diffs) == 1:
            step = diffs.pop()
            if ordered[0] == min(full):
                return f"{step}{unit}ごと"
    # 💡 連続範囲なら「a〜b」形式にする
    if ordered == list(range(ordered[0], ordered[-1] + 1)) and len(ordered) >= 3:
        return f"{ordered[0]}〜{ordered[-1]}{unit}"
    return "・".join(f"{v}{unit}" for v in ordered)


def describe_cron(cron: CronExpr) -> str:
    """📌 Cron式を日本語の説明文にする。"""
    minute = _describe_values(cron.minutes, "分", set(range(60)))
    hour = _describe_values(cron.hours, "時", set(range(24)))
    month = _describe_values(cron.months, "月", set(range(1, 13)))
    if cron.day_restricted:
        day = _describe_values(cron.days, "日", set(range(1, 32)))
    else:
        day = "毎日"
    if cron.weekday_restricted:
        ordered = sorted(cron.weekdays)
        if ordered == list(range(ordered[0], ordered[-1] + 1)) and len(ordered) >= 3:
            weekday = f"{_DOW_JP[ordered[0]]}曜〜{_DOW_JP[ordered[-1]]}曜"
        else:
            weekday = "・".join(f"{_DOW_JP[d]}曜" for d in ordered)
    else:
        weekday = "曜日指定なし"
    # 💡 日と曜日の両指定はOR条件になる点を明示する
    if cron.day_restricted and cron.weekday_restricted:
        when = f"{month}の{day}、または{weekday}"
    elif cron.weekday_restricted:
        when = f"{month}の{weekday}"
    elif cron.day_restricted:
        when = f"{month}の{day}"
    else:
        when = f"{month}・{day}"
    if minute.endswith("ごと") and hour == "毎時":
        return f"{when}、{minute}に実行"
    return f"{when}、{hour}の{minute}に実行"


def _day_matches(cron: CronExpr, day: date) -> bool:
    """📌 その日がCron条件に合うか判定する。"""
    if day.month not in cron.months:
        return False
    cron_dow = (day.weekday() + 1) % 7  # 💡 Pythonの月曜=0を日曜=0へ変換
    day_ok = day.day in cron.days
    dow_ok = cron_dow in cron.weekdays
    if cron.day_restricted and cron.weekday_restricted:
        return day_ok or dow_ok  # 💡 標準CronのOR条件
    if cron.day_restricted:
        return day_ok
    if cron.weekday_restricted:
        return dow_ok
    return True


def next_runs(
    cron: CronExpr, start: datetime, count: int = 10
) -> list[datetime]:
    """📌 startより後の実行時刻をcount件計算する（startのタイムゾーンで）。"""
    if start.tzinfo is None:
        raise ValueError("開始時刻にはタイムゾーンが必要です")
    times = sorted(time(h, m) for h in cron.hours for m in cron.minutes)
    results: list[datetime] = []
    day = start.date()
    # 💡 閏日指定でも見つかるよう最大で約8年先まで探す
    for _ in range(366 * 8):
        if _day_matches(cron, day):
            for t in times:
                candidate = datetime.combine(day, t, tzinfo=start.tzinfo)
                if candidate > start:
                    results.append(candidate)
                    if len(results) >= count:
                        return results
        day += timedelta(days=1)
    return results


def format_cron(expr: str, tz_name: str = "Asia/Tokyo", count: int = 10,
                start: datetime | None = None) -> str:
    """📌 説明と次回実行時刻の一覧を整形する。"""
    cron = parse_cron(expr)
    tz = ZoneInfo(tz_name)
    base = start.astimezone(tz) if start else datetime.now(tz)
    lines = [f"🕒 {cron.raw}", f"📝 {describe_cron(cron)}（{tz_name}）", "⏭️ 次回実行:"]
    for run in next_runs(cron, base, count):
        weekday = _DOW_JP[(run.weekday() + 1) % 7]
        lines.append(f"  {run:%Y-%m-%d}（{weekday}）{run:%H:%M}")
    return "\n".join(lines)
