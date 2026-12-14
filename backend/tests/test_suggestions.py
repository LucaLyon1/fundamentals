"""Suggestions de sous-jacents (spec underlying-suggestions) : corrélation moyenne, filtre, tri, volatilité."""
from datetime import date, timedelta

import numpy as np
import pytest

from app.models import ScreenerStock
from app.suggestions import SUGGESTIONS, maturity_vol, mean_correlation, rank


def returns(seed: int, n: int = 120) -> dict[object, float]:
    start = date(2026, 1, 1)
    return {start + timedelta(days=i): float(r) for i, r in enumerate(np.random.default_rng(seed).normal(0, 0.01, n))}


def row(ticker: str, peg: float | None = 1.0, upside: float | None = 10.0, cap_eur: float | None = 2e11) -> ScreenerStock:
    return ScreenerStock(ticker=ticker, name=ticker, market="europe", indices=[], peg=peg, upside_pct=upside,
                         market_cap_eur=cap_eur)


def test_correlation_moyenne():
    # Scénario « Corrélation moyenne » : moyenne des corrélations de chaque paire.
    a = returns(1)
    opposite = {k: -v for k, v in a.items()}
    assert mean_correlation(a, [a, opposite]) == pytest.approx(0.0)
    assert mean_correlation(a, [a]) == pytest.approx(1.0)
    short = dict(list(a.items())[:59])  # moins de 60 rendements communs : corrélation inconnue, valeur écartée
    assert mean_correlation(short, [a, a]) is None


def test_filtre_fondamentaux_solides():
    # Scénario « Filtre actif » : un PEG de 3,1 n'est proposé qu'une fois le filtre désactivé.
    rows = [row("A"), row("B", peg=3.1), row("C", upside=-2.0), row("D", peg=None)]
    corr = {"A": 0.5, "B": 0.1, "C": 0.2, "D": 0.3}
    assert [r.ticker for r in rank(rows, corr, "correlation", True)] == ["A"]
    assert [r.ticker for r in rank(rows, corr, "correlation", False)] == ["B", "C", "D", "A"]
    assert [r.ticker for r in rank(rows, corr, "correlation_high", False)] == ["A", "D", "C", "B"]


def test_filtre_grandes_capitalisations():
    # Scénario « Petite capitalisation » : 80 Md€ à 1,10 $ font 88 Md$, sous le seuil de 100 Md$.
    rows = [row("A", cap_eur=80e9), row("B", cap_eur=95e9), row("C", cap_eur=None)]
    corr = {"A": 0.1, "B": 0.2, "C": 0.3}
    assert [r.ticker for r in rank(rows, corr, "correlation", False, True, 1.10)] == ["B"]
    assert [r.ticker for r in rank(rows, corr, "correlation", False, True, None)] == []
    assert len(rank(rows, corr, "correlation", False, False, 1.10)) == 3


def test_tri_inconnu_en_dernier_et_dix_au_plus():
    # Scénario « Tri par potentiel » ; PEG inconnu ou négatif en dernier ; une valeur sans corrélation est écartée.
    rows = [row(f"S{i}", upside=float(i)) for i in range(12)] + [row("X", upside=None), row("Z")]
    corr = {r.ticker: 0.3 for r in rows if r.ticker != "Z"}
    upside = rank(rows, corr, "upside", False)
    assert len(upside) == SUGGESTIONS and [r.ticker for r in upside[:2]] == ["S11", "S10"]
    peg = rank([row("A", peg=-1.0), row("B", peg=2.5), row("C", peg=0.8)], {"A": 0, "B": 0, "C": 0}, "peg", False)
    assert [r.ticker for r in peg] == ["C", "B", "A"]


def test_volatilite_sur_la_duree_du_produit():
    # Scénarios « Fenêtre de la volatilité » et « Historique trop court ».
    closes = 100 * np.exp(np.cumsum(np.random.default_rng(3).normal(0, 0.25 / np.sqrt(252), 3 * 252 + 1)))
    assert maturity_vol(list(closes), 36) == pytest.approx(25, abs=3)
    assert maturity_vol(list(closes), 60) is None
