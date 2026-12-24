"""📌 SSL・DNS・死活ウォッチャー。"""

from __future__ import annotations

import socket
import ssl
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class WatchResult:
    host: str
    port: int
    dns: list[str] = field(default_factory=list)
    dns_error: str = ""
    tcp_ok: bool = False
    tcp_ms: float | None = None
    tcp_error: str = ""
    tls_ok: bool | None = None  # 💡 NoneはTLS確認をしていない
    cert_expires: datetime | None = None
    cert_days_left: int | None = None
    cert_issuer: str = ""
    tls_error: str = ""

    @property
    def ok(self) -> bool:
        if self.dns_error or not self.tcp_ok:
            return False
        if self.tls_ok is False:
            return False
        if self.cert_days_left is not None and self.cert_days_left < 0:
            return False
        return True


def check_host(host: str, port: int = 443, timeout: float = 5.0,
               use_tls: bool | None = None) -> WatchResult:
    """📌 DNS解決・TCP接続・TLS証明書期限を確認する。"""
    if use_tls is None:
        use_tls = port == 443
    result = WatchResult(host=host, port=port)
    # 🌐 DNS解決
    try:
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
        result.dns = sorted({info[4][0] for info in infos})
    except OSError as exc:
        result.dns_error = str(exc)
        return result
    # 🔌 TCP接続と応答時間
    started = time.monotonic()
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            result.tcp_ok = True
            result.tcp_ms = (time.monotonic() - started) * 1000
            if use_tls:
                _check_tls(sock, host, result)
    except OSError as exc:
        result.tcp_error = str(exc)
        if use_tls and result.tls_ok is None and result.tcp_ok:
            result.tls_ok = False
    return result


def _check_tls(sock: socket.socket, host: str, result: WatchResult) -> None:
    """📌 接続済みソケット上でTLSハンドシェイクと証明書確認を行う。"""
    context = ssl.create_default_context()
    try:
        with context.wrap_socket(sock, server_hostname=host) as tls_sock:
            cert = tls_sock.getpeercert()
        result.tls_ok = True
        not_after = cert.get("notAfter", "")
        if not_after:
            expires = datetime.strptime(not_after, "%b %d %H:%M:%S %Y %Z")
            expires = expires.replace(tzinfo=timezone.utc)
            result.cert_expires = expires
            result.cert_days_left = (expires - datetime.now(timezone.utc)).days
        issuer = dict(x[0] for x in cert.get("issuer", ()))
        result.cert_issuer = issuer.get("organizationName") or issuer.get("commonName", "")
    except (ssl.SSLError, OSError, ValueError) as exc:
        result.tls_ok = False
        result.tls_error = str(exc)


def format_result(result: WatchResult) -> str:
    """📌 確認結果を人間向けに整形する。"""
    lines = [f"🔎 {result.host}:{result.port}"]
    if result.dns_error:
        lines.append(f"  ❌ DNS解決失敗: {result.dns_error}")
        return "\n".join(lines)
    lines.append(f"  🌐 DNS: {', '.join(result.dns)}")
    if result.tcp_ok:
        lines.append(f"  ✅ TCP接続OK（{result.tcp_ms:.0f}ms）")
    else:
        lines.append(f"  ❌ TCP接続失敗: {result.tcp_error}")
    if result.tls_ok is True:
        lines.append("  🔐 TLSハンドシェイクOK")
        if result.cert_expires:
            days = result.cert_days_left
            mark = "❌" if days is not None and days < 0 else "⚠️" if days is not None and days < 14 else "📅"
            lines.append(
                f"  {mark} 証明書期限: {result.cert_expires:%Y-%m-%d}（残り{days}日）"
            )
        if result.cert_issuer:
            lines.append(f"  🏢 発行者: {result.cert_issuer}")
    elif result.tls_ok is False:
        lines.append(f"  ❌ TLS失敗: {result.tls_error or result.tcp_error}")
    return "\n".join(lines)
