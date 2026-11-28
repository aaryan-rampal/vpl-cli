import json
import logging
from pathlib import Path

import pytest

from vpl import cli, client, logs
from vpl.client import Bib, Copy

BIB = Bib(
    bib_id="S1",
    title="Piranesi",
    subtitle="",
    authors=("Clarke, Susanna",),
    year="2020",
    format="BK",
    language="eng",
    available_copies=1,
    total_copies=3,
    holds=5,
)
COPIES = [
    Copy("DUN", "Dunbar Branch Library", "AVAILABLE", None, "Adult Fiction", "FIC CLA"),
    Copy("KER", "Kerrisdale Branch Library", "CHECKED_OUT", "2026-12-10", "Adult Fiction", "FIC"),
    Copy("CEN", "Central Branch", "ON_HOLD", None, "Adult Fiction", "FIC CLA"),
]
EXPORT_HEADER = "Book Id,Title,Author,Number of Pages,Exclusive Shelf,Bookshelves\n"


@pytest.fixture(autouse=True)
def fake_catalogue(monkeypatch, tmp_path):
    monkeypatch.setattr(client, "search", lambda query, fmt="BK", limit=25: [BIB])
    monkeypatch.setattr(client, "copies", lambda bib_id: COPIES)
    monkeypatch.setattr(logs, "LOG_DIR", tmp_path / "logs")
    yield
    root = logging.getLogger()
    for handler in root.handlers[:]:
        root.removeHandler(handler)
        handler.close()


def test_check_filters_branches_by_code_and_name(capsys):
    assert cli.main(["check", "Piranesi", "-a", "Clarke", "-b", "dun", "-b", "KER"]) == 0
    out = capsys.readouterr().out
    assert "Dunbar Branch Library" in out
    assert "Kerrisdale Branch Library" in out
    assert "Central" not in out


def test_check_json_reports_counts(capsys):
    assert cli.main(["check", "Piranesi", "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["on_shelf"] == 1
    assert report["copies"] == 3
    assert report["holds"] == 5
    assert report["next_due"] == "2026-12-10"


def test_goodreads_shelf_lists_on_shelf_branches(tmp_path: Path, capsys):
    export = tmp_path / "export.csv"
    export.write_text(
        EXPORT_HEADER
        + '1,Piranesi,Susanna Clarke,245,to-read,"to-read, fantasy"\n'
        + "2,Other Book,Someone,100,read,\n",
        encoding="utf-8",
    )
    assert cli.main(["goodreads", str(export), "--shelf", "fantasy"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 1
    assert "ON SHELF: Dunbar" in lines[0]


def test_goodreads_rejects_non_export_csv(tmp_path: Path, capsys):
    bad = tmp_path / "bad.csv"
    bad.write_text("a,b\n1,2\n", encoding="utf-8")
    assert cli.main(["goodreads", str(bad)]) == 1
    assert "Export library" in capsys.readouterr().err
