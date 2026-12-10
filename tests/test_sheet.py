import pytest

from mxik_ariza.sheet import SheetError, parse_rows, pending, read_csv

from .conftest import HEADER, sheet_line


def test_columns_are_found_by_header_not_position():
    header = list(reversed(HEADER))
    line = list(reversed(sheet_line(1, "Тестамин раствор №5")))
    rows = parse_rows([header, line])
    assert rows[0].name == "Тестамин раствор №5"
    assert rows[0].gtin == "4780000000011"
    assert rows[0].row_no == 2


def test_missing_column_is_reported_by_name():
    header = [h for h in HEADER if h != "ИКПУ"]
    with pytest.raises(SheetError, match="ИКПУ"):
        parse_rows([header])


def test_values_are_cleaned():
    line = sheet_line(1, "  Тестамин   раствор\n№5 ", gtin=" 4780000000011\n", tnved="3004 900002")
    row = parse_rows([HEADER, line])[0]
    assert row.name == "Тестамин раствор №5"
    assert row.gtin == "4780000000011"
    assert row.tnved == "3004900002"


def test_blank_and_short_lines_are_skipped():
    rows = parse_rows([HEADER, [], ["", ""], sheet_line(3, "Тестамин №5")[:8]])
    assert len(rows) == 1 and rows[0].row_no == 4 and rows[0].asl == ""


def test_pending_needs_published_and_no_code():
    rows = parse_rows(
        [
            HEADER,
            sheet_line(1, "A №1", ikpu="03004110002124001"),
            sheet_line(2, "B №1", asl="На модерации"),
            sheet_line(3, "C №1", asl=" опубликованные "),
        ]
    )
    assert [r.name for r in pending(rows)] == ["C №1"]


def test_csv_with_line_breaks_inside_cells(tmp_path):
    path = tmp_path / "s.csv"
    path.write_bytes('a,b\r\n1,"x\ny"\r\n'.encode("utf-8-sig"))
    assert read_csv(path) == [["a", "b"], ["1", "x\ny"]]


def test_unreadable_csv_is_a_sheet_error(tmp_path):
    with pytest.raises(SheetError):
        read_csv(tmp_path / "missing.csv")
