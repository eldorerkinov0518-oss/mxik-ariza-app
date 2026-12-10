from mxik_ariza.checker import Status, check_rows
from mxik_ariza.journal import Journal
from mxik_ariza.sheet import parse_rows
from mxik_ariza.tasnif import TasnifError

from .conftest import HEADER, sheet_line

GOOD = "Тестамин Раствор для инъекций 100 мг/5 мл 5 мл №5"


def run(lines, catalog, ru_root, tmp_path, lookup=lambda g: None, journal=None):
    journal = journal or Journal(tmp_path / "journal.jsonl")
    rows = parse_rows([HEADER, *lines])
    return check_rows(rows, catalog, ru_root, tmp_path / "work", journal, lookup), journal


def test_ready_row_has_image_and_catalog_text(catalog, ru_root, tmp_path):
    (r,), _ = run([sheet_line(1, GOOD)], catalog, ru_root, tmp_path)
    assert r.status is Status.READY and r.reasons == []
    assert r.pages == 2 and r.image.endswith(".png") and "Тестамин" in r.catalog_text


def test_rows_with_code_or_unpublished_are_left_out(catalog, ru_root, tmp_path):
    results, _ = run(
        [sheet_line(1, GOOD, ikpu="0300411"), sheet_line(2, GOOD, asl="Черновик")], catalog, ru_root, tmp_path
    )
    assert results == []


def test_same_barcode_twice_gives_one_application(catalog, ru_root, tmp_path):
    a, b = run([sheet_line(1, GOOD), sheet_line(2, GOOD + " ")], catalog, ru_root, tmp_path)[0]
    assert a.status is Status.READY
    assert b.status is Status.DUPLICATE and "2-qatorda" in b.reasons[0]


def test_existing_code_stops_application_and_is_remembered(catalog, ru_root, tmp_path):
    (r,), journal = run([sheet_line(1, GOOD)], catalog, ru_root, tmp_path, lookup=lambda g: "03004000000000001")
    assert r.status is Status.HAS_CODE and r.code == "03004000000000001"
    assert journal.codes() == {"4780000000011": "03004000000000001"}


def test_already_sent_row_is_not_prepared_again(catalog, ru_root, tmp_path):
    journal = Journal(tmp_path / "journal.jsonl")
    journal.add_sent("4780000000011", GOOD, "DV/M 1")
    (r,), _ = run([sheet_line(1, GOOD)], catalog, ru_root, tmp_path, journal=journal)
    assert r.status is Status.SENT and r.sent_at


def test_name_and_ru_problems_are_both_listed(catalog, ru_root, tmp_path):
    line = sheet_line(1, "Нетунет раствор для иньекций №5", gtin="4780000000011")
    (r,), _ = run([line], catalog, ru_root, tmp_path)
    assert r.status is Status.STOPPED
    assert any("Brend" in x for x in r.reasons) and any("shakli" in x for x in r.reasons)


def test_wording_difference_alone_is_a_warning_the_user_can_accept(catalog, ru_root, tmp_path):
    line = sheet_line(1, "Тестамин раствор для иньекций 100 мг/5 мл №5")
    (r,), _ = run([line], catalog, ru_root, tmp_path)
    assert r.status is Status.WARNING and r.image.endswith(".png")
    assert len(r.reasons) == 1 and "shakli" in r.reasons[0]


def test_missing_ru_folder_stops_row(catalog, ru_root, tmp_path):
    line = sheet_line(1, "Пробалин раствор для инъекций 3 мл №1", gtin="4780000000028", pack="№1")
    import shutil

    shutil.rmtree(ru_root / "12. Пробалин")
    (r,), _ = run([line], catalog, ru_root, tmp_path)
    assert r.status is Status.STOPPED and "papka topilmadi" in r.reasons[0]


def test_failed_code_lookup_stops_row(catalog, ru_root, tmp_path):
    def down(_gtin):
        raise TasnifError("aloqa yo'q")

    (r,), _ = run([sheet_line(1, GOOD)], catalog, ru_root, tmp_path, lookup=down)
    assert r.status is Status.STOPPED and "tekshirilmadi" in r.reasons[0]


def test_empty_required_cells_stop_row(catalog, ru_root, tmp_path):
    (r,), _ = run([sheet_line(1, GOOD, ru="", tnved="")], catalog, ru_root, tmp_path)
    assert r.status is Status.STOPPED and "RU raqami" in r.reasons[0] and "ТНВЭД" in r.reasons[0]


def test_barcode_not_in_catalog_uses_first_word_for_ru_lookup(catalog, ru_root, tmp_path):
    (r,), _ = run([sheet_line(1, GOOD, gtin="4780000009999")], catalog, ru_root, tmp_path)
    assert r.status is Status.STOPPED and r.reasons == ["Shtrix-kod mxik bayan katalogida yo'q."]
    assert r.ru_pdf.endswith("ТЕСТАМИН РУ.pdf")
