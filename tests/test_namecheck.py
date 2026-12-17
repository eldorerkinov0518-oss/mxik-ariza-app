from mxik_ariza.namecheck import check_name, pack_count


def test_matching_name_passes(catalog):
    item = catalog["4780000000011"]
    assert check_name("Тестамин Раствор для инъекций 100 мг/5мл 5мл ампулы №5(1x5)", "№5", item).ok


def test_spelling_difference_in_form_is_a_warning_not_a_stop(catalog):
    result = check_name("Тестамин раствор для иньекций 100 мг/5 мл №5", "№5", catalog["4780000000011"])
    assert result.ok and result.problems == []
    assert "Раствор для инъекций 100 мг/5 мл" in result.warnings[0]
    assert result.catalog_text.startswith("Тестамин")


def test_wrong_brand_or_pack_count_is_never_just_a_warning(catalog):
    result = check_name("Другой раствор для иньекций 100 мг/5 мл №10", "№10", catalog["4780000000011"])
    assert len(result.problems) == 2 and len(result.warnings) == 1


def test_brand_case_does_not_matter(catalog):
    assert check_name("Пробалин раствор для инъекций 3 мл №1", "№1", catalog["4780000000028"]).ok


def test_latin_brand_in_catalog_matches_cyrillic_name():
    from mxik_ariza.catalog import CatalogItem

    item = CatalogItem("1", "Primafer", "Primafer", "Раствор для инъекций 100 мг/5 мл", "5 стеклянных ампул 5 мл.")
    result = check_name("Примафер Раствор для инъекций 100 мг/5 мл 5 мл №5", "№5", item)
    assert result.ok and result.warnings == []
    assert not check_name("Ферри Раствор для инъекций 100 мг/5 мл 5 мл №5", "№5", item).ok


def test_other_brand_is_reported(catalog):
    result = check_name("Другой раствор для инъекций 3 мл №1", "№1", catalog["4780000000028"])
    assert any("Brend" in p for p in result.problems)


def test_pack_count_must_match_catalog(catalog):
    result = check_name("Тестамин Раствор для инъекций 100 мг/5 мл №10", "№10", catalog["4780000000011"])
    assert any("№10" in p and "5 ta" in p for p in result.problems)


def test_pack_column_must_match_name(catalog):
    result = check_name("Тестамин Раствор для инъекций 100 мг/5 мл №5", "№1", catalog["4780000000011"])
    assert any("Ед-изм" in p for p in result.problems)


def test_name_without_pack_number_is_reported(catalog):
    result = check_name("Тестамин Раствор для инъекций 100 мг/5 мл", "№5", catalog["4780000000011"])
    assert any("№" in p for p in result.problems)


def test_barcode_missing_from_catalog():
    result = check_name("Что-то №1", "№1", None)
    assert result.problems == ["Shtrix-kod mxik bayan katalogida yo'q."]


def test_pack_count_patterns():
    assert pack_count("Картонном пенале 2 блистерная упаковка 10 стеклянных ампул 5 мл.") == 10
    assert pack_count("Картонном пенале 1 стеклянная ампула 5 мл.") == 1
    assert pack_count("Картонном пенале стеклянных ампул 5 шт.") == 5
    assert pack_count("Картонный пенал 1 комплект") is None
