"""🧪 detect（入力からの道具提案）のテスト。"""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from kigaketto_urakata import cli, detect


def tools(text, filename=""):
    return [item.tool for item in detect.detect(text, filename=filename)]


class DetectTest(unittest.TestCase):
    def test_cron(self):
        result = detect.detect("*/15 9-17 * * 1-5")
        self.assertEqual(result[0].tool, "cron")
        self.assertIn("cron '*/15 9-17 * * 1-5'", result[0].example)

    def test_env_masks_values(self):
        text = "API_KEY=supersecretvalue\nDEBUG=true\n"
        result = detect.detect(text)
        self.assertIn("env-diff", tools(text))
        shown = detect.format_suggestions(text, result)
        self.assertNotIn("supersecretvalue", shown)
        self.assertIn("API_KEY=***", shown)

    def test_json_and_package_json(self):
        self.assertIn("api-diff", tools('{"a": 1, "b": [2]}'))
        package = '{"name": "x", "dependencies": {"left-pad": "^1.0.0"}}'
        self.assertEqual(tools(package)[0], "dep-risk")

    def test_requirements(self):
        self.assertIn("dep-risk", tools("requests==2.32.0\nflask>=3.0\n"))

    def test_log_lines(self):
        text = ("2026-12-25 10:00:00 ERROR failed to connect\n"
                "2026-12-25 10:01:00 ERROR failed to connect\n")
        self.assertIn("log-summary", tools(text))

    def test_url_and_hostname(self):
        self.assertIn("watch", tools("https://example.com/api/items"))
        self.assertIn("api-diff", tools("https://example.com/api/items"))
        self.assertEqual(tools("example.com")[0], "watch")
        self.assertEqual(tools("example.com:8443")[0], "watch")
        self.assertIn("--port 8443", detect.detect("example.com:8443")[0].example)

    def test_url_secret_masked(self):
        text = "https://user:hunter2pass@example.com/api?token=abc123secret"
        shown = detect.format_suggestions(text, detect.detect(text))
        self.assertNotIn("hunter2pass", shown)
        self.assertNotIn("abc123secret", shown)

    def test_convert_inputs(self):
        for value in ("1700000000", "#3a7bd5", "150cm", "2026-01-01 12:00"):
            self.assertIn("convert", tools(value), value)

    def test_commit_lines(self):
        text = "feat: add detect\nfix(cli): mask secrets\n"
        self.assertIn("release-notes", tools(text))

    def test_filename_hint(self):
        self.assertIn("log-summary", tools("hello", filename="app.log"))
        self.assertIn("env-diff", tools("hello", filename=".env"))

    def test_secret_token_masked(self):
        text = "Authorization: Bearer abcdefghijklmnop"
        shown = detect.format_suggestions(text, detect.detect(text))
        self.assertNotIn("abcdefghijklmnop", shown)
        self.assertTrue(detect.contains_secret(text))

    def test_unknown_fallback_lists_all_tools(self):
        text = "ふつうの文章です"
        self.assertEqual(detect.detect(text), [])
        shown = detect.format_suggestions(text, [])
        self.assertIn("判定できませんでした", shown)
        for tool, _ in detect.ALL_TOOLS:
            self.assertIn(tool, shown)

    def test_empty_input(self):
        self.assertEqual(detect.detect("  \n"), [])


class DetectCliTest(unittest.TestCase):
    def run_cli(self, argv, stdin=""):
        buffer = io.StringIO()
        with mock.patch("sys.stdin", io.StringIO(stdin)):
            with contextlib.redirect_stdout(buffer):
                code = cli.main(argv)
        return code, buffer.getvalue()

    def test_argument_input(self):
        code, out = self.run_cli(["detect", "*/15 9-17 * * 1-5"])
        self.assertEqual(code, 0)
        self.assertIn("cron", out)
        self.assertIn("自動実行はしません", out)

    def test_stdin_input(self):
        code, out = self.run_cli(["detect"], stdin='{"a": 1}')
        self.assertEqual(code, 0)
        self.assertIn("api-diff", out)

    def test_file_input_and_json_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "app.log"
            path.write_text("ERROR boom\nERROR boom again\n", encoding="utf-8")
            code, out = self.run_cli(["detect", "--file", str(path), "--json"])
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertIn("log-summary",
                      [item["tool"] for item in payload["suggestions"]])
        self.assertIn("env-diff", payload["all_tools"])


if __name__ == "__main__":
    unittest.main()
