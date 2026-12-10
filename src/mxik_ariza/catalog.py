"""The mxik bayan catalog: barcode -> registered product description.

The catalog has two parts, and the site itself merges them the same way:
catalog.json in the repository, and the barcodes the admin added later from a
GS1 list (the site's shared database, settings/catalog). Reading only the first
part makes freshly added products look missing.
"""

from dataclasses import dataclass

import requests

from .i18n import tr


class CatalogError(Exception):
    """The catalog cannot be loaded; the message is shown to the user."""


@dataclass(frozen=True)
class CatalogItem:
    gtin: str
    name_lat: str
    brand: str
    form: str
    pack: str

    @property
    def text(self) -> str:
        return f"{self.brand} · {self.form} · {self.pack}"


def load_catalog(data: dict) -> dict[str, CatalogItem]:
    """Parse catalog.json: {"catalog": [[gtin, latin name, brand, form, pack], ...]}."""
    try:
        items = data["catalog"]
        return {str(i[0]).strip(): CatalogItem(*(str(x).strip() for x in i[:5])) for i in items}
    except (KeyError, TypeError, IndexError):
        raise CatalogError(tr("Katalog fayli kutilgan ko'rinishda emas.")) from None


def fetch_catalog(url: str, timeout: float = 20) -> dict[str, CatalogItem]:
    try:
        resp = requests.get(url, timeout=timeout)
        resp.raise_for_status()
        return load_catalog(resp.json())
    except (requests.RequestException, ValueError) as e:
        raise CatalogError(tr("Katalogni yuklab bo'lmadi: {error}", error=e)) from None


def load_extra(data) -> dict[str, CatalogItem]:
    """Parse the admin-added barcodes: {gtin: {"n": latin name, "b": brand, "d": form, "p": pack}}."""
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise CatalogError(tr("Katalog fayli kutilgan ko'rinishda emas."))
    items = {}
    for gtin, v in data.items():
        fields = [v.get(k) for k in ("n", "b", "d", "p")] if isinstance(v, dict) else []
        if str(gtin).isdigit() and len(fields) == 4 and all(isinstance(x, str) for x in fields):
            items[str(gtin)] = CatalogItem(str(gtin), *(x.strip() for x in fields))
    return items


def fetch_extra(url: str, timeout: float = 20) -> dict[str, CatalogItem]:
    try:
        resp = requests.get(url, timeout=timeout)
        resp.raise_for_status()
        return load_extra(resp.json())
    except (requests.RequestException, ValueError) as e:
        raise CatalogError(tr("Katalogni yuklab bo'lmadi: {error}", error=e)) from None
