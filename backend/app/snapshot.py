"""Assemblage d'une fiche : données Yahoo normalisées + indicateurs calculés."""
from datetime import datetime

from app.markets import Constituent
from app.metrics import consensus_label, day_change, realized_vol, upside
from app.models import (
    Breakdown, ConsensusMonth, FxOut, PricePoint, StockDetails, StockDetailsRecord, StockSnapshot, TargetRange,
)
from app.source_yahoo import RawQuote
from app.universe import to_eur


def price_to_cf(market_cap: float | None, currency: str | None, cash_flow: float | None,
                financial_currency: str | None, fx: FxOut | None) -> float | None:
    """Capitalisation / flux de trésorerie opérationnel. Yahoo publie la capitalisation dans la devise de cotation
    (en livres pour une valeur cotée en pence) et le flux dans celle des comptes : s'ils diffèrent, les deux passent
    en euros. Pas le `freeCashflow` de Yahoo, un flux « levered » recalculé souvent aberrant (−1,2 Md$ pour Alphabet)."""
    if market_cap is None or not cash_flow or currency is None or financial_currency is None:
        return None
    if ("GBP" if currency == "GBp" else currency) == financial_currency:
        return market_cap / cash_flow
    if fx is None:
        return None
    cap_eur, cf_eur = to_eur(market_cap, currency, fx), to_eur(cash_flow, financial_currency, fx)
    return cap_eur / cf_eur if cap_eur is not None and cf_eur else None


def build_snapshot(c: Constituent, q: RawQuote, as_of: datetime, fx: FxOut | None = None) -> StockSnapshot:
    up, up_pct = upside(q.target_price, q.last_close)
    change, change_pct = day_change(q.closes)
    b = q.breakdown
    return StockSnapshot(
        ticker=c.ticker,
        name=q.name or c.name,
        sector=q.sector,
        currency=q.currency,
        financial_currency=q.financial_currency,
        indices=list(c.indices),
        pe=q.pe,
        eps=q.eps,
        peg=q.peg,
        ev_to_ebitda=q.ev_to_ebitda,
        price_to_cf=price_to_cf(q.market_cap, q.currency, q.operating_cashflow, q.financial_currency, fx),
        market_cap=q.market_cap,
        dividend_yield=q.dividend_yield,
        ex_dividend_date=q.ex_dividend_date,
        recommendation_score=q.recommendation_score,
        recommendation_label=consensus_label(q.recommendation_score),
        analyst_count=q.analyst_count,
        recommendation_breakdown=Breakdown(
            strong_buy=b["strongBuy"], buy=b["buy"], hold=b["hold"], sell=b["sell"], strong_sell=b["strongSell"],
        ) if b else None,
        target_price=q.target_price,
        last_close=q.last_close,
        last_close_date=q.last_close_date,
        day_change=change,
        day_change_pct=change_pct,
        upside=up,
        upside_pct=up_pct,
        vol10=realized_vol(q.closes, 10),
        vol20=realized_vol(q.closes, 20),
        vol30=realized_vol(q.closes, 30),
        vol50=realized_vol(q.closes, 50),
        next_earnings_date=q.next_earnings_date,
        data_status="ok",
        as_of=as_of,
    )


def identity_snapshot(c: Constituent) -> StockSnapshot:
    """Fiche d'une valeur jamais récupérée : identité seule."""
    return StockSnapshot(ticker=c.ticker, name=c.name, indices=list(c.indices), data_status="unavailable")


def build_details(q: RawQuote) -> StockDetailsRecord:
    """Données de la page d'une valeur, tirées de la même récupération que la fiche."""
    return StockDetailsRecord(
        history=[PricePoint(date=d, close=c) for d, c in q.sessions],
        details=StockDetails(**q.details),
        consensus_trend=[
            ConsensusMonth(period=m["period"], strong_buy=m["strongBuy"], buy=m["buy"], hold=m["hold"],
                           sell=m["sell"], strong_sell=m["strongSell"])
            for m in q.consensus_trend
        ],
        target_range=TargetRange(**q.target_range),
    )
