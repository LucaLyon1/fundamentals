"""Screener (fonctions pures) : catalogue, fusion des deux couches, évaluation des critères et tri."""
from collections.abc import Sequence
from typing import Literal, get_args

from app.markets import Universe
from app.models import (
    Criterion, DeepMetric, LightMetric, ListCriterion, RangeCriterion, ScreenerStock, StockDetailsRecord,
    StockSnapshot, UniverseQuote,
)
from app.sorting import sort_models
from app.universe import members

# Indicateur → couche d'origine.
CATALOG: dict[str, Literal["light", "deep"]] = {
    **{m: "light" for m in get_args(LightMetric)},
    **{m: "deep" for m in get_args(DeepMetric)},
}
# Identifiant JSON (camelCase) → attribut Python de `ScreenerStock`.
_FIELDS = {info.alias or name: name for name, info in ScreenerStock.model_fields.items()}
# Indicateurs repris de la fiche (les autres indicateurs approfondis viennent des données approfondies).
_FROM_SNAPSHOT = ("peg", "upside_pct", "analyst_count")


def screener_rows(
    universe: Universe,
    quotes: dict[str, UniverseQuote],
    snapshots: dict[str, StockSnapshot],
    details: dict[str, StockDetailsRecord],
) -> list[ScreenerStock]:
    """Une ligne par valeur de l'univers, dans l'ordre des tickers. PER, rendement et score viennent de la
    couche légère, la plus fraîche ; le secteur et les indicateurs approfondis, de la dernière fiche."""
    rows = []
    for market, c in members(universe):
        fields: dict = {"ticker": c.ticker, "name": c.name, "market": market, "indices": list(c.indices)}
        snapshot = snapshots.get(c.ticker)
        if snapshot is not None:
            fields |= {"name": snapshot.name, "sector": snapshot.sector, "currency": snapshot.currency,
                       "deep_as_of": snapshot.as_of}
            fields |= {f: getattr(snapshot, f) for f in _FROM_SNAPSHOT}
        record = details.get(c.ticker)
        if record is not None:
            d = record.details
            fields |= {f: getattr(d, f) for f in ("revenue_growth", "earnings_growth", "gross_margin",
                                                    "operating_margin", "profit_margin", "return_on_equity",
                                                    "debt_to_equity", "beta")}
        quote = quotes.get(c.ticker)
        if quote is not None and quote.as_of is not None:
            fields |= {"name": quote.name, "currency": quote.currency,
                       "recommendation_label": quote.recommendation_label}
            fields |= {_FIELDS[m]: getattr(quote, _FIELDS[m]) for m in get_args(LightMetric)}
        rows.append(ScreenerStock(**fields))
    return rows


def metric_value(row: ScreenerStock, metric: str) -> float | None:
    return getattr(row, _FIELDS[metric])


def evaluate(row: ScreenerStock, criterion: Criterion) -> bool | None:
    """`True` ou `False`, ou `None` si la donnée manque pour trancher."""
    if isinstance(criterion, RangeCriterion):
        v = metric_value(row, criterion.metric)
        if v is None:
            return None
        return (criterion.min is None or v >= criterion.min) and (criterion.max is None or v <= criterion.max)
    return _evaluate_list(row, criterion)


def _evaluate_list(row: ScreenerStock, criterion: ListCriterion) -> bool | None:
    if criterion.field == "market":
        return row.market in criterion.values
    if criterion.field == "index":
        return any(i in criterion.values for i in row.indices)
    value = row.sector if criterion.field == "sector" else row.recommendation_label
    return None if value is None else value in criterion.values


def screen(rows: Sequence[ScreenerStock], match: Literal["all", "any"],
           criteria: Sequence[Criterion]) -> tuple[list[ScreenerStock], int]:
    """Valeurs retenues, et nombre de valeurs écartées dont au moins un critère n'a pu être évalué."""
    if not criteria:
        return list(rows), 0
    kept, missing = [], 0
    for row in rows:
        results = [evaluate(row, c) for c in criteria]
        ok = all(r is True for r in results) if match == "all" else any(r is True for r in results)
        if ok:
            kept.append(row)
        elif None in results:
            missing += 1
    return kept, missing


def sort_rows(rows: Sequence[ScreenerStock], key: str, order: Literal["asc", "desc"]) -> list[ScreenerStock]:
    """Même règle que le tableau d'un indice : valeurs absentes en fin de liste, tri stable."""
    return sort_models(rows, _FIELDS[key], order)
