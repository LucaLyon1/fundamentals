"""Grammaire visuelle (spec agent-visuals)."""
from datetime import date, timedelta

import pytest
from pydantic import ValidationError

from app.technicals import rsi, rsi_series
from app.visual_grammar import VisualFacts, describe_errors, epistemic_kind, parse_spec, resolve
from tests.test_valuation import assumptions, reference
from app.valuation import dcf

QUADRANT = {
    "kind": "scatter", "title": "Croissance et valorisation", "dataset": "stocks",
    "x": {"field": "revenueGrowth"}, "y": {"field": "forwardPe"},
    "quadrants": {"x": "median", "y": "median",
                  "labels": ["Cher et lent", "Cher et rapide", "Bon marché et lent", "Bon marché et rapide"]},
}


def stocks(n: int) -> list[dict]:
    return [{"ticker": f"T{i}", "revenueGrowth": float(i), "forwardPe": 10.0 + i} for i in range(n)]


def refused(data) -> str:
    with pytest.raises(ValidationError) as exc:
        parse_spec(data)
    return describe_errors(exc.value)


def test_quadrant_is_valid():
    assert parse_spec(QUADRANT).quadrants.labels[3] == "Bon marché et rapide"


def test_html_and_unknown_fields_are_refused():
    assert "html" in refused({**QUADRANT, "html": "<b>x</b>"})
    assert "interdits" in refused({**QUADRANT, "title": "<script>alert(1)</script>"})
    assert "champ inconnu : moonScore" in refused({**QUADRANT, "y": {"field": "moonScore"}})
    assert refused({**QUADRANT, "kind": "pie"})


def test_literal_data_is_refused():
    # Scénario « Point inventé » : aucun champ ne porte des valeurs.
    assert refused({**QUADRANT, "values": [12.5, 14.1]})
    assert refused({**QUADRANT, "x": {"field": "revenueGrowth", "values": [1, 2]}})


def test_rsi_references_are_allowed():
    spec = parse_spec({"kind": "line", "title": "RSI 14", "dataset": "rsi", "series": [{"field": "rsi14"}],
                       "references": [{"value": 30, "label": "Survendu"}, {"value": 70, "label": "Suracheté"}]})
    assert [r.value for r in spec.references] == [30, 70]


def test_combinations_are_checked():
    assert "impossible" in refused({**QUADRANT, "dataset": "history"})
    assert "vue" in refused({"kind": "heatmap", "title": "S", "dataset": "dcf"})
    assert "waterfall" in refused({"kind": "heatmap", "title": "S", "dataset": "dcf", "view": "bridge"})
    assert refused({"kind": "bar", "title": "B", "dataset": "stocks", "series": [{"field": "pe"}] * 6})


def test_scatter_truncates_and_names_omitted_points():
    spec = parse_spec(QUADRANT)
    out = resolve(spec, VisualFacts(stocks=stocks(60)))
    assert len(out.points) == 40 and out.total == 60
    rows = stocks(5)
    rows[2]["forwardPe"] = None
    out = resolve(spec, VisualFacts(stocks=rows))
    assert len(out.points) == 4 and out.omitted == ["T2 : P/E prévisionnel inconnu"]
    assert out.quadrant_x == pytest.approx(2.0)  # médiane de 0, 1, 3, 4


def test_scatter_needs_three_points():
    assert resolve(parse_spec(QUADRANT), VisualFacts(stocks=stocks(2))) is None


def test_bar_and_table():
    bar = parse_spec({"kind": "bar", "title": "Perf.", "dataset": "breadth", "view": "markets",
                      "series": [{"field": "perf1m"}, {"field": "perf3m"}], "sense": "higher_is_better"})
    out = resolve(bar, VisualFacts(breadth={"markets": [{"label": "US", "perf1m": 1.2, "perf3m": None}]}))
    assert out.rows[0].label == "US" and out.rows[0].values == [1.2, None]
    assert out.columns == ["Perf. 1 mois", "Perf. 3 mois"]
    table = parse_spec({"kind": "table", "title": "T", "dataset": "stocks",
                        "series": [{"field": "name"}, {"field": "pe", "label": "PER"}]})
    out = resolve(table, VisualFacts(stocks=[{"ticker": "X", "name": "Xco", "pe": 12.0}] * 12))
    assert len(out.rows) == 10 and out.total == 12 and out.rows[0].values == ["Xco", 12.0]


def test_price_line_with_levels():
    start = date(2026, 1, 1)
    closes = [(start + timedelta(days=i), 100.0 + i % 7) for i in range(300)]
    spec = parse_spec({"kind": "line", "title": "Cours", "dataset": "history",
                       "series": [{"field": "close"}, {"field": "sma50"}],
                       "references": [{"level": "supports", "label": "Support"}]})
    out = resolve(spec, VisualFacts(history={"X": closes}, technicals=[{"ticker": "X", "supports": [101.0, 100.0]}]))
    assert [s.label for s in out.series] == ["Cours", "MM50"]
    assert len(out.series[0].points) == 260
    assert [r.value for r in out.references] == [101.0, 100.0]


def test_multi_series_price_line_needs_one_stock():
    start = date(2026, 1, 1)
    closes = [(start + timedelta(days=i), 100.0 + i % 7) for i in range(60)]
    levels = parse_spec({"kind": "line", "title": "Cours", "dataset": "history",
                         "series": [{"field": "close"}, {"field": "sma20"}]})
    assert resolve(levels, VisualFacts(history={"X": closes, "Y": closes})) is None
    rebased = parse_spec({"kind": "line", "title": "Base 100", "dataset": "history", "series": [{"field": "rebased"}]})
    out = resolve(rebased, VisualFacts(history={"X": closes, "Y": closes}))
    assert [s.label for s in out.series] == ["X · Base 100", "Y · Base 100"]


def test_rsi_series_ends_on_rsi():
    closes = [10 + (i % 5) * 0.7 for i in range(60)]
    series = rsi_series(closes)
    assert series[13] is None and series[14] is not None and series[-1] == pytest.approx(rsi(closes))


def test_dcf_views_are_opinions():
    result = dcf(reference(), assumptions())
    bridge = parse_spec({"kind": "waterfall", "title": "Pont DCF", "dataset": "dcf", "view": "bridge"})
    out = resolve(bridge, VisualFacts(dcf=[result]))
    assert [round(s.value) for s in out.steps] == [100, 255, 355, -50, 15, 320]
    assert [s.total for s in out.steps] == [False, False, True, False, False, True]
    assert epistemic_kind(bridge) == "opinion" and epistemic_kind(parse_spec(QUADRANT)) == "facts"
    heat = parse_spec({"kind": "heatmap", "title": "Sensibilité", "dataset": "dcf", "view": "sensitivity"})
    out = resolve(heat, VisualFacts(dcf=[result]))
    assert out.matrix.values[2][2] == pytest.approx(32) and out.matrix.reference == 25.0
    assert resolve(heat, VisualFacts()) is None
