"""РУ taken from the product's Asl Belgisi card on the mxik bayan site."""

import io

import requests
from PIL import Image

from mxik_ariza.checker import Status, check_rows
from mxik_ariza.journal import Journal
from mxik_ariza.sheet import parse_rows
from mxik_ariza.site_ru import CardRu, pick_ru

from .conftest import HEADER, make_pdf, sheet_line

GOOD = "Тестамин Раствор для инъекций 100 мг/5 мл 5 мл №5"


class Resp:
    def __init__(self, status=200, body=None, content=b""):
        self.status_code, self._body, self.content = status, body, content

    def json(self):
        if self._body is None:
            raise ValueError("no json")
        return self._body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))


class FakeSite:
    def __init__(self, cards=None, files=None):
        self.cards, self.files, self.asked, self.auth = cards or {}, files or {}, [], set()

    def get(self, url, headers=None, timeout=None):
        path = url.split("/asl/", 1)[1]
        self.asked.append(path)
        self.auth.add(headers["Authorization"])
        if path.startswith("cards/"):
            gtin = path[len("cards/") : -len(".json")]
            return Resp(200, self.cards[gtin]) if gtin in self.cards else Resp(404)
        name = requests.utils.unquote(path[len("file/") :])
        return Resp(200, content=self.files[name]) if name in self.files else Resp(404)


def pdf_bytes(tmp_path):
    return make_pdf(tmp_path / "src" / "ru.pdf").read_bytes()


def jpg_bytes():
    buf = io.BytesIO()
    Image.new("RGB", (800, 1100), "white").save(buf, "JPEG")
    return buf.getvalue()


CARD = {
    "files": [
        {"name": "a1.pdf", "label": {"ru": "Инструкция по медицинскому применению", "uz": "Yo'riqnoma"}},
        {"name": "b2.pdf", "label": {"ru": "Регистрационное удостоверение", "uz": "Ro'yxatdan o'tganlik guvohnomasi"}},
    ]
}


def test_ru_document_is_told_apart_from_the_instruction():
    doc, names = pick_ru(CARD["files"])
    assert doc["name"] == "b2.pdf" and names == [
        "Инструкция по медицинскому применению",
        "Регистрационное удостоверение",
    ]
    assert pick_ru([{"name": "x.pdf", "desc": "РУ DV/M 04674/08/24"}])[0]["name"] == "x.pdf"
    assert pick_ru([{"name": "x.pdf", "desc": "Фото упаковки"}])[0] is None
    two = [{"name": "1.pdf", "desc": "РУ"}, {"name": "2.pdf", "desc": "Регистрационное удостоверение"}]
    assert pick_ru(two)[0] is None  # never guess between two


def test_pdf_from_the_card_becomes_the_upload_image(tmp_path):
    site = FakeSite({"04780000000011": CARD}, {"b2.pdf": pdf_bytes(tmp_path)})
    image, source, problem = CardRu("https://site", lambda: "tok", tmp_path / "work", session=site)(
        "4780000000011", "Тестамин РУ 1"
    )
    assert problem == "" and image.suffix == ".png" and source.endswith(".pdf")
    assert site.asked == ["cards/04780000000011.json", "file/b2.pdf"] and site.auth == {"Bearer tok"}


def test_picture_from_the_card_is_used_and_13_digit_card_is_tried(tmp_path):
    card = {"files": [{"name": "ru.jpg", "desc": "РУ"}]}
    site = FakeSite({"4780000000011": card}, {"ru.jpg": jpg_bytes()})
    image, _source, problem = CardRu("https://site", lambda: "t", tmp_path, session=site)("4780000000011", "x")
    assert problem == "" and image.exists()


def test_missing_card_or_document_says_what_is_there(tmp_path):
    card_ru = CardRu("https://site", lambda: "t", tmp_path, session=FakeSite())
    assert "hali yo'q" in card_ru("4780000000011", "x")[2]
    site = FakeSite({"04780000000011": {"files": [{"name": "a.pdf", "desc": "Инструкция"}]}})
    problem = CardRu("https://site", lambda: "t", tmp_path, session=site)("4780000000011", "x")[2]
    assert "RU hujjati aniqlanmadi" in problem and "Инструкция" in problem


def test_checker_uses_the_card_when_the_folder_has_no_ru(catalog, tmp_path):
    empty_root = tmp_path / "ru"
    empty_root.mkdir()
    site = FakeSite({"04780000000011": CARD}, {"b2.pdf": pdf_bytes(tmp_path)})
    card_ru = CardRu("https://site", lambda: "t", tmp_path / "work", session=site)
    rows = parse_rows([HEADER, sheet_line(1, GOOD)])
    (r,) = check_rows(
        rows, catalog, empty_root, tmp_path / "work", Journal(tmp_path / "j"), lambda g: None, card_ru=card_ru
    )
    assert r.status is Status.READY and r.reasons == [] and r.image.endswith(".png")

    (r,) = check_rows(
        rows,
        catalog,
        empty_root,
        tmp_path / "w2",
        Journal(tmp_path / "j2"),
        lambda g: None,
        card_ru=CardRu("https://site", lambda: "t", tmp_path, session=FakeSite()),
    )
    assert r.status is Status.STOPPED and any("papka topilmadi" in x for x in r.reasons)
    assert any("Asl Belgisi" in x for x in r.reasons)  # both places are named
