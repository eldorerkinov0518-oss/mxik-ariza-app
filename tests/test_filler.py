"""The filler against a local copy of the site's form built with the same UI library."""

from dataclasses import replace
from pathlib import Path

import pytest
from PIL import Image

from mxik_ariza.filler import CodeExists, FormError, FormValues, NotLoggedIn, TasnifForm

from .mock_site.server import CAPTCHA, DIST, MockSite

pytestmark = pytest.mark.skipif(not (DIST / "app.js").exists(), reason="mock site is not built (npm run build)")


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


@pytest.fixture
def page(browser, site):
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    p = context.new_page()
    p.goto(site.url)
    p.evaluate("() => localStorage.setItem('token', 'test-token')")
    yield p
    context.close()


@pytest.fixture
def values(tmp_path) -> FormValues:
    image = tmp_path / "ТЕСТАМИН РУ.png"
    Image.new("RGB", (400, 1100), "white").save(image)
    return FormValues(
        phone="901234567",
        group="ТОВАРЫ",
        klass="ЛЕКАРСТВЕННЫЕ СРЕДСТВА И ИЗДЕЛИЯ МЕДИЦИНСКОГО НАЗНАЧЕНИЯ",
        subclass="ЛЕКАРСТВЕННЫЕ СРЕДСТВА И ИЗДЕЛИЯ МЕДИЦИНСКОГО НАЗНАЧЕНИЯ",
        position="МЕДИЦИНА (ЛЕКАРСТВЕННЫЕ СРЕДСТВА)",
        name="Тестамин Раствор для инъекций 100 мг/5 мл 5 мл №5",
        description="DV/M 00001/01/25",
        tnved="3004900002",
        barcode="4780000000011",
        unit="штук (ампула)",
        packaging="Тестамин Раствор для инъекций 100 мг/5 мл 5 мл №5",
        image=str(image),
    )


def once(action):
    """A should_stop callback that performs the user's action on its first call and never stops."""
    steps = iter([action])
    return lambda: bool(next(steps, lambda: None)())


def user_submits(page, captcha=CAPTCHA):
    """What the person does: type the captcha and press «Отправить»."""
    page.locator("#captcha").fill(captcha)
    page.locator('.ant-modal button[type="submit"]').click()


def test_fills_every_field_and_leaves_captcha_and_submit_to_the_user(page, site, values):
    form = TasnifForm(page, site.url)
    form.open()
    form.fill(values)
    assert page.locator("#captcha").input_value() == ""
    assert site.applications == [] and site.captcha_tries == []

    outcome = form.wait_submitted(once(lambda: user_submits(page)))
    assert outcome.sent
    assert site.applications == [
        {
            "phone": "+998 (90) 123 45 67",
            "category_id": 61,
            "productName": values.name,
            "productInfo": "DV/M 00001/01/25",
            "tnved": "3004900002",
            "internationalCode": "4780000000011",
            "unit_id": 63,
            "packagingName": values.packaging,
            "fileGuid": "file-1",
        }
    ]
    assert site.uploads[0]["filename"] == "ТЕСТАМИН РУ.png"
    assert site.uploads[0]["authorization"] == "Bearer test-token"


def test_wrong_captcha_is_reported_and_the_wait_continues(page, site, values):
    form = TasnifForm(page, site.url)
    form.open()
    form.fill(values)
    rejected = []
    steps = iter([lambda: user_submits(page, "wrong"), lambda: None, lambda: None, lambda: user_submits(page)])
    outcome = form.wait_submitted(lambda: bool(next(steps, lambda: None)()), rejected.append)
    assert outcome.sent
    assert len(rejected) == 1 and "Incorrect captcha" in rejected[0]
    assert len(site.applications) == 1


def test_second_application_starts_from_a_clean_form(page, site, values):
    form = TasnifForm(page, site.url)
    for barcode in ("4780000000011", "4780000000028"):
        form.open()
        form.fill(replace(values, barcode=barcode))
        assert form.wait_submitted(once(lambda: user_submits(page))).sent
    assert [a["internationalCode"] for a in site.applications] == ["4780000000011", "4780000000028"]


def test_stop_request_ends_the_wait_without_sending(page, site, values):
    form = TasnifForm(page, site.url)
    form.open()
    form.fill(values)
    outcome = form.wait_submitted(lambda: True)
    assert outcome.cancelled and not outcome.sent and site.applications == []


def test_closing_the_form_ends_the_wait(page, site, values):
    form = TasnifForm(page, site.url)
    form.open()
    form.fill(values)
    outcome = form.wait_submitted(once(lambda: page.locator(".ant-modal-close").click()))
    assert outcome.cancelled and site.applications == []


def test_not_signed_in_is_detected_before_anything_is_typed(page, site):
    page.evaluate("() => localStorage.removeItem('token')")
    with pytest.raises(NotLoggedIn):
        TasnifForm(page, site.url).open()


def test_expired_session_is_detected_when_the_site_redirects(page, site):
    page.evaluate("() => localStorage.setItem('token', 'expired')")
    with pytest.raises(NotLoggedIn):
        TasnifForm(page, site.url).open()


def test_barcode_that_already_has_a_code_stops_the_application(page, site, values):
    site.existing["4780000000011"] = "03004110002124001"
    form = TasnifForm(page, site.url)
    form.open()
    with pytest.raises(CodeExists, match="03004110002124001"):
        form.fill(values)
    assert site.uploads == []


def test_value_missing_from_a_site_list_is_reported(page, site, values):
    form = TasnifForm(page, site.url, timeout_ms=6000)
    form.open()
    with pytest.raises(FormError, match="topilmadi"):
        form.fill(replace(values, unit="штук (нет такой)"))


def test_file_the_site_refuses_is_reported(page, site, values, tmp_path):
    big = Path(tmp_path / "big.png")
    big.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * (2 * 1024 * 1024 + 10))
    form = TasnifForm(page, site.url)
    form.open()
    with pytest.raises(FormError, match="qabul qilmadi"):
        form.fill(replace(values, image=str(big)))
