import pytest
import requests

from mxik_ariza import config
from mxik_ariza.journal import Journal
from mxik_ariza.tasnif import TasnifError, find_code_by_gtin


class FakeResponse:
    def __init__(self, body, status=200):
        self._body, self.status_code = body, status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))

    def json(self):
        if self._body is None:
            raise ValueError("no json")
        return self._body


class FakeSession:
    def __init__(self, response=None, error=None):
        self.response, self.error, self.calls = response, error, []

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, params))
        if self.error:
            raise self.error
        return self.response


def content(*items):
    return FakeResponse({"data": {"content": list(items)}})


def test_code_found_for_exact_barcode():
    s = FakeSession(content({"mxikCode": "03004110002124001", "internationalCode": "4780000000011"}))
    assert find_code_by_gtin("4780000000011", session=s) == "03004110002124001"
    assert s.calls[0][1]["gtin"] == "4780000000011"


def test_barcode_inside_a_list_and_with_leading_zero():
    s = FakeSession(content({"mxikCode": "X1", "internationalCode": "111, 04780000000011"}))
    assert find_code_by_gtin("4780000000011", session=s) == "X1"


def test_other_barcodes_do_not_count():
    s = FakeSession(content({"mxikCode": "X1", "internationalCode": "47800000000119"}))
    assert find_code_by_gtin("4780000000011", session=s) is None


def test_empty_and_malformed_answers_mean_no_code():
    assert find_code_by_gtin("1", session=FakeSession(content())) is None
    assert find_code_by_gtin("1", session=FakeSession(FakeResponse({"data": None}))) is None


@pytest.mark.parametrize(
    "session",
    [
        FakeSession(error=requests.ConnectionError("down")),
        FakeSession(FakeResponse({}, status=500)),
        FakeSession(FakeResponse(None)),
    ],
)
def test_failures_raise_tasnif_error(session):
    with pytest.raises(TasnifError):
        find_code_by_gtin("1", session=session)


def test_journal_roundtrip_and_damaged_line(tmp_path):
    j = Journal(tmp_path / "a" / "journal.jsonl")
    assert j.sent() == {} and j.codes() == {}
    j.add_sent("111", "Тестамин", "DV/M 1")
    with open(j.path, "a", encoding="utf-8") as f:
        f.write('{"event": "sent", "gt')  # crash mid-write
    j2 = Journal(j.path)
    assert list(j2.sent()) == ["111"] and j2.sent()["111"]["name"] == "Тестамин"


def test_journal_code_is_recorded_once(tmp_path):
    j = Journal(tmp_path / "journal.jsonl")
    j.add_code("111", "Тестамин", "0300")
    j.add_code("111", "Тестамин", "0300")
    assert j.codes() == {"111": "0300"} and len(j.entries()) == 1


def test_refusal_reopens_a_barcode_until_it_is_sent_again(tmp_path):
    j = Journal(tmp_path / "journal.jsonl")
    j.add_sent("111", "Тестамин", "DV/M 1")
    j.add_rejected("111", "Тестамин", "Инструкция")
    assert j.sent() == {} and j.rejections()["111"]["reason"] == "Инструкция"
    j.add_sent("111", "Тестамин", "DV/M 1")
    assert list(j.sent()) == ["111"] and j.rejections() == {}


def test_settings_roundtrip_and_validation(tmp_path):
    s = config.update(
        config.Settings(),
        {
            "phone": "+998 (90) 123 45 67",
            "csv_path": " c:/x.csv ",
            "sheet_mode": "weird",
            "unknown": "x",
            "unit": 5,
            "ru_root": " D:/ru ",
            "spreadsheet_id": "https://docs.google.com/spreadsheets/d/abc_DEF-123/edit?gid=77#gid=77",
        },
    )
    assert s.phone == "901234567" and s.csv_path == "c:/x.csv" and s.sheet_mode == "site"
    assert s.ru_root == "D:/ru" and s.spreadsheet_id == "abc_DEF-123" and s.sheet_gid == "77"
    assert s.unit == "штук (ампула)"
    assert s.problems() == []
    config.save(tmp_path / "c" / "config.json", s)
    assert config.load(tmp_path / "c" / "config.json") == s


def test_missing_or_broken_settings_file_gives_defaults(tmp_path):
    assert config.load(tmp_path / "none.json") == config.Settings()
    (tmp_path / "bad.json").write_text("{", encoding="utf-8")
    assert config.load(tmp_path / "bad.json") == config.Settings()
    problems = config.Settings().problems()
    assert any("Telefon" in p for p in problems) and any("RU papkasi" in p for p in problems)
    assert not any("Google jadval" in p for p in problems)  # the default source is the mxik bayan site
    assert config.update(config.Settings(), {"site_url": ""}).problems()[-1].startswith("mxik bayan sayti")


def test_admin_added_barcodes_are_parsed_and_bad_entries_skipped():
    from mxik_ariza.catalog import CatalogError, load_extra

    good = {
        "b": "Гемотофер",
        "d": "Раствор для инъекций 100 мг/5 мл",
        "k": "10005845",
        "n": "Gemotofer",
        "p": "Картонном пенале 1 стеклянная ампула 5 мл.",
    }
    data = {
        "4780090867092": good,
        "4780090867078": {"b": "Вазомелд", "d": "Раствор", "n": "Vazomeld"},  # no pack text
        "not-a-barcode": {"b": "x", "d": "x", "n": "x", "p": "x"},
        "4780090867085": "text",
    }
    items = load_extra(data)
    assert list(items) == ["4780090867092"]
    assert items["4780090867092"].brand == "Гемотофер" and items["4780090867092"].name_lat == "Gemotofer"
    assert load_extra(None) == {}
    with pytest.raises(CatalogError):
        load_extra(["x"])


def test_tasnif_dates_are_read_in_both_forms():
    from mxik_ariza.filler import iso_day

    assert iso_day("06.12.2026 18:08") == "2026-12-06T18:08"
    assert iso_day("2026-12-06T18:08:00") == "2026-12-06T18:08:00"
    assert iso_day(None) == "" and iso_day("вчера") == ""


def test_site_address_moves_from_the_old_server_and_is_tidied(tmp_path):
    path = tmp_path / "config.json"
    path.write_text('{"phone": "901234567", "site_url": "https://mxik.95-182-118-199.sslip.io/"}', encoding="utf-8")
    s = config.load(path)
    assert s.site_url == config.SITE_URL and s.phone == "901234567"
    path.write_text('{"site_url": "https://mxik.example.uz"}', encoding="utf-8")
    assert config.load(path).site_url == "https://mxik.example.uz"  # an address the user chose is kept
    assert config.update(config.Settings(), {"site_url": " mxik.example.uz/ "}).site_url == "https://mxik.example.uz"
