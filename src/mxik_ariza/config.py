"""Settings kept in the user's profile (never in the repository)."""

import json
import os
import re
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from .i18n import LANGUAGES, tr
from .site import OLD_SITE_URLS, SITE_URL

CATALOG_URL = "https://raw.githubusercontent.com/eldorerkinov0518-oss/bayan-mxik/main/catalog.json"
# Barcodes added in the site's admin panel after catalog.json was last rebuilt.
CATALOG_EXTRA_URL = "https://bayan-chat-1b132-default-rtdb.europe-west1.firebasedatabase.app/settings/catalog.json"


def app_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / ".config")
    return Path(base) / "mxik-ariza"


@dataclass
class Settings:
    lang: str = "ru"  # interface language: "ru" or "uz"
    phone: str = ""  # 9 digits after +998
    ru_root: str = ""  # folder with the registration certificates; set in the settings
    # "browser": the sheet is downloaded through the program's own browser window,
    # where the user is signed in to Google. "file": a CSV the user downloaded.
    # "site": the products list of the company's mxik bayan site (needs a sign-in there).
    sheet_mode: str = "site"
    site_url: str = SITE_URL
    spreadsheet_id: str = ""
    sheet_gid: str = ""
    csv_path: str = ""
    catalog_url: str = CATALOG_URL
    catalog_extra_url: str = CATALOG_EXTRA_URL
    site: str = "https://tasnif.soliq.uz"
    group: str = "ТОВАРЫ"
    klass: str = "ЛЕКАРСТВЕННЫЕ СРЕДСТВА И ИЗДЕЛИЯ МЕДИЦИНСКОГО НАЗНАЧЕНИЯ"
    subclass: str = "ЛЕКАРСТВЕННЫЕ СРЕДСТВА И ИЗДЕЛИЯ МЕДИЦИНСКОГО НАЗНАЧЕНИЯ"
    position: str = "МЕДИЦИНА (ЛЕКАРСТВЕННЫЕ СРЕДСТВА)"
    unit: str = "штук (ампула)"

    def problems(self) -> list[str]:
        """What must be filled in before the program can work."""
        out = []
        if not re.fullmatch(r"\d{9}", self.phone):
            out.append(tr("Telefon raqami 9 ta raqam bo'lishi kerak (+998 dan keyingi qismi)."))
        if not self.ru_root:
            out.append(tr("RU papkasi ko'rsatilmagan."))
        if self.sheet_mode == "file" and not self.csv_path:
            out.append(tr("Jadvalning CSV fayli ko'rsatilmagan."))
        if self.sheet_mode == "site" and not self.site_url:
            out.append(tr("mxik bayan sayti manzili ko'rsatilmagan."))
        if self.sheet_mode == "browser" and not self.spreadsheet_id:
            out.append(tr("Google jadval ID ko'rsatilmagan."))
        return out


def load(path: Path) -> Settings:
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return Settings()
    known = {f.name for f in fields(Settings)}
    settings = Settings(**{k: str(v) for k, v in raw.items() if k in known and v is not None})
    if settings.site_url.rstrip("/") in OLD_SITE_URLS:  # the site moved to a new server
        settings.site_url = SITE_URL
    return settings


def save(path: Path, settings: Settings) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(asdict(settings), ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def update(settings: Settings, changes: dict) -> Settings:
    """Apply values coming from the settings form; unknown keys are ignored."""
    known = {f.name for f in fields(Settings)}
    data = asdict(settings)
    for key, value in changes.items():
        if key in known and isinstance(value, str):
            data[key] = value.strip()
    data["phone"] = re.sub(r"\D", "", data["phone"])[-9:]
    site = data["site_url"].rstrip("/")
    if site and not re.match(r"https?://", site):
        site = "https://" + site
    data["site_url"] = site
    link = re.search(r"/spreadsheets/d/([\w-]+)", data["spreadsheet_id"])  # a pasted sheet link
    if link:
        gid = re.search(r"[#?&]gid=(\d+)", data["spreadsheet_id"])
        data["spreadsheet_id"], data["sheet_gid"] = link.group(1), gid.group(1) if gid else ""
    if data["lang"] not in LANGUAGES:
        data["lang"] = "ru"
    if data["sheet_mode"] not in ("site", "browser", "file"):
        data["sheet_mode"] = "site"
    return Settings(**data)
