"""Catalogue GenUI Option A et sélection des cartes par Jev (spec ai-terminal)."""
import asyncio
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.ai_clients import ReplayJevClient
from app.models import Provenance
from app.terminal_ui import (
    FundamentalsRow, FundamentalsTableCard, Kpi, KpiStripCard, MentorCritiqueCard, JevUISelector,
    ThesisSynthesisCard, dump_card, validate_card,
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


def test_jev_keeps_at_least_one_card():
    jev = ReplayJevClient({"include_*": 0.1, "include_fundamentals-msft": 0.3})
    chosen = asyncio.run(JevUISelector(jev).select("?", "general", candidates()))
    assert [c.id for c in chosen] == ["fundamentals-msft"]
    assert asyncio.run(JevUISelector(jev).select("?", "general", [])) == []
