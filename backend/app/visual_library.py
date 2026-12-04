"""Bibliothèque de modèles de visuels des spécialistes (spec agent-visuals).

Les modèles intégrés vivent dans ce module, avec des identifiants stables, et ne sont jamais écrits en base. Les modèles
créés à la volée sont enregistrés en `draft` (table `visual_templates`) ; seuls ceux que l'utilisateur garde (`kept`)
sont proposés au choix. Les brouillons de plus de 30 jours sont purgés au démarrage.
"""
import uuid
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Literal

from app.cache import Cache
from app.models import ApiModel
from app.refresh import utcnow
from app.visual_grammar import VisualSpec, parse_spec

TemplateStatus = Literal["builtin", "kept", "draft"]
Specialist = Literal["market_strategist", "financial_analyst", "technical_analyst"]
SPECIALISTS: tuple[str, ...] = ("market_strategist", "financial_analyst", "technical_analyst")
DRAFT_TTL = timedelta(days=30)


class VisualTemplate(ApiModel):
    id: str
    agent: Specialist
    status: TemplateStatus
    title: str
    purpose: str  # phrase d'usage, lue par System One pour choisir le modèle
    spec: VisualSpec
    created_at: datetime | None = None


def _builtin(id_: str, agent: str, purpose: str, spec: dict) -> VisualTemplate:
    s = parse_spec(spec)
    return VisualTemplate(id=id_, agent=agent, status="builtin", title=s.title, purpose=purpose, spec=s)


BASKET_CORRELATION = "fa-basket-correlation"  # premier visuel du Financial Analyst pour un panier construit
QUADRANT_SECTORS = ["Rebond", "Leaders", "Retardataires", "Essoufflement"]  # haut-gauche → bas-droite

BUILTIN_TEMPLATES: tuple[VisualTemplate, ...] = (
    _builtin("fa-dcf-bridge", "financial_analyst",
             "DCF valuation bridge: discounted free cash flows and terminal value to enterprise value, then equity "
             "value and value per share. For intrinsic value or DCF questions.",
             {"kind": "waterfall", "title": "Pont de valorisation DCF", "dataset": "dcf", "view": "bridge"}),
    _builtin("fa-dcf-sensitivity", "financial_analyst",
             "Sensitivity of the DCF value per share to WACC and terminal growth. For intrinsic value, DCF or "
             "valuation-risk questions.",
             {"kind": "heatmap", "title": "Sensibilité du DCF", "dataset": "dcf", "view": "sensitivity",
              "sense": "higher_is_better"}),
    _builtin("fa-fcf-projections", "financial_analyst",
             "Five-year projected free cash flow and its present value in the DCF. For cash generation or DCF "
             "questions.",
             {"kind": "bar", "title": "Projections de free cash flow", "dataset": "dcf", "view": "projections",
              "series": [{"field": "freeCashFlow"}, {"field": "presentValue"}]}),
    _builtin("fa-margins", "financial_analyst",
             "Gross, operating and net margins of the stocks discussed or of the basket. For profitability, quality, "
             "stock selection or comparison questions.",
             {"kind": "bar", "title": "Marges", "dataset": "stocks",
              "series": [{"field": "grossMargin"}, {"field": "operatingMargin"}, {"field": "profitMargin"}]}),
    _builtin("fa-valuation-multiples", "financial_analyst",
             "Trailing and forward P/E of the stocks discussed or of the basket. For valuation, cheap or expensive, "
             "stock selection or comparison questions.",
             {"kind": "bar", "title": "Multiples de valorisation", "dataset": "stocks",
              "series": [{"field": "pe"}, {"field": "forwardPe"}]}),
    _builtin("fa-revenue-fcf", "financial_analyst",
             "Revenue and free cash flow over the last fiscal years of one stock. For growth, cash generation or "
             "financial statements questions.",
             {"kind": "bar", "title": "Chiffre d'affaires et free cash flow", "dataset": "financials",
              "series": [{"field": "Total Revenue"}, {"field": "Free Cash Flow"}]}),
    _builtin(BASKET_CORRELATION, "financial_analyst",
             "Pairwise return correlations of a custom basket of underlyings: dispersion and worst-of risk. For "
             "basket or structured product questions.",
             {"kind": "heatmap", "title": "Corrélations du panier", "dataset": "correlation"}),
    _builtin("fa-basket-volatility", "financial_analyst",
             "30-day, 90-day and 1-year realized volatility of each stock of a custom basket. For basket volatility "
             "level, autocall or structured product pricing questions.",
             {"kind": "bar", "title": "Volatilités du panier", "dataset": "basket",
              "series": [{"field": "vol30"}, {"field": "vol90"}, {"field": "vol252"}]}),
    _builtin("ms-growth-value", "market_strategist",
             "Scatter of revenue growth against forward P/E for the stocks discussed, split into four quadrants. "
             "For comparing three or more stocks or a basket on growth versus valuation.",
             {"kind": "scatter", "title": "Croissance et valorisation", "dataset": "stocks",
              "x": {"field": "revenueGrowth"}, "y": {"field": "forwardPe"},
              "quadrants": {"x": "median", "y": "median",
                            "labels": ["Cher et lent", "Cher et rapide", "Bon marché et lent",
                                       "Bon marché et rapide"]}}),
    _builtin("ms-sector-rotation", "market_strategist",
             "Sector rotation: median 3-month against 1-month performance of each sector, in four quadrants "
             "(leaders, laggards, rebound, fading). For sector, rotation or allocation questions.",
             {"kind": "scatter", "title": "Rotation sectorielle", "dataset": "breadth", "view": "sectors",
              "x": {"field": "perf3m"}, "y": {"field": "perf1m"},
              "quadrants": {"x": 0, "y": 0, "labels": QUADRANT_SECTORS}}),
    _builtin("ms-market-performance", "market_strategist",
             "Median 1-month and 3-month performance by market (US, Europe, Asia). For regional comparison or "
             "market backdrop questions.",
             {"kind": "bar", "title": "Performance des marchés", "dataset": "breadth", "view": "markets",
              "series": [{"field": "perf1m"}, {"field": "perf3m"}], "sense": "higher_is_better"}),
    _builtin("ta-price-levels", "technical_analyst",
             "Price chart with 50 and 200-day moving averages and support and resistance levels. For trend, "
             "levels, entry or invalidation questions on one stock.",
             {"kind": "line", "title": "Cours, moyennes et niveaux", "dataset": "history",
              "series": [{"field": "close"}, {"field": "sma50"}, {"field": "sma200"}],
              "references": [{"level": "supports", "label": "Support"},
                             {"level": "resistances", "label": "Résistance"}]}),
    _builtin("ta-rsi", "technical_analyst",
             "14-day RSI over time with overbought (70) and oversold (30) zones. For momentum, overbought or "
             "oversold questions.",
             {"kind": "line", "title": "RSI 14", "dataset": "rsi", "series": [{"field": "rsi14"}],
              "references": [{"value": 70, "to": 100, "label": "Suracheté"},
                             {"value": 0, "to": 30, "label": "Survendu"}]}),
    _builtin("ta-ma-gaps", "technical_analyst",
             "Distance of each stock's price to its 20, 50 and 200-day moving averages. For comparing trend "
             "extension across several stocks.",
             {"kind": "bar", "title": "Écarts aux moyennes", "dataset": "technicals",
              "series": [{"field": "vsSma20"}, {"field": "vsSma50"}, {"field": "vsSma200"}],
              "sense": "higher_is_better"}),
    _builtin("ta-basket-drawdowns", "technical_analyst",
             "Distance to the all-time high and maximum drawdowns over 1 and 5 years of each stock of a custom "
             "basket. For basket entry level, barrier or downside risk questions.",
             {"kind": "bar", "title": "Plus haut historique et drawdowns", "dataset": "basket",
              "series": [{"field": "fromAllTimeHigh"}, {"field": "maxDrawdown1y"}, {"field": "maxDrawdown5y"}],
              "sense": "higher_is_better"}),
)
BUILTIN_BY_ID = {t.id: t for t in BUILTIN_TEMPLATES}


class BuiltinTemplateError(Exception):
    """Un modèle intégré ne se retire pas."""


class VisualLibrary:
    def __init__(self, cache: Cache, clock: Callable[[], datetime] = utcnow):
        self.cache, self.clock = cache, clock
        old = [i for i, _, status, _, created in cache.read_visual_templates()
               if status == "draft" and self.clock() - created > DRAFT_TTL]
        if old:
            cache.delete_visual_templates(old)

    def _stored(self) -> list[VisualTemplate]:
        return [VisualTemplate(id=i, agent=agent, status=status, title=p["title"], purpose=p["purpose"],
                               spec=parse_spec(p["spec"]), created_at=created)
                for i, agent, status, p, created in self.cache.read_visual_templates()]

    def templates(self, agent: str) -> list[VisualTemplate]:
        """Modèles proposés au choix : intégrés puis gardés. Jamais les brouillons."""
        return [t for t in BUILTIN_TEMPLATES if t.agent == agent] + \
            [t for t in self._stored() if t.agent == agent and t.status == "kept"]

    def get(self, template_id: str) -> VisualTemplate | None:
        return BUILTIN_BY_ID.get(template_id) or next((t for t in self._stored() if t.id == template_id), None)

    def add_draft(self, agent: str, title: str, purpose: str, spec: VisualSpec) -> VisualTemplate:
        template = VisualTemplate(id=f"draft-{uuid.uuid4().hex[:12]}", agent=agent, status="draft", title=title,
                                  purpose=purpose, spec=spec, created_at=self.clock())
        self.cache.write_visual_template(
            template.id, agent, "draft",
            {"title": title, "purpose": purpose, "spec": spec.model_dump(mode="json", by_alias=True, exclude_none=True)},
            template.created_at)
        return template

    def keep(self, template_id: str) -> VisualTemplate:
        """Passe un brouillon en `kept` (sans effet sur un intégré ou un modèle déjà gardé) ; KeyError si inconnu."""
        template = self.get(template_id)
        if template is None:
            raise KeyError(template_id)
        if template.status == "draft":
            self.cache.set_visual_template_status(template_id, "kept")
            template = template.model_copy(update={"status": "kept"})
        return template

    def remove(self, template_id: str) -> None:
        if template_id in BUILTIN_BY_ID:
            raise BuiltinTemplateError(template_id)
        if not self.cache.delete_visual_templates([template_id]):
            raise KeyError(template_id)
