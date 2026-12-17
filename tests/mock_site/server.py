"""Local stand-in for tasnif.soliq.uz used by the filler and app tests."""

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

DIST = Path(__file__).parent / "dist"
API = "/api/cls-api"
CAPTCHA = "abcde"
PIXEL = "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"
CATEGORIES = {
    0: [(1, "ТОВАРЫ"), (2, "УСЛУГИ"), (3, "НЕМАТЕРИАЛЬНЫЕ АКТИВЫ")],
    1: [
        (410, "ПРОДОВОЛЬСТВЕННЫЕ ТОВАРЫ"),
        (411, "ТОВАРЫ ДЛЯ ДОМА"),
        (412, "ЭЛЕКТРОНИКА"),
        (413, "ЛЕКАРСТВЕННЫЕ СРЕДСТВА И ИЗДЕЛИЯ МЕДИЦИНСКОГО НАЗНАЧЕНИЯ"),
        (414, "ПРОЧИЕ"),
    ],
    413: [(15, "ЛЕКАРСТВЕННЫЕ СРЕДСТВА И ИЗДЕЛИЯ МЕДИЦИНСКОГО НАЗНАЧЕНИЯ")],
    15: [
        (60, "СРЕДСТВА ГИГИЕНЫ И КРАСОТЫ"),
        (61, "МЕДИЦИНА (ЛЕКАРСТВЕННЫЕ СРЕДСТВА)"),
        (62, "БИОЛОГИЧЕСКИЕ АКТИВНЫЕ ДОБАВКИ"),
    ],
}
# 90 units like the real list; «штук (ампула)» sits far down so the dropdown must be scrolled.
UNITS = [(i, f"единица {i}") for i in range(1, 91) if i != 63]
UNITS.insert(80, (63, "штук (ампула)"))
INDEX = """<!doctype html><html><head><meta charset="utf-8"><title>mock tasnif</title>
<link rel="stylesheet" href="/app.css"></head>
<body><div id="root"></div><script src="/app.js"></script></body></html>"""


class MockSite:
    def __init__(self):
        self.applications: list[dict] = []
        self.uploads: list[dict] = []
        self.existing: dict[str, str] = {}  # barcode -> MXIK code already issued
        self.captcha_tries: list[str] = []
        self.my_list: list[dict] = []  # «Мои заявки», as /user-products/list returns them
        self.list_auth: list[str] = []
        site = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                pass

            def _send(self, status, body, ctype="application/json"):
                data = body if isinstance(body, bytes) else body.encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", ctype + "; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def _json(self, obj, status=200):
                self._send(status, json.dumps(obj, ensure_ascii=False))

            def do_GET(self):
                url = urlparse(self.path)
                q = parse_qs(url.query)
                if url.path in ("/app.js", "/app.css"):
                    ctype = "text/javascript" if url.path.endswith(".js") else "text/css"
                    return self._send(200, (DIST / url.path[1:]).read_bytes(), ctype)
                if url.path == API + "/category/list":
                    items = CATEGORIES.get(int(q.get("category_id", ["0"])[0]), [])
                    return self._json({"data": [{"code": c, "name": n} for c, n in items]})
                if url.path == API + "/integration-mxik/references/get/units/all":
                    return self._json({"data": [{"id": i, "name": n} for i, n in UNITS]})
                if url.path == API + "/captcha/get":
                    return self._json({"data": {"image": PIXEL, "guid": "guid-1"}})
                if url.path == API + "/mxik/search/by-params":
                    gtin = q.get("gtin", [""])[0]
                    code = site.existing.get(gtin)
                    content = [{"mxikCode": code, "internationalCode": gtin}] if code else []
                    return self._json({"data": {"content": content}})
                if url.path == API + "/user-products/list":
                    site.list_auth.append(self.headers.get("Authorization", ""))
                    if self.headers.get("Authorization", "") in ("", "Bearer null"):
                        return self._json({"error": "unauthorized"}, 401)
                    size, page = int(q.get("size", ["10"])[0]), int(q.get("page", ["0"])[0])
                    part = site.my_list[page * size : (page + 1) * size]
                    return self._json({"data": part, "recordTotal": len(site.my_list)})
                if url.path.startswith(API):
                    return self._json({"error": "not found"}, 404)
                return self._send(200, INDEX, "text/html")

            def do_POST(self):
                url = urlparse(self.path)
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                if url.path == API + "/file/upload":
                    name = re.search(rb'filename="([^"]*)"', body)
                    site.uploads.append(
                        {
                            "filename": name.group(1).decode("utf-8", "replace") if name else "",
                            "size": len(body),
                            "authorization": self.headers.get("Authorization", ""),
                        }
                    )
                    return self._json(f"file-{len(site.uploads)}")
                if url.path == API + "/user-products/add-product":
                    captcha = parse_qs(url.query).get("captcha", [""])[0]
                    site.captcha_tries.append(captcha)
                    if captcha != CAPTCHA:
                        return self._json({"error": "Incorrect captcha code!"}, 400)
                    site.applications.append(json.loads(body))
                    return self._json({"success": True})
                return self._json({"error": "not found"}, 404)

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._server.server_address[1]}"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def start(self):
        self._thread.start()
        return self

    def stop(self):
        self._server.shutdown()
        self._server.server_close()
