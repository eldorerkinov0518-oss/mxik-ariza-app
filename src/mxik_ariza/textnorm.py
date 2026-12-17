"""Text normalisation shared by the name check and the RU file lookup."""

import re


def fold(text: str) -> str:
    """Lower-case and treat ё as е, so spelling variants compare equal."""
    return text.casefold().replace("ё", "е")


def squash(text: str) -> str:
    """Fold and drop all whitespace: '100 мг/5 мл' and '100 мг/5мл' compare equal."""
    return re.sub(r"\s+", "", fold(text))


def clean(text: str) -> str:
    """Trim and collapse runs of whitespace (including line breaks) to one space."""
    return re.sub(r"\s+", " ", text or "").strip()


_CYR = {
    "а": "a",
    "б": "b",
    "в": "v",
    "г": "g",
    "ғ": "g",
    "д": "d",
    "е": "e",
    "ё": "e",
    "ж": "zh",
    "з": "z",
    "и": "i",
    "й": "i",
    "к": "k",
    "қ": "k",
    "л": "l",
    "м": "m",
    "н": "n",
    "о": "o",
    "ў": "o",
    "п": "p",
    "р": "r",
    "с": "s",
    "т": "t",
    "у": "u",
    "ф": "f",
    "х": "h",
    "ҳ": "h",
    "ц": "ts",
    "ч": "ch",
    "ш": "sh",
    "щ": "sch",
    "ъ": "",
    "ы": "y",
    "ь": "",
    "э": "e",
    "ю": "yu",
    "я": "ya",
}
_LAT = (("ph", "f"), ("kh", "h"), ("x", "ks"), ("c", "k"), ("q", "k"), ("w", "v"), ("y", "i"), ("j", "i"))


def skeleton(text: str) -> str:
    """Spell Cyrillic and Latin the same way, so 'Примафер' and 'Primafer' compare equal.

    Only for matching names; never shown to the user. Doubled letters are collapsed
    ('Феррирейн' / 'Ferirein') and y/j/i are treated as one letter.
    """
    out = "".join(_CYR.get(ch, ch) for ch in fold(text))
    for a, b in _LAT:
        out = out.replace(a, b)
    return re.sub(r"([^\W\d_])\1+", r"\1", out)
