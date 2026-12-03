"""DCF (spec valuation-models)."""
from datetime import date, datetime, timezone

import pytest

from app.models import StockSnapshot
from app.terminal_tools import FinancialLine, FinancialStatements
from app.valuation import DcfAssumptions, DcfInputs, check_assumptions, dcf, dcf_inputs

PERIODS = [date(2025, 12, 31), date(2024, 12, 31), date(2023, 12, 31)]  # du plus récent au plus ancien


def statements(lines: dict[str, list], currency="EUR") -> FinancialStatements:
    from app.models import Provenance
    return FinancialStatements(
        ticker="SAP.DE", currency=currency, periods=PERIODS,
        lines=[FinancialLine(statement="income", line=k, label=k, values=v) for k, v in lines.items()],
        provenance=Provenance(sources=["yahoo:financials"], as_of=datetime(2026, 12, 1, tzinfo=timezone.utc)))


def snapshot(**kw) -> StockSnapshot:
    return StockSnapshot.model_construct(**{"currency": "EUR", "last_close": 25.0, "market_cap": 250.0, **kw})


def reference(**kw) -> DcfInputs:
    data = dict(ticker="X", currency="EUR", periods=PERIODS[::-1], revenue=[80.0, 90.0, 100.0],
                free_cash_flow=[15.0, 17.0, 20.0], fcf_margin=[18.75, 18.9, 20.0], total_debt=50.0, total_cash=15.0,
                shares=10.0, last_close=25.0, quote_currency="EUR")
    return DcfInputs(**{**data, **kw})


def assumptions(**kw) -> DcfAssumptions:
    data = dict(ticker="X", revenue_growth=[10.0] * 5, growth_reason="r", fcf_margin=20.0, margin_reason="r",
                wacc=10.0, wacc_reason="r", terminal_growth=2.0, terminal_reason="r")
    return DcfAssumptions(**{**data, **kw})


def test_reference_case():
    # Scénarios « Calcul de référence », « Potentiel » et « Cellule centrale ».
    r = dcf(reference(), assumptions())
    assert r.pv_sum == pytest.approx(100)
    assert r.pv_terminal == pytest.approx(255)
    assert r.enterprise_value == pytest.approx(355)
    assert r.equity_value == pytest.approx(320)
    assert r.per_share == pytest.approx(32)
    assert r.upside == pytest.approx(28)
    assert r.sensitivity.values[2][2] == pytest.approx(32)
    assert len(r.sensitivity.values) == 5 and all(len(row) == 5 for row in r.sensitivity.values)
    assert [y.year for y in r.projections] == [1, 2, 3, 4, 5]


def test_invalid_sensitivity_corner():
    r = dcf(reference(), assumptions(wacc=6.0, terminal_growth=4.0))
    assert r.sensitivity.waccs[0] == pytest.approx(5.0) and r.sensitivity.growths[-1] == pytest.approx(4.5)
    assert r.sensitivity.values[0][-1] is None
    assert r.sensitivity.values[2][2] == pytest.approx(r.per_share)


def test_bounds():
    assert dcf(reference(), assumptions(wacc=5.0, terminal_growth=3.5)) == [
        "WACC − croissance terminale < 2 points"]
    errors = check_assumptions(assumptions(revenue_growth=[60.0, 10, 10, 10]))
    assert any("5 taux" in e for e in errors) and any("croissance de 60 %" in e for e in errors)
    assert check_assumptions(assumptions(fcf_margin=70.0)) and check_assumptions(assumptions(wacc=16.0))


def test_inputs_from_statements():
    lines = {"Total Revenue": [100.0, 90.0, 80.0], "Free Cash Flow": [20.0, 17.0, None],
             "Total Debt": [50.0, 40.0, 30.0], "Cash And Cash Equivalents": [15.0, 10.0, 5.0],
             "Ordinary Shares Number": [10.0, 10.0, 10.0]}
    inputs = dcf_inputs(statements(lines), snapshot(), "Technology")
    assert inputs.revenue == [90.0, 100.0]  # exercice sans free cash flow écarté, du plus ancien au plus récent
    assert inputs.fcf_margin == [pytest.approx(18.89, abs=0.01), 20.0]
    assert (inputs.total_debt, inputs.total_cash, inputs.shares) == (50.0, 15.0, 10.0)


def test_exclusions():
    lines = {"Total Revenue": [100.0, 90.0], "Free Cash Flow": [20.0, 17.0]}
    assert dcf_inputs(statements(lines), snapshot(), "Financial Services") == \
        "DCF non pertinent pour une valeur financière"
    assert "moins de deux exercices" in dcf_inputs(statements({"Total Revenue": [100.0]}), snapshot(), None)
    assert "nombre d'actions" in dcf_inputs(statements(lines), snapshot(market_cap=None), None)


def test_shares_fall_back_to_market_cap_in_pence():
    lines = {"Total Revenue": [100.0, 90.0], "Free Cash Flow": [20.0, 17.0]}
    inputs = dcf_inputs(statements(lines, currency="GBP"),
                        snapshot(currency="GBp", last_close=2500.0, market_cap=250.0), None)
    assert inputs.last_close == 25.0 and inputs.quote_currency == "GBP" and inputs.shares == 10.0


def test_different_currencies_give_no_upside():
    # Scénario « Devises différentes » : comptes en USD, cotation en pence.
    r = dcf(reference(currency="USD", quote_currency="GBP"), assumptions())
    assert r.upside is None and r.last_close is None
    assert r.currency_note == "devise des comptes différente de la cotation" and r.currency == "USD"
