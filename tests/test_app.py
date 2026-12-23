"""The whole flow against the local stand-in site: check, apply (user submits), codes."""

import json
import threading
import urllib.error
import urllib.request

import pytest

from mxik_ariza import config
from mxik_ariza.app import App
from mxik_ariza.catalog import CatalogError, CatalogItem
from mxik_ariza.panel import PanelServer

from .conftest import HEADER, sheet_line
from .mock_site.server import CAPTCHA, DIST, MockSite

pytestmark = pytest.mark.skipif(not (DIST / "app.js").exists(), reason="mock site is not built (npm run build)")
GOOD = "Тестамин Раствор для инъекций 100 мг/5 мл 5 мл №5"
OTHER = "Пробалин раствор для инъекций 3 мл №1"


@pytest.fixture(scope="module")
def browser():
    sync_api = pytest.importorskip("playwright.sync_api")
    with sync_api.sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except sync_api.Error as e:
            pytest.skip(f"no browser for tests: {e}")
        yield b
        b.close()


@pytest.fixture
def site():
    s = MockSite().start()
    yield s
    s.stop()


def write_sheet(path, lines):
    import csv

    with open(path, "w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([HEADER, *lines])


@pytest.fixture
def app(tmp_path, site, browser, ru_root, catalog, monkeypatch):
    base = tmp_path / "appdata"
    sheet = tmp_path / "sheet.csv"
    write_sheet(sheet, [sheet_line(1, GOOD), sheet_line(2, OTHER, gtin="4780000000028", pack="№1")])
    settings = config.update(
        config.Settings(),
        {
            "lang": "uz",
            "phone": "901234567",
            "ru_root": str(ru_root),
            "sheet_mode": "file",
            "csv_path": str(sheet),
            "site": site.url,
        },
    )
    config.save(base / "config.json", settings)
    monkeypatch.setattr("mxik_ariza.app.fetch_catalog", lambda url: dict(catalog))
    monkeypatch.setattr("mxik_ariza.app.fetch_extra", lambda url: {})
    a = App(base)
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    page = context.new_page()
    page.goto(site.url)
    page.evaluate("() => localStorage.setItem('token', 'test-token')")
    a.attach(context, page)
    a.sheet_path = sheet
    yield a
    context.close()


def submit_when_ready(app, captcha=CAPTCHA):
    """Plays the user: once the program asks for the captcha, type it and press «Отправить»."""
    done = set()

    def tick():
        gtin = app.snapshot()["current"]
        if "captchani yozing" in app.snapshot()["message"] and gtin not in done:
            done.add(gtin)
            app.site_page.locator("#captcha").fill(captcha)
            app.site_page.locator('.ant-modal button[type="submit"]').click()

    app.on_tick = tick


def statuses(app):
    return {r["gtin"]: r["status"] for r in app.snapshot()["rows"]}


def test_check_apply_and_codes(app, site):
    app.handle({"cmd": "check"})
    snap = app.snapshot()
    assert snap["error"] == "" and "2 tasi tayyor, 0 tasi ogohlantirish" in snap["message"]
    assert statuses(app) == {"4780000000011": "tayyor", "4780000000028": "tayyor"}

    submit_when_ready(app)
    app.handle({"cmd": "apply", "gtins": ["4780000000011"]})  # only the ticked row
    assert [a["internationalCode"] for a in site.applications] == ["4780000000011"]
    assert site.applications[0]["productName"] == GOOD and site.applications[0]["fileGuid"] == "file-1"
    assert statuses(app) == {"4780000000011": "yuborilgan", "4780000000028": "tayyor"}
    assert "Yuborilgan arizalar: 1 ta" in app.snapshot()["message"]

    # A second attempt for the same row must not create a second application.
    app.handle({"cmd": "apply", "gtins": ["4780000000011"]})
    assert len(site.applications) == 1
    app.handle({"cmd": "check"})
    assert statuses(app)["4780000000011"] == "yuborilgan"

    # The code appears on the site later; the codes step picks it up.
    app.handle({"cmd": "codes"})
    assert app.snapshot()["history"][0]["code"] == ""
    site.existing["4780000000011"] = "03004000000000001"
    app.handle({"cmd": "codes"})
    history = app.snapshot()["history"]
    assert history == [
        {
            "gtin": "4780000000011",
            "name": GOOD,
            "sent_at": history[0]["sent_at"],
            "code": "03004000000000001",
            "rejected": "",
            "rejected_at": "",
        }
    ]
    assert statuses(app)["4780000000011"] == "kod bor"


def test_only_the_ticked_rows_are_checked_again(app, site, monkeypatch):
    ruined = [sheet_line(1, GOOD, pack="№9"), sheet_line(2, OTHER, gtin="4780000000028", pack="№9")]
    write_sheet(app.sheet_path, ruined)
    app.handle({"cmd": "check"})
    assert statuses(app) == {"4780000000011": "to'xtatildi", "4780000000028": "to'xtatildi"}
    app._set(checked_at="kecha")

    # Both causes are fixed in the source, but only the first row is ticked.
    write_sheet(app.sheet_path, [sheet_line(1, GOOD), sheet_line(2, OTHER, gtin="4780000000028", pack="№1")])
    looked_up = []
    lookup = app._lookup
    monkeypatch.setattr(app, "_lookup", lambda gtin: looked_up.append(gtin) or lookup(gtin))
    app.handle({"cmd": "check", "gtins": ["4780000000011"]})
    snap = app.snapshot()
    assert snap["error"] == "" and looked_up == ["4780000000011"]
    assert [(r["gtin"], r["status"]) for r in snap["rows"]] == [
        ("4780000000011", "tayyor"),
        ("4780000000028", "to'xtatildi"),
    ]
    assert snap["checked_at"] == "kecha"  # the time of the full check stays

    app.handle({"cmd": "check", "gtins": []})
    assert "belgilanmagan" in app.snapshot()["error"] and len(app.snapshot()["rows"]) == 2

    write_sheet(app.sheet_path, [sheet_line(1, GOOD)])  # the second product left the list
    app.handle({"cmd": "check", "gtins": ["4780000000028"]})
    assert statuses(app) == {"4780000000011": "tayyor"}


def test_warning_row_is_sent_as_written_only_when_the_user_ticks_it(app, site, browser):
    typo = "Тестамин раствор для иньекций 100 мг/5 мл №5"
    write_sheet(app.sheet_path, [sheet_line(1, typo)])
    app.handle({"cmd": "check"})
    assert statuses(app) == {"4780000000011": "ogohlantirish"}

    server = PanelServer(app).start()
    context = browser.new_context()
    page = context.new_page()
    try:
        page.goto(server.url)
        page.wait_for_selector("#rows .it")
        box = page.locator("#rows .it input[type=checkbox]")
        assert not box.is_checked() and box.is_enabled()  # offered, but not ticked for the user
        assert page.locator("#btn-apply").is_disabled()
        box.check()
        page.locator("#btn-apply").click()
        cmd = app.commands.get(timeout=5)
    finally:
        context.close()
        server.stop()

    submit_when_ready(app)
    app.handle(cmd)
    assert [a["productName"] for a in site.applications] == [typo]
    assert statuses(app) == {"4780000000011": "yuborilgan"}


def test_code_that_already_exists_is_shown_instead_of_applying(app, site):
    site.existing["4780000000011"] = "03004000000000009"
    app.handle({"cmd": "check"})
    row = next(r for r in app.snapshot()["rows"] if r["gtin"] == "4780000000011")
    assert row["status"] == "kod bor" and row["code"] == "03004000000000009"
    app.handle({"cmd": "apply", "gtins": ["4780000000011"]})
    assert site.applications == [] and "belgilanmagan" in app.snapshot()["error"]


def test_stop_during_captcha_wait_sends_nothing_and_keeps_row_ready(app, site):
    app.handle({"cmd": "check"})
    app.on_tick = lambda: "captchani yozing" in app.snapshot()["message"] and app.post({"cmd": "stop"})
    app.handle({"cmd": "apply", "gtins": ["4780000000011", "4780000000028"]})
    assert site.applications == []
    assert statuses(app) == {"4780000000011": "tayyor", "4780000000028": "tayyor"}
    assert app.journal.sent() == {}


def test_not_signed_in_waits_for_the_user_then_continues(app, site):
    app.handle({"cmd": "check"})
    app.site_page.evaluate("() => localStorage.removeItem('token')")
    seen = []

    def tick():
        message = app.snapshot()["message"]
        if "Saytga kirilmagan" in message and not seen:
            seen.append(message)
            app.site_page.goto(site.url)  # the user signs in (here: the token appears)
            app.site_page.evaluate("() => localStorage.setItem('token', 'test-token')")
        elif "captchani yozing" in message and len(seen) == 1:
            seen.append(message)
            app.site_page.locator("#captcha").fill(CAPTCHA)
            app.site_page.locator('.ant-modal button[type="submit"]').click()

    app.on_tick = tick
    app.handle({"cmd": "apply", "gtins": ["4780000000011"]})
    snap = app.snapshot()
    details = (seen, snap["error"], snap["message"], [(r["status"], r["reasons"]) for r in snap["rows"]])
    assert len(site.applications) == 1 and len(seen) == 2, details


def test_closed_site_window_is_reopened_for_the_next_application(app, site):
    app.handle({"cmd": "check"})
    app.site_page.close()
    submit_when_ready(app)
    app.handle({"cmd": "apply", "gtins": ["4780000000011"]})
    assert len(site.applications) == 1 and not app.site_page.is_closed()


def test_closing_the_panel_window_ends_the_program_but_closing_the_site_window_does_not(app):
    app.panel_page = app.context.new_page()
    app.site_page.close()
    app._last_idle = 0
    app._idle()
    assert not app.quit_flag.is_set()
    app.panel_page.close()
    app._last_idle = 0
    app._idle()
    assert app.quit_flag.is_set()


def test_barcode_added_in_the_site_admin_panel_is_found(app, site, monkeypatch):
    added = CatalogItem(
        "4780000000035", "Yangidori", "Янгидори", "Раствор для инъекций", "Картонном пенале 1 стеклянная ампула 3 мл."
    )
    line = sheet_line(1, "Янгидори раствор для инъекций 3 мл №1", gtin="4780000000035", pack="№1")
    write_sheet(app.sheet_path, [line])
    app.handle({"cmd": "check"})
    assert "katalogida yo'q" in app.snapshot()["rows"][0]["reasons"][0]

    monkeypatch.setattr("mxik_ariza.app.fetch_extra", lambda url: {added.gtin: added})
    app.handle({"cmd": "check"})
    row = app.snapshot()["rows"][0]
    assert not any("katalogida" in r for r in row["reasons"]) and "Янгидори" in row["catalog_text"]


def test_unreadable_added_barcodes_are_reported_but_the_check_still_runs(app, monkeypatch):
    def down(url):
        raise CatalogError("aloqa yo'q")

    monkeypatch.setattr("mxik_ariza.app.fetch_extra", down)
    app.handle({"cmd": "check"})
    snap = app.snapshot()
    assert snap["error"] == "" and len(snap["rows"]) == 2
    assert "yangi qo'shilgan kodlar o'qilmadi: aloqa yo'q" in snap["message"]


def test_site_source_reads_the_sign_in_from_the_programs_browser(app, site, monkeypatch):
    from mxik_ariza.site import rows_from_products

    app.handle({"cmd": "save_settings", "settings": {"sheet_mode": "site", "site_url": site.url}})
    seen = []

    def fake_fetch(url, refresh, **kw):
        seen.append((url, refresh))
        return rows_from_products(
            {
                "products": [
                    {
                        "gtin": "04780000000011",
                        "ru": GOOD,
                        "ruNo": "DV/M 00001/01/25",
                        "ruTo": "2030-01-01",
                        "tnved": "3004900002",
                        "pack": "UNIT",
                        "status": "PUBLISHED",
                    }
                ]
            }
        )

    monkeypatch.setattr("mxik_ariza.app.fetch_rows", fake_fetch)
    monkeypatch.setattr("mxik_ariza.app.SharedLog", FakeShared)
    app.handle({"cmd": "check"})
    assert "mxik bayan saytiga kiring" in app.snapshot()["error"] and seen == []

    page = app._mxik_page
    page.evaluate("() => localStorage.setItem('bayan-user-rt', JSON.stringify('RT-123'))")
    app.handle({"cmd": "check"})
    assert app.snapshot()["error"] == "" and seen == [(site.url, "RT-123")]
    assert [r["status"] for r in app.snapshot()["rows"]] == ["tayyor"]


class FakeShared:
    """Stands in for the site's shared application log."""

    store: dict = {}
    fail = False

    def __init__(self, token, *a, **k):
        self.token = token

    def _check(self):
        if FakeShared.fail:
            from mxik_ariza.shared import SharedError

            raise SharedError("ruxsat yo'q")

    def all(self):
        self._check()
        return dict(FakeShared.store)

    def one(self, gtin):
        self._check()
        return FakeShared.store.get(gtin)

    def mark_sent(self, gtin, name, ru_number, by=""):
        self._check()
        FakeShared.store[gtin] = {"gtin": gtin, "name": name, "ruNo": ru_number, "sentAt": "2026-12-16T19:00:00+05:00"}

    def mark_code(self, gtin, code):
        self._check()
        FakeShared.store.setdefault(gtin, {})["code"] = code

    checks: dict = {}

    def put_checks(self, answers):
        self._check()
        FakeShared.checks.update(answers)


@pytest.fixture
def site_app(app, site, monkeypatch):
    from mxik_ariza.site import rows_from_products

    FakeShared.store, FakeShared.fail, FakeShared.checks = {}, False, {}
    app.handle({"cmd": "save_settings", "settings": {"sheet_mode": "site", "site_url": site.url}})
    products = {
        "products": [
            {
                "gtin": "04780000000011",
                "ru": GOOD,
                "ruNo": "DV/M 00001/01/25",
                "ruTo": "2030-01-01",
                "tnved": "3004900002",
                "pack": "UNIT",
                "status": "PUBLISHED",
            }
        ]
    }
    monkeypatch.setattr("mxik_ariza.app.fetch_rows", lambda url, refresh, **kw: rows_from_products(products))
    monkeypatch.setattr("mxik_ariza.app.SharedLog", FakeShared)
    monkeypatch.setattr("mxik_ariza.app.uid_of", lambda token: "uid-1")

    class FakeToken:
        def __init__(self, refresh):
            self.refresh_token = refresh

        def __call__(self):
            return "TOK"

    monkeypatch.setattr("mxik_ariza.app.TokenCache", FakeToken)
    app._site_sign_in = lambda: "RT"
    app._token = None
    return app


def test_sent_application_is_written_to_the_site_and_its_code_too(site_app, site):
    site_app.handle({"cmd": "check"})
    submit_when_ready(site_app)
    site_app.handle({"cmd": "apply", "gtins": ["4780000000011"]})
    assert len(site.applications) == 1 and FakeShared.store["4780000000011"]["name"] == GOOD
    site.existing["4780000000011"] = "03004000000000001"
    site_app.handle({"cmd": "codes"})
    assert FakeShared.store["4780000000011"]["code"] == "03004000000000001"


def test_tasnif_answers_go_to_the_site_and_old_codes_stay_out_of_the_list(site_app, site, monkeypatch):
    from mxik_ariza.site import rows_from_products

    def product(gtin, name):
        return {
            "gtin": "0" + gtin,
            "ru": name,
            "ruNo": "DV/M 1",
            "ruTo": "2030-01-01",
            "tnved": "3004900002",
            "pack": "UNIT",
            "status": "PUBLISHED",
        }

    products = {"products": [product("4780000000011", GOOD), product("4780000000028", OTHER)]}
    monkeypatch.setattr("mxik_ariza.app.fetch_rows", lambda url, refresh, **kw: rows_from_products(products))
    site.existing["4780000000028"] = "03004000000000028"  # had its code long ago, not through this program
    site_app.handle({"cmd": "check"})
    assert FakeShared.checks == {"4780000000011": None, "4780000000028": "03004000000000028"}
    assert statuses(site_app) == {"4780000000011": "tayyor"}


def test_application_sent_from_another_computer_is_not_sent_again(site_app, site):
    FakeShared.store["4780000000011"] = {"name": GOOD, "ruNo": "DV/M 1", "sentAt": "2026-12-15T10:00:00+05:00"}
    site_app.handle({"cmd": "check"})
    assert statuses(site_app) == {"4780000000011": "yuborilgan"}
    assert site_app.journal.sent()["4780000000011"]["source"] == "site"


def test_sent_elsewhere_between_check_and_apply_is_caught(site_app, site):
    site_app.handle({"cmd": "check"})
    FakeShared.store["4780000000011"] = {"name": GOOD, "sentAt": "2026-12-16T18:59:00+05:00"}
    site_app.handle({"cmd": "apply", "gtins": ["4780000000011"]})
    assert site.applications == [] and statuses(site_app) == {"4780000000011": "yuborilgan"}


def test_unreachable_shared_log_does_not_stop_the_work(site_app, site):
    FakeShared.fail = True
    site_app.handle({"cmd": "check"})
    assert site_app.snapshot()["error"] == "" and "ruxsat yo'q" in site_app.snapshot()["message"]
    submit_when_ready(site_app)
    site_app.handle({"cmd": "apply", "gtins": ["4780000000011"]})
    assert len(site.applications) == 1
    assert "faqat shu kompyuterda saqlandi" in site_app.snapshot()["message"]
    assert "4780000000011" in site_app.journal.sent()


def refused(gtin, day="01.01.2099", reason="Инструкция не соответствует."):
    # Tasnif writes the date as dd.mm.yyyy (seen on the real «Мои заявки» page).
    return {"internationalCode": gtin, "statusCode": 0, "resultText": reason, "createdAt": day + " 10:00"}


def test_refused_application_can_be_sent_again_after_the_user_ticks_it(app, site):
    app.handle({"cmd": "check"})
    submit_when_ready(app)
    app.handle({"cmd": "apply", "gtins": ["4780000000011"]})
    assert len(site.applications) == 1

    site.my_list = [
        {"internationalCode": "4780000000028", "statusCode": 2, "createdAt": "2099-01-01T09:00:00"},  # not ours
        refused("4780000000011"),
    ]
    app.handle({"cmd": "codes"})
    assert site.list_auth[-1] == "Bearer test-token"
    assert "Rad etilgan arizalar: 1 ta" in app.snapshot()["message"]
    history = {h["gtin"]: h for h in app.snapshot()["history"]}
    assert history["4780000000011"]["rejected"] == "Инструкция не соответствует."

    app.handle({"cmd": "check"})
    row = next(r for r in app.snapshot()["rows"] if r["gtin"] == "4780000000011")
    assert row["status"] == "ogohlantirish"  # back in the list, but never ticked for the user
    assert "Инструкция не соответствует." in row["reasons"][0]

    submit_when_ready(app)  # the user types the captcha again for the new application
    app.handle({"cmd": "apply", "gtins": ["4780000000011"]})
    assert len(site.applications) == 2
    assert statuses(app)["4780000000011"] == "yuborilgan"

    # The old refusal (created before the new application) does not undo the new one.
    site.my_list = [refused("4780000000011", day="31.12.2000")]
    app.handle({"cmd": "codes"})
    assert statuses(app)["4780000000011"] == "yuborilgan"


def test_accepted_application_code_is_taken_from_the_list(app, site):
    app.handle({"cmd": "check"})
    submit_when_ready(app)
    app.handle({"cmd": "apply", "gtins": ["4780000000011"]})
    site.my_list = [
        {"internationalCode": "4780000000011", "statusCode": 3, "mxikCode": "03004900001001001", "createdAt": "2099"}
    ]
    app.handle({"cmd": "codes"})
    assert statuses(app)["4780000000011"] == "kod bor"
    assert app.journal.codes()["4780000000011"] == "03004900001001001"


def test_codes_without_tasnif_sign_in_still_search_and_say_why_refusals_are_unknown(app, site):
    app.handle({"cmd": "check"})
    submit_when_ready(app)
    app.handle({"cmd": "apply", "gtins": ["4780000000011"]})
    app.site_page.evaluate("() => localStorage.removeItem('token')")
    site.existing["4780000000011"] = "03004900001001001"
    app.handle({"cmd": "codes"})
    snap = app.snapshot()
    assert "yangi kod: 1 ta" in snap["message"] and "tasnif.soliq.uz'ga kiring" in snap["message"]


def test_user_can_mark_a_sent_application_as_refused(app, site):
    app.handle({"cmd": "check"})
    submit_when_ready(app)
    app.handle({"cmd": "apply", "gtins": ["4780000000011"]})
    app.handle({"cmd": "reopen", "gtin": "4780000000011"})
    assert app.snapshot()["error"] == ""
    assert statuses(app)["4780000000011"] == "to'xtatildi"
    assert "4780000000011" not in app.journal.sent()
    app.handle({"cmd": "check"})
    assert statuses(app)["4780000000011"] == "ogohlantirish"
    app.handle({"cmd": "reopen", "gtin": "4780000000028"})  # nothing sent for it
    assert app.snapshot()["error"]


def test_missing_settings_are_reported_not_crashed(app):
    app.handle({"cmd": "save_settings", "settings": {"phone": "12"}})
    app.handle({"cmd": "check"})
    assert "Telefon" in app.snapshot()["error"] and app.snapshot()["busy"] is False


def test_uploaded_csv_must_be_the_sheet(app):
    app.handle({"cmd": "upload_csv", "text": "a,b\n1,2\n"})
    assert "ustuni topilmadi" in app.snapshot()["error"]
    good = ",".join(HEADER) + "\n"
    app.handle({"cmd": "upload_csv", "text": good})
    assert app.snapshot()["error"] == "" and app.settings.csv_path.endswith("sheet.csv")


def test_unknown_or_malformed_commands_are_ignored(app):
    app.handle({"cmd": "format_disk"})
    app.handle({})
    assert app.snapshot()["error"] == ""


def call(url, token=None, body=None, host=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None)
    if token:
        req.add_header("X-Token", token)
    if host:
        req.add_header("Host", host)
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, None


def test_image_preview_needs_the_token(app, site):
    app.handle({"cmd": "check"})
    server = PanelServer(app).start()
    try:
        url = server.url + "api/image/4780000000011"
        assert call(url)[0] == 403 and call(url + "?t=wrong")[0] == 403
        with urllib.request.urlopen(url + "?t=" + server.token, timeout=5) as r:
            assert r.status == 200 and r.headers["Content-Type"] == "image/png" and r.read(4) == b"\x89PNG"
        assert call(server.url + "api/image/4780000009999?t=" + server.token)[0] == 404
        assert call(server.url + "api/image/..%2Fx?t=" + server.token)[0] == 404
    finally:
        server.stop()


def test_panel_api_needs_token_and_own_host(tmp_path):
    a = App(tmp_path / "x")
    server = PanelServer(a).start()
    try:
        assert call(server.url + "api/state")[0] == 403
        assert call(server.url + "api/state", token="wrong")[0] == 403
        assert call(server.url + "api/state", token=server.token, host="evil.example")[0] == 403
        status, snap = call(server.url + "api/state", token=server.token)
        assert status == 200 and snap["rows"] == [] and snap["settings"]["unit"] == "штук (ампула)"
        assert call(server.url + "api/cmd", body={"cmd": "check"})[0] == 403
        assert call(server.url + "api/cmd", token=server.token, body=["x"])[0] == 400
        assert call(server.url + "api/cmd", token=server.token, body={"cmd": "check"})[0] == 200
        assert a.commands.get_nowait() == {"cmd": "check"}
        assert call(server.url + "api/cmd", token=server.token, body={"cmd": "stop"})[0] == 200
        assert a.stop_flag.is_set()
    finally:
        server.stop()


def test_panel_page_shows_rows_and_sends_only_ticked_ones(app, site, browser):
    app.handle({"cmd": "check"})
    server = PanelServer(app).start()
    context = browser.new_context()
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    try:
        page.goto(server.url)
        page.wait_for_selector("#rows .it")
        assert page.locator("#rows .it").count() == 2
        assert GOOD in page.locator("#rows").inner_text()
        assert page.locator("#btn-apply").inner_text() == "2. Ariza berish (2)"
        assert page.locator("#btn-lang").inner_text() == "Русский"
        # The detail pane shows what the application will carry, and the prepared RU image.
        detail = page.locator(".det")
        assert "Arizaga ketadigan ma'lumot" in detail.inner_text() and "3004900002" in detail.inner_text()
        page.wait_for_function(
            "document.querySelector('.det .ru img') && document.querySelector('.det .ru img').naturalWidth > 0"
        )
        page.locator("#rows .it").nth(1).click()
        assert "Пробалин" in page.locator(".det h2").inner_text()
        page.locator("#rows .it").nth(1).locator("input[type=checkbox]").uncheck()
        page.locator("#btn-apply").click()
        cmd = app.commands.get(timeout=5)
        assert cmd == {"cmd": "apply", "gtins": ["4780000000011"]}
        assert errors == []
    finally:
        context.close()
        server.stop()


def test_sheet_text_is_not_treated_as_html_in_the_panel(app, site, browser):
    write_sheet(app.sheet_path, [sheet_line(1, '<img src=x onerror="window.hacked=1"> №5')])
    app.handle({"cmd": "check"})
    server = PanelServer(app).start()
    context = browser.new_context()
    page = context.new_page()
    try:
        page.goto(server.url)
        page.wait_for_selector("#rows .it")
        page.locator("#rows .it").first.click()
        assert page.locator("#rows img[src='x']").count() == 0 and "<img" in page.locator(".det h2").inner_text()
        assert page.evaluate("() => window.hacked") is None
    finally:
        context.close()
        server.stop()


def test_post_from_another_thread_reaches_the_loop(app):
    threading.Timer(0.2, lambda: app.post({"cmd": "save_settings", "settings": {"unit": "штук (доза)"}})).start()
    threading.Timer(0.8, app.quit_flag.set).start()
    app.loop()
    assert app.settings.unit == "штук (доза)"


def test_panel_ticks_rows_to_check_again(app, browser):
    ruined = [sheet_line(1, GOOD, pack="№9"), sheet_line(2, OTHER, gtin="4780000000028", pack="№9")]
    write_sheet(app.sheet_path, ruined)
    app.handle({"cmd": "check"})
    server = PanelServer(app).start()
    context = browser.new_context()
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    try:
        page.goto(server.url)
        button = page.locator("#btn-recheck")
        button.wait_for()
        assert button.is_disabled() and page.locator("#btn-apply").count() == 0  # nothing is ticked for the user
        page.locator("#tick-all").check()
        assert button.inner_text() == "Belgilanganlarni tekshirish (2)"
        page.locator('.it[data-gtin="4780000000028"] input').uncheck()
        assert page.locator("#tick-all").evaluate("e => e.indeterminate")
        page.wait_for_timeout(1300)  # the page redraws itself every second; the tick must stay
        assert button.inner_text() == "Belgilanganlarni tekshirish (1)"
        with page.expect_response("**/api/cmd"):
            button.click()
        assert app.commands.get(timeout=5) == {"cmd": "check", "gtins": ["4780000000011"]}
        assert errors == []
    finally:
        context.close()
        server.stop()
