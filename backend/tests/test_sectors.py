import pytest

from app.models import StockSnapshot
from app.sectors import sector_stats


def stock(ticker, status="ok", **fields):
    return StockSnapshot(ticker=ticker, name=ticker, indices=["sp100"], data_status=status, **fields)


def by_name(entries):
    return {e.name: e for e in entries}


def test_sector_means_scenario():
    rows = [stock(t, sector="Energy", pe=pe, currency="USD", market_cap=1.0) for t, pe in (("A", 10), ("B", 20), ("C", 40))]
    energy = by_name(sector_stats(rows, rows, "USD"))["Energy"]
    assert energy.count == 3
    assert energy.summary.pe.value == pytest.approx(3 / (1 / 10 + 1 / 20 + 1 / 40))
    assert energy.summary.pe.count == 3


def test_day_change_mean_scenario():
    rows = [stock("A", sector="Energy", day_change_pct=1.0), stock("B", sector="Energy", day_change_pct=-2.0),
            stock("C", sector="Energy")]
    energy = sector_stats(rows, rows, "USD")[0]
    assert energy.day_change_pct.value == pytest.approx(-0.5)
    assert energy.day_change_pct.count == 2


def test_weights_sum_to_100_without_filter_scenario():
    rows = [stock("A", sector="Technology", currency="USD", market_cap=60.0),
            stock("B", sector="Energy", currency="USD", market_cap=30.0),
            stock("C", sector="Utilities", currency="USD", market_cap=10.0)]
    weights = {e.name: e.weight for e in sector_stats(rows, rows, "USD")}
    assert weights == pytest.approx({"Technology": 60.0, "Energy": 30.0, "Utilities": 10.0})
    assert sum(weights.values()) == pytest.approx(100.0)


def test_weight_with_filter_uses_whole_index_scenario():
    rows = [stock("A", sector="Technology", currency="USD", market_cap=30.0),
            stock("B", sector="Technology", currency="USD", market_cap=30.0),
            stock("C", sector="Energy", currency="USD", market_cap=40.0)]
    tech = by_name(sector_stats(rows, rows[:1], "USD"))["Technology"]
    assert tech.count == 1
    assert tech.weight == pytest.approx(30.0)  # 30 sur les 100 de tout l'indice, pas 100 %


def test_other_currency_excluded_and_pence_mapped_to_pounds_scenario():
    rows = [stock("SHEL.L", sector="Energy", currency="GBp", market_cap=150.0),
            stock("CPG.L", sector="Consumer Cyclical", currency="USD", market_cap=50.0),
            stock("AZN.L", sector="Healthcare", currency="GBp", market_cap=50.0)]
    stats = by_name(sector_stats(rows, rows, "GBp"))
    assert stats["Energy"].weight == pytest.approx(75.0)  # CPG.L hors numérateur et dénominateur
    assert stats["Consumer Cyclical"].weight == 0.0
    assert stats["Consumer Cyclical"].count == 1  # la valeur compte dans les moyennes, pas dans le poids


def test_unknown_sector_and_unavailable_excluded():
    rows = [stock("A", sector="Energy", currency="USD", market_cap=1.0), stock("B", currency="USD", market_cap=1.0),
            stock("C", status="unavailable", sector="Utilities")]
    assert [e.name for e in sector_stats(rows, rows, "USD")] == ["Energy"]


def test_sector_without_retained_value_absent():
    rows = [stock("A", sector="Energy"), stock("B", sector="Utilities")]
    assert [e.name for e in sector_stats(rows, rows[:1], "USD")] == ["Energy"]


def test_weight_null_when_index_cap_unknown():
    rows = [stock("A", sector="Energy"), stock("B", sector="Energy", currency="EUR", market_cap=5.0)]
    assert sector_stats(rows, rows, "USD")[0].weight is None


def test_entries_sorted_by_name():
    rows = [stock("A", sector="Utilities"), stock("B", sector="energy services"), stock("C", sector="Basic Materials")]
    assert [e.name for e in sector_stats(rows, rows, "USD")] == ["Basic Materials", "energy services", "Utilities"]
