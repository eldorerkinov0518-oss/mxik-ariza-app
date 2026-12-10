"""Both interface languages: every message has a Russian text with the same placeholders."""

import ast
import string
from pathlib import Path

from mxik_ariza import config, i18n
from mxik_ariza.app import App
from mxik_ariza.namecheck import check_name

SRC = Path(__file__).parent.parent / "src" / "mxik_ariza"


def tr_calls():
    for path in SRC.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "tr":
                first = node.args[0]
                assert isinstance(first, ast.Constant), f"{path.name}:{node.lineno} tr() needs a literal text"
                yield path.name, node.lineno, first.value, {k.arg for k in node.keywords}


def fields(template: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(template) if name}


def test_every_message_has_a_russian_text_with_the_same_placeholders():
    used = set()
    for file, line, text, passed in tr_calls():
        used.add(text)
        assert text in i18n.RU, f"{file}:{line} has no Russian text: {text!r}"
        assert fields(text) == fields(i18n.RU[text]) == passed, f"{file}:{line} placeholders differ: {text!r}"
    assert set(i18n.RU) == used, f"unused Russian texts: {set(i18n.RU) - used}"


def test_language_switch_changes_messages(catalog):
    item = catalog["4780000000011"]
    i18n.set_language("ru")
    assert check_name("Тестамин раствор №5", "№5", item).warnings == [
        "Лекарственная форма или дозировка отличается: в каталоге «Раствор для инъекций 100 мг/5 мл»."
    ]
    i18n.set_language("uz")
    assert "Dori shakli" in check_name("Тестамин раствор №5", "№5", item).warnings[0]


def test_unknown_language_falls_back_to_russian():
    i18n.set_language("en")
    assert i18n.get_language() == "ru"
    assert config.update(config.Settings(), {"lang": "en"}).lang == "ru"
    assert config.Settings().lang == "ru"


def test_program_starts_in_the_saved_language_and_switches(tmp_path):
    app = App(tmp_path)
    assert app.snapshot()["lang"] == "ru" and "9 цифр" in app.snapshot()["settings_problems"][0]
    app.handle({"cmd": "save_settings", "settings": {"lang": "uz"}})
    assert app.snapshot()["lang"] == "uz" and app.snapshot()["message"] == "Sozlamalar saqlandi."
    assert "9 ta raqam" in app.snapshot()["settings_problems"][0]
    assert App(tmp_path).snapshot()["lang"] == "uz"
