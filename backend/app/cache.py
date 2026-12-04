"""Cache SQLite : une fiche JSON par valeur, et la date du dernier rafraîchissement par marché.

La couche légère de l'univers a ses propres tables (`universe_quotes`, `fx_rates`) ; sa fraîcheur
est rangée dans `market_refresh` sous la clé `universe`. Les séries macro sont dans `macro_series`,
leur fraîcheur sous la clé `macro`.

Le Terminal (spec ai-terminal) ajoute `on_demand_cache` (données récupérées à la demande, TTL géré par
l'appelant) et `terminal_views` (vues sauvegardées).

Une connexion par opération et une transaction par écriture : chaque valeur écrite est
immédiatement visible des lectures concurrentes (affichage progressif).
"""
import json
import os
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

from app.models import (
    EconomySeriesOut, FxOut, MarketNewsItemOut, MarketSeriesOut, NewsRecord, RevisionsRecord, StockDetailsRecord, StockSnapshot,
    UniverseQuote, ValuationSeriesOut,
)

DEFAULT_DB = Path(__file__).resolve().parent.parent / "data" / "cache.sqlite3"

SCHEMA = """
CREATE TABLE IF NOT EXISTS snapshots (
    market TEXT NOT NULL,
    ticker TEXT NOT NULL,
    payload TEXT NOT NULL,
    as_of TEXT,
    status TEXT NOT NULL,
    PRIMARY KEY (market, ticker)
);
CREATE TABLE IF NOT EXISTS market_refresh (
    market TEXT PRIMARY KEY,
    last_refreshed_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS stock_details (
    market TEXT NOT NULL,
    ticker TEXT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (market, ticker)
);
CREATE TABLE IF NOT EXISTS news (
    ticker TEXT PRIMARY KEY,
    payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS analyst_revisions (
    ticker TEXT PRIMARY KEY,
    payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS visual_templates (
    id TEXT PRIMARY KEY,
    agent TEXT NOT NULL,
    status TEXT NOT NULL,
    payload TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS universe_quotes (
    ticker TEXT PRIMARY KEY,
    payload TEXT NOT NULL,
    as_of TEXT
);
CREATE TABLE IF NOT EXISTS fx_rates (
    currency TEXT PRIMARY KEY,
    rate REAL NOT NULL,
    as_of TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS macro_series (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    payload TEXT NOT NULL,
    as_of TEXT
);
CREATE TABLE IF NOT EXISTS market_news (
    id TEXT PRIMARY KEY,
    published_at TEXT NOT NULL,
    importance INTEGER NOT NULL,
    category TEXT NOT NULL,
    payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS on_demand_cache (
    key TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    payload TEXT NOT NULL,
    as_of TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS terminal_views (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    payload TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""

UNIVERSE_KEY = "universe"  # clé de fraîcheur de l'univers dans `market_refresh`
MACRO_KEY = "macro"  # clé de fraîcheur des données macro dans `market_refresh`
MACRO_KINDS = {MarketSeriesOut: "market", EconomySeriesOut: "economy", ValuationSeriesOut: "valuation"}
MARKET_NEWS_KEY = "market_news"  # clé de fraîcheur des actualités marché dans `market_refresh`


@dataclass(frozen=True)
class OnDemandEntry:
    kind: str
    payload: Any  # JSON décodé
    as_of: datetime


@dataclass(frozen=True)
class TerminalViewRecord:
    id: str
    title: str
    created_at: datetime
    updated_at: datetime
    payload: Any | None = None  # JSON décodé ; omis dans la liste des vues


def db_path() -> Path:
    return Path(os.environ.get("FUNDAMENTALS_DB") or DEFAULT_DB)


class Cache:
    def __init__(self, path: Path | None = None):
        self.path = Path(path or db_path())
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.executescript(SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=30)

    def upsert(self, market: str, snapshot: StockSnapshot, details: StockDetailsRecord | None = None) -> None:
        """Écrit la fiche, et ses détails s'ils sont fournis, dans une même transaction."""
        with closing(self._connect()) as conn, conn:
            if details is not None:
                conn.execute(
                    "INSERT INTO stock_details (market, ticker, payload) VALUES (?, ?, ?) "
                    "ON CONFLICT (market, ticker) DO UPDATE SET payload = excluded.payload",
                    (market, snapshot.ticker, details.model_dump_json()),
                )
            conn.execute(
                "INSERT INTO snapshots (market, ticker, payload, as_of, status) VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT (market, ticker) DO UPDATE SET payload = excluded.payload, "
                "as_of = excluded.as_of, status = excluded.status",
                (market, snapshot.ticker, snapshot.model_dump_json(),
                 snapshot.as_of.isoformat() if snapshot.as_of else None, snapshot.data_status),
            )

    def read_market(self, market: str) -> dict[str, StockSnapshot]:
        with closing(self._connect()) as conn:
            rows = conn.execute("SELECT ticker, payload FROM snapshots WHERE market = ?", (market,)).fetchall()
        return {ticker: StockSnapshot.model_validate_json(payload) for ticker, payload in rows}

    def read_all_snapshots(self) -> dict[str, StockSnapshot]:
        """Toutes les fiches de tous les marchés, en une requête (Screener)."""
        with closing(self._connect()) as conn:
            rows = conn.execute("SELECT ticker, payload FROM snapshots").fetchall()
        return {ticker: StockSnapshot.model_validate_json(payload) for ticker, payload in rows}

    def read_all_details(self) -> dict[str, StockDetailsRecord]:
        """Toutes les données approfondies de tous les marchés, en une requête (Screener)."""
        with closing(self._connect()) as conn:
            rows = conn.execute("SELECT ticker, payload FROM stock_details").fetchall()
        return {ticker: StockDetailsRecord.model_validate_json(payload) for ticker, payload in rows}

    def read_as_of(self) -> dict[str, datetime]:
        """Date de dernière récupération réussie de chaque fiche, tous marchés confondus (compte-gouttes)."""
        with closing(self._connect()) as conn:
            rows = conn.execute("SELECT ticker, as_of FROM snapshots WHERE as_of IS NOT NULL").fetchall()
        return {ticker: datetime.fromisoformat(as_of) for ticker, as_of in rows}

    def last_refreshed_at(self, market: str) -> datetime | None:
        with closing(self._connect()) as conn:
            row = conn.execute("SELECT last_refreshed_at FROM market_refresh WHERE market = ?", (market,)).fetchone()
        return datetime.fromisoformat(row[0]) if row else None

    def set_last_refreshed_at(self, market: str, when: datetime) -> None:
        with closing(self._connect()) as conn, conn:
            conn.execute(
                "INSERT INTO market_refresh (market, last_refreshed_at) VALUES (?, ?) "
                "ON CONFLICT (market) DO UPDATE SET last_refreshed_at = excluded.last_refreshed_at",
                (market, when.isoformat()),
            )

    def read_details(self, market: str, ticker: str) -> StockDetailsRecord | None:
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT payload FROM stock_details WHERE market = ? AND ticker = ?", (market, ticker)).fetchone()
        return StockDetailsRecord.model_validate_json(row[0]) if row else None

    def read_news(self, ticker: str) -> NewsRecord | None:
        with closing(self._connect()) as conn:
            row = conn.execute("SELECT payload FROM news WHERE ticker = ?", (ticker,)).fetchone()
        return NewsRecord.model_validate_json(row[0]) if row else None

    def write_news(self, ticker: str, record: NewsRecord) -> None:
        with closing(self._connect()) as conn, conn:
            conn.execute(
                "INSERT INTO news (ticker, payload) VALUES (?, ?) "
                "ON CONFLICT (ticker) DO UPDATE SET payload = excluded.payload",
                (ticker, record.model_dump_json()),
            )

    def read_revisions(self, ticker: str) -> RevisionsRecord | None:
        with closing(self._connect()) as conn:
            row = conn.execute("SELECT payload FROM analyst_revisions WHERE ticker = ?", (ticker,)).fetchone()
        return RevisionsRecord.model_validate_json(row[0]) if row else None

    def write_revisions(self, ticker: str, record: RevisionsRecord) -> None:
        with closing(self._connect()) as conn, conn:
            conn.execute(
                "INSERT INTO analyst_revisions (ticker, payload) VALUES (?, ?) "
                "ON CONFLICT (ticker) DO UPDATE SET payload = excluded.payload",
                (ticker, record.model_dump_json()),
            )

    # --- Modèles de visuels des spécialistes (spec agent-visuals) ------------

    def write_visual_template(self, template_id: str, agent: str, status: str, payload: Any,
                              created_at: datetime) -> None:
        with closing(self._connect()) as conn, conn:
            conn.execute(
                "INSERT INTO visual_templates (id, agent, status, payload, created_at) VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT (id) DO UPDATE SET status = excluded.status, payload = excluded.payload",
                (template_id, agent, status, json.dumps(payload, ensure_ascii=False), created_at.isoformat()))

    def read_visual_templates(self) -> list[tuple[str, str, str, Any, datetime]]:
        """(id, agent, status, payload, created_at), du plus ancien au plus récent."""
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT id, agent, status, payload, created_at FROM visual_templates ORDER BY created_at").fetchall()
        return [(i, a, st, json.loads(p), datetime.fromisoformat(c)) for i, a, st, p, c in rows]

    def set_visual_template_status(self, template_id: str, status: str) -> bool:
        with closing(self._connect()) as conn, conn:
            return conn.execute("UPDATE visual_templates SET status = ? WHERE id = ?",
                                (status, template_id)).rowcount > 0

    def delete_visual_templates(self, ids: list[str]) -> int:
        with closing(self._connect()) as conn, conn:
            return sum(conn.execute("DELETE FROM visual_templates WHERE id = ?", (i,)).rowcount for i in ids)

    # --- Couche légère de l'univers ------------------------------------------

    def write_universe(self, quotes: list[UniverseQuote], fx: FxOut) -> None:
        """Écrit les valeurs et les taux de change dans une même transaction."""
        with closing(self._connect()) as conn, conn:
            conn.executemany(
                "INSERT INTO universe_quotes (ticker, payload, as_of) VALUES (?, ?, ?) "
                "ON CONFLICT (ticker) DO UPDATE SET payload = excluded.payload, as_of = excluded.as_of",
                [(q.ticker, q.model_dump_json(), q.as_of.isoformat() if q.as_of else None) for q in quotes],
            )
            conn.executemany(
                "INSERT INTO fx_rates (currency, rate, as_of) VALUES (?, ?, ?) "
                "ON CONFLICT (currency) DO UPDATE SET rate = excluded.rate, as_of = excluded.as_of",
                [(currency, rate, fx.date.isoformat()) for currency, rate in fx.rates.items()],
            )

    def read_universe(self) -> dict[str, UniverseQuote]:
        with closing(self._connect()) as conn:
            rows = conn.execute("SELECT ticker, payload FROM universe_quotes").fetchall()
        return {ticker: UniverseQuote.model_validate_json(payload) for ticker, payload in rows}

    def read_fx(self) -> FxOut:
        with closing(self._connect()) as conn:
            rows = conn.execute("SELECT currency, rate, as_of FROM fx_rates").fetchall()
        dates = [date.fromisoformat(as_of) for _, _, as_of in rows]
        return FxOut(date=max(dates, default=None), rates={currency: rate for currency, rate, _ in rows})

    # --- Séries macro --------------------------------------------------------------

    def write_macro_series(self, series: MarketSeriesOut | EconomySeriesOut | ValuationSeriesOut) -> None:
        """Une transaction par série : chacune est visible dès qu'elle est écrite (affichage progressif)."""
        kind = MACRO_KINDS[type(series)]
        with closing(self._connect()) as conn, conn:
            conn.execute(
                "INSERT INTO macro_series (id, kind, payload, as_of) VALUES (?, ?, ?, ?) "
                "ON CONFLICT (id) DO UPDATE SET kind = excluded.kind, payload = excluded.payload, as_of = excluded.as_of",
                (series.id, kind, series.model_dump_json(), series.as_of.isoformat() if series.as_of else None),
            )

    def read_macro(self) -> tuple[dict[str, MarketSeriesOut], dict[str, EconomySeriesOut],
                                  dict[str, ValuationSeriesOut]]:
        """Séries de marché, indicateurs économiques et indicateurs de valorisation en cache, par identifiant.
        Une ligne d'un autre type est ignorée."""
        with closing(self._connect()) as conn:
            rows = conn.execute("SELECT id, kind, payload FROM macro_series").fetchall()
        out: dict[str, dict] = {kind: {} for kind in MACRO_KINDS.values()}
        models = {kind: model for model, kind in MACRO_KINDS.items()}
        for i, kind, payload in rows:
            if kind in models:
                out[kind][i] = models[kind].model_validate_json(payload)
        return out["market"], out["economy"], out["valuation"]

    # --- Actualités marché (spec market-news) -----------------------------------

    def write_market_news(self, items: list[MarketNewsItemOut]) -> None:
        """Remplace la sélection en cache dans une même transaction (liste déjà bornée et triée)."""
        with closing(self._connect()) as conn, conn:
            conn.execute("DELETE FROM market_news")
            conn.executemany(
                "INSERT INTO market_news (id, published_at, importance, category, payload) VALUES (?, ?, ?, ?, ?)",
                [(item.id, item.published_at.isoformat(), item.importance, item.category, item.model_dump_json())
                 for item in items],
            )

    def read_market_news(self) -> list[MarketNewsItemOut]:
        """Actualités marché en cache, triées par importance décroissante puis date décroissante."""
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT payload FROM market_news ORDER BY importance DESC, published_at DESC"
            ).fetchall()
        return [MarketNewsItemOut.model_validate_json(p) for (p,) in rows]

    # --- Terminal : cache à la demande (spec ai-terminal) ----------------------------

    def read_on_demand(self, key: str) -> OnDemandEntry | None:
        with closing(self._connect()) as conn:
            row = conn.execute("SELECT kind, payload, as_of FROM on_demand_cache WHERE key = ?", (key,)).fetchone()
        return OnDemandEntry(row[0], json.loads(row[1]), datetime.fromisoformat(row[2])) if row else None

    def write_on_demand(self, key: str, kind: str, payload: Any, as_of: datetime) -> None:
        with closing(self._connect()) as conn, conn:
            conn.execute(
                "INSERT INTO on_demand_cache (key, kind, payload, as_of) VALUES (?, ?, ?, ?) "
                "ON CONFLICT (key) DO UPDATE SET kind = excluded.kind, payload = excluded.payload, as_of = excluded.as_of",
                (key, kind, json.dumps(payload), as_of.isoformat()),
            )

    # --- Terminal : vues sauvegardées --------------------------------------------------

    def list_terminal_views(self) -> list[TerminalViewRecord]:
        """Vues sauvegardées, de la plus récemment modifiée à la plus ancienne, sans leur contenu."""
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT id, title, created_at, updated_at FROM terminal_views ORDER BY updated_at DESC").fetchall()
        return [TerminalViewRecord(i, t, datetime.fromisoformat(c), datetime.fromisoformat(u)) for i, t, c, u in rows]

    def read_terminal_view(self, view_id: str) -> TerminalViewRecord | None:
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT id, title, created_at, updated_at, payload FROM terminal_views WHERE id = ?",
                (view_id,)).fetchone()
        if row is None:
            return None
        return TerminalViewRecord(row[0], row[1], datetime.fromisoformat(row[2]), datetime.fromisoformat(row[3]),
                                  json.loads(row[4]))

    def create_terminal_view(self, view_id: str, title: str, payload: Any, now: datetime) -> None:
        with closing(self._connect()) as conn, conn:
            conn.execute(
                "INSERT INTO terminal_views (id, title, payload, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                (view_id, title, json.dumps(payload), now.isoformat(), now.isoformat()),
            )

    def update_terminal_view(self, view_id: str, now: datetime, title: str | None = None,
                             payload: Any | None = None) -> bool:
        """Renomme et/ou remplace le contenu d'une vue ; False si elle n'existe pas."""
        sets, params = ["updated_at = ?"], [now.isoformat()]
        if title is not None:
            sets.append("title = ?")
            params.append(title)
        if payload is not None:
            sets.append("payload = ?")
            params.append(json.dumps(payload))
        with closing(self._connect()) as conn, conn:
            cur = conn.execute(f"UPDATE terminal_views SET {', '.join(sets)} WHERE id = ?", (*params, view_id))
        return cur.rowcount > 0

    def delete_terminal_view(self, view_id: str) -> bool:
        with closing(self._connect()) as conn, conn:
            cur = conn.execute("DELETE FROM terminal_views WHERE id = ?", (view_id,))
        return cur.rowcount > 0
