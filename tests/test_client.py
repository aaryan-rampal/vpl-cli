import io
import urllib.error
from email.message import Message

import pytest

from vpl import client


def http_error(code: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError("https://example", code, "error", Message(), io.BytesIO())


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    sleeps: list[float] = []
    monkeypatch.setattr(client.time, "sleep", sleeps.append)
    return sleeps


def test_retries_rate_limit_then_succeeds(monkeypatch, no_sleep):
    responses = [http_error(403), {"ok": True}]

    def fake_fetch(url):
        result = responses.pop(0)
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(client, "_fetch", fake_fetch)
    assert client._get_json("https://gateway") == {"ok": True}
    assert no_sleep == [client.RETRY_BACKOFF_SECONDS[0]]


def test_gives_actionable_error_after_retries(monkeypatch):
    def always_429(url):
        raise http_error(429)

    monkeypatch.setattr(client, "_fetch", always_429)
    with pytest.raises(client.CatalogueError, match="rate-limits"):
        client._get_json("https://gateway")


def test_does_not_retry_not_found(monkeypatch):
    calls = []

    def not_found(url):
        calls.append(url)
        raise http_error(404)

    monkeypatch.setattr(client, "_fetch", not_found)
    with pytest.raises(client.CatalogueError, match="HTTP 404"):
        client._get_json("https://gateway")
    assert len(calls) == 1
