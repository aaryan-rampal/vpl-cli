import pytest

from vpl.client import Bib
from vpl.matching import author_matches, clean_title, matching_bibs, surname, title_key


def make_bib(title: str, authors: tuple[str, ...], language: str = "eng") -> Bib:
    return Bib(
        bib_id=title,
        title=title,
        subtitle="",
        authors=authors,
        year="2020",
        format="BK",
        language=language,
        available_copies=0,
        total_copies=1,
        holds=0,
    )


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("The Two Towers (The Lord of the Rings, #2)", "The Two Towers"),
        ("Sapiens: A Brief History of Humankind", "Sapiens"),
        ("Piranesi", "Piranesi"),
    ],
)
def test_clean_title_drops_series_and_subtitle(raw, expected):
    assert clean_title(raw) == expected


def test_title_key_ignores_stopwords_accents_and_apostrophes():
    assert title_key("Notes from Underground") == title_key("Notes From the Underground")
    assert title_key("Man\u2019s Search for Meaning") == ("mans", "search", "for", "meaning")
    assert title_key("Shōgun") == ("shogun",)


@pytest.mark.parametrize(
    ("author", "expected"),
    [("Clarke, Susanna", "clarke"), ("George Orwell.", "orwell"), ("Stephen  King", "king")],
)
def test_surname(author, expected):
    assert surname(author) == expected


def test_author_matches_transliteration_but_not_other_authors():
    assert author_matches("Fyodor Dostoevsky", ("Dostoyevsky, Fyodor",))
    assert not author_matches("Isaac Asimov", ("Brin, David",))


def test_matching_bibs_excludes_sequels_other_languages_and_authors():
    bibs = [
        make_bib("Foundation", ("Asimov, Isaac",)),
        make_bib("Foundation and Empire", ("Asimov, Isaac",)),
        make_bib("Foundation", ("Asimov, Isaac",), language="spa"),
        make_bib("Foundation", ("Someone, Else",)),
    ]
    assert matching_bibs(bibs, "Foundation (Foundation, #1)", "Isaac Asimov") == [bibs[0]]
