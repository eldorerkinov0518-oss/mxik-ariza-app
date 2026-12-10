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
