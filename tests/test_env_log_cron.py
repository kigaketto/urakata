"""🧪 env差分・ログ要約・Cronのテスト。"""

import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

from kigaketto_urakata import cron_jp, env_diff, log_summary

JST = ZoneInfo("Asia/Tokyo")


class EnvDiffTest(unittest.TestCase):
    def test_missing_empty_extra(self):
        example = env_diff.parse_env_text("A=1\nB=2\nC=3\n")
        actual = env_diff.parse_env_text("A=secret-value\nB=\nD=extra-secret\n")
        diff = env_diff.diff_env(example, actual)
        self.assertEqual(diff.missing, ["C"])
        self.assertEqual(diff.empty, ["B"])
        self.assertEqual(diff.extra, ["D"])
        self.assertFalse(diff.ok)

    def test_values_never_shown(self):
        example = env_diff.parse_env_text("TOKEN=example\n")
        actual = env_diff.parse_env_text("TOKEN=super-secret-value\nOTHER=another-secret\n")
        text = env_diff.format_diff(env_diff.diff_env(example, actual))
        self.assertNotIn("super-secret-value", text)
        self.assertNotIn("another-secret", text)
        self.assertIn("OTHER", text)

    def test_quoted_empty_and_duplicates_and_export(self):
        parsed = env_diff.parse_env_text('export A=""\nA=1\n# コメント\n壊れた行\n')
        self.assertEqual(parsed.duplicates, ["A"])
        self.assertEqual(parsed.invalid_lines, [4])
        self.assertFalse(parsed.keys["A"])  # 💡 後勝ちで空ではない

    def test_ok(self):
        diff = env_diff.diff_env(
            env_diff.parse_env_text("A=\n"), env_diff.parse_env_text("A=1\n"))
        self.assertTrue(diff.ok)
        self.assertIn("差分なし", env_diff.format_diff(diff))


class LogSummaryTest(unittest.TestCase):
    LOG = (
        "2026-12-24 10:00:00 INFO start\n"
        "2026-12-24 10:01:00 ERROR connection failed id=123\n"
        "2026-12-24 10:02:00 ERROR connection failed id=456\n"
        "2026-12-24 10:03:00 WARN slow query\n"
        "2026-12-24 10:04:00 ERROR disk full\n"
    )

    def test_aggregate(self):
        summary = log_summary.summarize_log(self.LOG)
        self.assertEqual(summary.total_lines, 5)
        self.assertEqual(summary.error_lines, 3)
        self.assertEqual(summary.groups[0].count, 2)
        self.assertIn("2026-12-24 10:01:00", summary.groups[0].first_seen)
        self.assertIn("2026-12-24 10:02:00", summary.groups[0].last_seen)

    def test_warn_flag(self):
        summary = log_summary.summarize_log(self.LOG, include_warn=True)
        self.assertEqual(summary.error_lines, 4)

    def test_no_errors(self):
        summary = log_summary.summarize_log("INFO ok\n")
        self.assertIn("見つかりませんでした", log_summary.format_summary(summary))


class CronTest(unittest.TestCase):
    def test_weekday_business_hours(self):
        cron = cron_jp.parse_cron("*/15 9-17 * * 1-5")
        start = datetime(2026, 12, 24, 10, 7, tzinfo=JST)  # 💡 木曜
        runs = cron_jp.next_runs(cron, start, 3)
        self.assertEqual([r.strftime("%H:%M") for r in runs],
                         ["10:15", "10:30", "10:45"])
        self.assertIn("月曜〜金曜", cron_jp.describe_cron(cron))

    def test_weekend_skip(self):
        cron = cron_jp.parse_cron("0 9 * * 1-5")
        start = datetime(2026, 12, 25, 10, 0, tzinfo=JST)  # 💡 金曜
        runs = cron_jp.next_runs(cron, start, 1)
        self.assertEqual(runs[0].date().isoformat(), "2026-12-28")  # 💡 月曜

    def test_dom_dow_or(self):
        cron = cron_jp.parse_cron("0 0 1 * 1")  # 💡 毎月1日、または月曜
        start = datetime(2026, 12, 24, 0, 0, tzinfo=JST)
        runs = cron_jp.next_runs(cron, start, 2)
        self.assertEqual([r.date().isoformat() for r in runs],
                         ["2026-12-28", "2027-01-01"])

    def test_leap_day_and_names(self):
        cron = cron_jp.parse_cron("30 12 29 FEB *")
        start = datetime(2026, 1, 1, tzinfo=JST)
        runs = cron_jp.next_runs(cron, start, 1)
        self.assertEqual(runs[0].date().isoformat(), "2028-02-29")

    def test_sunday_seven(self):
        cron = cron_jp.parse_cron("0 0 * * 7")
        self.assertEqual(cron.weekdays, {0})

    def test_invalid(self):
        with self.assertRaises(ValueError):
            cron_jp.parse_cron("* * * *")
        with self.assertRaises(ValueError):
            cron_jp.parse_cron("61 * * * *")
        with self.assertRaises(ValueError):
            cron_jp.parse_cron("*/0 * * * *")


if __name__ == "__main__":
    unittest.main()
