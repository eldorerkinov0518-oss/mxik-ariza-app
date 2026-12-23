"""The products list from the company's mxik bayan site (its Asl Belgisi page).

The site keeps every product registered in Asl Belgisi: barcode, names, registration
certificate (РУ) number and term, ТНВЭД code and status. It is the same base the
«Свод кодов» sheet is filled from, so reading it directly skips the sheet.

Access uses the person's own sign-in on the site: the program reads the sign-in the
site saved in the program's browser and asks the site's server with it. Only the
staff the site's admin has ticked may read the list.
"""

import re
from datetime import date

import requests

from .i18n import tr
from .sheet import Row

SITE_URL = "https://mxik.87-192-253-214.sslip.io"
# Addresses the site had before; a saved setting with one of them moves to SITE_URL by itself.
OLD_SITE_URLS = ("https://mxik.95-182-118-199.sslip.io",)
# The site's public web key (it is in the site's own page); it only turns a sign-in into a short-lived token.
FB_KEY = "AIzaSyB6E3zcDW7--9a9rO5AWhu4udb9twmBiBs"
PUBLISHED = "PUBLISHED"
SIGN_IN_KEYS = ("bayan-user-rt", "bayan-admin-rt")


class SiteError(Exception):
    """The list could not be read; the message is shown to the user."""


class NotSignedIn(SiteError):
    pass


def g13(gtin) -> str:
    """Asl Belgisi gives 14-digit barcodes with a leading zero; the catalog and tasnif use 13."""
    return re.sub(r"^0+(?=\d{13}$)", "", str(gtin or "").strip())


def _iso_day(value) -> date | None:
    m = re.match(r"(\d{4})-(\d\d)-(\d\d)", str(value or ""))
    if not m:
        return None
    try:
        return date(int(m[1]), int(m[2]), int(m[3]))
    except ValueError:
        return None


def rows_from_products(data, invoices=None) -> list[Row]:
    """Turn the site's products.json (and mxik.json) into rows the checker understands.

    Kept: single packs (a shipping box has its own barcode and needs no code) with a
    13-digit barcode. Status «PUBLISHED» becomes the sheet's «Опубликованные».
    """
    if not isinstance(data, dict) or not isinstance(data.get("products"), list):
        raise SiteError(tr("Saytdan kelgan ro'yxat kutilgan ko'rinishda emas."))
    codes = {}
    for gtin, v in ((invoices or {}).get("mxik") or {}).items() if isinstance(invoices, dict) else []:
        if isinstance(v, dict) and v.get("code"):
            codes[g13(gtin)] = str(v["code"])
    rows = []
    for p in data["products"]:
        if not isinstance(p, dict) or p.get("pack") == "BOX":
            continue
        gtin = g13(p.get("gtin"))
        if not re.fullmatch(r"\d{13}", gtin):
            continue
        name = re.sub(r"\s+", " ", str(p.get("ru") or p.get("uz") or "")).strip()
        if not name:
            continue
        ru_to = _iso_day(p.get("ruTo"))
        rows.append(
            Row(
                row_no=len(rows) + 1,
                name=name,
                ru_number=re.sub(r"\s+", " ", str(p.get("ruNo") or "")).strip(),
                tnved=re.sub(r"\D", "", str(p.get("tnved") or "")),
                gtin=gtin,
                pack="",
                ikpu="",
                asl="Опубликованные" if p.get("status") == PUBLISHED else str(p.get("status") or ""),
                ru_to=ru_to.isoformat() if ru_to else "",
                invoice_code=codes.get(gtin, ""),
            )
        )
    return rows


def id_token(refresh_token: str, key: str = FB_KEY, session=None, timeout: float = 20) -> str:
    http = session or requests
    try:
        resp = http.post(
            f"https://securetoken.googleapis.com/v1/token?key={key}",
            data={"grant_type": "refresh_token", "refresh_token": refresh_token},
            timeout=timeout,
        )
    except requests.RequestException as e:
        raise SiteError(tr("Saytga ulanib bo'lmadi: {error}", error=e)) from None
    if resp.status_code in (400, 401, 403):
        raise NotSignedIn(tr("Saytdagi kirish muddati tugagan."))
    try:
        resp.raise_for_status()
        return str(resp.json()["id_token"])
    except (requests.RequestException, ValueError, KeyError) as e:
        raise SiteError(tr("Saytga ulanib bo'lmadi: {error}", error=e)) from None


def _get(site: str, path: str, token: str, session, timeout: float):
    http = session or requests
    try:
        resp = http.get(f"{site.rstrip('/')}/asl/{path}", headers={"Authorization": "Bearer " + token}, timeout=timeout)
    except requests.RequestException as e:
        raise SiteError(tr("Saytga ulanib bo'lmadi: {error}", error=e)) from None
    if resp.status_code == 401:
        raise NotSignedIn(tr("Saytdagi kirish muddati tugagan."))
    if resp.status_code == 403:
        raise SiteError(
            tr("Sizga saytning Asl Belgisi sahifasi ochilmagan. Admin sizni «Ходимлар» ro'yxatida belgilashi kerak.")
        )
    try:
        resp.raise_for_status()
        return resp.json()
    except (requests.RequestException, ValueError) as e:
        raise SiteError(tr("Saytga ulanib bo'lmadi: {error}", error=e)) from None


class TokenCache:
    """Turns the site sign-in into short-lived tokens, reusing one until shortly before it expires."""

    def __init__(self, refresh_token: str, key: str = FB_KEY, session=None, lifetime: float = 50 * 60):
        import time

        self._time = time.monotonic
        self.refresh_token, self.key, self.session, self.lifetime = refresh_token, key, session, lifetime
        self._token, self._until = "", 0.0

    def __call__(self) -> str:
        if not self._token or self._time() >= self._until:
            self._token = id_token(self.refresh_token, self.key, self.session)
            self._until = self._time() + self.lifetime
        return self._token


def fetch_rows(
    site: str, refresh_token: str, key: str = FB_KEY, session=None, timeout: float = 30, token=None
) -> list[Row]:
    token = token() if token else id_token(refresh_token, key, session, timeout)
    products = _get(site, "products.json", token, session, timeout)
    try:
        invoices = _get(site, "mxik.json", token, session, timeout)
    except NotSignedIn:
        raise
    except SiteError:
        invoices = None  # optional: an older server copy has no such file
    return rows_from_products(products, invoices)
