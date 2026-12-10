import pymupdf
import pytest

from mxik_ariza import i18n
from mxik_ariza.catalog import CatalogItem

HEADER = [
    "оч",
    "Наименование препарата",
    "Кол-во",
    "Сумма",
    "Серия",
    "Описание (RU)",
    "Код ТНВЭД",
    "GTIN / Штрих-код",
    "Ед-изм",
    "ИКПУ",
    "Реф цена с НДС",
    "Асл белгиси",
    "Примечание",
    "Статус заявки",
]


def sheet_line(
    n,
    name,
    ru="DV/M 00001/01/25",
    gtin="4780000000011",
    pack="№5",
    ikpu="",
    asl="Опубликованные",
    tnved="3004900002",
):
    return [str(n), name, "", "", "", ru, tnved, gtin, pack, ikpu, "", asl, "", ""]


@pytest.fixture(autouse=True)
def uzbek_messages():
    """The tests assert on the Uzbek texts; the Russian ones are covered by test_i18n.py."""
    i18n.set_language("uz")
    yield
    i18n.set_language("uz")


@pytest.fixture
def catalog():
    return {
        "4780000000011": CatalogItem(
            "4780000000011",
            "Testamin",
            "Тестамин",
            "Раствор для инъекций 100 мг/5 мл",
            "Картонном пенале 1 блистерная упаковка 5 стеклянных ампул 5 мл.",
        ),
        "4780000000028": CatalogItem(
            "4780000000028",
            "Probalin",
            "ПРОБАЛИН",
            "Раствор для инъекций",
            "Картонном пенале 1 стеклянная ампула 3 мл.",
        ),
    }


def make_pdf(path, pages=("Certificate page 1", "Certificate page 2", "")):
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page()
        if text:
            page.insert_text((72, 120), text, fontsize=24)
            page.draw_rect(pymupdf.Rect(72, 200, 500, 600), color=(0, 0, 0), width=2)
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(path)
    doc.close()
    return path


@pytest.fixture
def ru_root(tmp_path):
    root = tmp_path / "ГП"
    make_pdf(root / "7. Тестамин" / "ТЕСТАМИН РУ.pdf")
    (root / "7. Тестамин" / "Тестамин_рус.pdf").write_bytes(b"%PDF-1.4")
    (root / "7. Тестамин" / "Тестамин_узб.pdf").write_bytes(b"%PDF-1.4")
    make_pdf(root / "12. Пробалин" / "ПРОБАЛИН РУ.pdf")
    return root
