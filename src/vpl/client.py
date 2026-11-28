"""BiblioCommons gateway client for the Vancouver Public Library catalogue."""

import json
import logging
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

logger = logging.getLogger(__name__)

API_ROOT = "https://gateway.bibliocommons.com/v2/libraries/vpl/bibs"
RECORD_URL = "https://vpl.bibliocommons.com/v2/record/{bib_id}"
USER_AGENT = "vpl-cli/0.1 (+https://github.com/aaryan-rampal/vpl-cli)"
TIMEOUT_SECONDS = 30
REQUEST_INTERVAL_SECONDS = 1.0
RETRY_STATUSES = frozenset({403, 429, 500, 502, 503, 504})
RETRY_BACKOFF_SECONDS = (15, 60)
_last_request = float("-inf")


class CatalogueError(RuntimeError):
    """Raised when the VPL catalogue gateway cannot be read."""


@dataclass(frozen=True)
class Bib:
    """One catalogue record (a specific edition) with system-wide counts."""

    bib_id: str
    title: str
    subtitle: str
    authors: tuple[str, ...]
    year: str
    format: str
    language: str
    available_copies: int
    total_copies: int
    holds: int

    @property
    def url(self) -> str:
        """Return the public catalogue page for this record."""
        return RECORD_URL.format(bib_id=self.bib_id)


@dataclass(frozen=True)
class Copy:
    """One physical item of a record at a branch."""

    branch_code: str
    branch_name: str
    status: str
    due_date: str | None
    collection: str
    call_number: str


def _wait_for_turn() -> None:
    global _last_request  # noqa: PLW0603 - one process-wide request clock
    delay = _last_request + REQUEST_INTERVAL_SECONDS - time.monotonic()
    if delay > 0:
        time.sleep(delay)
    _last_request = time.monotonic()


def _fetch(url: str) -> dict:
    request = urllib.request.Request(  # noqa: S310 - URL is always the https gateway
        url, headers={"Accept": "application/json", "User-Agent": USER_AGENT}
    )
    _wait_for_turn()
    logger.debug("GET %s", url)
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310
        return json.load(response)


def _get_json(url: str) -> dict:
    for attempt, backoff in enumerate((*RETRY_BACKOFF_SECONDS, None), start=1):
        try:
            return _fetch(url)
        except urllib.error.HTTPError as error:
            if error.code not in RETRY_STATUSES:
                message = f"VPL catalogue returned HTTP {error.code} for {url}."
                raise CatalogueError(message) from error
            if backoff is None:
                message = (
                    f"VPL catalogue kept returning HTTP {error.code} for {url}. "
                    "It rate-limits clients that send many requests; wait 15 to 30 minutes "
                    "and try again, or check fewer books at once."
                )
                raise CatalogueError(message) from error
            logger.warning(
                "HTTP %d from VPL catalogue (attempt %d); retrying in %ds",
                error.code,
                attempt,
                backoff,
            )
            time.sleep(backoff)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
            message = (
                f"Could not read VPL catalogue at {url}: {error}. "
                "Check your network connection, or open the URL in a browser to see if "
                "the BiblioCommons gateway changed."
            )
            raise CatalogueError(message) from error
    message = f"Unreachable retry state for {url}"
    raise AssertionError(message)


def _parse_bib(bib_id: str, raw: dict) -> Bib:
    info = raw.get("briefInfo", {})
    counts = raw.get("availability", {})
    return Bib(
        bib_id=bib_id,
        title=info.get("title", ""),
        subtitle=info.get("subtitle") or "",
        authors=tuple(info.get("authors") or ()),
        year=info.get("publicationDate") or "",
        format=info.get("format") or "",
        language=info.get("primaryLanguage") or "",
        available_copies=counts.get("availableCopies") or 0,
        total_copies=counts.get("totalCopies") or 0,
        holds=counts.get("heldCopies") or 0,
    )


def search(query: str, fmt: str | None = "BK", limit: int = 25) -> list[Bib]:
    """Search the catalogue and return records in relevance order.

    Args:
        query: Free-text search, such as a title and author surname.
        fmt: BiblioCommons format code to filter on (``BK`` is print book), or None for all.
        limit: Maximum number of records to return. The gateway returns one page of up
            to 25 search results, so larger limits do not return more.

    Returns:
        Matching records with system-wide copy and hold counts.

    """
    params = {"query": query, "searchType": "smart"}
    if fmt:
        params["f_FORMAT"] = fmt
    data = _get_json(f"{API_ROOT}/search?{urllib.parse.urlencode(params)}")
    order = data.get("catalogSearch", {}).get("results", [])
    bibs = data.get("entities", {}).get("bibs", {})
    ids: list[str] = []
    for result in order:
        for bib_id in [result.get("representative"), *result.get("manifestations", [])]:
            if bib_id and bib_id not in ids:
                ids.append(bib_id)
    ids += [bib_id for bib_id in bibs if bib_id not in ids]
    return [_parse_bib(bib_id, bibs[bib_id]) for bib_id in ids if bib_id in bibs][:limit]


def copies(bib_id: str) -> list[Copy]:
    """Return every physical copy of a record with its branch and status."""
    data = _get_json(f"{API_ROOT}/{urllib.parse.quote(bib_id)}/availability")
    items = data.get("entities", {}).get("bibItems", {}).values()
    return [
        Copy(
            branch_code=item.get("branch", {}).get("code", ""),
            branch_name=(item.get("branchName") or "").lstrip("_"),
            status=item.get("availability", {}).get("status", "UNKNOWN"),
            due_date=item.get("dueDate"),
            collection=item.get("collection") or "",
            call_number=item.get("callNumber") or "",
        )
        for item in items
    ]
