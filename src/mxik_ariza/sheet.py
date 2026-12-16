"""Reads the «Свод кодов» sheet. The sheet is input only: nothing here writes to it."""

import csv
import re
from dataclasses import dataclass
from pathlib import Path

from .i18n import tr
from .textnorm import clean, fold

# Field -> header text in the sheet. Columns are found by header, not by position,
# so adding or moving columns in the sheet does not break the program.
HEADERS = {
    "name": "Наименование препарата",
    "ru_number": "Описание (RU)",
    "tnved": "Код ТНВЭД",
    "gtin": "GTIN / Штрих-код",
    "pack": "Ед-изм",
    "ikpu": "ИКПУ",
    "asl": "Асл белгиси",
}
ASL_PUBLISHED = "опубликованные"


class SheetError(Exception):
    """The sheet cannot be read as expected; the message is shown to the user."""


@dataclass(frozen=True)
class Row:
    row_no: int  # 1-based row number in the sheet, header is row 1
    name: str
    ru_number: str
    tnved: str
    gtin: str
    pack: str
    ikpu: str
    asl: str
    ru_to: str = ""  # РУ valid until, ISO date; only known when the list comes from the site
    invoice_code: str = ""  # a code the company's own invoices use for this barcode


def parse_rows(values: list[list[str]]) -> list[Row]:
    """Turn raw cell values (first row = header) into rows; blank lines are skipped."""
    if not values:
        raise SheetError(tr("Jadval bo'sh."))
    header = [fold(clean(str(h))) for h in values[0]]
    col = {}
    for field, title in HEADERS.items():
        try:
            col[field] = header.index(fold(title))
        except ValueError:
            raise SheetError(tr("Jadvalda «{title}» ustuni topilmadi.", title=title)) from None

    def cell(line: list, field: str) -> str:
        i = col[field]
        return clean(str(line[i])) if i < len(line) and line[i] is not None else ""

    rows = []
    for n, line in enumerate(values[1:], start=2):
        name = cell(line, "name")
        if not name:
            continue
        rows.append(
            Row(
                row_no=n,
                name=name,
                ru_number=cell(line, "ru_number"),
                tnved=re.sub(r"\D", "", cell(line, "tnved")),
                gtin=re.sub(r"\D", "", cell(line, "gtin")),
                pack=cell(line, "pack"),
                ikpu=re.sub(r"\D", "", cell(line, "ikpu")),
                asl=cell(line, "asl"),
            )
        )
    return rows


def read_csv(path: Path) -> list[list[str]]:
    """Read a CSV downloaded from Google Sheets (cells may contain line breaks)."""
    try:
        with open(path, encoding="utf-8-sig", newline="") as f:
            return [line for line in csv.reader(f)]
    except OSError as e:
        raise SheetError(tr("CSV faylni o'qib bo'lmadi: {error}", error=e)) from None
    except UnicodeDecodeError:
        raise SheetError(tr("CSV fayl UTF-8 emas. Google Sheets'dan qayta yuklab oling.")) from None


def pending(rows: list[Row]) -> list[Row]:
    """Rows that need an application: published in Asl Belgisi and no code yet."""
    return [r for r in rows if fold(r.asl) == ASL_PUBLISHED and not r.ikpu]
