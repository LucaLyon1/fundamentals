"""Marchés, indices et constituants (listes CSV embarquées dans data/universes)."""
import csv
from dataclasses import dataclass
from pathlib import Path

UNIVERSES_DIR = Path(__file__).resolve().parent.parent / "data" / "universes"


@dataclass(frozen=True)
class Index:
    id: str
    label: str
    csv: str
    currency: str  # devise de cotation de référence (majoritaire)
    yahoo: str  # ticker Yahoo de l'indice, sous-jacent d'un produit (spec product-builder)


@dataclass(frozen=True)
class Market:
    id: str
    label: str
    indices: tuple[Index, ...]


MARKETS: tuple[Market, ...] = (
    Market("us", "États-Unis", (
        Index("sp100", "S&P 100", "sp100.csv", "USD", "^OEX"),
        Index("nasdaq100", "Nasdaq 100", "nasdaq100.csv", "USD", "^NDX"),
    )),
    Market("europe", "Europe", (
        Index("eurostoxx50", "Euro Stoxx 50", "eurostoxx50.csv", "EUR", "^STOXX50E"),
        Index("ftse100", "FTSE 100", "ftse100.csv", "GBp", "^FTSE"),
    )),
    Market("asia", "Asie", (
        Index("nikkei225", "Nikkei 225", "nikkei225.csv", "JPY", "^N225"),
    )),
)


@dataclass(frozen=True)
class Constituent:
    ticker: str
    name: str
    indices: tuple[str, ...]  # identifiants des indices du marché contenant la valeur


@dataclass(frozen=True)
class Universe:
    index_members: dict[str, list[str]]  # indice -> tickers, dans l'ordre du CSV
    market_members: dict[str, dict[str, Constituent]]  # marché -> ticker -> constituant (dédoublonné)


def app_index(yahoo: str) -> Index | None:
    """Indice de l'application dont le ticker Yahoo est donné (« ^STOXX50E »)."""
    return next((i for m in MARKETS for i in m.indices if i.yahoo == yahoo), None)


def find_market(market_id: str) -> Market | None:
    return next((m for m in MARKETS if m.id == market_id), None)


def _read_csv(path: Path) -> list[tuple[str, str]]:
    with path.open(encoding="utf-8") as f:
        rows = csv.DictReader(line for line in f if not line.startswith("#"))
        return [(r["ticker"].strip(), r["name"].strip()) for r in rows]


def load_universe(directory: Path = UNIVERSES_DIR) -> Universe:
    index_members: dict[str, list[str]] = {}
    market_members: dict[str, dict[str, Constituent]] = {}
    for market in MARKETS:
        members: dict[str, Constituent] = {}
        for index in market.indices:
            rows = _read_csv(directory / index.csv)
            index_members[index.id] = [ticker for ticker, _ in rows]
            for ticker, name in rows:
                prev = members.get(ticker)
                if prev is None:
                    members[ticker] = Constituent(ticker, name, (index.id,))
                else:
                    members[ticker] = Constituent(ticker, prev.name, prev.indices + (index.id,))
        market_members[market.id] = members
    return Universe(index_members, market_members)
