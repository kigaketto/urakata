"""📌 1入力なんでも変換（日時・バイト・色・進数・単位）。"""

from __future__ import annotations

import colorsys
import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

# 📏 単位の換算表（基準単位への倍率）
_LENGTH = {"mm": 0.001, "cm": 0.01, "m": 1.0, "km": 1000.0,
           "in": 0.0254, "ft": 0.3048, "yd": 0.9144, "mi": 1609.344}
_WEIGHT = {"mg": 0.001, "g": 1.0, "kg": 1000.0, "t": 1_000_000.0,
           "oz": 28.349523125, "lb": 453.59237}
_TIME = {"ms": 0.001, "s": 1.0, "min": 60.0, "h": 3600.0, "day": 86400.0}
_BYTES = {"b": 1, "kb": 1000, "mb": 1000**2, "gb": 1000**3, "tb": 1000**4,
          "kib": 1024, "mib": 1024**2, "gib": 1024**3, "tib": 1024**4}
_UNIT_GROUPS = [("長さ", _LENGTH, "m"), ("重さ", _WEIGHT, "g"),
                ("時間", _TIME, "s"), ("容量", _BYTES, "b")]


def _fmt(number: float) -> str:
    """📌 数値を読みやすく整形する。"""
    if number == int(number) and abs(number) < 1e15:
        return f"{int(number):,}"
    return f"{number:,.6g}"


def human_bytes(num_bytes: float) -> str:
    """📌 バイト数を人間向け表記にする。"""
    value = float(num_bytes)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB", "PiB"):
        if abs(value) < 1024 or unit == "PiB":
            return f"{_fmt(value)} {unit}"
        value /= 1024
    return f"{_fmt(value)} PiB"


def _color_lines(red: int, green: int, blue: int) -> list[str]:
    """📌 RGBから色の各表記を作る。"""
    hue, lightness, saturation = colorsys.rgb_to_hls(red / 255, green / 255, blue / 255)
    return [
        "🎨 色:",
        f"  HEX: #{red:02x}{green:02x}{blue:02x}",
        f"  RGB: rgb({red}, {green}, {blue})",
        f"  HSL: hsl({hue * 360:.0f}, {saturation * 100:.0f}%, {lightness * 100:.0f}%)",
    ]


def _timestamp_lines(value: float) -> list[str]:
    """📌 Unixタイムスタンプとして解釈した表示を作る。"""
    seconds = value / 1000 if abs(value) >= 1e12 else value  # 💡 ミリ秒判定
    unit = "ミリ秒" if abs(value) >= 1e12 else "秒"
    try:
        moment_utc = datetime.fromtimestamp(seconds, tz=timezone.utc)
    except (OverflowError, OSError, ValueError):
        return []
    moment_jst = moment_utc.astimezone(ZoneInfo("Asia/Tokyo"))
    return [
        f"🕒 タイムスタンプ（{unit}として）:",
        f"  JST: {moment_jst:%Y-%m-%d %H:%M:%S}",
        f"  UTC: {moment_utc:%Y-%m-%d %H:%M:%S}",
    ]


def convert_value(raw: str) -> str:
    """📌 入力を自動判定して、該当する変換をすべて表示する。"""
    text = raw.strip()
    lines: list[str] = [f"🔄 入力: {text}"]

    # 🎨 色（#rrggbb / #rgb / rgb(...)）
    hex_match = re.fullmatch(r"#?([0-9a-fA-F]{6}|[0-9a-fA-F]{3})", text)
    rgb_match = re.fullmatch(r"rgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)", text, re.I)
    if rgb_match:
        r, g, b = (min(255, int(v)) for v in rgb_match.groups())
        lines += _color_lines(r, g, b)
        return "\n".join(lines)
    if hex_match and (text.startswith("#") or re.search(r"[a-fA-F]", text)):
        digits = hex_match.group(1)
        if len(digits) == 3:
            digits = "".join(c * 2 for c in digits)
        r, g, b = (int(digits[i:i + 2], 16) for i in (0, 2, 4))
        lines += _color_lines(r, g, b)
        return "\n".join(lines)

    # 📏 単位付き数値（150cm、2kg、500MB など）
    unit_match = re.fullmatch(r"([+-]?\d+(?:\.\d+)?)\s*([A-Za-z°]+)", text)
    # 💡 0xFF のような進数表記を単位付き数値と誤判定しない
    if unit_match and not re.fullmatch(r"0[xXbBoO][0-9a-fA-F]+", text):
        number = float(unit_match.group(1))
        unit = unit_match.group(2).lower()
        if unit in ("c", "°c", "f", "°f"):
            celsius = number if unit.endswith("c") else (number - 32) * 5 / 9
            fahrenheit = celsius * 9 / 5 + 32
            kelvin = celsius + 273.15
            lines += ["🌡️ 温度:", f"  {_fmt(celsius)} °C = {_fmt(fahrenheit)} °F = {_fmt(kelvin)} K"]
            return "\n".join(lines)
        for group_name, table, _base in _UNIT_GROUPS:
            if unit in table:
                base_value = number * table[unit]
                lines.append(f"📏 {group_name}:")
                for name, factor in table.items():
                    lines.append(f"  {_fmt(base_value / factor)} {name}")
                if group_name == "容量":
                    lines.append(f"  人間向け: {human_bytes(base_value)}")
                return "\n".join(lines)
        lines.append(f"❓ 未知の単位です: {unit_match.group(2)}")
        return "\n".join(lines)

    # 🔢 進数表記（0x / 0b / 0o）
    radix_match = re.fullmatch(r"0[xX]([0-9a-fA-F]+)|0[bB]([01]+)|0[oO]([0-7]+)", text)
    plain_number = re.fullmatch(r"[+-]?\d+(?:\.\d+)?", text)
    if radix_match or plain_number:
        if radix_match:
            if radix_match.group(1):
                value = int(radix_match.group(1), 16)
            elif radix_match.group(2):
                value = int(radix_match.group(2), 2)
            else:
                value = int(radix_match.group(3), 8)
            number = float(value)
        else:
            number = float(text)
            value = int(number) if number == int(number) else None
        if value is not None and value >= 0:
            lines += [
                "🔢 進数:",
                f"  10進数: {value:,}",
                f"  16進数: 0x{value:X}",
                f"  8進数: 0o{value:o}",
                f"  2進数: 0b{value:b}",
            ]
            lines.append(f"💾 バイト数として: {human_bytes(value)}")
        # 💡 タイムスタンプらしい範囲なら日時も表示する
        if 0 <= number <= 4_102_444_800 or 1e12 <= number <= 4_102_444_800_000:
            lines += _timestamp_lines(number)
        # 💡 秒数としての時間換算も添える
        if number >= 0:
            lines.append(
                f"⏱️ 秒数として: {_fmt(number / 60)}分 / {_fmt(number / 3600)}時間"
                f" / {_fmt(number / 86400)}日"
            )
        return "\n".join(lines)

    # 📅 日時文字列 → タイムスタンプ
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            moment = datetime.strptime(text, fmt).replace(tzinfo=ZoneInfo("Asia/Tokyo"))
        except ValueError:
            continue
        lines += [
            "🕒 日時（JSTとして）:",
            f"  Unix秒: {int(moment.timestamp()):,}",
            f"  Unixミリ秒: {int(moment.timestamp() * 1000):,}",
            f"  UTC: {moment.astimezone(timezone.utc):%Y-%m-%d %H:%M:%S}",
        ]
        return "\n".join(lines)

    lines.append("❓ 解釈できませんでした。数値、#色、150cm、2026-01-01 12:00 などを指定してください。")
    return "\n".join(lines)
