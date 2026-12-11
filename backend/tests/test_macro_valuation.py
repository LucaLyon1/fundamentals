"""Indicateurs de valorisation (spec macro-dashboard) : rapports, centile, médiane et estimation à date."""
from datetime import date, datetime, timedelta, timezone

import pytest

from app.macro import (
    VALUATION_GROUPS, VALUATION_SERIES, NoObservationError, identity_valuation, percentile, shift_months, thresholds,
    valuation_observations, valuation_series,
)
from app.models import MacroPoint, MarketSeriesOut

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
BY_ID = {d.id: d for d in VALUATION_SERIES}


def quarterly(end: date, values: list[float]) -> list[tuple[date, float]]:
    n = len(values)
    return [(shift_months(end, 3 * (i - n + 1)), v) for i, v in enumerate(values)]


def sp500(points: list[tuple[date, float]], status="ok") -> MarketSeriesOut:
    return MarketSeriesOut(id="sp500", label="S&P 500", source="yahoo", unit="price", data_status=status,
                           history=[MacroPoint(date=d, value=v) for d, v in points])


def test_catalog_order():
    # Scénario « Ordre des indicateurs ».
    assert [d.label for d in VALUATION_SERIES] == [
        "CAPE de Shiller", "Excess CAPE Yield", "Indicateur de Buffett", "Q de Tobin", "S&P 500 / M2"]
    assert list(VALUATION_GROUPS.values()) == ["Valorisation des actions"]
    assert {d.group for d in VALUATION_SERIES} == set(VALUATION_GROUPS)
    assert [d.frequency for d in VALUATION_SERIES] == ["monthly", "monthly", "quarterly", "quarterly", "monthly"]
    # Scénario « Formats » : décimales envoyées par l'API.
    assert [d.decimals for d in VALUATION_SERIES] == [1, 1, 1, 2, 3]
    assert [d.unit for d in VALUATION_SERIES] == ["ratio", "percent", "percent", "ratio", "ratio"]
    # Identifiants FRED : M2 est partagé avec l'indicateur économique.
    assert [i for d in VALUATION_SERIES for i in d.fred_ids] == ["NCBEILQ027S", "GDP", "NCBEILQ027S", "TNWMVBSNNCB",
                                                                  "M2SL"]
    assert BY_ID["sp500-m2"].sources == ["shiller", "fred"]


def test_buffett_indicator():
    # Scénario « Indicateur de Buffett » : millions / milliards, en %.
    q2 = date(2026, 4, 1)
    obs = valuation_observations(BY_ID["buffett"], {"fred:NCBEILQ027S": [(q2, 83_050_847.0)],
                                                    "fred:GDP": [(q2, 32_900.0)]})
    assert obs == [(q2, pytest.approx(252.43, abs=5e-3))]


def test_gdp_more_recent_than_equities():
    # Scénario « PIB plus récent que les actions » : seules les périodes communes comptent.
    terms = {"fred:NCBEILQ027S": quarterly(date(2026, 4, 1), [80_000_000.0, 83_050_847.0]),
             "fred:GDP": quarterly(date(2026, 7, 1), [32_500.0, 32_900.0, 33_200.0])}
    s = valuation_series(BY_ID["buffett"], valuation_observations(BY_ID["buffett"], terms), NOW)
    assert s.period == date(2026, 4, 1) and s.last == pytest.approx(252.43, abs=5e-3)
    assert len(s.history) == 2


def test_sp500_over_m2_uses_common_months():
    terms = {"shiller:price": [(date(2026, 9, 1), 7000.0), (date(2026, 10, 1), 7100.0), (date(2026, 11, 1), 7300.0)],
             "fred:M2SL": [(date(2026, 9, 1), 23_400.0), (date(2026, 10, 1), 23_532.8)]}
    obs = valuation_observations(BY_ID["sp500-m2"], terms)
    assert [d for d, _ in obs] == [date(2026, 9, 1), date(2026, 10, 1)]
    assert obs[-1][1] == pytest.approx(7100 / 23_532.8)


def test_cape_very_high():
    # Scénario « CAPE très élevé » et « CAPE sans estimation » : 97 % des valeurs antérieures sont inférieures.
    start = date(1881, 1, 1)
    values = [10.0 + i % 30 * 0.5 for i in range(100)]  # de 10 à 24,5
    values[:3] = [45.0, 41.0, 40.0]  # 3 valeurs sur 100 au-dessus
    obs = [(shift_months(start, i), v) for i, v in enumerate(values)] + [(date(2026, 11, 1), 39.4)]
    s = valuation_series(BY_ID["cape"], obs, NOW, sp500([(date(2026, 11, 30), 7344.73)]))
    assert (s.last, s.period, s.percentile) == (39.4, date(2026, 11, 1), 97)
    assert s.since == start and s.frequency == "monthly" and s.estimate is None
    assert s.median == pytest.approx(sorted(values + [39.4])[50])
    assert len(s.history) == 101  # tout l'historique
    assert s.data_status == "ok" and s.as_of == NOW and s.sources == ["shiller"]


def test_all_time_high_is_100th_percentile():
    # Scénario « Plus haut historique ».
    assert percentile([1.0, 2.0, 3.0]) == 100
    assert percentile([3.0, 1.0, 3.0]) == 50  # égalité : pas strictement inférieure
    assert percentile([2.0]) is None


def test_thresholds_of_a_simple_history():
    # Scénario « Seuils d'un historique simple » : onze valeurs de 10 à 20.
    values = [float(v) for v in range(10, 21)]
    assert thresholds(values) == (11.0, 12.5, 17.5, 19.0)
    assert thresholds([39.4]) == (39.4, 39.4, 39.4, 39.4)


def test_series_carries_thresholds():
    # Les seuils portent sur tout l'historique, dernière valeur comprise ; l'indicateur jamais récupéré n'en a pas.
    obs = [(shift_months(date(1881, 1, 1), i), float(v)) for i, v in enumerate(range(10, 21))]
    s = valuation_series(BY_ID["cape"], obs, NOW)
    assert (s.decile1, s.quartile1, s.median, s.quartile3, s.decile9) == (11.0, 12.5, 15.0, 17.5, 19.0)
    empty = identity_valuation(BY_ID["cape"])
    assert (empty.decile1, empty.quartile1, empty.quartile3, empty.decile9) == (None, None, None, None)


def test_estimate_after_quarter_end():
    # Scénario « Marché en hausse depuis la fin du trimestre ».
    q2 = date(2026, 4, 1)
    obs = [(shift_months(q2, -3), 240.0), (q2, 252.4)]
    market = sp500([(date(2026, 6, 29), 6850.0), (date(2026, 6, 30), 6900.0), (date(2026, 7, 1), 6950.0),
                    (date(2026, 11, 30), 7344.73)])
    s = valuation_series(BY_ID["buffett"], obs, NOW, market)
    assert s.last == 252.4
    assert s.estimate is not None
    assert s.estimate.value == pytest.approx(268.67, abs=5e-3) and s.estimate.date == date(2026, 11, 30)


def test_estimate_uses_last_close_on_or_before_quarter_end():
    # Le 30/09/2026 est un mercredi ; sans séance ce jour-là, la clôture du 29 sert.
    q3 = date(2026, 7, 1)
    market = sp500([(date(2026, 9, 29), 7000.0), (date(2026, 10, 1), 7100.0), (date(2026, 11, 30), 7350.0)])
    s = valuation_series(BY_ID["tobin-q"], [(q3, 2.0)], NOW, market)
    assert s.estimate.value == pytest.approx(2.0 * 7350 / 7000)


def test_no_estimate_without_sp500():
    # Scénario « S&P 500 indisponible ».
    obs = [(date(2026, 4, 1), 252.4)]
    assert valuation_series(BY_ID["buffett"], obs, NOW, None).estimate is None
    assert valuation_series(BY_ID["buffett"], obs, NOW, sp500([], status="unavailable")).estimate is None
    # Historique d'un an qui ne remonte pas jusqu'à la fin du trimestre : pas d'estimation.
    late = sp500([(date(2026, 7, 1) + timedelta(days=k), 7000.0) for k in range(10)])
    assert valuation_series(BY_ID["buffett"], obs, NOW, late).estimate is None


def test_empty_valuation_raises():
    with pytest.raises(NoObservationError):
        valuation_series(BY_ID["cape"], [], NOW)


def test_identity_valuation():
    s = identity_valuation(BY_ID["tobin-q"])
    assert s.data_status == "unavailable" and s.last is None and s.decimals == 2 and s.estimate is None
