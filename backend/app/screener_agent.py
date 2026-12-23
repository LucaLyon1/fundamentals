"""Agent du Screener (spec screener-agent) : une phrase traduite par l'IA en critères du catalogue (actions) ou en
filtre des grands indices. L'IA ne voit que la phrase et le catalogue ; chaque critère est vérifié ici avant d'être
appliqué, et un critère invalide est rendu comme non couvert."""
import json
from typing import Literal, get_args

from pydantic import BaseModel, Field, ValidationError

from app.ai_clients import LLMProvider
from app.markets import MARKETS
from app.models import (
    ApiModel, ListCriterion, MetricId, RangeCriterion, RecommendationLabel, ScreenerQuery, ScreenerStock,
)
from app.screener import screen, sort_rows

# Libellés et unités du constructeur (frontend/src/screenerCatalog.ts), pour le prompt et les parties non couvertes.
CATALOG: dict[str, tuple[str, str]] = {
    "marketCapEur": ("Capitalisation", "milliards d'euros"), "dayChangePct": ("Variation du jour", "%"),
    "perf1m": ("Performance 1 mois", "%"), "perf3m": ("Performance 3 mois", "%"),
    "fromHigh52w": ("Écart au plus haut 52 semaines", "%, négatif ou nul"),
    "fromLow52w": ("Écart au plus bas 52 semaines", "%, positif ou nul"),
    "fromMa200": ("Écart à la moyenne mobile 200 jours", "%"), "pe": ("PER", "ratio"),
    "forwardPe": ("PER prévisionnel", "ratio"), "peg": ("PEG", "ratio"), "priceToBook": ("Cours / valeur comptable", "ratio"),
    "dividendYield": ("Rendement du dividende", "%"),
    "recommendationScore": ("Score de consensus", "1 (achat fort) à 5 (vente forte)"),
    "upsidePct": ("Potentiel jusqu'à l'objectif des analystes", "%"), "analystCount": ("Nombre d'analystes", "nombre"),
    "vol10": ("Volatilité 10 jours", "% annualisé"), "vol30": ("Volatilité 30 jours", "% annualisé"),
    "vol50": ("Volatilité 50 jours", "% annualisé"), "vol252": ("Volatilité 1 an", "% annualisé"),
    "beta": ("Bêta", "ratio"), "debtToEquity": ("Dette / fonds propres", "ratio"),
    "revenueGrowth": ("Croissance du chiffre d'affaires", "%"), "earningsGrowth": ("Croissance des bénéfices", "%"),
    "grossMargin": ("Marge brute", "%"), "operatingMargin": ("Marge opérationnelle", "%"),
    "profitMargin": ("Marge nette", "%"), "returnOnEquity": ("ROE", "%"),
}
LIST_LABELS = {"market": "marché", "index": "indice", "sector": "secteur", "consensus": "consensus"}
SECTORS = ("Basic Materials", "Communication Services", "Consumer Cyclical", "Consumer Defensive", "Energy",
           "Financial Services", "Healthcare", "Industrials", "Real Estate", "Technology", "Utilities")
# Indicateurs calculables sur l'historique d'un indice (et la région, critère « market »).
INDEX_METRICS = ("vol252", "perf1m", "perf3m", "fromHigh52w", "fromLow52w", "fromMa200", "dividendYield")
MAX_TEXT = 500


class AgentCriterion(BaseModel):
    field: str = Field(description="identifiant d'un indicateur, ou market / index / sector / consensus")
    min: float | None = None
    max: float | None = None
    values: list[str] = Field(default_factory=list, description="valeurs d'un critère de liste")


class ScreenerAgentOutput(BaseModel):
    universe: Literal["stocks", "indices"]
    match: Literal["all", "any"] = "all"
    criteria: list[AgentCriterion] = Field(default_factory=list)
    sort: str | None = None
    order: Literal["asc", "desc"] = "desc"
    understood: str = Field(description="la demande reformulée en une phrase, en français")
    unsupported: list[str] = Field(default_factory=list, description="parties de la demande sans indicateur")


class ScreenerAgentIn(ApiModel):
    text: str = Field(min_length=1, max_length=MAX_TEXT)


class ScreenerAgentOut(ApiModel):
    available: bool
    reason: str | None = None  # agent indisponible : la raison
    universe: Literal["stocks", "indices"] | None = None
    understood: str | None = None
    unsupported: list[str] = []
    query: ScreenerQuery | None = None  # actions : à appliquer au constructeur
    indices: list[ScreenerStock] | None = None  # indices retenus, triés
    index_total: int = 0
    index_missing: list[str] = []  # indices écartés faute d'historique


def system_prompt() -> str:
    metrics = "\n".join(f"- {k} : {label} ({unit})" for k, (label, unit) in CATALOG.items())
    markets = ", ".join(f"{m.id} ({m.label})" for m in MARKETS)
    indices = ", ".join(f"{i.id} ({i.label})" for m in MARKETS for i in m.indices)
    return (
        "Tu traduis une demande de screen d'un structureur de produits structurés en critères d'un screener. "
        "Ne rends que des critères du catalogue ; ce qui n'y figure pas va dans `unsupported`, sans critère inventé.\n"
        "universe : « indices » si la demande porte sur des indices boursiers, sinon « stocks » (actions).\n"
        f"Indicateurs numériques (field = identifiant ; bornes min et/ou max dans l'unité donnée, 3 % s'écrit 3) :\n"
        f"{metrics}\n"
        f"Critères de liste (field, values) : market parmi {markets} ; index parmi {indices} ; sector parmi "
        f"{', '.join(SECTORS)} (en anglais) ; consensus parmi {', '.join(get_args(RecommendationLabel))}.\n"
        f"Pour des indices, seuls comptent {', '.join(INDEX_METRICS)} et market (la région).\n"
        "sort : un identifiant d'indicateur ou « name » ; order : asc ou desc. « Les moins volatiles d'abord » : "
        "sort vol252, order asc. Sans tri demandé, laisse sort vide. match : all (toutes les règles), any (au moins une).\n"
        "understood : la demande reformulée en une phrase courte, en français, avec les bornes retenues."
    )


def _label(field: str) -> str:
    return CATALOG[field][0] if field in CATALOG else LIST_LABELS.get(field, field)


def _describe(c: AgentCriterion) -> str:
    if c.values:
        return f"{_label(c.field)} : {', '.join(c.values)}"
    bounds = [f"≥ {c.min:g}" if c.min is not None else "", f"≤ {c.max:g}" if c.max is not None else ""]
    return f"{_label(c.field)} {' '.join(b for b in bounds if b)}".strip()


def to_query(out: ScreenerAgentOutput) -> tuple[ScreenerQuery, list[str]]:
    """Critères vérifiés contre le catalogue ; un critère invalide, ou sans objet pour des indices, est non couvert."""
    indices = out.universe == "indices"
    unsupported = list(out.unsupported)
    criteria: list[RangeCriterion | ListCriterion] = []
    for c in out.criteria:
        if indices and c.field not in (*INDEX_METRICS, "market"):
            unsupported.append(_label(c.field))
            continue
        try:
            if c.field in LIST_LABELS:
                values = c.values
                if c.field == "sector":
                    known = {s.lower(): s for s in SECTORS}
                    if any(v.lower() not in known for v in values):
                        raise ValueError("secteur inconnu")
                    values = [known[v.lower()] for v in values]
                criteria.append(ListCriterion(kind="list", field=c.field, values=values))
            elif c.field in get_args(MetricId):
                scale = 1e9 if c.field == "marketCapEur" else 1.0  # milliards d'euros → euros
                criteria.append(RangeCriterion(kind="range", metric=c.field,
                                               min=None if c.min is None else c.min * scale,
                                               max=None if c.max is None else c.max * scale))
            else:
                raise ValueError("indicateur inconnu")
        except (ValueError, ValidationError):
            unsupported.append(_describe(c))
    allowed = ("name", *INDEX_METRICS) if indices else ("name", *CATALOG)
    default = ("vol252", "asc") if indices else ("marketCapEur", "desc")
    sort, order = (out.sort, out.order) if out.sort in allowed else default
    return ScreenerQuery(match=out.match, criteria=criteria, sort=sort, order=order), unsupported


async def translate(llm: LLMProvider, text: str) -> ScreenerAgentOutput | str:
    """Sortie de l'IA, ou la raison de son indisponibilité."""
    if not llm.configured:
        return "clé API Anthropic absente"
    try:
        return await llm.structured("fast", system_prompt(), json.dumps({"demande": text}, ensure_ascii=False),
                                    ScreenerAgentOutput)
    except Exception as e:  # l'agent est accessoire : le constructeur reste utilisable
        return f"la traduction a échoué ({type(e).__name__})"


def screen_indices(rows: list[ScreenerStock], query: ScreenerQuery) -> list[ScreenerStock]:
    matched, _ = screen(rows, query.match, query.criteria)
    return sort_rows(matched, query.sort, query.order)
