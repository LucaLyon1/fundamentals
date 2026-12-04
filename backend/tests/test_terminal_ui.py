"""Catalogue GenUI Option A et sélection des cartes par Jev (spec ai-terminal)."""
import asyncio
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.ai_clients import ReplayJevClient
from app.models import Provenance
from app.terminal_ui import (
    BreadthItem, FundamentalsRow, FundamentalsTableCard, Kpi, KpiStripCard, MarketBreadthCard, MentorCritiqueCard,
    JevUISelector, OpinionSection, TechnicalRow, TechnicalSnapshotCard, TerminalViewIn, ThesisSynthesisCard,
    dump_card, validate_card,
)

NOW = datetime(2026, 12, 2, 9, 0, tzinfo=timezone.utc)
PROV = Provenance(sources=["yahoo:fiche"], as_of=NOW)


def fundamentals(card_id="fundamentals-msft"):
    return FundamentalsTableCard(id=card_id, title="Fondamentaux MSFT", provenance=PROV, subjects=["MSFT"],
                                 rows=[FundamentalsRow(ticker="MSFT", name="Microsoft", pe=28.4)])


def test_fundamentals_card_validates_and_round_trips():
    # Scénario « Validation stricte d'une carte ».
    card = fundamentals()
    data = dump_card(card)
    assert data["type"] == "FundamentalsTableCard" and data["epistemicKind"] == "facts"
    assert data["rows"][0]["pe"] == 28.4  # chiffre de l'outil, intact
    assert data["provenance"]["asOf"] is not None and data["provenance"]["sources"] == ["yahoo:fiche"]
    assert validate_card(data) == card


def test_unknown_type_and_extra_fields_are_rejected():
    data = dump_card(fundamentals())
    with pytest.raises(ValidationError):
        validate_card({**data, "type": "HtmlCard"})
    with pytest.raises(ValidationError):
        validate_card({**data, "html": "<script>"})
    with pytest.raises(ValidationError):
        validate_card({**data, "rows": [{**data["rows"][0], "pe": "28,4 (estimé)"}]})
    with pytest.raises(ValidationError):
        validate_card({**data, "id": "Bad Id!"})


def test_opinion_cards_cannot_claim_to_be_facts():
    card = MentorCritiqueCard(id="mentor-nvda", title="Critique", provenance=PROV, headline="Prudence",
                              invalidation_criteria=["Clôture sous la MM200"], risk_reward="Asymétrie faible")
    data = dump_card(card)
    assert data["epistemicKind"] == "opinion" and data["agent"] == "trader_mentor"
    with pytest.raises(ValidationError):
        validate_card({**data, "epistemicKind": "facts"})
    with pytest.raises(ValidationError):  # au moins un critère d'invalidation
        validate_card({**data, "invalidationCriteria": []})


def candidates():
    return [
        KpiStripCard(id="kpi-msft", title="Indicateurs MSFT", provenance=PROV,
                     items=[Kpi(label="PER", value=28.4, format="multiple")]),
        fundamentals(),
        ThesisSynthesisCard(id="analyst-msft", title="Synthèse Analyst", provenance=PROV, agent="analyst",
                            headline="Valorisation exigeante", stance="neutral", points=["Croissance cloud"]),
    ]


def test_jev_selects_orders_and_sizes_cards():
    # Scénario « Sélection optimale de densité » : un jeu resserré de cartes.
    jev = ReplayJevClient({
        "include_kpi-msft": 0.9, "include_fundamentals-msft": 0.2, "include_analyst-msft": 0.8,
        "priority_kpi-msft": 3, "priority_analyst-msft": 2,
        "density_kpi-msft": "compact", "density_analyst-msft": "expanded",
    })
    chosen = asyncio.run(JevUISelector(jev).select("La valorisation de MSFT est-elle tendue ?", "stock_analysis",
                                                   candidates()))
    assert [c.id for c in chosen] == ["kpi-msft", "analyst-msft"]
    assert [c.priority for c in chosen] == [1.0, pytest.approx(0.667)]
    assert [c.density for c in chosen] == ["compact", "expanded"]
    # Un seul appel Jev pour les trois questions de chaque carte.
    assert len(jev.calls) == 1 and len(jev.calls[0][1]) == 9


def test_stock_table_comes_first_whatever_its_priority():
    # Scénario « Priorité basse donnée par le moteur ».
    jev = ReplayJevClient({"include_*": 0.9, "priority_kpi-msft": 3, "priority_analyst-msft": 3,
                           "priority_fundamentals-msft": 0})
    chosen = asyncio.run(JevUISelector(jev).select("MSFT ?", "stock_analysis", candidates()))
    assert [c.id for c in chosen] == ["fundamentals-msft", "kpi-msft", "analyst-msft"]


def test_jev_keeps_at_least_one_card():
    jev = ReplayJevClient({"include_*": 0.1, "include_fundamentals-msft": 0.3})
    chosen = asyncio.run(JevUISelector(jev).select("?", "general", candidates()))
    assert [c.id for c in chosen] == ["fundamentals-msft"]
    assert asyncio.run(JevUISelector(jev).select("?", "general", [])) == []


# --- Cartes des spécialistes (spec terminal-specialists) -------------------------------------

def test_specialist_fact_cards_validate():
    breadth = MarketBreadthCard(
        id="breadth", title="Largeur de marché", provenance=PROV, subjects=["macro"],
        markets=[BreadthItem(group="market", key="us", label="États-Unis", count=167, perf1m=1.2, above_ma200=61.0)],
        sectors=[BreadthItem(group="sector", key="Energy", label="Energy", count=20, perf3m=-4.0)])
    tech = TechnicalSnapshotCard(
        id="technicals-nvda", title="Technique", provenance=PROV, subjects=["NVDA"], period="2y",
        rows=[TechnicalRow(ticker="NVDA", sessions=500, trend="up", rsi14=64.2, supports=[120.5, 112.0])])
    for card in (breadth, tech):
        data = dump_card(card)
        assert data["epistemicKind"] == "facts" and validate_card(data) == card
    assert dump_card(breadth)["markets"][0]["perf1m"] == 1.2  # alias explicite, pas « perf1M »


def test_specialist_opinion_card_sections():
    card = ThesisSynthesisCard(
        id="technical-nvda", title="Technical Analyst", provenance=PROV, agent="technical_analyst",
        headline="Tendance haussière", stance="bullish", points=["Au-dessus des moyennes"],
        sections=[OpinionSection(label="Tendance", items=["NVDA : haussière"]),
                  OpinionSection(label="Niveaux clés", items=["Support 120,50 USD"])])
    data = dump_card(card)
    assert validate_card(data) == card
    with pytest.raises(ValidationError):
        validate_card({**data, "sections": [data["sections"][0]] * 5})  # au plus 4 rubriques
    with pytest.raises(ValidationError):
        validate_card({**data, "agent": "trader_mentor"})


def test_saved_view_with_legacy_agent_cards_still_loads():
    # Scénario « Vue sauvegardée avant le changement d'agents ».
    mentor = MentorCritiqueCard(id="mentor-nvda", title="Critique", provenance=PROV, headline="Prudence",
                                invalidation_criteria=["Clôture sous la MM200"], risk_reward="Asymétrie faible")
    economist = ThesisSynthesisCard(id="economist-macro", title="Synthèse Economist", provenance=PROV,
                                    agent="economist", headline="Désinflation", stance="neutral", points=["Taux"])
    view = TerminalViewIn.model_validate({"title": "Ancienne vue",
                                          "cards": [dump_card(mentor), dump_card(economist)]})
    assert [c.type for c in view.cards] == ["MentorCritiqueCard", "ThesisSynthesisCard"]
    assert view.cards[1].agent == "economist" and view.cards[1].sections == []


# --- Panier construit (spec basket-analytics) ---------------------------------------------------

def basket(verdict="solid"):
    from app.basket import BasketAggregates, BasketRow, FundamentalTest, Position
    rows = [BasketRow(ticker=t, name=t, market="europe", currency="EUR", market_cap_eur=cap, vol30=22.0,
                      verdict=verdict, tests=[FundamentalTest(id="free_cashflow", label="FCF positif", status="pass")],
                      position=Position(flags=["near_high"]))
            for t, cap in (("ASML.AS", 2.5e11), ("SAP.DE", 2.2e11))]
    aggregates = BasketAggregates(count=2, currencies=["EUR"], multi_currency=False, mean_vol252=None,
                                  basket_vol252=None, mean_correlation=None, least_correlated=None,
                                  most_correlated=None, mean_dividend_yield=None, next_earnings=None,
                                  solid_count=2, fragile_count=0)
    return {"type": "BasketCard", "id": "basket-1", "title": "Panier", "provenance": PROV.model_dump(by_alias=True),
            "basketId": "basket-1", "mode": "named", "aggregates": aggregates.model_dump(by_alias=True),
            "rows": [r.model_dump(by_alias=True) | {"verdict": verdict} for r in rows]}


def test_basket_card_validates_with_market_cap():
    card = validate_card(basket())
    assert card.type == "BasketCard" and card.epistemic_kind == "facts"
    data = dump_card(card)
    assert data["rows"][0]["marketCapEur"] == 2.5e11 and data["rows"][0]["verdict"] == "solid"
    assert validate_card(data) == card


def test_basket_card_rejects_unknown_verdict():
    # Scénario « Panier invalide ».
    with pytest.raises(ValidationError):
        validate_card(basket(verdict="excellent"))


def test_basket_card_comes_before_fundamentals_table():
    # Scénario « Panier et fondamentaux ».
    jev = ReplayJevClient({"include_*": 0.9, "priority_fundamentals-msft": 3, "priority_basket-1": 0})
    cards = candidates() + [validate_card(basket())]
    chosen = asyncio.run(JevUISelector(jev).select("Panier", "basket", cards))
    assert [c.id for c in chosen][:2] == ["basket-1", "fundamentals-msft"]


def test_saved_view_with_basket_card_loads():
    view = TerminalViewIn.model_validate({"title": "Panier", "cards": [basket()]})
    assert view.cards[0].type == "BasketCard" and [r.ticker for r in view.cards[0].rows] == ["ASML.AS", "SAP.DE"]
