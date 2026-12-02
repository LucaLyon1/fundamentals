import urllib.error
from datetime import date
from pathlib import Path

import pytest

from app import source_fred
from app.source_fred import FredTransientError, download, parse_csv

FIXTURES = Path(__file__).parent / "fixtures" / "fred"


def fixture(series_id: str) -> str:
    return (FIXTURES / f"{series_id}.csv").read_text(encoding="utf-8")


def test_parse_fixture_in_chronological_order():
    obs = parse_csv(fixture("UNRATE"))
    assert obs[-1] == (date(2026, 10, 1), 4.1)
    assert [d for d, _ in obs] == sorted(d for d, _ in obs)


def test_missing_observation_is_ignored():
    # Scénario « Observation FRED manquante » : valeur vide au 26/11/2026.
    obs = dict(parse_csv(fixture("DGS2")))
    assert date(2026, 11, 26) not in obs
    assert obs[date(2026, 11, 27)] == 4.69


def test_dot_and_blank_values_are_ignored():
    text = "observation_date,X\n2026-01-01,1.5\n2026-01-02,.\n2026-01-03,\n2026-01-04,2\n"
    assert parse_csv(text) == [(date(2026, 1, 1), 1.5), (date(2026, 1, 4), 2.0)]


def test_header_only_gives_empty_list():
    assert parse_csv("observation_date,X\n") == []


def failing_urlopen(exc):
    def urlopen(request, timeout):
        raise exc
    return urlopen


@pytest.mark.parametrize("code", [429, 503])
def test_rate_limit_and_server_errors_are_transient(monkeypatch, code):
    error = urllib.error.HTTPError(source_fred.CSV_URL, code, "erreur", {}, None)
    monkeypatch.setattr(source_fred.urllib.request, "urlopen", failing_urlopen(error))
    with pytest.raises(FredTransientError):
        download("UNRATE")


def test_network_error_is_transient(monkeypatch):
    monkeypatch.setattr(source_fred.urllib.request, "urlopen", failing_urlopen(urllib.error.URLError("reset")))
    with pytest.raises(FredTransientError):
        download("UNRATE")


def test_not_found_is_not_transient(monkeypatch):
    error = urllib.error.HTTPError(source_fred.CSV_URL, 404, "absent", {}, None)
    monkeypatch.setattr(source_fred.urllib.request, "urlopen", failing_urlopen(error))
    with pytest.raises(urllib.error.HTTPError):
        download("INCONNUE")
