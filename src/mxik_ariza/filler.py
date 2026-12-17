"""Fills the «Отправить заявку» form on tasnif.soliq.uz in the program's browser.

The program fills every field and attaches the RU image. It never touches the
captcha box and never presses «Отправить»: the user does both, and the program
only watches for the site's answer.

Fields are located by structure (the label's `for` attribute, which antd sets to
the form field name), not by visible text, so the site's language does not matter.
"""

import re
import time
from collections.abc import Callable
from dataclasses import dataclass

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Locator, Page
from playwright.sync_api import TimeoutError as PlaywrightTimeout

from .config import Settings
from .i18n import tr
from .sheet import Row
from .textnorm import clean, fold

SUBMIT_PATH = "/user-products/add-product"
LIST_PATH = "/api/cls-api/user-products/list"  # «Мои заявки»: statusCode 0 refused, 1 new, 2 in review, 3 accepted
REFUSED, ACCEPTED = 0, 3
SEARCH_PATH = "/mxik/search/by-params"


class FormError(Exception):
    """The form could not be prepared; the message is shown to the user."""


class NotLoggedIn(FormError):
    pass


class CodeExists(FormError):
    """The site says a code already exists for this barcode."""

    def __init__(self, text: str):
        super().__init__(tr("Sayt xabari: {text}", text=text))
        self.text = text


@dataclass(frozen=True)
class FormValues:
    phone: str
    group: str
    klass: str
    subclass: str
    position: str
    name: str
    description: str
    tnved: str
    barcode: str
    unit: str
    packaging: str
    image: str


@dataclass(frozen=True)
class Application:
    """One of the user's applications as Tasnif lists it."""

    barcodes: tuple[str, ...]
    status: int | None
    reason: str
    code: str
    created: str


@dataclass(frozen=True)
class Outcome:
    sent: bool
    cancelled: bool = False


def form_values(row: Row, settings: Settings, image: str) -> FormValues:
    return FormValues(
        phone=settings.phone,
        group=settings.group,
        klass=settings.klass,
        subclass=settings.subclass,
        position=settings.position,
        name=row.name,
        description=row.ru_number,
        tnved=row.tnved,
        barcode=row.gtin,
        unit=settings.unit,
        packaging=row.name,
        image=image,
    )


def _same(a: str, b: str) -> bool:
    return fold(clean(a)) == fold(clean(b))


def iso_day(value) -> str:
    """Tasnif's createdAt as 'YYYY-MM-DD…' ('06.12.2026 18:08' and '2026-12-06T18:08' both occur); '' if unknown."""
    text = str(value or "").strip()
    m = re.match(r"(\d{2})\.(\d{2})\.(\d{4})(.*)", text)
    if m:
        return f"{m[3]}-{m[2]}-{m[1]}{m[4].replace(' ', 'T', 1)}"
    return text if re.match(r"\d{4}-\d{2}-\d{2}", text) else ""


class TasnifForm:
    def __init__(self, page: Page, site: str, timeout_ms: int = 15000):
        self.page = page
        self.site = site.rstrip("/")
        self.timeout = timeout_ms
        self._answers: list = []
        page.on("response", self._on_response)

    # -- state ---------------------------------------------------------------

    def _on_response(self, response) -> None:
        # Only remember the response here; its body is read later, outside the event handler.
        if SUBMIT_PATH in response.url and response.request.method == "POST":
            self._answers.append(response)

    def is_logged_in(self) -> bool:
        try:
            if not self.page.url.startswith(self.site):
                return False
            return bool(self.page.evaluate("() => !!localStorage.getItem('token')"))
        except PlaywrightError:
            return False

    @property
    def _modal(self) -> Locator:
        return self.page.locator(".ant-modal").filter(has=self.page.locator('label[for="productName"]'))

    def _item(self, field: str) -> Locator:
        return self._modal.locator(f'.ant-form-item:has(label[for="{field}"])')

    # -- opening -------------------------------------------------------------

    def open(self) -> None:
        """Load the home page fresh (new captcha, empty form) and open the application form."""
        page = self.page
        try:
            page.goto(self.site + "/", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_load_state("networkidle", timeout=30000)
        except PlaywrightTimeout:
            pass  # a slow page may still be usable; the checks below decide
        except PlaywrightError as e:
            raise FormError(tr("Sayt ochilmadi: {error}", error=e.message.splitlines()[0])) from None
        if not self.is_logged_in():
            raise NotLoggedIn(tr("Saytga kirilmagan."))

        triggers = page.locator("p.cursor-pointer.underline")
        try:
            triggers.first.wait_for(state="visible", timeout=self.timeout)
        except PlaywrightTimeout:
            raise FormError(tr("Bosh sahifada ariza havolasi topilmadi. Sayt o'zgargan bo'lishi mumkin.")) from None
        for i in range(triggers.count()):
            triggers.nth(i).click()
            try:
                self._modal.wait_for(state="visible", timeout=4000)
                break
            except PlaywrightTimeout:
                if "/sign-in" in page.url:
                    raise NotLoggedIn(tr("Sayt qayta kirishni so'radi.")) from None
        else:
            raise FormError(tr("Ariza oynasi ochilmadi. Sayt o'zgargan bo'lishi mumkin."))
        page.wait_for_timeout(500)
        if "/sign-in" in page.url or not self._modal.is_visible():
            raise NotLoggedIn(tr("Sayt qayta kirishni so'radi."))

    # -- filling -------------------------------------------------------------

    def _select(self, field: str, title: str) -> None:
        box = self._item(field).locator(".ant-select")
        deadline = time.monotonic() + self.timeout / 1000
        while "ant-select-disabled" in (box.get_attribute("class") or ""):
            if time.monotonic() > deadline:
                raise FormError(tr("«{title}» ni tanlab bo'lmadi: ro'yxat ochilmadi.", title=title))
            self.page.wait_for_timeout(100)
        box.locator(".ant-select-selector").click()
        dropdown = self.page.locator(".ant-select-dropdown:not(.ant-select-dropdown-hidden)").last
        seen: set[str] = set()
        stalled = 0
        while time.monotonic() < deadline:
            options = dropdown.locator(".ant-select-item-option")
            titles = options.evaluate_all("els => els.map(e => e.getAttribute('title') || e.textContent)")
            for i, text in enumerate(titles):
                if _same(text, title):
                    options.nth(i).click()
                    chosen = box.locator(".ant-select-selection-item").get_attribute("title") or ""
                    if not _same(chosen, title):
                        raise FormError(
                            tr("«{title}» tanlanmadi, o'rniga «{chosen}» chiqdi.", title=title, chosen=chosen)
                        )
                    return
            # Long lists are virtual: only a window of options exists, so scroll for more.
            stalled = stalled + 1 if set(titles) <= seen and titles else 0
            seen.update(titles)
            if stalled > 8:
                break
            holder = dropdown.locator(".rc-virtual-list-holder")
            if holder.count():
                holder.first.evaluate("e => { e.scrollTop += 180 }")
            self.page.wait_for_timeout(120)
        self.page.keyboard.press("Escape")
        raise FormError(tr("«{title}» sayt ro'yxatida topilmadi.", title=title))

    def _type(self, field: str, text: str) -> None:
        """Type into inputs that format or filter what is entered (phone mask, digits only)."""
        box = self._item(field).locator("input").first
        box.click()
        box.press("Control+A")
        box.press("Delete")
        box.press_sequentially(text, delay=25)

    def _type_phone(self, phone: str) -> None:
        """The phone box is masked as '+998 (00) 000 00 00'.

        Masks differ in whether typed digits may overwrite the fixed '+998' prefix,
        so both ways are tried and the result is read back.
        """
        for text in ("+998" + phone, phone):
            self._type("phone", text)
            digits = "".join(c for c in self._value("phone") if c.isdigit())
            if digits == "998" + phone:
                return
        raise FormError(tr("Telefon raqami maydonga to'g'ri yozilmadi."))

    def _fill(self, field: str, text: str) -> None:
        self._item(field).locator("input, textarea").first.fill(text)

    def _value(self, field: str) -> str:
        return self._item(field).locator("input, textarea").first.input_value()

    def _check_barcode_is_new(self) -> None:
        self.page.wait_for_timeout(2500)  # the site looks the barcode up 0.5 s after typing stops
        explain = self._item("internationalCode").locator(".ant-form-item-explain")
        if explain.count() and clean(explain.first.inner_text()):
            raise CodeExists(clean(explain.first.inner_text()))

    def _upload(self, image: str) -> None:
        self._modal.locator('input[type="file"]').set_input_files(image)
        item = self._modal.locator(".ant-upload-list-item")
        try:
            item.first.wait_for(state="visible", timeout=10000)
        except PlaywrightTimeout:
            raise FormError(tr("Sayt RU rasmini qabul qilmadi (formati yoki hajmi mos emas).")) from None
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            cls = item.first.get_attribute("class") or ""
            if "ant-upload-list-item-done" in cls:
                return
            if "ant-upload-list-item-error" in cls:
                raise FormError(tr("RU rasmi saytga yuklanmadi."))
            self.page.wait_for_timeout(200)
        raise FormError(tr("RU rasmi 90 soniyada yuklanmadi."))

    def fill(self, v: FormValues) -> None:
        """Fill everything except the captcha, then read the form back and compare."""
        try:
            self._type_phone(v.phone)
            self._select("category_id", v.group)
            self._select("class", v.klass)
            self._select("subClass", v.subclass)
            self._select("position", v.position)
            self._fill("productName", v.name)
            self._fill("productInfo", v.description)
            self._type("tnved", v.tnved)
            self._type("internationalCode", v.barcode)
            self._check_barcode_is_new()
            self._select("unit_id", v.unit)
            self._fill("packagingName", v.packaging)
            self._upload(v.image)
            self._verify(v)
            self._answers.clear()
            captcha = self._modal.locator("#captcha")
            if captcha.count():
                captcha.first.scroll_into_view_if_needed()
                captcha.first.focus()
        except PlaywrightTimeout as e:
            raise FormError(
                tr("Shakl maydoni topilmadi yoki javob bermadi: {error}", error=e.message.splitlines()[0])
            ) from None
        except PlaywrightError as e:
            raise FormError(tr("Brauzer xatosi: {error}", error=e.message.splitlines()[0])) from None

    def _verify(self, v: FormValues) -> None:
        digits = "".join(c for c in self._value("phone") if c.isdigit())
        wrong = []
        if digits != "998" + v.phone:
            wrong.append(tr("telefon"))
        for field, want, label in (
            ("productName", v.name, tr("nom")),
            ("productInfo", v.description, tr("RU raqami")),
            ("tnved", v.tnved, tr("ТНВЭД")),
            ("internationalCode", v.barcode, tr("shtrix-kod")),
            ("packagingName", v.packaging, tr("qadoq nomi")),
        ):
            if self._value(field) != want:
                wrong.append(label)
        for field, want, label in (
            ("category_id", v.group, tr("guruh")),
            ("class", v.klass, tr("klass")),
            ("subClass", v.subclass, tr("podklass")),
            ("position", v.position, tr("pozitsiya")),
            ("unit_id", v.unit, tr("o'lchov birligi")),
        ):
            shown = self._item(field).locator(".ant-select-selection-item")
            if not shown.count() or not _same(shown.first.get_attribute("title") or "", want):
                wrong.append(label)
        if wrong:
            raise FormError(tr("Shakl to'g'ri to'lmadi: {fields}. Ariza yuborilmasin.", fields=", ".join(wrong)))

    # -- the user's applications ---------------------------------------------

    def my_applications(self, page_size: int = 100, max_pages: int = 30) -> list[Application]:
        """Read «Мои заявки» with the user's own sign-in. Never changes anything on the site."""
        if not self.is_logged_in():
            try:
                self.page.goto(self.site + "/", wait_until="domcontentloaded", timeout=60000)
            except PlaywrightError as e:
                raise FormError(tr("Sayt ochilmadi: {error}", error=e.message.splitlines()[0])) from None
            if not self.is_logged_in():
                raise NotLoggedIn(tr("Saytga kirilmagan."))
        out: list[Application] = []
        for n in range(max_pages):
            try:
                answer = self.page.evaluate(
                    """async ([url, size, page]) => {
                        const r = await fetch(url + '?size=' + size + '&page=' + page, {headers: {
                          Authorization: 'Bearer ' + localStorage.getItem('token'),
                          'Accept-Language': localStorage.getItem('i18nextLng') || 'ru'}});
                        return {status: r.status, body: r.ok ? await r.json() : null};
                    }""",
                    [self.site + LIST_PATH, page_size, n],
                )
            except PlaywrightError as e:
                raise FormError(tr("Arizalar ro'yxati o'qilmadi: {error}", error=e.message.splitlines()[0])) from None
            if answer["status"] == 401:
                raise NotLoggedIn(tr("Sayt qayta kirishni so'radi."))
            if answer["status"] != 200:
                raise FormError(tr("Arizalar ro'yxati o'qilmadi: HTTP {status}", status=answer["status"]))
            body = answer["body"] or {}
            items = body.get("data")
            if isinstance(items, dict):
                items = items.get("content") or items.get("data")
            if not isinstance(items, list):
                raise FormError(tr("Arizalar ro'yxati kutilmagan ko'rinishda keldi. Sayt o'zgargan bo'lishi mumkin."))
            for it in items:
                if not isinstance(it, dict):
                    continue
                status = it.get("statusCode")
                text = clean(str(it.get("resultText") or ""))
                out.append(
                    Application(
                        barcodes=tuple(c for c in re.split(r"\D+", str(it.get("internationalCode") or "")) if c),
                        status=status if isinstance(status, int) else None,
                        reason="" if text in ("undefined", "null") else text,
                        code=str(it.get("mxikCode") or ""),
                        created=iso_day(it.get("createdAt")),
                    )
                )
            total = body.get("recordTotal")
            if len(items) < page_size or (isinstance(total, int) and len(out) >= total):
                break
        return out

    # -- waiting for the user ---------------------------------------------------

    def wait_submitted(
        self, should_stop: Callable[[], bool], on_rejected: Callable[[str], None] = lambda _t: None
    ) -> Outcome:
        """Wait while the user types the captcha and presses «Отправить».

        Returns sent=True only after the site answers the submission with HTTP 200.
        A rejected attempt (wrong captcha, etc.) is reported and the wait continues.
        """
        while True:
            if should_stop():
                return Outcome(sent=False, cancelled=True)
            try:
                self.page.wait_for_timeout(300)
                while self._answers:
                    response = self._answers.pop(0)
                    if response.status == 200:
                        return Outcome(sent=True)
                    try:
                        text = clean(response.text())[:300]
                    except PlaywrightError:
                        text = ""
                    on_rejected(text or f"HTTP {response.status}")
                if not self._modal.is_visible():
                    return Outcome(sent=False, cancelled=True)
            except PlaywrightError:
                return Outcome(sent=False, cancelled=True)  # the tab or the browser was closed
