import json
import os
import tempfile
import threading
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

import pytest

from app.markets import Constituent, Universe
from app.source_yahoo import RawQuote, normalize

# Les tests n'écrivent jamais dans backend/data/cache.sqlite3 (app.main crée une app à l'import).
os.environ["FUNDAMENTALS_DB"] = str(Path(tempfile.mkdtemp()) / "test-cache.sqlite3")
# Ni compte-gouttes vers Yahoo : les tests qui l'exercent le construisent avec une source factice.
os.environ["FUNDAMENTALS_TRICKLE"] = "off"
# Ni appel IA réel : des clés vides masquent celles de backend/.env (load_dotenv n'écrase pas une variable définie).
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["TYPESAFE_API_KEY"] = ""
# Ni serveur Laya local : le moteur System One par défaut des tests est Jev, sans clé (donc inactif).
os.environ["SYSTEM_ONE"] = "jev"

FIXTURES = Path(__file__).parent / "fixtures"
FIXTURE_NOW = datetime(2026, 11, 27, 10, 56, tzinfo=timezone.utc)


@pytest.fixture(scope="session")
def base_quote() -> RawQuote:
    payload = json.loads((FIXTURES / "AAPL.json").read_text(encoding="utf-8"))
    return normalize(payload, FIXTURE_NOW)


def make_universe(us_sp100: list[str], us_nasdaq100: list[str] = ()) -> Universe:
    members: dict[str, Constituent] = {}
    for index_id, tickers in (("sp100", us_sp100), ("nasdaq100", us_nasdaq100)):
        for t in tickers:
            prev = members.get(t)
            members[t] = Constituent(t, f"{t} Corp", (prev.indices if prev else ()) + (index_id,))
    return Universe(
        index_members={"sp100": list(us_sp100), "nasdaq100": list(us_nasdaq100),
                       "eurostoxx50": [], "ftse100": [], "nikkei225": []},
        market_members={"us": members, "europe": {}, "asia": {}},
    )


class FakeFetch:
    """Faux `fetch_raw` : compte les appels, échoue à la demande, peut se bloquer après N valeurs."""

    def __init__(self, quote: RawQuote, failures: dict[str, list[Exception]] | None = None,
                 block_after: int | None = None):
        self.quote = quote
        self.failures = {k: list(v) for k, v in (failures or {}).items()}
        self.calls: dict[str, int] = {}
        self.block_after = block_after
        self.release = threading.Event()
        self.reached = threading.Event()
        self._lock = threading.Lock()

    def __call__(self, ticker: str) -> RawQuote:
        with self._lock:
            self.calls[ticker] = self.calls.get(ticker, 0) + 1
            served = sum(self.calls.values())
            errors = self.failures.get(ticker)
            error = errors.pop(0) if errors else None
        if self.block_after is not None and served > self.block_after:
            self.reached.set()
            self.release.wait(timeout=10)
        if error is not None:
            raise error
        return replace(self.quote, name=f"{ticker} (Yahoo)")
