"""The control panel: a page served only to this computer, shown in the program's browser.

Every API call must carry the random token embedded in the page, and the Host
header must be the panel's own address, so other web pages cannot drive the program.
"""

import json
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources

MAX_BODY = 6_000_000


class PanelServer:
    def __init__(self, app, port: int = 0):
        self.app = app
        self.token = secrets.token_urlsafe(24)
        html = resources.files("mxik_ariza").joinpath("panel.html").read_text(encoding="utf-8")
        page = html.replace("__TOKEN__", self.token).encode("utf-8")
        panel = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                pass

            def _send(self, status: int, body: bytes, ctype: str) -> None:
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                self.wfile.write(body)

            def _json(self, obj, status: int = 200) -> None:
                self._send(status, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json")

            def _allowed(self) -> bool:
                host_ok = self.headers.get("Host") == panel.host
                token_ok = secrets.compare_digest(self.headers.get("X-Token") or "", panel.token)
                return host_ok and token_ok

            def do_GET(self):
                if self.path.split("?")[0] == "/":
                    if self.headers.get("Host") != panel.host:
                        return self._json({"error": "forbidden"}, 403)
                    return self._send(200, page, "text/html; charset=utf-8")
                route, _, query = self.path.partition("?")
                if route.startswith("/api/image/"):
                    # An <img> cannot send headers, so the token comes in the address here.
                    token = query.removeprefix("t=")
                    host_ok = self.headers.get("Host") == panel.host
                    if not (host_ok and secrets.compare_digest(token, panel.token)):
                        return self._json({"error": "forbidden"}, 403)
                    gtin = route.removeprefix("/api/image/")
                    path = panel.app.image_for(gtin) if gtin.isdigit() else None
                    if path is None:
                        return self._json({"error": "not found"}, 404)
                    ctype = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
                    return self._send(200, path.read_bytes(), ctype)
                if self.path == "/api/state":
                    if not self._allowed():
                        return self._json({"error": "forbidden"}, 403)
                    return self._json(panel.app.snapshot())
                return self._json({"error": "not found"}, 404)

            def do_POST(self):
                if self.path != "/api/cmd":
                    return self._json({"error": "not found"}, 404)
                if not self._allowed():
                    return self._json({"error": "forbidden"}, 403)
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    length = -1
                if not 0 < length <= MAX_BODY:
                    return self._json({"error": "bad request"}, 400)
                try:
                    cmd = json.loads(self.rfile.read(length))
                except ValueError:
                    cmd = None
                if not isinstance(cmd, dict) or not isinstance(cmd.get("cmd"), str):
                    return self._json({"error": "bad request"}, 400)
                panel.app.post(cmd)
                return self._json({"ok": True})

        self._server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.host = f"127.0.0.1:{self._server.server_address[1]}"
        self.url = f"http://{self.host}/"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def start(self) -> "PanelServer":
        self._thread.start()
        return self

    def stop(self) -> None:
        self._server.shutdown()
        self._server.server_close()
