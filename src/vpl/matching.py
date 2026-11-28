"""Title and author matching between a wanted book and catalogue records."""

import re
import unicodedata
from difflib import SequenceMatcher

from vpl.client import Bib

STOPWORDS = frozenset({"a", "an", "and", "the", "of", "from", "in", "on", "to", "or"})
SURNAME_SIMILARITY = 0.8


def _fold(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(char for char in decomposed if not unicodedata.combining(char)).lower()


def clean_title(title: str) -> str:
    """Strip a series note and subtitle, as Goodreads adds them.

    ``"The Two Towers (The Lord of the Rings, #2)"`` becomes ``"The Two Towers"`` and
    ``"Sapiens: A Brief History of Humankind"`` becomes ``"Sapiens"``.
    """
    without_series = re.sub(r"\s*\([^)]*#[^)]*\)\s*$", "", title)
    return without_series.split(":")[0].strip()


def title_key(title: str) -> tuple[str, ...]:
    """Return the comparable words of a title, without punctuation or stopwords."""
    without_apostrophes = re.sub("['\u2019]", "", _fold(clean_title(title)))
    words = re.findall(r"[a-z0-9]+", without_apostrophes)
    return tuple(word for word in words if word not in STOPWORDS)


def surname(author: str) -> str:
    """Return the surname from ``"First Last"`` or ``"Last, First"`` forms."""
    folded = _fold(author).strip().rstrip(".")
    if "," in folded:
        return folded.split(",")[0].strip()
    parts = folded.split()
    return parts[-1] if parts else ""


def author_matches(wanted: str, authors: tuple[str, ...]) -> bool:
    """Return True when the wanted author's surname is close to one of the record's.

    Close rather than equal, so transliterations like Dostoevsky and Dostoyevsky match.
    """
    target = surname(wanted)
    return any(
        SequenceMatcher(None, target, surname(author)).ratio() >= SURNAME_SIMILARITY
        for author in authors
    )


def matching_bibs(bibs: list[Bib], title: str, author: str | None) -> list[Bib]:
    """Keep English records whose title words equal the wanted title's, by the author."""
    wanted = title_key(title)
    return [
        bib
        for bib in bibs
        if bib.language in {"eng", ""}
        and title_key(bib.title) == wanted
        and (author is None or author_matches(author, bib.authors))
    ]
