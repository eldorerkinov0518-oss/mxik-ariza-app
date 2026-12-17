import pytest
from PIL import Image

from mxik_ariza.ru_files import MAX_UPLOAD_BYTES, find_ru_pdf, make_upload_image

from .conftest import make_pdf


def test_finds_ru_pdf_and_ignores_instruction_files(ru_root):
    found = find_ru_pdf(ru_root, "Тестамин")
    assert found.pdf.name == "ТЕСТАМИН РУ.pdf" and not found.problems


def test_brand_case_is_ignored(ru_root):
    assert find_ru_pdf(ru_root, "пробалин").pdf.name == "ПРОБАЛИН РУ.pdf"


def test_missing_brand_folder(ru_root):
    assert "papka topilmadi" in find_ru_pdf(ru_root, "Нетунет").problems[0]


def test_longer_brand_does_not_match_shorter_request(ru_root):
    (ru_root / "30. Тестаминол").mkdir()
    assert find_ru_pdf(ru_root, "Тестамин").pdf is not None
    assert find_ru_pdf(ru_root, "Тест").pdf is None


def test_exact_folder_wins_over_folder_with_suffix(ru_root):
    make_pdf(ru_root / "31. Тестамин BAYAN" / "x РУ.pdf")
    assert find_ru_pdf(ru_root, "Тестамин").pdf.parent.name == "7. Тестамин"


def test_two_ru_files_are_not_guessed(ru_root):
    make_pdf(ru_root / "7. Тестамин" / "РУ старый.pdf")
    found = find_ru_pdf(ru_root, "Тестамин")
    assert found.pdf is None and "bir nechta RU" in found.problems[0]


def test_folder_without_ru_file(ru_root):
    (ru_root / "7. Тестамин" / "ТЕСТАМИН РУ.pdf").unlink()
    problem = find_ru_pdf(ru_root, "Тестамин").problems[0]
    assert "«РУ» bor PDF yo'q" in problem and "Bor fayllar:" in problem  # the user sees what is there


def test_latin_catalog_brand_finds_cyrillic_folder_and_latin_ru(ru_root):
    make_pdf(ru_root / "12. Примафер" / "Primafer RU.pdf")
    make_pdf(ru_root / "12. Примафер" / "Primafer instruksiya.pdf")
    assert find_ru_pdf(ru_root, "Primafer").pdf.name == "Primafer RU.pdf"


def test_second_spelling_is_tried_when_the_first_names_no_folder(ru_root):
    assert find_ru_pdf(ru_root, ["Нетунет", "Тестамин"]).pdf.name == "ТЕСТАМИН РУ.pdf"
    assert "Нетунет / Другой" in find_ru_pdf(ru_root, ["Нетунет", "Другой"]).problems[0]


def test_ru_inside_a_word_is_not_an_ru_file(ru_root):
    folder = ru_root / "13. Крукс"
    make_pdf(folder / "Инструкция Крукс.pdf")
    assert find_ru_pdf(ru_root, "Крукс").pdf is None


def test_unreachable_root_is_a_problem_not_a_crash(tmp_path):
    assert "ochilmadi" in find_ru_pdf(tmp_path / "none", "Тестамин").problems[0]


def test_blank_pages_are_dropped_and_pages_stacked(ru_root, tmp_path):
    image, pages = make_upload_image(ru_root / "7. Тестамин" / "ТЕСТАМИН РУ.pdf", tmp_path / "out", "Тестамин РУ")
    assert pages == 2
    assert image.suffix == ".png" and image.stat().st_size <= MAX_UPLOAD_BYTES
    with Image.open(image) as img:
        assert img.height > img.width * 2  # two A4 pages stacked


def test_pdf_with_only_blank_pages_is_refused(tmp_path):
    pdf = make_pdf(tmp_path / "blank.pdf", pages=("", ""))
    with pytest.raises(ValueError, match="bo'sh"):
        make_upload_image(pdf, tmp_path / "out", "x")


def test_damaged_pdf_is_refused(tmp_path):
    bad = tmp_path / "bad.pdf"
    bad.write_bytes(b"not a pdf")
    with pytest.raises(ValueError, match="ochilmadi"):
        make_upload_image(bad, tmp_path / "out", "x")
