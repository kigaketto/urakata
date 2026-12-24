"""🧪 Webhook受け皿・死活確認・CLIのテスト（ローカルサーバー使用）。"""

import contextlib
import io
import json
import socket
import tempfile
import threading
import unittest
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from kigaketto_urakata import cli, watch, webhook_sink


class WebhookStoreTest(unittest.TestCase):
    def test_save_list_load_diff(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = webhook_sink.save_record(
                tmp, "POST", "/hook", {"Content-Type": "application/json"},
                b'{"a": 1}')
            second = webhook_sink.save_record(
                tmp, "POST", "/hook", {"Content-Type": "application/json"},
                b'{"a": 2, "b": "x"}')
            records = webhook_sink.list_records(tmp)
            self.assertEqual(len(records), 2)
            loaded = webhook_sink.load_record(tmp, first["id"])
            self.assertEqual(loaded["id"], first["id"])
            diff = webhook_sink.diff_records(first, second)
            self.assertIn("body.b", diff)
            self.assertIn("body.a", diff)


class WebhookServerTest(unittest.TestCase):
    def test_serve_receive_and_replay(self):
        received: list[bytes] = []

        class CaptureHandler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                pass

            def do_POST(self):
                length = int(self.headers.get("Content-Length") or 0)
                received.append(self.rfile.read(length))
                self.send_response(201)
                self.end_headers()
                self.wfile.write(b"created")

        capture = ThreadingHTTPServer(("127.0.0.1", 0), CaptureHandler)
        capture_thread = threading.Thread(target=capture.serve_forever, daemon=True)
        capture_thread.start()
        with tempfile.TemporaryDirectory() as tmp:
            server = webhook_sink.make_server("127.0.0.1", 0, tmp)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                port = server.server_address[1]
                request = urllib.request.Request(
                    f"http://127.0.0.1:{port}/events?x=1",
                    data=b'{"hello": "world"}',
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(request, timeout=5) as response:
                    payload = json.loads(response.read())
                self.assertTrue(payload["ok"])
                record = webhook_sink.load_record(tmp, payload["id"])
                self.assertEqual(record["path"], "/events?x=1")
                self.assertEqual(record["body_json"], {"hello": "world"})
                status, body = webhook_sink.replay_record(
                    record, f"http://127.0.0.1:{capture.server_address[1]}/again")
                self.assertEqual(status, 201)
                self.assertEqual(body, "created")
                self.assertEqual(received, [b'{"hello": "world"}'])
            finally:
                server.shutdown()
                server.server_close()
                capture.shutdown()
                capture.server_close()


class WatchTest(unittest.TestCase):
    def test_localhost_tcp(self):
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        port = listener.getsockname()[1]
        try:
            result = watch.check_host("127.0.0.1", port=port, timeout=2,
                                      use_tls=False)
        finally:
            listener.close()
        self.assertTrue(result.tcp_ok)
        self.assertTrue(result.ok)
        self.assertIn("TCP接続OK", watch.format_result(result))

    def test_unreachable(self):
        # 💡 閉じているポートへの接続失敗を確認する
        probe = socket.socket()
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
        probe.close()
        result = watch.check_host("127.0.0.1", port=port, timeout=2, use_tls=False)
        self.assertFalse(result.ok)


class CliTest(unittest.TestCase):
    def run_cli(self, argv):
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = cli.main(argv)
        return code, buffer.getvalue()

    def test_cron_convert_password(self):
        code, out = self.run_cli(["cron", "0 9 * * 1-5", "--count", "2"])
        self.assertEqual(code, 0)
        self.assertIn("月曜〜金曜", out)
        code, out = self.run_cli(["convert", "255"])
        self.assertEqual(code, 0)
        self.assertIn("0xFF", out)
        code, out = self.run_cli(["password", "--length", "12", "--count", "2"])
        self.assertEqual(code, 0)
        self.assertEqual(len(out.strip().splitlines()), 2)

    def test_env_diff_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            example = Path(tmp) / ".env.example"
            actual = Path(tmp) / ".env"
            example.write_text("A=1\nB=2\n", encoding="utf-8")
            actual.write_text("A=secret\n", encoding="utf-8")
            code, out = self.run_cli(["env-diff", str(example), str(actual)])
            self.assertEqual(code, 1)
            self.assertIn("欠落", out)
            self.assertNotIn("secret", out)
            actual.write_text("A=secret\nB=secret2\n", encoding="utf-8")
            code, _ = self.run_cli(["env-diff", str(example), str(actual)])
            self.assertEqual(code, 0)

    def test_api_diff_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = Path(tmp) / "old.json"
            new = Path(tmp) / "new.json"
            old.write_text('{"a": 1}', encoding="utf-8")
            new.write_text('{"a": 1, "b": 2}', encoding="utf-8")
            code, out = self.run_cli(["api-diff", str(old), str(new)])
            self.assertEqual(code, 1)
            self.assertIn("$.b", out)


if __name__ == "__main__":
    unittest.main()
