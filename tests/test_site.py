"""The products list from the mxik bayan site."""

from datetime import date

import pytest
import requests

from mxik_ariza.checker import Status, check_rows
from mxik_ariza.journal import Journal
from mxik_ariza.site import NotSignedIn, SiteError, fetch_rows, g13, id_token, rows_from_products


def product(**over):
    p = {
        "gtin": "04780000000011",
        "ru": "Тестамин Раствор для инъекций 100 мг/5 мл 5 мл №5",
        "uz": "Testamin inyeksiya uchun eritma №5",
        "ruNo": "DV/M 00001/01/25",
        "ruTo": "2030-01-17T00:00:00Z",
        "tnved": "3004 90 000 2",
        "pack": "UNIT",
        "status": "PUBLISHED",
    }
    p.update(over)
    return p


def test_products_become_rows_like_the_sheet():
    (row,) = rows_from_products({"products": [product()]})
    assert row.gtin == "4780000000011" and row.asl == "Опубликованные" and row.ikpu == ""
    assert row.name.startswith("Тестамин Раствор") and row.ru_number == "DV/M 00001/01/25"
    assert row.tnved == "3004900002" and row.ru_to == "2030-01-17" and row.row_no == 1


def test_boxes_bad_barcodes_and_nameless_products_are_left_out():
    data = {"products": [product(pack="BOX"), product(gtin="123"), product(ru="", uz=""), "x", product()]}
    rows = rows_from_products(data)
    assert len(rows) == 1 and rows[0].row_no == 1


def test_uzbek_name_is_used_when_there_is_no_russian_one_and_status_is_kept():
    (row,) = rows_from_products({"products": [product(ru=None, status="MODERATION")]})
    assert row.name.startswith("Testamin") and row.asl == "MODERATION"


def test_invoice_codes_are_attached_by_barcode():
    invoices = {"mxik": {"04780000000011": {"code": "03004561002014001"}, "bad": "x"}}
    (row,) = rows_from_products({"products": [product()]}, invoices)
    assert row.invoice_code == "03004561002014001"


def test_unexpected_answer_is_an_error():
    with pytest.raises(SiteError):
        rows_from_products({"items": []})
    assert g13("004780000000011") == "4780000000011" and g13(None) == ""


class Resp:
    def __init__(self, status=200, body=None):
        self.status_code, self._body = status, body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))

    def json(self):
        if self._body is None:
            raise ValueError("no json")
        return self._body


class Session:
    def __init__(self, token=None, routes=None):
        self.token = token or Resp(200, {"id_token": "T"})
        self.routes, self.calls = routes or {}, []

    def post(self, url, data=None, timeout=None):
        self.calls.append(("POST", url, data))
        return self.token

    def get(self, url, headers=None, timeout=None):
        self.calls.append(("GET", url, headers))
        return self.routes.get(url.rsplit("/", 1)[-1], Resp(404, {}))


def test_fetch_uses_the_sign_in_and_tolerates_a_missing_invoice_list():
    s = Session(routes={"products.json": Resp(200, {"products": [product()]})})
    rows = fetch_rows("https://site/", "RT", key="K", session=s)
    assert len(rows) == 1 and rows[0].invoice_code == ""
    assert s.calls[0][2] == {"grant_type": "refresh_token", "refresh_token": "RT"} and "key=K" in s.calls[0][1]
    assert s.calls[1][1] == "https://site/asl/products.json" and s.calls[1][2] == {"Authorization": "Bearer T"}


def test_expired_sign_in_and_missing_access_are_told_apart():
    with pytest.raises(NotSignedIn):
        id_token("RT", session=Session(token=Resp(400, {})))
    with pytest.raises(NotSignedIn):
        fetch_rows("https://site", "RT", session=Session(routes={"products.json": Resp(401, {})}))
    with pytest.raises(SiteError, match="Ходимлар") as e:
        fetch_rows("https://site", "RT", session=Session(routes={"products.json": Resp(403, {})}))
    assert not isinstance(e.value, NotSignedIn)


def test_network_failure_is_a_site_error():
    class Down(Session):
        def post(self, *a, **k):
            raise requests.ConnectionError("down")

    with pytest.raises(SiteError, match="ulanib"):
        fetch_rows("https://site", "RT", session=Down())


def test_expired_ru_and_invoice_code_stop_the_row(catalog, ru_root, tmp_path):
    rows = rows_from_products(
        {
            "products": [
                product(ruTo="2025-11-05"),
                product(gtin="4780000000028", ru="Пробалин раствор для инъекций 3 мл №1"),
            ]
        },
        {"mxik": {"4780000000028": {"code": "0300"}}},
    )
    a, b = check_rows(
        rows, catalog, ru_root, tmp_path / "w", Journal(tmp_path / "j.jsonl"), lambda g: None, today=date(2026, 12, 16)
    )
    assert a.status is Status.STOPPED and a.reasons == ["РУ muddati tugagan: 05.11.2025."]
    assert b.status is Status.STOPPED and "0300" in b.reasons[0]


def test_valid_site_row_is_ready(catalog, ru_root, tmp_path):
    rows = rows_from_products({"products": [product()]})
    (r,) = check_rows(
        rows, catalog, ru_root, tmp_path / "w", Journal(tmp_path / "j.jsonl"), lambda g: None, today=date(2026, 12, 16)
    )
    assert r.status is Status.READY and r.image.endswith(".png")


def test_shared_log_requests_and_errors():
    from mxik_ariza.shared import SharedError, SharedLog, uid_of

    class DB:
        def __init__(self, status=200, body=None):
            self.status, self.body, self.calls = status, body, []

        def request(self, method, url, params=None, data=None, timeout=None):
            self.calls.append((method, url, params, data))
            return Resp(self.status, self.body)

    db = DB(body={"4780000000011": {"sentAt": "x"}, "bad": "y"})
    log = SharedLog(lambda: "TOK", db_url="https://db/", session=db)
    assert log.all() == {"4780000000011": {"sentAt": "x"}}
    log.mark_sent("4780000000011", "Тестамин", "DV/M 1", by="u1")
    method, url, params, data = db.calls[-1]
    assert method == "PATCH" and url == "https://db/mxikApps/4780000000011.json" and params == {"auth": "TOK"}
    assert '"by": "u1"' in data and "sentAt" in data
    with pytest.raises(SharedError):
        log.one("../settings")
    with pytest.raises(SharedError, match="qoida"):
        SharedLog(lambda: "T", session=DB(status=401, body={})).all()
    import base64

    payload = base64.urlsafe_b64encode(b'{"user_id":"abc"}').decode().rstrip("=")
    assert uid_of(f"h.{payload}.s") == "abc" and uid_of("garbage") == ""


def test_tasnif_answers_are_saved_per_barcode():
    from mxik_ariza.shared import SharedLog

    calls = []

    class DB:
        def request(self, method, url, params=None, data=None, timeout=None):
            calls.append((method, url, data))
            return Resp(200, {})

    log = SharedLog(lambda: "T", db_url="https://db", session=DB())
    log.put_checks({})
    assert calls == []
    log.put_checks({"4780000000011": None, "4780000000028": "0300"})
    import json

    method, url, data = calls[0]
    body = json.loads(data)
    assert method == "PATCH" and url == "https://db/mxikCheck.json"
    assert body["4780000000011"]["state"] == "no" and body["4780000000028"] == {
        **body["4780000000028"],
        "state": "yes",
        "code": "0300",
    }
