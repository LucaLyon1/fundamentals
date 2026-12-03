"""Modèles de valorisation calculés en Python (spec valuation-models) : le DCF.

Le Financial Analyst choisit et justifie les hypothèses ; ce module fait tous les calculs. Fonctions pures : elles
reçoivent les états financiers et la fiche déjà lus par les outils du Terminal.
"""
from datetime import date

from pydantic import BaseModel

from app.models import ApiModel, StockSnapshot

YEARS = 5
FINANCIAL_SECTOR = "Financial Services"
# Bornes des hypothèses, en %.
GROWTH_BOUNDS = (-30.0, 50.0)
MARGIN_BOUNDS = (-20.0, 60.0)
WACC_BOUNDS = (5.0, 15.0)
TERMINAL_BOUNDS = (-1.0, 4.0)
MIN_SPREAD = 2.0  # WACC − croissance terminale, en points
SENSITIVITY_MIN_SPREAD = 1.0
WACC_STEPS = (-1.0, -0.5, 0.0, 0.5, 1.0)
GROWTH_STEPS = (-0.5, -0.25, 0.0, 0.25, 0.5)
PENCE = {"GBp": "GBP", "GBX": "GBP"}


class DcfAssumptions(BaseModel):
    """Hypothèses du Financial Analyst pour une valeur, en %, chacune justifiée par les faits."""
    ticker: str
    revenue_growth: list[float]  # 5 taux annuels
    growth_reason: str
    fcf_margin: float
    margin_reason: str
    wacc: float
    wacc_reason: str
    terminal_growth: float
    terminal_reason: str


class DcfInputs(ApiModel):
    ticker: str
    currency: str | None  # devise des comptes
    periods: list[date]  # du plus ancien au plus récent
    revenue: list[float | None]
    free_cash_flow: list[float | None]
    fcf_margin: list[float | None]  # en %
    total_debt: float
    total_cash: float
    shares: float
    beta: float | None = None
    last_close: float | None = None  # dans la devise de cotation, pence convertis
    quote_currency: str | None = None


class DcfYear(ApiModel):
    year: int
    revenue: float
    free_cash_flow: float
    discount: float
    present_value: float


class DcfSensitivity(ApiModel):
    waccs: list[float]  # lignes
    growths: list[float]  # colonnes
    values: list[list[float | None]]  # valeur par action


class DcfResult(ApiModel):
    ticker: str
    currency: str | None
    assumptions: DcfAssumptions
    base_revenue: float
    projections: list[DcfYear]
    pv_sum: float
    terminal_value: float
    pv_terminal: float
    enterprise_value: float
    total_debt: float
    total_cash: float
    equity_value: float
    shares: float
    per_share: float
    last_close: float | None
    upside: float | None  # en %
    currency_note: str | None
    sensitivity: DcfSensitivity


def _line(lines: list, name: str) -> list[float | None] | None:
    return next((list(line.values) for line in lines if line.line == name), None)


def _latest(values: list[float | None] | None) -> float | None:
    """Valeurs du plus récent au plus ancien (ordre des états financiers) : la première connue."""
    return next((v for v in values or [] if v is not None), None)


def dcf_inputs(financials, snapshot: StockSnapshot | None, sector: str | None,
               beta: float | None = None) -> DcfInputs | str:
    """Entrées du DCF d'une valeur, ou le motif de son exclusion."""
    if sector == FINANCIAL_SECTOR:
        return "DCF non pertinent pour une valeur financière"
    if financials is None:
        return "DCF impossible : états financiers indisponibles"
    revenue, fcf = _line(financials.lines, "Total Revenue"), _line(financials.lines, "Free Cash Flow")
    pairs = [(p, r, f) for p, r, f in zip(financials.periods, revenue or [], fcf or [])
             if r is not None and f is not None]
    if len(pairs) < 2:
        return "DCF impossible : moins de deux exercices de chiffre d'affaires et de free cash flow"
    pairs.reverse()  # du plus ancien au plus récent
    shares = _latest(_line(financials.lines, "Ordinary Shares Number"))
    quote = snapshot.currency if snapshot else None
    close = snapshot.last_close if snapshot else None
    if close is not None and quote in PENCE:
        close, quote = close / 100, PENCE[quote]
    if shares is None and snapshot and snapshot.market_cap and close:
        shares = snapshot.market_cap / close
    if not shares:
        return "DCF impossible : nombre d'actions inconnu"
    return DcfInputs(
        ticker=financials.ticker, currency=financials.currency,
        periods=[p for p, _, _ in pairs], revenue=[r for _, r, _ in pairs], free_cash_flow=[f for _, _, f in pairs],
        fcf_margin=[f / r * 100 if r else None for _, r, f in pairs],
        total_debt=_latest(_line(financials.lines, "Total Debt")) or 0.0,
        total_cash=_latest(_line(financials.lines, "Cash And Cash Equivalents")) or 0.0,
        shares=shares, beta=beta, last_close=close, quote_currency=quote,
    )


def _fmt(value: float) -> str:
    return f"{value:g}".replace(".", ",") + " %"


def check_assumptions(a: DcfAssumptions) -> list[str]:
    """Motifs de refus d'un jeu d'hypothèses ; liste vide s'il est dans les bornes."""
    errors = []
    if len(a.revenue_growth) != YEARS:
        errors.append(f"{YEARS} taux de croissance attendus, {len(a.revenue_growth)} reçus")
    for g in a.revenue_growth:
        if not GROWTH_BOUNDS[0] <= g <= GROWTH_BOUNDS[1]:
            errors.append(f"croissance de {_fmt(g)} hors de [−30 %, +50 %]")
    if not MARGIN_BOUNDS[0] <= a.fcf_margin <= MARGIN_BOUNDS[1]:
        errors.append(f"marge de free cash flow de {_fmt(a.fcf_margin)} hors de [−20 %, +60 %]")
    if not WACC_BOUNDS[0] <= a.wacc <= WACC_BOUNDS[1]:
        errors.append(f"WACC de {_fmt(a.wacc)} hors de [5 %, 15 %]")
    if not TERMINAL_BOUNDS[0] <= a.terminal_growth <= TERMINAL_BOUNDS[1]:
        errors.append(f"croissance terminale de {_fmt(a.terminal_growth)} hors de [−1 %, 4 %]")
    if a.wacc - a.terminal_growth < MIN_SPREAD:
        errors.append("WACC − croissance terminale < 2 points")
    return errors


def _value(inputs: DcfInputs, growth: list[float], margin: float, wacc: float, terminal: float):
    """Projections, somme actualisée, valeur terminale (Gordon-Shapiro) et sa valeur actualisée."""
    w, g = wacc / 100, terminal / 100
    revenue = inputs.revenue[-1]
    years = []
    for year, rate in enumerate(growth, 1):
        revenue *= 1 + rate / 100
        fcf = revenue * margin / 100
        discount = 1 / (1 + w) ** year
        years.append(DcfYear(year=year, revenue=revenue, free_cash_flow=fcf, discount=discount,
                             present_value=fcf * discount))
    terminal_value = years[-1].free_cash_flow * (1 + g) / (w - g)
    return years, sum(y.present_value for y in years), terminal_value, terminal_value * years[-1].discount


def _per_share(inputs: DcfInputs, pv_sum: float, pv_terminal: float) -> float:
    return (pv_sum + pv_terminal - inputs.total_debt + inputs.total_cash) / inputs.shares


def dcf(inputs: DcfInputs, a: DcfAssumptions) -> DcfResult | list[str]:
    """DCF sur 5 ans, ou les motifs de refus des hypothèses."""
    errors = check_assumptions(a)
    if errors:
        return errors
    years, pv_sum, terminal_value, pv_terminal = _value(inputs, a.revenue_growth, a.fcf_margin, a.wacc,
                                                         a.terminal_growth)
    ev = pv_sum + pv_terminal
    per_share = _per_share(inputs, pv_sum, pv_terminal)
    same = inputs.currency is not None and inputs.currency == inputs.quote_currency
    upside = (per_share / inputs.last_close - 1) * 100 if same and inputs.last_close else None
    waccs = [a.wacc + d for d in WACC_STEPS]
    growths = [a.terminal_growth + d for d in GROWTH_STEPS]
    matrix = []
    for w in waccs:
        row = []
        for g in growths:
            if w - g < SENSITIVITY_MIN_SPREAD:
                row.append(None)
            else:
                _, s, _, t = _value(inputs, a.revenue_growth, a.fcf_margin, w, g)
                row.append(_per_share(inputs, s, t))
        matrix.append(row)
    return DcfResult(
        ticker=inputs.ticker, currency=inputs.currency, assumptions=a, base_revenue=inputs.revenue[-1],
        projections=years, pv_sum=pv_sum, terminal_value=terminal_value, pv_terminal=pv_terminal,
        enterprise_value=ev, total_debt=inputs.total_debt, total_cash=inputs.total_cash,
        equity_value=ev - inputs.total_debt + inputs.total_cash, shares=inputs.shares, per_share=per_share,
        last_close=inputs.last_close if same else None, upside=upside,
        currency_note=None if same else "devise des comptes différente de la cotation",
        sensitivity=DcfSensitivity(waccs=waccs, growths=growths, values=matrix),
    )
