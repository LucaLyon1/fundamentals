"""Tri de la liste d'un indice et des résultats du Screener (fonctions pures)."""
import unicodedata
from collections.abc import Sequence
from typing import Any, Literal, TypeVar

from app.models import StockSnapshot

SortKey = Literal[
    "name", "sector", "lastClose", "dayChangePct", "marketCap", "vol10", "vol20", "vol30", "vol50", "vol252",
    "pe", "eps", "peg", "evToEbitda", "priceToCf", "dividendYield", "exDividendDate", "recommendationScore", "targetPrice",
    "upsidePct", "nextEarningsDate",
]
SortOrder = Literal["asc", "desc"]
T = TypeVar("T")

# Clé JSON (camelCase) → attribut Python.
_FIELDS = {info.alias: name for name, info in StockSnapshot.model_fields.items()}


def text_key(value: str) -> str:
    """Comparaison sans casse ni accents."""
    return "".join(c for c in unicodedata.normalize("NFKD", value) if not unicodedata.combining(c)).casefold()


def sort_stocks(stocks: Sequence[StockSnapshot], key: SortKey, order: SortOrder = "asc") -> list[StockSnapshot]:
    return sort_models(stocks, _FIELDS[key], order)


def sort_models(items: Sequence[T], field: str, order: SortOrder = "asc") -> list[T]:
    """Tri sur un attribut : valeurs nulles en fin de liste dans les deux sens ; ex æquo dans l'ordre
    d'entrée (tri stable) ; textes sans casse ni accents."""

    def value(s: T) -> Any:
        v = getattr(s, field)
        return text_key(v) if isinstance(v, str) else v

    present = [s for s in items if getattr(s, field) is not None]
    missing = [s for s in items if getattr(s, field) is None]
    return sorted(present, key=value, reverse=order == "desc") + missing
