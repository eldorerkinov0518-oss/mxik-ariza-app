"""Finds a product's registration certificate (RU) PDF and turns it into one image.

The RU is located by brand folder, not by its DV/M number: one number can be
shared by an old and a new trade name, each with its own certificate file.

tasnif.soliq.uz keeps only the first uploaded file of an application and refuses
files of 2 MB or more, so all non-blank pages are stacked into a single image.
"""

import io
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf
from PIL import Image

from .i18n import tr
from .textnorm import skeleton

MAX_UPLOAD_BYTES = 1_900_000  # the site rejects files >= 2 MB
_LETTER = r"[^\W\d_]"
_RU_TOKEN = re.compile(rf"(?<!{_LETTER})ru(?!{_LETTER})")  # «РУ» or «RU», matched on skeleton()


@dataclass
class RuLookup:
    pdf: Path | None = None
    problems: list[str] = field(default_factory=list)


def _is_brand_folder(folder_name: str, brand: str) -> bool:
    # skeleton(): a Latin catalog brand («Primafer») finds a Cyrillic folder («Примафер») and back.
    return re.search(rf"(?<!{_LETTER}){re.escape(skeleton(brand))}(?!{_LETTER})", skeleton(folder_name)) is not None


def _strip_number(folder_name: str) -> str:
    return re.sub(r"^\s*\d+\s*\.\s*", "", folder_name).strip()


def _brand_folders(folders: list[str], brand: str) -> list[str]:
    matches = [f for f in folders if _is_brand_folder(f, brand)]
    exact = [f for f in matches if skeleton(_strip_number(f)) == skeleton(brand)]
    return exact or matches


def find_ru_pdf(root: Path, brand: str | list[str]) -> RuLookup:
    """Look for '<n>. <brand>/…РУ….pdf' under root.

    brand may list several spellings (the catalog's brand, then the first word of the
    product name); the first one that names a folder is used.
    """
    brands = [b for b in dict.fromkeys([brand] if isinstance(brand, str) else brand) if b and b.strip()]
    try:
        folders = [e.name for e in os.scandir(root) if e.is_dir()]
    except OSError as e:
        return RuLookup(problems=[tr("RU papkasi ochilmadi ({root}): {error}", root=root, error=e.strerror or e)])

    matches: list[str] = []
    for b in brands:
        matches = _brand_folders(folders, b)
        if matches:
            brand = b
            break
    else:
        brand = brands[0] if brands else ""
    if not matches:
        return RuLookup(problems=[tr("«{brand}» nomli papka topilmadi.", brand=" / ".join(brands) or brand)])
    if len(matches) > 1:
        return RuLookup(
            problems=[
                tr(
                    "«{brand}» uchun bir nechta papka bor: {folders}.",
                    brand=brand,
                    folders=", ".join(sorted(matches)),
                )
            ]
        )

    folder = Path(root) / matches[0]
    try:
        pdfs = [p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() == ".pdf"]
    except OSError as e:
        return RuLookup(
            problems=[tr("«{folder}» papkasi o'qilmadi: {error}", folder=matches[0], error=e.strerror or e)]
        )
    ru = sorted(p for p in pdfs if _RU_TOKEN.search(skeleton(p.stem)))
    if not ru:
        if not pdfs:
            return RuLookup(problems=[tr("«{folder}» papkasida PDF fayl yo'q.", folder=matches[0])])
        names = ", ".join(sorted(p.name for p in pdfs)[:8])
        return RuLookup(
            problems=[
                tr(
                    "«{folder}» papkasida nomida «РУ» bor PDF yo'q. Bor fayllar: {names}. "
                    "RU faylining nomiga «РУ» so'zini qo'shing.",
                    folder=matches[0],
                    names=names,
                )
            ]
        )
    if len(ru) > 1:
        names = ", ".join(p.name for p in ru)
        return RuLookup(
            problems=[tr("«{folder}» papkasida bir nechta RU fayli bor: {names}.", folder=matches[0], names=names)]
        )
    return RuLookup(pdf=ru[0])


def _is_blank(img: Image.Image) -> bool:
    hist = img.convert("L").histogram()
    dark = sum(hist[:245])
    return dark / max(1, img.width * img.height) < 0.0005


def render_pages(pdf: Path, dpi: int = 150) -> list[Image.Image]:
    """Render every non-blank page of the PDF."""
    pages = []
    with pymupdf.open(pdf) as doc:
        for page in doc:
            pix = page.get_pixmap(dpi=dpi, alpha=False)
            img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            if not _is_blank(img):
                pages.append(img)
    return pages


def _stack(pages: list[Image.Image]) -> Image.Image:
    width = max(p.width for p in pages)
    sheet = Image.new("RGB", (width, sum(p.height for p in pages)), "white")
    y = 0
    for p in pages:
        sheet.paste(p, ((width - p.width) // 2, y))
        y += p.height
    return sheet


def _encode(img: Image.Image, fmt: str) -> bytes:
    buf = io.BytesIO()
    if fmt == "PNG":
        img.save(buf, "PNG", optimize=True)
    else:
        img.save(buf, "JPEG", quality=85)
    return buf.getvalue()


def picture_upload_image(picture: Path, out_dir: Path, stem: str) -> Path:
    """A scanned РУ that is already a picture (JPG/PNG), written under the upload limit."""
    try:
        with Image.open(picture) as img:
            sheet = img.convert("RGB")
    except Exception as e:  # Pillow raises several error types for files that are not pictures
        raise ValueError(tr("Rasm ochilmadi: {error}", error=e)) from None
    return _write_under_limit(sheet, out_dir, stem)


def _write_under_limit(sheet: Image.Image, out_dir: Path, stem: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^\w .-]", "_", stem).strip() or "RU"
    for scale in (1.0, 0.85, 0.7, 0.6, 0.5):
        img = (
            sheet
            if scale == 1.0
            else sheet.resize((int(sheet.width * scale), int(sheet.height * scale)), Image.LANCZOS)
        )
        data = _encode(img, "PNG")
        if len(data) <= MAX_UPLOAD_BYTES:
            path = out_dir / f"{safe}.png"
            path.write_bytes(data)
            return path
    data = _encode(sheet.resize((sheet.width // 2, sheet.height // 2), Image.LANCZOS), "JPEG")
    if len(data) > MAX_UPLOAD_BYTES:
        raise ValueError(tr("RU rasmi 2 MB dan kichik qilib bo'lmadi."))
    path = out_dir / f"{safe}.jpg"
    path.write_bytes(data)
    return path


def make_upload_image(pdf: Path, out_dir: Path, stem: str) -> tuple[Path, int]:
    """Write one image with all non-blank pages, under the upload limit.

    Returns (image path, number of pages in it). PNG is kept when it fits;
    otherwise the image is scaled down, and JPEG is the last resort.
    """
    try:
        pages = render_pages(pdf)
    except Exception as e:  # PyMuPDF raises its own error types for damaged files
        raise ValueError(tr("PDF ochilmadi: {error}", error=e)) from None
    if not pages:
        raise ValueError(tr("PDF ichida bo'sh bo'lmagan bet yo'q."))
    return _write_under_limit(_stack(pages), out_dir, stem), len(pages)
