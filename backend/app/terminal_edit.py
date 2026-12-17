"""Modification des cartes du canvas (spec ai-terminal) : opérations déterministes sur une carte existante.

Le modèle léger traduit la demande en `CanvasEdit` ; ce module l'applique sans jamais produire de chiffre : retirer
ou garder des lignes, ajouter des valeurs (lues par les outils), afficher ou masquer des colonnes du catalogue,
trier, supprimer la carte. La carte garde son identifiant : le frontend la remplace sur place.
"""
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel

from app.basket import MAX_BASKET, MIN_BASKET
from app.models import ScreenerStock
from app.product_analytics import SolveParameter
from app.structurer import TerminalProductParams
from app.terminal_ui import (
    MAX_TABLE_ROWS, METRIC_FIELDS, PRODUCT_CARD_TYPES, DetailKind, DropScreenRowOut, FundamentalsRow, StockMetrics, TerminalCard, dump_card,
    validate_card,
)


class ProductSolve(BaseModel):
    """Demande de résolution (spec product-analytics) : le paramètre à faire varier pour atteindre un coupon annuel
    cible (une participation cible pour la note protégée). Sans paramètre : la barrière de protection (le plancher)."""
    parameter: SolveParameter | None = None
    target_pct: float


class CardEdit(BaseModel):
    """Modification d'une carte, lue dans la demande par le modèle léger (sans les termes d'un produit, lus à part)."""
    card_id: str
    remove_card: bool = False
    remove_rows: list[str] = []  # clés de ligne (tickers, identifiants) à retirer
    keep_rows: list[str] = []  # si non vide : seules ces lignes restent
    add_rows: list[str] = []  # tickers à ajouter (tableaux de valeurs)
    add_columns: list[str] = []  # identifiants du catalogue de colonnes
    remove_columns: list[str] = []
    sort_by: str | None = None  # identifiant de colonne
    sort_descending: bool = True


class CanvasEdit(CardEdit):
    """Modification d'une carte, avec, pour un produit structuré affiché, ses termes changés, une résolution ou des
    cartes de détail à afficher."""
    product: TerminalProductParams | None = None  # paramètres changés d'un produit structuré affiché
    product_solve: ProductSolve | None = None  # résolution sur un produit affiché
    show_details: list[DetailKind] = []  # cartes de détail à ajouter pour un produit affiché


# Lignes d'une carte : attribut de la liste, puis clé d'une ligne.
ROWS: dict[str, tuple[str, str]] = {
    "FundamentalsTableCard": ("rows", "ticker"),
    "DropScreenCard": ("rows", "ticker"),
    "BasketCard": ("rows", "ticker"),
    "RiskProfileCard": ("rows", "ticker"),
    "PriceChartCard": ("series", "ticker"),
    "KpiStripCard": ("items", "label"),
    "MacroContextCard": ("items", "id"),
    "NewsImpactCard": ("items", "id"),
    "FinancialStatementsCard": ("lines", "line"),
}
STOCK_TABLES = ("FundamentalsTableCard", "DropScreenCard")

COLUMN_LABELS: dict[str, str] = {
    "marketCapEur": "Capitalisation (€)", "dayChangePct": "Variation du jour", "perf1m": "Performance 1 mois",
    "perf3m": "Performance 3 mois", "fromHigh52w": "Écart au plus haut 52 s",
    "fromLow52w": "Écart au plus bas 52 s", "fromMa200": "Écart à la moyenne mobile 200 j", "pe": "PER",
    "forwardPe": "PER prévisionnel", "peg": "PEG", "priceToBook": "Cours / valeur comptable",
    "dividendYield": "Rendement du dividende", "recommendationScore": "Score de consensus", "upsidePct": "Potentiel",
    "analystCount": "Nombre d'analystes", "vol10": "Volatilité 10 jours", "vol30": "Volatilité 30 jours",
    "vol50": "Volatilité 50 jours", "beta": "Bêta", "debtToEquity": "Dette / fonds propres",
    "revenueGrowth": "Croissance du chiffre d'affaires", "earningsGrowth": "Croissance des bénéfices",
    "grossMargin": "Marge brute", "operatingMargin": "Marge opérationnelle", "profitMargin": "Marge nette",
    "returnOnEquity": "ROE", "sector": "Secteur", "consensus": "Consensus",
    "perf": "Performance sur la période du screening", "sectorMedian": "Médiane du secteur",
}
SCREEN_ONLY_COLUMNS = ("perf", "sectorMedian")


def allowed_columns(card_type: str) -> list[str]:
    return [c for c in COLUMN_LABELS if card_type == "DropScreenCard" or c not in SCREEN_ONLY_COLUMNS]


@dataclass
class EditResult:
    card_id: str
    title: str
    card: TerminalCard | None  # None : carte supprimée
    changes: list[str] = field(default_factory=list)  # ce qui a été fait, en clair
    notes: list[str] = field(default_factory=list)  # ce qui n'a pas pu l'être


def describe_canvas(cards: list[TerminalCard]) -> list[dict[str, Any]]:
    """Ce que le modèle léger doit voir du canvas pour traduire une demande de modification."""
    out = []
    for c in cards:
        entry: dict[str, Any] = {"id": c.id, "type": c.type, "title": c.title}
        if c.type in ROWS:
            attr, key = ROWS[c.type]
            entry["rows"] = [getattr(r, key) for r in getattr(c, attr)]
        if c.type in STOCK_TABLES:
            entry["columns"] = list(c.columns)
        if c.type in PRODUCT_CARD_TYPES:  # paramètres du produit, pour un ajustement (spec product-structurer)
            entry["product"] = c.params.model_dump(mode="json", by_alias=True, exclude={"defaults"},
                                                   exclude_none=True)
        out.append(entry)
    return out


def _quote(items: list[str]) -> str:
    return ", ".join(items)


def _metric_row(row: ScreenerStock) -> dict[str, Any]:
    return row.model_dump(include=set(StockMetrics.model_fields))


def _sort_value(row: Any, column: str) -> Any:
    if column == "perf":
        return row.perf
    if column == "sectorMedian":
        return row.sector_median
    if column in ("sector", "consensus"):
        return None
    return getattr(row, METRIC_FIELDS[column])


def basket_tickers(current: list[str], edit: CanvasEdit, known: set[str]) -> tuple[list[str], list[str], list[str]]:
    """Nouvelle liste d'un panier, ses changements et ses refus. Une valeur ajoutée prend la place d'une valeur
    retirée (« remplace X par Y »), dans l'ordre ; les autres s'ajoutent en fin, 10 au plus."""
    changes, notes = [], []
    by_upper = {t.upper(): t for t in current}
    removed: list[str] = []
    if edit.keep_rows:
        kept = {by_upper[k.upper()] for k in edit.keep_rows if k.upper() in by_upper}
        removed += [t for t in current if t not in kept] if kept else []
    removed += [by_upper[k.upper()] for k in edit.remove_rows if k.upper() in by_upper and by_upper[k.upper()] not in removed]
    missing = [k for k in edit.remove_rows + edit.keep_rows if k.upper() not in by_upper]
    if missing:
        notes.append(f"{_quote(missing)} absent du panier")
    slots = [None if t in removed else t for t in current]
    added, unknown = [], []
    for name in edit.add_rows:
        ticker = next((k for k in known if k.upper() == name.upper()), None)
        if ticker is None:
            unknown.append(name)
            continue
        if ticker in slots or ticker in added:
            continue
        if None in slots:
            slots[slots.index(None)] = ticker
        elif len(slots) < MAX_BASKET:
            slots.append(ticker)
        else:
            notes.append(f"{MAX_BASKET} valeurs au plus : {ticker} non ajoutée")
            continue
        added.append(ticker)
    tickers = [t for t in slots if t is not None]
    if removed:
        changes.append(f"{_quote(removed)} retiré{'s' if len(removed) > 1 else ''}")
    if added:
        changes.append(f"{_quote(added)} ajouté{'s' if len(added) > 1 else ''}")
    if unknown:
        notes.append(f"{_quote(unknown)} introuvable dans l'univers suivi")
    if edit.add_columns or edit.remove_columns or edit.sort_by:
        notes.append("les colonnes du panier ne se modifient pas")
    return tickers, changes, notes


def apply_edit(card: TerminalCard, edit: CanvasEdit, stock_rows,
               rebuild_basket: Callable[[list[str]], TerminalCard] | None = None) -> EditResult:
    """Applique une modification. `stock_rows(tickers)` lit les lignes fusionnées des valeurs (outil déterministe) ;
    `rebuild_basket(tickers)` recalcule un panier (identifiant conservé) depuis le cache."""
    result = EditResult(card.id, card.title, card)
    if edit.remove_card:
        result.card = None
        result.changes.append("carte retirée")
        return result
    if card.type == "BasketCard":
        current = [r.ticker for r in card.rows]
        known = set(stock_rows(current + edit.add_rows)) if edit.add_rows else set(current)
        tickers, result.changes, result.notes = basket_tickers(current, edit, known)
        if result.changes:
            if len(tickers) < MIN_BASKET:
                result.card = None
                result.changes.append("panier de moins de deux valeurs, donc retiré")
            else:
                result.card = rebuild_basket(tickers)
        return result
    data = dump_card(card)
    stock_table = card.type in STOCK_TABLES
    attr, key = ROWS.get(card.type, (None, None))

    def rows_of() -> list[dict]:
        return data[attr] if attr else []

    def find(keys: list[str]) -> tuple[set[str], list[str]]:
        present = {str(r[key]).upper(): r[key] for r in rows_of()}
        found = {present[k.upper()] for k in keys if k.upper() in present}
        missing = [k for k in keys if k.upper() not in present]
        return found, missing

    wants_rows = edit.remove_rows or edit.keep_rows or edit.add_rows
    if wants_rows and attr is None:
        result.notes.append(f"« {card.title} » n'a pas de lignes à modifier")
    if attr and edit.keep_rows:
        found, missing = find(edit.keep_rows)
        if missing:
            result.notes.append(f"{_quote(missing)} absent de « {card.title} »")
        if found:
            dropped = [r[key] for r in rows_of() if r[key] not in found]
            data[attr] = [r for r in rows_of() if r[key] in found]
            if dropped:
                result.changes.append(f"{_quote(dropped)} retiré{'s' if len(dropped) > 1 else ''}")
    if attr and edit.remove_rows:
        found, missing = find(edit.remove_rows)
        if missing:
            result.notes.append(f"{_quote(missing)} absent de « {card.title} »")
        if found:
            data[attr] = [r for r in rows_of() if r[key] not in found]
            result.changes.append(f"{_quote(sorted(found))} retiré{'s' if len(found) > 1 else ''}")

    # Ajout de valeurs et rafraîchissement des indicateurs : tableaux de valeurs seulement.
    if edit.add_rows and attr and not stock_table:
        result.notes.append(f"on ne peut pas ajouter de valeur à « {card.title} »")
    if stock_table and (edit.add_rows or edit.add_columns or edit.sort_by):
        current = [r["ticker"] for r in rows_of()]
        wanted = [t for t in edit.add_rows if t.upper() not in {c.upper() for c in current}]
        fresh = stock_rows(current + wanted)
        for r in rows_of():
            if r["ticker"] in fresh:  # indicateurs relus : une colonne ajoutée a toujours ses chiffres
                r.update(dump_metrics(fresh[r["ticker"]]))
        by_upper = {t.upper(): t for t in fresh}
        added, unknown = [], []
        for t in wanted:
            ticker = by_upper.get(t.upper())
            if ticker is None or ticker in current or ticker in added:
                unknown += [t] if ticker is None else []
                continue
            if len(rows_of()) >= MAX_TABLE_ROWS:
                result.notes.append(f"{MAX_TABLE_ROWS} lignes au plus : {t} non ajouté")
                continue
            row = fresh[ticker]
            base = {"ticker": ticker, "name": row.name, "sector": row.sector,
                    "recommendationLabel": row.recommendation_label, **dump_metrics(row)}
            if card.type == "DropScreenCard":
                base |= {"perf": row.perf1m if data["period"] == "1m" else row.perf3m, "inBasket": False}
            else:
                base["currency"] = row.currency
            rows_of().append(base)
            added.append(ticker)
        if added:
            result.changes.append(f"{_quote(added)} ajouté{'s' if len(added) > 1 else ''}")
        if unknown:
            result.notes.append(f"{_quote(unknown)} introuvable dans l'univers suivi")

    # Colonnes et tri : tableaux de valeurs seulement.
    if (edit.add_columns or edit.remove_columns or edit.sort_by) and not stock_table:
        result.notes.append(f"les colonnes de « {card.title} » ne se modifient pas")
    if stock_table:
        allowed = allowed_columns(card.type)
        columns: list[str] = data["columns"]
        for c in edit.add_columns:
            if c not in allowed:
                result.notes.append(f"colonne « {c} » inconnue")
            elif c not in columns:
                columns.append(c)
                result.changes.append(f"colonne « {COLUMN_LABELS[c]} » ajoutée")
        for c in edit.remove_columns:
            if c in columns and len(columns) > 1:
                columns.remove(c)
                result.changes.append(f"colonne « {COLUMN_LABELS.get(c, c)} » retirée")
        if edit.sort_by:
            if edit.sort_by not in allowed or edit.sort_by in ("sector", "consensus"):
                result.notes.append(f"tri par « {edit.sort_by} » impossible")
            else:
                model = DropScreenRowOut if card.type == "DropScreenCard" else FundamentalsRow
                rows = [model.model_validate(r) for r in rows_of()]
                known = [r for r in rows if _sort_value(r, edit.sort_by) is not None]
                known.sort(key=lambda r: _sort_value(r, edit.sort_by), reverse=edit.sort_descending)
                rest = [r for r in rows if _sort_value(r, edit.sort_by) is None]  # valeurs absentes en fin
                order = [r.ticker for r in known + rest]
                data[attr] = sorted(rows_of(), key=lambda r: order.index(r["ticker"]))
                result.changes.append(f"tri par « {COLUMN_LABELS[edit.sort_by]} », "
                                      f"{'décroissant' if edit.sort_descending else 'croissant'}")

    if attr and not data[attr]:
        result.card = None
        result.changes.append("carte vidée, donc retirée")
        return result
    if result.changes:
        result.card = validate_card(data)
    return result


def dump_metrics(row: ScreenerStock) -> dict[str, Any]:
    """Indicateurs d'une ligne fusionnée, au format JSON d'une carte (camelCase)."""
    return StockMetrics.model_validate(_metric_row(row)).model_dump(mode="json", by_alias=True)


def edit_reply(results: list[EditResult]) -> str:
    """Réponse du tour de modification : ce qui a été fait, et ce qui n'a pas pu l'être."""
    parts = []
    for r in results:
        if r.changes:
            parts.append(f"« {r.title} » : {', '.join(r.changes)}.")
        if r.notes:
            parts.append(f"Non appliqué : {'; '.join(r.notes)}.")
    return " ".join(parts) or "Aucune modification à appliquer."

