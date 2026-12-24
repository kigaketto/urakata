"""📌 ローカルWebhook受け皿（受信・保存・一覧・再生・差分）。"""

from __future__ import annotations

import json
import secrets
import urllib.request
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .api_diff import diff_json, format_diff

DEFAULT_DIR = ".kigaketto-webhooks"
# 🚫 再送時に引き継がないヘッダー
_SKIP_HEADERS = {"host", "content-length", "connection"}


def _record_path(store_dir: Path, record_id: str) -> Path:
    return store_dir / f"{record_id}.json"


def save_record(store_dir: str | Path, method: str, path: str,
                headers: dict[str, str], body: bytes) -> dict[str, Any]:
    """📌 受信内容をJSONファイルとして保存する。"""
    store = Path(store_dir)
    store.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    record_id = now.strftime("%Y%m%dT%H%M%S") + "-" + secrets.token_hex(3)
    body_text = body.decode("utf-8", errors="replace")
    try:
        body_json: Any = json.loads(body_text) if body_text.strip() else None
    except json.JSONDecodeError:
        body_json = None
    record = {
        "id": record_id,
        "received_at": now.isoformat(),
        "method": method,
        "path": path,
        "headers": headers,
        "body": body_text,
        "body_json": body_json,
    }
    _record_path(store, record_id).write_text(
        json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return record


def list_records(store_dir: str | Path) -> list[dict[str, Any]]:
    """📌 保存済みレコードを古い順に返す。"""
    store = Path(store_dir)
    if not store.exists():
        return []
    records = []
    for path in sorted(store.glob("*.json")):
        try:
            records.append(json.loads(path.read_text(encoding="utf-8")))
        except (json.JSONDecodeError, OSError):
            continue
    return records


def load_record(store_dir: str | Path, record_id: str) -> dict[str, Any]:
    """📌 ID（前方一致可）でレコードを読む。"""
    matches = [r for r in list_records(store_dir) if r["id"].startswith(record_id)]
    if not matches:
        raise FileNotFoundError(f"レコードが見つかりません: {record_id}")
    if len(matches) > 1:
        raise ValueError(f"IDが曖昧です（{len(matches)}件一致）: {record_id}")
    return matches[0]


def format_list(records: list[dict[str, Any]]) -> str:
    """📌 レコード一覧を整形する。"""
    if not records:
        return "📭 保存済みWebhookはありません。"
    lines = [f"📬 保存済みWebhook: {len(records)}件"]
    for record in records:
        lines.append(
            f"  {record['id']}  {record['received_at']}  "
            f"{record['method']} {record['path']}  ({len(record['body'])}文字)"
        )
    return "\n".join(lines)


def replay_record(record: dict[str, Any], target_url: str,
                  timeout: float = 10.0) -> tuple[int, str]:
    """📌 保存済みWebhookを指定URLへ再送し、ステータスと応答本文を返す。"""
    headers = {k: v for k, v in record["headers"].items()
               if k.lower() not in _SKIP_HEADERS}
    request = urllib.request.Request(
        target_url,
        data=record["body"].encode("utf-8") if record["body"] else None,
        headers=headers,
        method=record["method"],
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", errors="replace")


def diff_records(first: dict[str, Any], second: dict[str, Any]) -> str:
    """📌 2件のレコードの差分を表示する。"""
    lines = [f"🔍 {first['id']} → {second['id']}"]
    if first["method"] != second["method"]:
        lines.append(f"  メソッド: {first['method']} → {second['method']}")
    if first["path"] != second["path"]:
        lines.append(f"  パス: {first['path']} → {second['path']}")
    header_diff = diff_json(
        {k.lower(): v for k, v in first["headers"].items()},
        {k.lower(): v for k, v in second["headers"].items()},
        path="headers", include_values=True,
    )
    if not header_diff.ok:
        lines.append("  ヘッダー差分:")
        lines += ["  " + line for line in format_diff(header_diff).splitlines()]
    if first["body_json"] is not None and second["body_json"] is not None:
        body_diff = diff_json(first["body_json"], second["body_json"],
                              path="body", include_values=True)
        lines.append("  本文（JSON）差分:")
        lines += ["  " + line for line in format_diff(body_diff).splitlines()]
    elif first["body"] != second["body"]:
        lines.append("  本文が異なります（JSONではないため詳細差分は省略）")
    if len(lines) == 1:
        lines.append("  ✅ 差分なし")
    return "\n".join(lines)


def make_server(host: str, port: int, store_dir: str | Path) -> ThreadingHTTPServer:
    """📌 Webhook受信サーバーを作る（起動は呼び出し側）。"""

    class Handler(BaseHTTPRequestHandler):
        # 💡 アクセスログは標準エラーへ出さず、受信時だけ表示する
        def log_message(self, format: str, *args: Any) -> None:
            pass

        def _handle(self) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else b""
            record = save_record(
                store_dir, self.command, self.path,
                {k: v for k, v in self.headers.items()}, body,
            )
            print(f"📬 受信: {record['id']} {self.command} {self.path}", flush=True)
            payload = json.dumps({"ok": True, "id": record["id"]}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        do_GET = _handle
        do_POST = _handle
        do_PUT = _handle
        do_PATCH = _handle
        do_DELETE = _handle

    return ThreadingHTTPServer((host, port), Handler)


def serve(host: str, port: int, store_dir: str | Path) -> None:
    """📌 Webhook受信サーバーを起動し続ける（Ctrl+Cで終了）。"""
    server = make_server(host, port, store_dir)
    print(f"🪝 Webhook受け皿を起動: http://{host}:{port}/ （保存先: {store_dir}、Ctrl+Cで終了）")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n👋 終了しました。")
    finally:
        server.server_close()
