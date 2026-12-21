"""The check step: decides, per sheet row, whether an application can be prepared."""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum
from pathlib import Path

from .catalog import CatalogItem
from .i18n import tr
from .journal import Journal
from .namecheck import check_name
from .ru_files import find_ru_pdf, make_upload_image
from .sheet import Row, pending
from .tasnif import TasnifError


class Status(StrEnum):
    READY = "tayyor"
    WARNING = "ogohlantirish"  # only the wording differs from the catalog; the user decides
    STOPPED = "to'xtatildi"
    HAS_CODE = "kod bor"
    SENT = "yuborilgan"
    DUPLICATE = "takror"


@dataclass
class CheckResult:
    row: Row
    status: Status
    reasons: list[str] = field(default_factory=list)
    catalog_text: str = ""
    ru_pdf: str = ""
    image: str = ""
    pages: int = 0
    code: str = ""
    sent_at: str = ""


def _brand(row: Row, item: CatalogItem | None) -> str:
    if item:
        return item.brand
    return row.name.split(" ")[0] if row.name else ""


def check_rows(
    rows: list[Row],
    catalog: dict[str, CatalogItem],
    ru_root: Path,
    work_dir: Path,
    journal: Journal,
    code_lookup: Callable[[str], str | None],
    progress: Callable[[str], None] = lambda _msg: None,
    today: date | None = None,
    on_lookup: Callable[[str, str | None], None] = lambda _gtin, _code: None,
    hide_known_codes: bool = False,
    rejected: dict[str, str] | None = None,
    card_ru: Callable[[str, str], tuple[Path | None, str, str]] | None = None,
) -> list[CheckResult]:
    """Check every row that still needs a code. Never sends anything.

    on_lookup gets every Tasnif answer (barcode, code or None). hide_known_codes leaves out
    products that already had a code without an application from this program.
    rejected maps a barcode whose last application Tasnif refused to the site's reason:
    such a row may be sent again, but only when the user ticks it after fixing the cause.
    card_ru, when given, takes the РУ from the product's Asl Belgisi card if the RU folder has none.
    """
    rejected = rejected or {}
    today = today or date.today()
    results: list[CheckResult] = []
    first_row_of: dict[str, int] = {}
    known_codes, sent = journal.codes(), journal.sent()

    for row in pending(rows):
        progress(tr("Tekshirilmoqda: {name}", name=row.name))
        if row.gtin and row.gtin in first_row_of:
            results.append(
                CheckResult(
                    row,
                    Status.DUPLICATE,
                    [
                        tr(
                            "Shu shtrix-kod {row}-qatorda ham bor, ariza o'sha qator bo'yicha.",
                            row=first_row_of[row.gtin],
                        )
                    ],
                )
            )
            continue
        if row.gtin:
            first_row_of[row.gtin] = row.row_no

        missing = [
            title
            for value, title in (
                (row.gtin, tr("shtrix-kod")),
                (row.ru_number, tr("RU raqami («Описание (RU)»)")),
                (row.tnved, tr("ТНВЭД kodi")),
            )
            if not value
        ]
        if missing:
            results.append(
                CheckResult(row, Status.STOPPED, [tr("Jadvalda yo'q: {fields}.", fields=", ".join(missing))])
            )
            continue

        code = known_codes.get(row.gtin)
        lookup_failed = ""
        if not code:
            try:
                code = code_lookup(row.gtin)
            except TasnifError as e:
                lookup_failed = str(e)
            if code:
                journal.add_code(row.gtin, row.name, code)
        if not lookup_failed:
            on_lookup(row.gtin, code or None)
        if code:
            if not (hide_known_codes and row.gtin not in sent):
                results.append(CheckResult(row, Status.HAS_CODE, code=code))
            continue
        if row.gtin in sent:
            results.append(CheckResult(row, Status.SENT, sent_at=sent[row.gtin].get("at", "")))
            continue

        item = catalog.get(row.gtin)
        name = check_name(row.name, row.pack, item)
        result = CheckResult(row, Status.READY, list(name.problems), catalog_text=name.catalog_text)
        if row.ru_to and row.ru_to < today.isoformat():
            day = ".".join(reversed(row.ru_to.split("-")))
            result.reasons.append(tr("РУ muddati tugagan: {day}.", day=day))
        if row.invoice_code:
            result.reasons.append(
                tr(
                    "Hisob-fakturalarda bu shtrix-kod uchun {code} kodi ishlatilgan. "
                    "Yangi ariza berishdan oldin tekshiring.",
                    code=row.invoice_code,
                )
            )
        if lookup_failed:
            # Without the lookup a code may already exist; do not risk a second application.
            result.reasons.append(tr("Kod bor-yo'qligi tekshirilmadi: {error}", error=lookup_failed))

        first_word = row.name.split(" ")[0] if row.name else ""
        lookup = find_ru_pdf(ru_root, [_brand(row, item), first_word])
        stem = f"{_brand(row, item)} РУ {row.gtin}"
        if not lookup.pdf and card_ru is not None:
            progress(tr("RU Asl Belgisi kartasidan olinmoqda: {name}", name=row.name))
            image, source, problem = card_ru(row.gtin, stem)
            if image:
                lookup = type(lookup)()  # the folder's problem no longer matters
                result.ru_pdf, result.image, result.pages = source, str(image), 1
            else:
                lookup.problems.append(problem)
        result.reasons.extend(lookup.problems)
        if lookup.pdf:
            result.ru_pdf = str(lookup.pdf)
            try:
                image, result.pages = make_upload_image(lookup.pdf, work_dir, stem)
                result.image = str(image)
            except (ValueError, OSError) as e:
                result.reasons.append(tr("RU fayli rasmga aylantirilmadi: {error}", error=e))

        warnings = list(name.warnings)
        if row.gtin in rejected:
            warnings.insert(
                0,
                tr(
                    "Oldingi ariza rad etilgan: {reason} Sababini tuzatgandan keyin belgilab, qayta yuboring.",
                    reason=rejected[row.gtin] or tr("sabab ko'rsatilmagan."),
                ),
            )
        if result.reasons:
            result.status = Status.STOPPED
            result.reasons.extend(warnings)
        elif warnings:
            result.status = Status.WARNING
            result.reasons = warnings
        results.append(result)
    return results
