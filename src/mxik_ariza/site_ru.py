"""The registration certificate (РУ) taken from the product's Asl Belgisi card.

Used when the RU folder has no file for a product. The mxik bayan site keeps each
product's Asl Belgisi card with its documents; the program asks the site's server
for the card with the person's own sign-in, picks the document that is the РУ,
downloads it and turns it into the one image Tasnif accepts.
"""

import re
from collections.abc import Callable
from pathlib import Path
from urllib.parse import quote

import requests

from .i18n import tr
from .ru_files import make_upload_image, picture_upload_image
from .textnorm import skeleton

# A document is the РУ when its label, description or file name says so; an instruction never is.
_IS_RU = re.compile(r"(?<![^\W\d_])ru(?![^\W\d_])|rui[iy]?atdan|regist|udostover|guvohnoma|certifikat|sertifikat")
_NOT_RU = re.compile(r"instruk|instruct|yo.?riknoma|ioriknoma|listok|vkladish|foto|photo|rasm|maket|etiket|label")


def _texts(f: dict) -> str:
    parts = [f.get("name"), f.get("desc")]
    label = f.get("label")
    parts += list(label.values()) if isinstance(label, dict) else [label]
    return " ".join(str(p) for p in parts if p)


def _shown(f: dict) -> str:
    label = f.get("label")
    if isinstance(label, dict):
        label = label.get("ru") or label.get("uz") or next(iter(label.values()), "")
    return str(f.get("desc") or label or f.get("name") or "?")


def pick_ru(files) -> tuple[dict | None, list[str]]:
    """(the РУ document, names of all documents). None when no document or more than one looks like the РУ."""
    docs = [f for f in files or [] if isinstance(f, dict) and f.get("name")]
    names = [_shown(f) for f in docs]
    hits = [f for f in docs if _IS_RU.search(skeleton(_texts(f))) and not _NOT_RU.search(skeleton(_texts(f)))]
    return (hits[0] if len(hits) == 1 else None), names


class CardRu:
    """Callable used by the checker: (barcode, file stem) -> (image path or None, path of the source, problem)."""

    def __init__(self, site: str, token: Callable[[], str], work_dir: Path, session=None, timeout: float = 60):
        self.site, self.token, self.work_dir = site.rstrip("/"), token, work_dir
        self.http, self.timeout = session or requests, timeout

    def _get(self, path: str):
        return self.http.get(
            f"{self.site}/asl/{path}", headers={"Authorization": "Bearer " + self.token()}, timeout=self.timeout
        )

    def _card(self, gtin: str):
        last = None
        for g in dict.fromkeys([gtin.zfill(14), gtin]):  # the site keeps cards by the 14-digit Asl Belgisi barcode
            last = self._get(f"cards/{quote(g)}.json")
            if last.status_code != 404:
                break
        return last

    def __call__(self, gtin: str, stem: str) -> tuple[Path | None, str, str]:
        try:
            resp = self._card(gtin)
            if resp.status_code == 404:
                return None, "", tr("Asl Belgisi kartasi saytda hali yo'q.")
            resp.raise_for_status()
            card = resp.json()
            doc, names = pick_ru(card.get("files") if isinstance(card, dict) else None)
            if doc is None:
                if not names:
                    return None, "", tr("Asl Belgisi kartasida hujjat yo'q.")
                return (
                    None,
                    "",
                    tr("Asl Belgisi kartasida RU hujjati aniqlanmadi. Hujjatlar: {names}.", names=", ".join(names)),
                )
            got = self._get("file/" + quote(str(doc["name"]), safe=""))
            got.raise_for_status()
            data = got.content
        except (requests.RequestException, ValueError, KeyError) as e:
            return None, "", tr("Asl Belgisi kartasidan RU olinmadi: {error}", error=e)

        self.work_dir.mkdir(parents=True, exist_ok=True)
        safe = re.sub(r"[^\w .-]", "_", stem).strip() or "RU"
        try:
            if data[:5] == b"%PDF-":
                source = self.work_dir / f"{safe} Asl Belgisi.pdf"
                source.write_bytes(data)
                image, _pages = make_upload_image(source, self.work_dir, safe)
            else:
                source = self.work_dir / f"{safe} Asl Belgisi.img"
                source.write_bytes(data)
                image = picture_upload_image(source, self.work_dir, safe)
        except (ValueError, OSError) as e:
            return None, "", tr("Asl Belgisi'dagi RU fayli rasmga aylantirilmadi: {error}", error=e)
        return image, str(source), ""
