"""Modification déterministe des cartes du canvas (spec ai-terminal)."""
import pytest
from datetime import datetime, timezone

from app.models import Provenance, ScreenerStock
from app.terminal_edit import CanvasEdit, EditResult, apply_edit, describe_canvas, edit_reply
from app.terminal_ui import (
    DropScreenCard, DropScreenRowOut, FundamentalsRow, FundamentalsTableCard, MacroContextCard, MacroItem,
)

PROV = Provenance(sources=["yahoo:fiche"], as_of=datetime(2026, 12, 2, tzinfo=timezone.utc))
BETAS = {"AAPL": 1.2, "MSFT": 0.9, "NVDA": None, "AMD": 1.8}


def stock_rows(tickers):
    """Faux outil : lignes fusionnées des valeurs connues de l'univers."""
    return {t: ScreenerStock(ticker=t, name=f"{t} Inc", market="us", indices=[], sector="Technology",
                             currency="USD", pe=20.0, beta=BETAS[t], perf3m=-15.0, recommendation_label="buy")
            for t in tickers if t in BETAS}


def table(**overrides):
    rows = [FundamentalsRow(ticker=t, name=f"{t} Inc", pe=p) for t, p in (("AAPL", 34.2), ("MSFT", 31.0), ("NVDA", 52.1))]
    return FundamentalsTableCard(id="fundamentals-aapl", title="Fondamentaux", provenance=PROV, rows=rows, **overrides)


def tickers(result: EditResult):
    return [r.ticker for r in result.card.rows]


def test_rows_are_removed_or_kept_whatever_the_case():
    r = apply_edit(table(), CanvasEdit(card_id="fundamentals-aapl", remove_rows=["nvda"]), stock_rows)
    assert tickers(r) == ["AAPL", "MSFT"] and r.card.id == "fundamentals-aapl"
    assert r.changes == ["NVDA retiré"]
    r = apply_edit(table(), CanvasEdit(card_id="x", keep_rows=["AAPL", "TSLA"]), stock_rows)
    assert tickers(r) == ["AAPL"] and r.changes == ["MSFT, NVDA retirés"]
    assert r.notes == ["TSLA absent de « Fondamentaux »"]


def test_stocks_are_added_from_the_tools_never_invented():
    r = apply_edit(table(), CanvasEdit(card_id="x", add_rows=["AMD", "ZZZZ", "AAPL"]), stock_rows)
    assert tickers(r) == ["AAPL", "MSFT", "NVDA", "AMD"]
    assert r.card.rows[-1].beta == 1.8 and r.card.rows[-1].name == "AMD Inc"
    assert r.changes == ["AMD ajouté"] and r.notes == ["ZZZZ introuvable dans l'univers suivi"]


def test_columns_come_from_the_catalogue_and_are_filled_by_the_tools():
    r = apply_edit(table(), CanvasEdit(card_id="x", add_columns=["beta", "magic"], remove_columns=["pe"]), stock_rows)
    assert "beta" in r.card.columns and "pe" not in r.card.columns
    assert [row.beta for row in r.card.rows] == [1.2, 0.9, None]  # relus pour la nouvelle colonne
    assert r.changes == ["colonne « Bêta » ajoutée", "colonne « PER » retirée"]
    assert r.notes == ["colonne « magic » inconnue"]
    # « perf » n'existe que dans le tableau du screening.
    assert apply_edit(table(), CanvasEdit(card_id="x", add_columns=["perf"]), stock_rows).notes == \
        ["colonne « perf » inconnue"]


def test_sort_puts_missing_values_last():
    r = apply_edit(table(), CanvasEdit(card_id="x", sort_by="beta", sort_descending=False), stock_rows)
    assert tickers(r) == ["MSFT", "AAPL", "NVDA"]
    assert r.changes == ["tri par « Bêta », croissant"]


def test_emptied_or_removed_card_leaves_the_canvas():
    r = apply_edit(table(), CanvasEdit(card_id="x", remove_rows=["AAPL", "MSFT", "NVDA"]), stock_rows)
    assert r.card is None and r.changes[-1] == "carte vidée, donc retirée"
    r = apply_edit(table(), CanvasEdit(card_id="x", remove_card=True), stock_rows)
    assert r.card is None and r.changes == ["carte retirée"]


def test_list_cards_lose_items_but_keep_their_columns():
    macro = MacroContextCard(id="macro-context", title="Contexte macro", provenance=PROV, items=[
        MacroItem(id="us10y", label="Taux US 10 ans", kind="market", unit="rate", last=4.1),
        MacroItem(id="wti", label="Pétrole WTI", kind="market", unit="price", last=70.0),
    ])
    r = apply_edit(macro, CanvasEdit(card_id="macro-context", remove_rows=["wti"], add_columns=["beta"]), stock_rows)
    assert [i.id for i in r.card.items] == ["us10y"]
    assert r.notes == ["les colonnes de « Contexte macro » ne se modifient pas"]


def test_screen_table_rows_added_with_their_period_performance():
    screen = DropScreenCard(id="screen-drops", title="Baisses", provenance=PROV, period="3m", criteria=["c"],
                            scope_count=10, match_count=1,
                            rows=[DropScreenRowOut(ticker="AAPL", name="AAPL Inc", perf=-20.0, in_basket=True)])
    r = apply_edit(screen, CanvasEdit(card_id="screen-drops", add_rows=["MSFT"], sort_by="perf"), stock_rows)
    assert [(row.ticker, row.perf, row.in_basket) for row in r.card.rows] == [("MSFT", -15.0, False), ("AAPL", -20.0, True)]


def test_canvas_description_and_reply():
    assert describe_canvas([table()]) == [{
        "id": "fundamentals-aapl", "type": "FundamentalsTableCard", "title": "Fondamentaux",
        "rows": ["AAPL", "MSFT", "NVDA"], "columns": table().columns,
    }]
    done = apply_edit(table(), CanvasEdit(card_id="x", remove_rows=["NVDA", "TSLA"]), stock_rows)
    assert edit_reply([done]) == "« Fondamentaux » : NVDA retiré. Non appliqué : TSLA absent de « Fondamentaux »."
    assert edit_reply([]) == "Aucune modification à appliquer."


# --- Panier construit (spec basket-analytics) ---------------------------------------------------

def test_basket_replacement_keeps_the_position():
    from app.terminal_edit import basket_tickers
    edit = CanvasEdit(card_id="basket", remove_rows=["sap.de"], add_rows=["SIE.DE"])
    tickers, changes, notes = basket_tickers(["ASML.AS", "SAP.DE", "MC.PA"], edit, {"SIE.DE"})
    assert tickers == ["ASML.AS", "SIE.DE", "MC.PA"] and changes == ["SAP.DE retiré", "SIE.DE ajouté"] and not notes


def test_basket_refuses_more_than_ten_and_unknown_stocks():
    from app.terminal_edit import basket_tickers
    current = [f"T{i}" for i in range(10)]
    tickers, changes, notes = basket_tickers(current, CanvasEdit(card_id="b", add_rows=["X", "Tesla"]), {"X"})
    assert tickers == current and changes == []
    assert notes == ["10 valeurs au plus : X non ajoutée", "Tesla introuvable dans l'univers suivi"]


def test_basket_card_is_rebuilt_or_removed_under_two_stocks():
    from tests.test_terminal_ui import basket
    from app.terminal_ui import validate_card
    card = validate_card(basket())  # ASML.AS, SAP.DE
    seen = []
    result = apply_edit(card, CanvasEdit(card_id="basket-1", add_rows=["AAPL"]), stock_rows,
                        lambda tickers: seen.append(tickers) or card)
    assert seen == [["ASML.AS", "SAP.DE", "AAPL"]] and result.card is card
    result = apply_edit(card, CanvasEdit(card_id="basket-1", remove_rows=["SAP.DE"]), stock_rows,
                        lambda tickers: pytest.fail("pas de recalcul sous deux valeurs"))
    assert result.card is None and result.changes[-1] == "panier de moins de deux valeurs, donc retiré"
    assert describe_canvas([card])[0]["rows"] == ["ASML.AS", "SAP.DE"]
