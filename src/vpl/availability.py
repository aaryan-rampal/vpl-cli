"""Combine search, matching and per-branch copies into one availability report."""

from dataclasses import dataclass, field

from vpl import client
from vpl.client import Bib, Copy
from vpl.matching import clean_title, matching_bibs, surname

ON_SHELF = "AVAILABLE"


@dataclass(frozen=True)
class Edition:
    """A matching record and its copies at the selected branches."""

    bib: Bib
    copies: tuple[Copy, ...]


@dataclass(frozen=True)
class Report:
    """Availability of one wanted book across its matching editions."""

    title: str
    author: str | None
    editions: tuple[Edition, ...] = field(default=())

    @property
    def copies(self) -> list[Copy]:
        """Return copies of every edition at the selected branches."""
        return [copy for edition in self.editions for copy in edition.copies]

    @property
    def on_shelf(self) -> list[Copy]:
        """Return copies on the shelf now."""
        return [copy for copy in self.copies if copy.status == ON_SHELF]

    @property
    def holds(self) -> int:
        """Return the system-wide hold queue summed over matching editions."""
        return sum(edition.bib.holds for edition in self.editions)

    @property
    def next_due(self) -> str | None:
        """Return the earliest due date among checked-out copies, if any."""
        dates = sorted(copy.due_date for copy in self.copies if copy.due_date)
        return dates[0] if dates else None


def branch_matches(copy: Copy, branches: list[str]) -> bool:
    """Return True when a copy is at one of the branches (code or part of the name)."""
    if not branches:
        return True
    name = copy.branch_name.lower()
    return any(wanted.upper() == copy.branch_code or wanted.lower() in name for wanted in branches)


def check(title: str, author: str | None, branches: list[str], fmt: str | None) -> Report:
    """Find editions of a book and their copies at the given branches.

    Args:
        title: Book title; Goodreads series notes and subtitles are ignored.
        author: Author name used to filter out other books with the same title.
        branches: Branch codes (``DUN``) or name fragments (``dunbar``); empty means all.
        fmt: BiblioCommons format code, such as ``BK``, or None for every format.

    Returns:
        The matching editions, each with copies at the selected branches.

    """
    query = f"{clean_title(title)} {surname(author)}" if author else clean_title(title)
    bibs = matching_bibs(client.search(query, fmt=fmt), title, author)
    editions = []
    for bib in bibs:
        if bib.total_copies == 0:
            editions.append(Edition(bib=bib, copies=()))
            continue
        at_branches = [copy for copy in client.copies(bib.bib_id) if branch_matches(copy, branches)]
        editions.append(Edition(bib=bib, copies=tuple(at_branches)))
    return Report(title=title, author=author, editions=tuple(editions))
