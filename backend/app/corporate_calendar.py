"""Événements corporate à venir d'un indice : résultats et détachements de dividende (fonctions pures, spec corporate-calendar)."""
from collections.abc import Sequence
from datetime import date, timedelta

from app.models import CalendarEventOut, StockSnapshot

# Pour une même valeur et un même jour, les résultats précèdent le détachement.
_TYPE_ORDER = {"earnings": 0, "exDividend": 1}


def horizon(today: date, days: int) -> tuple[date, date]:
    """Bornes incluses de l'horizon : du jour même à J + days − 1."""
    return today, today + timedelta(days=days - 1)


def upcoming_events(stocks: Sequence[StockSnapshot], today: date, days: int) -> list[CalendarEventOut]:
    """Événements datés dans l'horizon, triés par date, capitalisation décroissante (inconnue en dernier), puis type."""
    first, last = horizon(today, days)
    events = []
    for s in stocks:
        for kind, when in (("earnings", s.next_earnings_date), ("exDividend", s.ex_dividend_date)):
            if when is not None and first <= when <= last:
                events.append(CalendarEventOut(date=when, type=kind, stock=s))
    return sorted(events, key=lambda e: (
        e.date, e.stock.market_cap is None, -(e.stock.market_cap or 0), _TYPE_ORDER[e.type]))
