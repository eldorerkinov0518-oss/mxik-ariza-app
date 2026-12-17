"""Starts the program: the control panel plus a browser window it works in."""

import logging
import sys
from logging.handlers import RotatingFileHandler

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

from . import config
from .app import App
from .i18n import tr
from .panel import PanelServer

log = logging.getLogger("mxik_ariza")
# The site shows its lists in the page language; the settings hold the Russian names.
FORCE_RUSSIAN = """
try { if (location.hostname.endsWith('soliq.uz')) localStorage.setItem('i18nextLng', 'ru'); } catch (e) {}
"""


def alert(text: str) -> None:
    """Tell the user about a fatal start-up problem (the program has no console window)."""
    log.error(text)
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, text, "MXIK ariza", 0x10)
    else:
        print(text, file=sys.stderr)


def launch(playwright, profile_dir, panel_url):
    """Open the installed Edge (or Chrome) with the program's own profile, so sign-ins persist.

    The control panel opens as an app-style window (no tabs or address bar); the site
    the program fills in opens next to it as an ordinary browser window.
    """
    errors = []
    # The browser's own sandbox stays on (no «--no-sandbox» warning bar); without it only if it fails to start.
    for channel, sandbox in (("msedge", True), ("chrome", True), ("msedge", False), ("chrome", False)):
        try:
            return playwright.chromium.launch_persistent_context(
                str(profile_dir),
                channel=channel,
                headless=False,
                no_viewport=True,
                chromium_sandbox=sandbox,
                args=[f"--app={panel_url}", "--start-maximized"],
            )
        except PlaywrightError as e:
            errors.append(f"{channel}: {e.message.splitlines()[0]}")
    raise RuntimeError(tr("Brauzer ochilmadi.") + " " + " | ".join(errors))


def selftest() -> int:
    """Used by the build: proves the packaged program can open its panel in a browser."""
    import tempfile
    from pathlib import Path

    import pymupdf  # noqa: F401  (must be bundled)

    server = PanelServer(App(Path(tempfile.mkdtemp()))).start()
    try:
        with sync_playwright() as p:
            try:
                browser = p.chromium.launch(channel="msedge", headless=True)
            except PlaywrightError:
                browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto(server.url)
            page.wait_for_function("document.getElementById('btn-check').textContent.startsWith('1.')", timeout=20000)
            browser.close()
        return 0
    except Exception:
        return 2
    finally:
        server.stop()


def main() -> int:
    if "--selftest" in sys.argv:
        return selftest()
    base = config.app_dir()
    base.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(base / "mxik-ariza.log", maxBytes=1_000_000, backupCount=2, encoding="utf-8")
    logging.basicConfig(
        level=logging.INFO, handlers=[handler], format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    app = App(base)
    server = PanelServer(app).start()
    try:
        with sync_playwright() as p:
            try:
                context = launch(p, base / "browser", server.url)
            except RuntimeError as e:
                hint = tr(
                    "Dastur allaqachon ochiq bo'lishi mumkin. Microsoft Edge yoki Google Chrome "
                    "o'rnatilganini ham tekshiring."
                )
                alert(f"{e}\n\n{hint}")
                return 1
            context.add_init_script(FORCE_RUSSIAN)
            panel_page = context.pages[0] if context.pages else context.new_page()
            if not panel_page.url.startswith(server.url):
                panel_page.goto(server.url)
            site_page = context.new_page()
            app.attach(context, site_page, panel_page)
            try:
                site_page.goto(app.settings.site, wait_until="domcontentloaded", timeout=60000)
            except PlaywrightError:
                log.warning("the site did not open at start")
            panel_page.bring_to_front()
            app.loop()
            try:
                context.close()
            except PlaywrightError:
                pass
    except Exception as e:
        log.exception("fatal error")
        alert(
            tr("Dastur xato bilan to'xtadi: {error}", error=e)
            + "\n\n"
            + tr("Batafsil: {path}", path=base / "mxik-ariza.log")
        )
        return 1
    finally:
        server.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
