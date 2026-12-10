"""Read-only lookups in the public tasnif.soliq.uz catalog search."""

import re

import requests

from .i18n import tr

SITE = "https://tasnif.soliq.uz"
API_PATH = "/api/cls-api"


class TasnifError(Exception):
    """The lookup failed (network, server); the message is shown to the user."""


def _core(code: str) -> str:
    return re.sub(r"\D", "", code).lstrip("0")


def find_code_by_gtin(gtin: str, site: str = SITE, session=None, timeout: float = 20) -> str | None:
    """Return the MXIK code registered for this barcode, or None when there is none."""
    http = session or requests
    try:
        resp = http.get(
            f"{site}{API_PATH}/mxik/search/by-params",
            params={"gtin": gtin, "page": 0, "size": 20, "lang": "ru"},
            timeout=timeout,
        )
        resp.raise_for_status()
        body = resp.json()
    except (requests.RequestException, ValueError) as e:
        raise TasnifError(tr("tasnif.soliq.uz javob bermadi: {error}", error=e)) from None
    content = ((body or {}).get("data") or {}).get("content") or []
    want = _core(gtin)
    for item in content:
        # internationalCode may hold several barcodes separated by commas or spaces.
        codes = re.split(r"\D+", str(item.get("internationalCode") or ""))
        if want and any(_core(c) == want for c in codes if c) and item.get("mxikCode"):
            return str(item["mxikCode"])
    return None
