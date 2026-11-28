"""Command-line interface: ``vpl search``, ``vpl copies``, ``vpl check``, ``vpl goodreads``."""

import argparse
import json
import logging
import sys
import time
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from vpl import client
from vpl.availability import ON_SHELF, Report, branch_matches, check
from vpl.client import CatalogueError, Copy
from vpl.goodreads import read_shelf
from vpl.logs import setup_logging

logger = logging.getLogger(__name__)
PROGRESS_EVERY = 10


def _count(number: int, singular: str, plural: str | None = None) -> str:
    return f"{number} {singular if number == 1 else plural or singular + 's'}"


def _copy_line(copy: Copy) -> str:
    due = f" due {copy.due_date}" if copy.due_date else ""
    return f"    {copy.branch_name:<40} {copy.status:<12}{due}  [{copy.call_number}]"


def _report_json(report: Report) -> dict:
    return {
        "title": report.title,
        "author": report.author,
        "on_shelf": len(report.on_shelf),
        "copies": len(report.copies),
        "holds": report.holds,
        "next_due": report.next_due,
        "editions": [
            {**asdict(edition.bib), "url": edition.bib.url, "copies": edition.copies}
            for edition in report.editions
        ],
    }


def _print_report(report: Report) -> None:
    print(f"{report.title}" + (f" — {report.author}" if report.author else ""))
    if not report.editions:
        print("  no matching edition in the VPL catalogue")
        return
    for edition in report.editions:
        bib = edition.bib
        counts = f"{_count(bib.holds, 'hold')} on {_count(bib.total_copies, 'copy', 'copies')}"
        print(f"  {bib.year or '?'} edition, {counts}")
        print(f"  {bib.url}")
        if not edition.copies:
            print("    no copies at the selected branches")
        for copy in sorted(edition.copies, key=lambda c: (c.status != ON_SHELF, c.branch_name)):
            print(_copy_line(copy))


def cmd_search(args: argparse.Namespace) -> None:
    """Print catalogue records for a free-text query."""
    bibs = client.search(args.query, fmt=args.format or None, limit=args.limit)
    if args.json:
        print(json.dumps([{**asdict(bib), "url": bib.url} for bib in bibs], indent=2))
        return
    for bib in bibs:
        authors = "; ".join(bib.authors)
        counts = f"{bib.available_copies}/{bib.total_copies} on shelf, {_count(bib.holds, 'hold')}"
        print(f"{bib.bib_id}  {bib.title} — {authors} ({bib.year}, {bib.format}) {counts}")


def cmd_copies(args: argparse.Namespace) -> None:
    """Print copies of one record at the selected branches."""
    found = [copy for copy in client.copies(args.bib_id) if branch_matches(copy, args.branch)]
    if args.json:
        print(json.dumps([asdict(copy) for copy in found], indent=2))
        return
    for copy in sorted(found, key=lambda c: (c.status != ON_SHELF, c.branch_name)):
        print(_copy_line(copy))


def cmd_check(args: argparse.Namespace) -> None:
    """Print branch availability for each matching edition of one book."""
    report = check(args.title, args.author, args.branch, args.format or None)
    if args.json:
        print(json.dumps(_report_json(report), indent=2, default=asdict))
        return
    _print_report(report)


def _summary_line(report: Report, pages: str) -> str:
    if not report.editions:
        state = "not in catalogue"
    elif report.on_shelf:
        branches = sorted({copy.branch_name.split(" Branch")[0] for copy in report.on_shelf})
        state = "ON SHELF: " + ", ".join(branches)
    elif report.copies:
        state = f"out, next due {report.next_due or 'unknown'}"
    else:
        state = "no copies at selected branches"
    return f"{report.title[:50]:<50} {pages or '?':>5}p  {report.holds:>4} holds  {state}"


def cmd_goodreads(args: argparse.Namespace) -> None:
    """Check every book on a Goodreads shelf, printing each book's line as it finishes.

    With ``--json`` it prints one JSON object per line (JSON Lines), so results already
    printed survive if a later request fails.
    """
    books = read_shelf(args.csv, args.shelf)
    logger.info("Checking %d books from shelf %r in %s", len(books), args.shelf, args.csv)
    started = time.perf_counter()
    for index, book in enumerate(books, start=1):
        report = check(book.title, book.author, args.branch, args.format or None)
        if report.on_shelf or not args.on_shelf:
            if args.json:
                row = {**_report_json(report), "pages": book.pages}
                print(json.dumps(row, default=asdict), flush=True)
            else:
                print(_summary_line(report, book.pages), flush=True)
        if index % PROGRESS_EVERY == 0:
            logger.info("Checked %d/%d books", index, len(books))
    logger.info("Checked %d books in %.1fs", len(books), time.perf_counter() - started)


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser for all subcommands."""
    parser = argparse.ArgumentParser(
        prog="vpl", description="Read-only Vancouver Public Library catalogue and availability."
    )
    branch = argparse.ArgumentParser(add_help=False)
    branch.add_argument(
        "--branch",
        "-b",
        action="append",
        default=[],
        help="Branch code (DUN) or name fragment (dunbar). Repeat for several. Default: all.",
    )
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", help="Print JSON instead of text.")
    common.add_argument(
        "--format", default="BK", help="BiblioCommons format code (BK = print book, '' = all)."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    search = sub.add_parser("search", parents=[common], help="Search the catalogue.")
    search.add_argument("query")
    search.add_argument("--limit", type=int, default=10)
    search.set_defaults(handler=cmd_search)

    copies = sub.add_parser("copies", parents=[common, branch], help="Copies of one record ID.")
    copies.add_argument("bib_id", help="Record ID such as S38C7366461, from `vpl search`.")
    copies.set_defaults(handler=cmd_copies)

    one = sub.add_parser("check", parents=[common, branch], help="Branch availability of a book.")
    one.add_argument("title")
    one.add_argument("--author", "-a", help="Author name, to exclude other books with the title.")
    one.set_defaults(handler=cmd_check)

    shelf = sub.add_parser("goodreads", parents=[common, branch], help="Check a Goodreads shelf.")
    shelf.add_argument("csv", type=Path, help="Goodreads library export CSV.")
    shelf.add_argument("--shelf", default="to-read", help="Shelf or tag (default: to-read).")
    shelf.add_argument("--on-shelf", action="store_true", help="Only books on a shelf now.")
    shelf.set_defaults(handler=cmd_goodreads)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return a process exit code."""
    args = build_parser().parse_args(argv)
    log_file = setup_logging()
    logger.debug("Running %s with %s; log file %s", args.command, vars(args), log_file)
    try:
        args.handler(args)
    except (CatalogueError, ValueError, OSError) as error:
        logger.exception("vpl %s failed", args.command)
        print(f"vpl {args.command}: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
