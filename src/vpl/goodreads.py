"""Read books from a Goodreads library export CSV."""

import csv
from dataclasses import dataclass
from pathlib import Path

REQUIRED_COLUMNS = ("Title", "Author", "Exclusive Shelf", "Bookshelves")


@dataclass(frozen=True)
class ShelfBook:
    """A book from the Goodreads export."""

    title: str
    author: str
    pages: str


def read_shelf(path: Path, shelf: str) -> list[ShelfBook]:
    """Return books on a shelf, matching the exclusive shelf or any custom shelf tag.

    Args:
        path: Goodreads export, from My Books > Import and export > Export library.
        shelf: Shelf name such as ``to-read`` or a custom shelf such as ``books-i-own``.

    Raises:
        ValueError: The file is not a Goodreads library export.

    """
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        missing = [column for column in REQUIRED_COLUMNS if column not in (reader.fieldnames or [])]
        if missing:
            message = (
                f"{path} is missing Goodreads columns {missing}. "
                "Export it from Goodreads: My Books > Import and export > Export library."
            )
            raise ValueError(message)
        books = []
        for row in reader:
            tags = {tag.strip() for tag in row["Bookshelves"].split(",") if tag.strip()}
            if shelf in (row["Exclusive Shelf"], *tags):
                author = " ".join(row["Author"].split())
                books.append(ShelfBook(row["Title"], author, row.get("Number of Pages", "")))
        return books
