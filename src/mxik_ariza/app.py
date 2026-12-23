"""The program's brain: runs the three steps and keeps the state shown in the panel.

Threads: the panel's HTTP server calls snapshot() and post() from its own threads;
everything that touches the browser runs on the main thread inside loop()/handle().
"""

import csv
import io
import logging
import queue
import threading
import time
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError

from . import __version__, config
from .catalog import CatalogError, fetch_catalog, fetch_extra
from .checker import CheckResult, Status, check_rows
from .filler import ACCEPTED, REFUSED, Application, CodeExists, FormError, NotLoggedIn, TasnifForm, form_values
from .i18n import set_language, tr
from .journal import Journal
from .shared import SharedError, SharedLog, uid_of
from .sheet import Row, SheetError, parse_rows, read_csv
from .site import SIGN_IN_KEYS, NotSignedIn, SiteError, TokenCache, fetch_rows
from .site_ru import CardRu
from .tasnif import TasnifError, find_code_by_gtin

log = logging.getLogger(__name__)
MAX_CSV_BYTES = 5_000_000


class App:
    def __init__(self, base_dir: Path):
        self.dir = Path(base_dir)
        self.settings = config.load(self.dir / "config.json")
        set_language(self.settings.lang)
        self.journal = Journal(self.dir / "journal.jsonl")
        self.results: list[CheckResult] = []
        self.commands: queue.Queue = queue.Queue()
        self.stop_flag = threading.Event()
        self.quit_flag = threading.Event()
        self.on_tick = lambda: None  # test hook, called while waiting for the user
        self._lock = threading.Lock()
        self._state = {
            "busy": False,
            "message": "",
            "error": "",
            "current": "",
            "logged_in": False,
            "checked_at": "",
        }
        self.context = None
        self.site_page = None
        self.panel_page = None
        self.form: TasnifForm | None = None
        self._sheet_page = None
        self._mxik_page = None
        self.shared: SharedLog | None = None  # the site's shared application log (site source only)
        self._token: TokenCache | None = None
        self._push_error = ""
        self._last_idle = 0.0

    # ---- called from the panel server threads -------------------------------

    def snapshot(self) -> dict:
        with self._lock:
            state = dict(self._state)
            results = list(self.results)
            settings = self.settings
        sent, codes, refused = self.journal.sent(), self.journal.codes(), self.journal.rejections()
        entries = self.journal.entries()
        names = {e["gtin"]: e.get("name", "") for e in entries if e.get("gtin")}
        sent_at = {e["gtin"]: e.get("at", "") for e in entries if e.get("event") == "sent" and e.get("gtin")}
        history = [
            {
                "gtin": g,
                "name": names.get(g, ""),
                "sent_at": sent_at.get(g, ""),
                "code": codes.get(g, ""),
                "rejected": refused.get(g, {}).get("reason", "") if g in refused and g not in codes else "",
                "rejected_at": refused.get(g, {}).get("at", "") if g in refused and g not in codes else "",
            }
            for g in dict.fromkeys([*sent, *refused, *codes])
        ]
        return {
            **state,
            "version": __version__,
            "lang": settings.lang,
            "settings": asdict(settings),
            "settings_problems": settings.problems(),
            "rows": [
                {
                    "row_no": r.row.row_no,
                    "name": r.row.name,
                    "gtin": r.row.gtin,
                    "ru_number": r.row.ru_number,
                    "status": r.status.value,
                    "reasons": r.reasons,
                    "catalog_text": r.catalog_text,
                    "pages": r.pages,
                    "code": r.code,
                    "sent_at": r.sent_at,
                    "ru_pdf": Path(r.ru_pdf).name if r.ru_pdf else "",
                    "tnved": r.row.tnved,
                    "ru_to": r.row.ru_to,
                    "has_image": bool(r.image),
                }
                for r in results
            ],
            "history": history,
        }

    def image_for(self, gtin: str) -> Path | None:
        """The prepared RU image of a checked row, for the preview in the panel."""
        with self._lock:
            for r in self.results:
                if r.row.gtin == gtin and r.image:
                    path = Path(r.image)
                    return path if path.is_file() else None
        return None

    def post(self, cmd: dict) -> None:
        if cmd.get("cmd") == "stop":
            self.stop_flag.set()
        else:
            self.commands.put(cmd)

    # ---- main thread ----------------------------------------------------------

    def attach(self, context, site_page, panel_page=None) -> None:
        self.context, self.site_page, self.panel_page = context, site_page, panel_page
        self.form = TasnifForm(site_page, self.settings.site)

    def _ensure_site_page(self) -> None:
        """Reopen the site window if the user closed it."""
        if self.site_page is None or self.site_page.is_closed():
            self.site_page = self.context.new_page()
            self.form = TasnifForm(self.site_page, self.settings.site)

    def _set(self, **changes) -> None:
        with self._lock:
            self._state.update(changes)

    def loop(self) -> None:
        while not self.quit_flag.is_set():
            try:
                cmd = self.commands.get(timeout=0.3)
            except queue.Empty:
                self._idle()
                continue
            self.handle(cmd)

    def _idle(self) -> None:
        if time.monotonic() - self._last_idle < 1.5:
            return
        self._last_idle = time.monotonic()
        try:
            # Closing the panel window closes the program; closing only the site window does not.
            panel_closed = self.panel_page is not None and self.panel_page.is_closed()
            if self.context is not None and (panel_closed or not self.context.pages):
                self.quit_flag.set()
                return
            self._set(logged_in=bool(self.form and self.form.is_logged_in()))
        except PlaywrightError:
            self.quit_flag.set()  # the browser window was closed

    def handle(self, cmd: dict) -> None:
        name = cmd.get("cmd")
        actions = {
            "check": self._check,
            "apply": self._apply,
            "codes": self._codes,
            "reopen": self._reopen,
            "save_settings": self._save_settings,
            "upload_csv": self._upload_csv,
        }
        action = actions.get(name)
        if not action:
            return
        self.stop_flag.clear()
        self._set(busy=True, error="")
        try:
            action(cmd)
        except (SheetError, CatalogError, FormError, TasnifError) as e:
            self._set(error=str(e), message="")
        except PlaywrightError as e:
            log.exception("browser error in %s", name)
            self._set(error=tr("Brauzer xatosi: {error}", error=e.message.splitlines()[0]), message="")
        except Exception as e:  # keep the program alive; details go to the log file
            log.exception("unexpected error in %s", name)
            self._set(error=tr("Kutilmagan xato: {error}", error=e), message="")
        finally:
            self._set(busy=False, current="")

    # ---- settings ---------------------------------------------------------------

    def _save_settings(self, cmd: dict) -> None:
        settings = config.update(self.settings, cmd.get("settings") or {})
        config.save(self.dir / "config.json", settings)
        with self._lock:
            self.settings = settings
        set_language(settings.lang)
        if self.form:
            self.form.site = settings.site.rstrip("/")
        self._set(message=tr("Sozlamalar saqlandi."))

    def _upload_csv(self, cmd: dict) -> None:
        text = cmd.get("text")
        if not isinstance(text, str) or not text.strip():
            raise SheetError(tr("CSV fayl bo'sh."))
        if len(text.encode("utf-8")) > MAX_CSV_BYTES:
            raise SheetError(tr("CSV fayl juda katta."))
        parse_rows(list(csv.reader(io.StringIO(text))))  # refuse a file that is not the sheet
        path = self.dir / "sheet.csv"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="")
        self._save_settings({"settings": {"sheet_mode": "file", "csv_path": str(path)}})
        self._set(message=tr("CSV fayl qabul qilindi. Endi «Tekshirish»ni bosing."))

    # ---- step 1: check ------------------------------------------------------------

    def _site_sign_in(self) -> str | None:
        """The sign-in the mxik bayan site saved in the program's browser (None when not signed in)."""
        site = self.settings.site_url.rstrip("/")
        page = self._site_tab(site + "/", only_if_elsewhere=True)
        return page.evaluate(
            """keys => { for (const k of keys) { try { const v = JSON.parse(localStorage.getItem(k) || 'null');
               if (v) return String(v); } catch (e) {} } return null; }""",
            list(SIGN_IN_KEYS),
        )

    def _site_tab(self, url: str, only_if_elsewhere: bool = False):
        if self._mxik_page is None or self._mxik_page.is_closed():
            self._mxik_page = self.context.new_page()
        if not (only_if_elsewhere and self._mxik_page.url.startswith(url)):
            self._mxik_page.goto(url, wait_until="domcontentloaded", timeout=60000)
        return self._mxik_page

    def _site_rows(self) -> list[Row]:
        try:
            refresh = self._site_sign_in()
        except PlaywrightError as e:
            raise SheetError(tr("mxik bayan sayti ochilmadi: {error}", error=e.message.splitlines()[0])) from None
        try:
            if not refresh:
                raise NotSignedIn("")
            if self._token is None or self._token.refresh_token != refresh:
                self._token = TokenCache(refresh)
                self.shared = SharedLog(self._token)
            return fetch_rows(self.settings.site_url, refresh, token=self._token)
        except NotSignedIn:
            self._token = self.shared = None
            try:
                self._mxik_page.bring_to_front()
            except PlaywrightError:
                pass
            raise SheetError(tr("Ochilgan oynada mxik bayan saytiga kiring va «Tekshirish»ni qayta bosing.")) from None
        except SiteError as e:
            raise SheetError(str(e)) from None

    def _rows(self) -> list[Row]:
        if self.settings.sheet_mode == "site":
            return self._site_rows()
        return parse_rows(self._sheet_values())

    def _sheet_values(self) -> list[list[str]]:
        s = self.settings
        if s.sheet_mode == "file":
            return read_csv(Path(s.csv_path))
        base = f"https://docs.google.com/spreadsheets/d/{s.spreadsheet_id}"
        url = f"{base}/export?format=csv" + (f"&gid={s.sheet_gid}" if s.sheet_gid else "")
        try:
            resp = self.context.request.get(url, timeout=30000)
            is_csv = resp.ok and "text/csv" in (resp.headers.get("content-type") or "")
            text = resp.text() if is_csv else ""
        except PlaywrightError as e:
            raise SheetError(tr("Google jadval yuklanmadi: {error}", error=e.message.splitlines()[0])) from None
        if not is_csv:
            self._open_sheet_tab(base + "/edit")
            raise SheetError(
                tr(
                    "Google jadval o'qilmadi. Ochilgan oynada Google hisobingizga kiring va «Tekshirish»ni "
                    "qayta bosing. Google kirishga ruxsat bermasa, Sozlamalarda CSV faylni tanlang."
                )
            )
        return list(csv.reader(io.StringIO(text)))

    def _open_sheet_tab(self, url: str) -> None:
        try:
            if self._sheet_page is None or self._sheet_page.is_closed():
                self._sheet_page = self.context.new_page()
            self._sheet_page.goto(url, wait_until="domcontentloaded", timeout=30000)
            self._sheet_page.bring_to_front()
        except PlaywrightError:
            log.exception("could not open the sheet tab")

    def _pull_shared(self) -> str:
        """Learn applications sent from other computers, so they are not sent again from here."""
        if self.shared is None:
            return ""
        try:
            remote = self.shared.all()
        except SharedError as e:
            return " " + str(e)
        sent, codes, refused = self.journal.sent(), self.journal.codes(), self.journal.rejections()
        for gtin, rec in remote.items():
            # A refusal seen here wins over an older sentAt the site could not clear.
            newer = gtin not in refused or str(rec.get("sentAt", ""))[:19] > str(refused[gtin].get("at", ""))[:19]
            if rec.get("sentAt") and gtin not in sent and newer:
                self.journal.add_sent(
                    gtin, str(rec.get("name", "")), str(rec.get("ruNo", "")), at=str(rec["sentAt"]), source="site"
                )
            if rec.get("code") and gtin not in codes:
                self.journal.add_code(gtin, str(rec.get("name", "")), str(rec["code"]))
        return ""

    def _push(self, write) -> bool:
        """Write to the shared log; True when written or when there is no shared log in use."""
        if self.shared is None:
            return True
        try:
            write()
            return True
        except (SharedError, SiteError) as e:
            log.warning("shared log write failed", exc_info=True)
            self._push_error = str(e)
            return False

    def _sent_elsewhere(self, gtin: str) -> dict | None:
        if self.shared is None:
            return None
        try:
            return self.shared.one(gtin)
        except SharedError:
            return None  # the local journal still guards this computer

    def _lookup(self, gtin: str) -> str | None:
        return find_code_by_gtin(gtin, site=self.settings.site)

    def _check(self, cmd: dict) -> None:
        """Check the whole list, or only the barcodes in cmd["gtins"] (the others keep their last result)."""
        only = {str(g) for g in cmd["gtins"] or [] if g} if "gtins" in cmd else None
        if only is not None and not only:
            raise SheetError(tr("Qayta tekshirish uchun dori belgilanmagan."))
        problems = self.settings.problems()
        if problems:
            raise SheetError(tr("Avval sozlamalarni to'ldiring: {problems}", problems=" ".join(problems)))
        self._set(message=tr("Jadval o'qilmoqda…"))
        rows = self._rows()
        if only is not None:
            rows = [r for r in rows if r.gtin in only]
        shared_note = self._pull_shared() if self.settings.sheet_mode == "site" else ""
        if self.form is not None and self.form.is_logged_in():
            self._set(message=tr("Tasnif'dagi arizalar holati o'qilmoqda…"))
            shared_note += self._sync_applications()[1]
        self._set(message=tr("Katalog yuklanmoqda…"))
        catalog = fetch_catalog(self.settings.catalog_url)
        note = ""
        if self.settings.catalog_extra_url:
            try:
                catalog.update(fetch_extra(self.settings.catalog_extra_url))
            except CatalogError as e:
                # The check still runs, but the user must know that new barcodes may look missing.
                note = " " + tr("Katalogga yangi qo'shilgan kodlar o'qilmadi: {error}", error=e)
        answers: dict[str, str | None] = {}
        site_mode = self.settings.sheet_mode == "site"
        results = check_rows(
            rows,
            catalog,
            Path(self.settings.ru_root),
            self.dir / "work",
            self.journal,
            self._lookup,
            progress=lambda msg: self._set(message=msg),
            on_lookup=answers.__setitem__,
            hide_known_codes=site_mode,
            rejected={g: str(e.get("reason", "")) for g, e in self.journal.rejections().items()},
            card_ru=CardRu(self.settings.site_url, self._token, self.dir / "work")
            if site_mode and self._token is not None
            else None,
        )
        if site_mode and self.shared is not None and answers:
            try:
                self.shared.put_checks(answers)
            except SharedError as e:
                if str(e) not in shared_note:  # the same «no access» note once, not twice
                    shared_note += " " + str(e)
        with self._lock:
            self.results = results if only is None else _merge(self.results, results, only)
        ready = sum(r.status is Status.READY for r in results)
        warned = sum(r.status is Status.WARNING for r in results)
        # The shown time is that of the last full check: the rows left out were not looked at now.
        when = {"checked_at": datetime.now().strftime("%d.%m.%Y %H:%M")} if only is None else {}
        self._set(
            **when,
            message=tr(
                "Tekshirildi: {total} qator, {ready} tasi tayyor, {warned} tasi ogohlantirish bilan.",
                total=len(results),
                ready=ready,
                warned=warned,
            )
            + note
            + shared_note,
        )

    # ---- step 2: apply --------------------------------------------------------------

    def _should_stop(self) -> bool:
        self.on_tick()
        return self.stop_flag.is_set() or self.quit_flag.is_set()

    def _wait_for_login(self) -> bool:
        self._set(
            message=tr(
                "Saytga kirilmagan. Brauzer oynasida tasnif.soliq.uz'ga E-IMZO bilan kiring, dastur o'zi davom etadi."
            )
        )
        try:
            self.site_page.bring_to_front()
            if "/sign-in" not in self.site_page.url:
                self.site_page.goto(self.form.site + "/sign-in", wait_until="domcontentloaded", timeout=60000)
        except PlaywrightError:
            pass
        while not self._should_stop():
            if self.form.is_logged_in() and "/sign-in" not in self.site_page.url:
                self._set(logged_in=True)
                return True
            self.site_page.wait_for_timeout(700)
        return False

    def _mark(self, result: CheckResult, status: Status, reasons: list[str] | None = None, **fields) -> None:
        with self._lock:
            result.status = status
            result.reasons = reasons or []
            for key, value in fields.items():
                setattr(result, key, value)

    def _apply(self, cmd: dict) -> None:
        wanted = [str(g) for g in cmd.get("gtins") or []]
        # A warning row is sent only because the user ticked it; nothing is ticked for them.
        can_apply = (Status.READY, Status.WARNING)
        todo = [r for r in self.results if r.row.gtin in wanted and r.status in can_apply]
        if not todo:
            raise FormError(tr("Ariza uchun tayyor qator belgilanmagan."))
        self._ensure_site_page()
        sent = 0
        shared_failed = False
        for n, result in enumerate(todo, start=1):
            if self._should_stop():
                break
            row = result.row
            elsewhere = self._sent_elsewhere(row.gtin)
            refusal = self.journal.rejections().get(row.gtin)
            if refusal and elsewhere and str(elsewhere.get("sentAt", ""))[:19] <= str(refusal.get("at", ""))[:19]:
                elsewhere = None  # the shared log still shows the refused application
            if elsewhere and elsewhere.get("sentAt"):
                self.journal.add_sent(row.gtin, row.name, row.ru_number, at=str(elsewhere["sentAt"]), source="site")
                self._mark(result, Status.SENT, sent_at=str(elsewhere["sentAt"]))
                continue
            if row.gtin in self.journal.sent() or not Path(result.image).is_file():
                self._mark(result, Status.STOPPED, [tr("Qayta tekshirish kerak.")])
                continue
            filling = tr("{n}/{total}: {name} — shakl to'ldirilmoqda…", n=n, total=len(todo), name=row.name)
            self._set(current=row.gtin, message=filling)
            self.site_page.bring_to_front()
            try:
                try:
                    self.form.open()
                except NotLoggedIn:
                    if not self._wait_for_login():
                        break
                    self._set(message=filling)
                    self.form.open()
                self.form.fill(form_values(row, self.settings, result.image))
            except CodeExists as e:
                self._mark(
                    result,
                    Status.STOPPED,
                    [tr("Sayt bu shtrix-kodga kod borligini aytdi: {text}", text=e.text)],
                )
                continue
            except NotLoggedIn:
                self._mark(result, Status.STOPPED, [tr("Saytga kirib bo'lmadi.")])
                break
            except FormError as e:
                self._mark(result, Status.STOPPED, [str(e)])
                continue

            waiting = tr(
                "{n}/{total}: {name} — captchani yozing va «Отправить»ni bosing.",
                n=n,
                total=len(todo),
                name=row.name,
            )
            self._set(message=waiting)
            outcome = self.form.wait_submitted(
                self._should_stop,
                lambda text, waiting=waiting: self._set(
                    message=tr(
                        "Sayt arizani qabul qilmadi ({text}). Captchani yangilab, qayta urinib ko'ring. {waiting}",
                        text=text,
                        waiting=waiting,
                    )
                ),
            )
            if outcome.sent:
                self.journal.add_sent(row.gtin, row.name, row.ru_number)
                shared_failed |= not self._push(
                    lambda r=row: self.shared.mark_sent(r.gtin, r.name, r.ru_number, uid_of(self._token()))
                )
                self._mark(result, Status.SENT, sent_at=datetime.now().isoformat(timespec="seconds"))
                sent += 1
            else:
                break
        stopped = tr(" To'xtatildi.") if sent < len(todo) else ""
        lost = (
            " " + tr("Arizalar sayt ro'yxatiga yozilmadi, faqat shu kompyuterda saqlandi.") + " " + self._push_error
            if shared_failed
            else ""
        )
        self._set(message=tr("Yuborilgan arizalar: {sent} ta.", sent=sent) + stopped + lost)
        if self.panel_page is not None:
            try:
                self.panel_page.bring_to_front()
            except PlaywrightError:
                pass

    # ---- step 3: codes ----------------------------------------------------------------

    def _sync_applications(self) -> tuple[int, str]:
        """Read «Мои заявки» on Tasnif: note refusals and accepted codes. Returns (refused, note)."""
        try:
            apps = self.form.my_applications()
        except NotLoggedIn:
            return 0, " " + tr("Rad etilgan arizalarni ko'rish uchun brauzer oynasida tasnif.soliq.uz'ga kiring.")
        except FormError as e:
            return 0, " " + str(e)
        sent, codes = self.journal.sent(), self.journal.codes()
        refused = 0
        for gtin, record in sent.items():
            if gtin in codes:
                continue
            app = _latest_for(apps, gtin)
            if app is None:
                continue
            name = record.get("name", "")
            if app.status == ACCEPTED and app.code:
                self.journal.add_code(gtin, name, app.code)
                self._push(lambda g=gtin, c=app.code: self.shared.mark_code(g, c))
                self._mark_rows(gtin, Status.HAS_CODE, code=app.code)
            elif app.status == REFUSED and (not app.created or app.created[:10] >= str(record.get("at", ""))[:10]):
                self.journal.add_rejected(gtin, name, app.reason)
                self._push(lambda g=gtin, r=app.reason: self.shared.mark_rejected(g, r))
                refused += 1
        note = (
            " " + tr("Rad etilgan arizalar: {n} ta. Ular yana «Tayyor» bo'limida, ogohlantirish bilan.", n=refused)
            if refused
            else ""
        )
        return refused, note

    def _mark_rows(self, gtin: str, status: Status, reasons: list[str] | None = None, **fields) -> None:
        for result in self.results:
            if result.row.gtin == gtin:
                self._mark(result, status, reasons, **fields)

    def _reopen(self, cmd: dict) -> None:
        """The user says Tasnif refused this application (when it could not be read automatically)."""
        gtin = str(cmd.get("gtin") or "")
        record = self.journal.sent().get(gtin)
        if record is None or gtin in self.journal.codes():
            raise FormError(tr("Bu shtrix-kod bo'yicha javob kutayotgan ariza yo'q."))
        reason = tr("Foydalanuvchi rad etilgan deb belgiladi.")
        self.journal.add_rejected(gtin, record.get("name", ""), reason)
        self._push(lambda: self.shared.mark_rejected(gtin, reason))
        self._mark_rows(gtin, Status.STOPPED, [tr("Qayta yuborish uchun «1. Tekshirish»ni bosing.")])
        self._set(message=tr("Ariza rad etilgan deb belgilandi. Endi «1. Tekshirish»ni bosing."))

    def _codes(self, _cmd: dict) -> None:
        note = ""
        if self.form is not None:
            self._ensure_site_page()
            self._set(message=tr("Tasnif'dagi arizalar holati o'qilmoqda…"))
            note = self._sync_applications()[1]
        sent, codes = self.journal.sent(), self.journal.codes()
        waiting = [g for g in sent if g not in codes]
        found = 0
        for n, gtin in enumerate(waiting, start=1):
            if self._should_stop():
                break
            self._set(message=tr("Kod qidirilmoqda: {n}/{total}…", n=n, total=len(waiting)))
            code = self._lookup(gtin)
            if code:
                self.journal.add_code(gtin, sent[gtin].get("name", ""), code)
                self._push(lambda g=gtin, c=code: self.shared.mark_code(g, c))
                found += 1
                self._mark_rows(gtin, Status.HAS_CODE, code=code)
        self._set(
            message=tr(
                "Javob kutayotgan arizalar: {waiting} ta, yangi kod: {found} ta.",
                waiting=len(waiting),
                found=found,
            )
            + note
        )


def _merge(old: list[CheckResult], new: list[CheckResult], only: set[str]) -> list[CheckResult]:
    """Put re-checked rows where they were; a row that left the source list is dropped."""
    fresh: dict[str, list[CheckResult]] = {}
    for r in new:
        fresh.setdefault(r.row.gtin, []).append(r)
    out: list[CheckResult] = []
    for r in old:
        if r.row.gtin in only:
            out.extend(fresh.pop(r.row.gtin, []))
        else:
            out.append(r)
    return out + [r for rows in fresh.values() for r in rows]


def _core(code: str) -> str:
    return "".join(c for c in code if c.isdigit()).lstrip("0")


def _latest_for(apps: list[Application], gtin: str) -> Application | None:
    """The newest application listing this barcode."""
    want = _core(gtin)
    mine = [a for a in apps if want and any(_core(b) == want for b in a.barcodes)]
    return max(mine, key=lambda a: a.created) if mine else None
