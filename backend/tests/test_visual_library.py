"""Bibliothèque des visuels (spec agent-visuals)."""
from datetime import datetime, timedelta, timezone

import pytest

from app.cache import Cache
from app.visual_grammar import parse_spec
from app.visual_library import BUILTIN_TEMPLATES, BuiltinTemplateError, VisualLibrary

NOW = datetime(2026, 12, 3, 12, tzinfo=timezone.utc)
SPEC = parse_spec({"kind": "bar", "title": "Dispersion sectorielle", "dataset": "breadth", "view": "sectors",
                   "series": [{"field": "perf1m"}]})


def test_builtins_per_specialist():
    # Scénario « Bibliothèque neuve » : 15 modèles ; huit pour le Financial Analyst (trois de DCF, trois hors DCF et
    # deux de panier), quatre pour le Technical Analyst.
    assert len(BUILTIN_TEMPLATES) == 15
    counts = {agent: [t for t in BUILTIN_TEMPLATES if t.agent == agent]
              for agent in ("market_strategist", "financial_analyst", "technical_analyst")}
    assert {agent: len(ts) for agent, ts in counts.items()} ==         {"market_strategist": 3, "financial_analyst": 8, "technical_analyst": 4}
    datasets = [t.spec.dataset for t in counts["financial_analyst"]]
    assert datasets.count("dcf") == 3 and len([d for d in datasets if d not in ("dcf", "basket", "correlation")]) == 3
    kinds = {t.id: t.spec.kind for t in BUILTIN_TEMPLATES}
    assert kinds["fa-margins"] == kinds["fa-valuation-multiples"] == kinds["fa-revenue-fcf"] == "bar"
    assert kinds["fa-dcf-bridge"] == "waterfall" and kinds["fa-dcf-sensitivity"] == "heatmap"
    assert kinds["ms-growth-value"] == kinds["ms-sector-rotation"] == "scatter"
    assert kinds["ta-price-levels"] == kinds["ta-rsi"] == "line"
    # Scénario « Types des modèles intégrés » : la corrélation en carte de chaleur, les deux autres en barres.
    assert kinds["fa-basket-correlation"] == "heatmap"
    assert kinds["fa-basket-volatility"] == kinds["ta-basket-drawdowns"] == "bar"
    titles = {t.id: t.title for t in BUILTIN_TEMPLATES}
    assert titles["fa-basket-correlation"] == "Corrélations du panier"
    assert titles["fa-basket-volatility"] == "Volatilités du panier"
    assert titles["ta-basket-drawdowns"] == "Plus haut historique et drawdowns"


def test_draft_is_never_offered_until_kept(tmp_path):
    lib = VisualLibrary(Cache(tmp_path / "db.sqlite"), clock=lambda: NOW)
    draft = lib.add_draft("market_strategist", SPEC.title, "Sector dispersion.", SPEC)
    assert draft.status == "draft" and draft.id not in [t.id for t in lib.templates("market_strategist")]
    assert lib.keep(draft.id).status == "kept"
    # Relecture après réouverture de la base.
    reopened = VisualLibrary(Cache(tmp_path / "db.sqlite"), clock=lambda: NOW)
    kept = [t for t in reopened.templates("market_strategist") if t.status == "kept"]
    assert [t.id for t in kept] == [draft.id] and kept[0].spec == SPEC


def test_old_drafts_are_purged(tmp_path):
    lib = VisualLibrary(Cache(tmp_path / "db.sqlite"), clock=lambda: NOW - timedelta(days=31))
    old = lib.add_draft("market_strategist", SPEC.title, "Sector dispersion.", SPEC)
    kept = lib.add_draft("market_strategist", SPEC.title, "Sector dispersion.", SPEC)
    lib.keep(kept.id)
    lib = VisualLibrary(Cache(tmp_path / "db.sqlite"), clock=lambda: NOW)
    assert lib.get(old.id) is None and lib.get(kept.id) is not None


def test_remove(tmp_path):
    lib = VisualLibrary(Cache(tmp_path / "db.sqlite"), clock=lambda: NOW)
    with pytest.raises(BuiltinTemplateError):
        lib.remove("ta-rsi")
    with pytest.raises(KeyError):
        lib.remove("draft-inconnu")
    draft = lib.add_draft("technical_analyst", SPEC.title, "x", SPEC)
    lib.keep(draft.id)
    lib.remove(draft.id)
    assert lib.get(draft.id) is None
