"""HTTP: GET /status for the panel (LAN only, by the firewall) and GET /health for the outside watch (through the tunnel)."""

from __future__ import annotations

import hmac
import json
import logging
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable

log = logging.getLogger(__name__)


def make_handler(status: Callable[[], dict], health_token: str, alive: Callable[[], bool] = lambda: True) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        server_version = "charmlab-status"
        sys_version = ""
        timeout = 10  # a client that went away without closing does not hold a thread

        def _send(self, code: int, body: bytes = b"", kind: str = "text/plain; charset=utf-8") -> None:
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802 (http.server naming)
            path = self.path.split("?", 1)[0]
            if path == "/status":
                self._send(503) if not alive() else self._send(200, json.dumps(status(), ensure_ascii=False).encode(), "application/json; charset=utf-8")
            elif path == "/health":
                given = self.headers.get("X-Charmlab-Token", "")
                ok = bool(health_token) and hmac.compare_digest(given.encode(), health_token.encode())
                self._send(404) if not ok else self._send(200, b"ok") if alive() else self._send(503)
            else:
                self._send(404)

        do_HEAD = do_GET

        def log_message(self, fmt: str, *args: object) -> None:
            log.debug("%s %s", self.address_string(), fmt % args)

    return Handler


def serve(listen: str, port: int, status: Callable[[], dict], health_token: str, alive: Callable[[], bool]) -> ThreadingHTTPServer:
    httpd = ThreadingHTTPServer((listen, port), make_handler(status, health_token, alive))
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, name="http", daemon=True).start()
    log.info("HTTP on %s:%s", listen, port)
    return httpd
