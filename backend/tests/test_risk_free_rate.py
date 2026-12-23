"""Taux sans risque du produit par devise (spec product-structurer, « Taux sans risque par devise »)."""
import math
from datetime import date

import pytest

from app.basket_data import BasketData
from app.cache import Cache
from app.models import EconomySeriesOut
from tests.test_api_products import NOW, UNIVERSE


def data_with(tmp_path, **rates: tuple[float, date]) -> BasketData:
    """Données de base dont le cache macro contient les taux donnés (identifiant → valeur et mois)."""
    cache = Cache(tmp_path / "c.sqlite3")
    for sid, (last, period) in rates.items():
        cache.write_macro_series(EconomySeriesOut(id=sid.replace("_", "-"), label=sid, zone="intl", frequency="monthly",
                                                  unit="percent", last=last, period=period, data_status="ok",
                                                  as_of=NOW))
    return BasketData(UNIVERSE, cache, clock=lambda: NOW)


def test_produit_en_wons(tmp_path):
    rate = data_with(tmp_path, rate_krw=(3.37, date(2026, 11, 1))).risk_free_rate("KRW", 36)
    assert (rate.rate, rate.label, rate.note) == (3.37, "Taux interbancaire 3 mois de la Corée, nov. 2026", None)


def test_cours_en_pence(tmp_path):
    rate = data_with(tmp_path, rate_gbp=(3.95, date(2026, 11, 1))).risk_free_rate("GBp", 24)
    assert (rate.currency, rate.rate, rate.label) == ("GBp", 3.95, "Taux au jour le jour du Royaume-Uni, nov. 2026")


def test_devise_sans_taux_suivi(tmp_path):
    rate = data_with(tmp_path).risk_free_rate("HKD", 36)
    assert (rate.rate, rate.label) == (3.0, "Taux de repli")
    assert rate.note == "Taux sans risque de repli à 3 % : pas de taux suivi pour la devise HKD."


def test_taux_pas_encore_recupere(tmp_path):
    rate = data_with(tmp_path).risk_free_rate("JPY", 36)
    assert rate.rate == 3.0
    assert rate.note == "Taux sans risque de repli à 3 % : taux interbancaire 3 mois du Japon indisponible."


def test_taux_negatif_et_matrice_de_sensibilite(tmp_path):
    # Taux suisse négatif : lu tel quel ; la matrice lit le même taux à toutes les maturités.
    data = data_with(tmp_path, rate_chf=(-0.045, date(2026, 11, 1)))
    assert data.risk_free_rate("CHF", 36).rate == -0.045
    assert data.product_rates("CHF", [12, 36, 60]) == {m: pytest.approx(math.log(1 - 0.00045)) for m in (12, 36, 60)}
