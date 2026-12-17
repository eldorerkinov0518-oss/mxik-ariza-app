"""Compares a product name from the sheet with its catalog entry.

The program never corrects a name itself. A different brand or pack count holds
the row until the sheet is fixed. A difference only in the wording of the dosage
form (usually a spelling slip) is a warning: the user may still choose to apply.
"""

import re
from dataclasses import dataclass, field

from .catalog import CatalogItem
from .i18n import tr
from .textnorm import fold, skeleton, squash


@dataclass
class NameResult:
    problems: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    catalog_text: str = ""

    @property
    def ok(self) -> bool:
        return not self.problems


def pack_count(pack_text: str) -> int | None:
    """Ampoules per pack from a catalog pack description, None when it does not say."""
    text = fold(pack_text)
    m = re.search(r"(\d+)\s+(?:стеклянн\w*\s+)?ампул", text) or re.search(r"ампул\w*\s+(\d+)\s*шт", text)
    return int(m.group(1)) if m else None


def number_sign(text: str) -> int | None:
    """The N of a '№N' marker, e.g. '№10(2x5)' -> 10."""
    m = re.search(r"№\s*(\d+)", text)
    return int(m.group(1)) if m else None


def check_name(name: str, pack: str, item: CatalogItem | None) -> NameResult:
    if item is None:
        return NameResult([tr("Shtrix-kod mxik bayan katalogida yo'q.")])
    result = NameResult(catalog_text=item.text)

    # skeleton(): the catalog may spell the brand in Latin («Primafer») and the name in Cyrillic («Примафер»).
    words = re.findall(r"[^\W\d_]+(?:-[^\W\d_]+)*", skeleton(name))
    same_start = skeleton(squash(name)).startswith(skeleton(squash(item.brand)))
    if skeleton(item.brand) not in words and not same_start:
        result.problems.append(tr("Brend farq qiladi: katalogda «{brand}».", brand=item.brand))

    if squash(item.form) not in squash(name):
        result.warnings.append(tr("Dori shakli yoki dozasi farq qiladi: katalogda «{form}».", form=item.form))

    in_name, in_pack, in_catalog = number_sign(name), number_sign(pack), pack_count(item.pack)
    if in_name is None:
        result.problems.append(tr("Nomda qadoq soni (№) ko'rsatilmagan."))
    elif in_catalog is not None and in_name != in_catalog:
        result.problems.append(
            tr(
                "Qadoq soni farq qiladi: nomda №{in_name}, katalogda {in_catalog} ta ampula.",
                in_name=in_name,
                in_catalog=in_catalog,
            )
        )
    if in_name is not None and in_pack is not None and in_name != in_pack:
        result.problems.append(
            tr(
                "Nomdagi №{in_name} «Ед-изм» ustunidagi №{in_pack} ga mos emas.",
                in_name=in_name,
                in_pack=in_pack,
            )
        )
    return result
