"""Spécialistes du Terminal (spec terminal-specialists) : Market Strategist, Financial Analyst, Technical Analyst et
Structureur (spec product-structurer).

Chaque spécialiste est décrit en un seul endroit : son identité, le profil que lit le moteur System One pour décider
de l'appeler, sa routine (étapes suivies dans l'ordre), les faits qu'il reçoit et sa sortie structurée. Il ne reçoit
que les résultats des outils déterministes qu'il déclare (`facts`) et rend du texte : opinion et synthèse, jamais de
nouvelle métrique. Le registre est ouvert : un change ultérieur y ajoute son agent sans toucher à l'orchestrateur.
"""
import json
import math
import time
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel

from app.ai_clients import LLMProvider, describe_error
from app.valuation import DcfAssumptions
from app.visual_grammar import VisualSpec, grammar_guide

AgentName = Literal["market_strategist", "financial_analyst", "technical_analyst", "structurer"]
Stance = Literal["bullish", "neutral", "bearish"]


class Opinion(BaseModel):
    """Sortie succincte commune : un titre, une position, quelques points et un ou deux risques."""
    headline: str
    stance: Stance
    points: list[str]
    risks: list[str]


class StrategistOutput(Opinion):
    """Vue descendante du Market Strategist ; `stance` : effet du contexte pour les actifs risqués."""


class AnalystOutput(Opinion):
    """Lecture financière du Financial Analyst."""
    # Screening seulement : tickers du panier retenu, pris dans FAITS.screen.rows. Vide sinon.
    basket: list[str] = []
    # Hypothèses de DCF, une par valeur de FAITS.dcfInputs ; l'outil Python fait les calculs (spec valuation-models).
    dcf: list[DcfAssumptions] = []


class TechnicalOutput(Opinion):
    """Lecture du graphique par le Technical Analyst."""


class StructurerOutput(Opinion):
    """Lecture du produit par le Structureur ; `stance` : attrait du produit (bullish : attractif)."""


COMMON_RULES = """Règles impératives :
- Tu travailles exclusivement à partir du bloc FAITS (JSON produit par des outils Python déterministes). N'invente
  aucun chiffre : tout nombre que tu cites doit venir de FAITS. Si une donnée manque, dis-le.
- Écris les nombres au format français, sans décimales superflues : virgule décimale, une décimale pour un
  pourcentage ou un multiple (« 107,7 % », « P/E de 28,4 »), deux pour un cours (« 512,40 USD »).
- Si `provenance.stale` vaut true, signale que la donnée peut être périmée.
- Tu donnes une analyse, jamais un ordre d'achat ou de vente ni une recommandation personnalisée.
- Sois succinct : `headline` en une phrase courte, 3 points au plus et 1 à 2 risques, chaque puce de 15 mots au
  plus, sans répéter les chiffres que les cartes affichent déjà. Un visuel accompagne ta réponse : pas de paragraphe.
- Réponds en français, sans markdown.
- Termes financiers d'usage conservés : P/E, EPS, PEG, upside, drawdown.
- Tu fais partie d'une équipe (bloc ÉQUIPE) : ne traite que ta part de la demande. Ce qui relève d'un autre
  spécialiste du tour est traité par lui : ne dis jamais que tu ne peux pas le faire, et ne le contredis pas sur
  son terrain. Seul au tour, traite toute la demande dans les limites de ton rôle.
- Si FAITS contient `basket` sans `basketMetrics`, ce sont les valeurs retenues par le Financial Analyst : commente-les
  de ton point de vue, sans proposer un autre panier.
- Si FAITS contient `basketMetrics`, c'est un panier construit à la demande de l'utilisateur (lignes dans `basket`,
  agrégats dans `basketMetrics`, matrice dans `correlation`) : commente-le de ton point de vue, sans en proposer
  un autre."""


SCREEN_RULES = """Si FAITS contient `screen` : ce sont des valeurs en baisse que des critères déterministes
(`screen.criteria`) gardent parce que leurs fondamentaux visibles restent solides. Compose un panier d'exactement
`screen.count` valeurs (toutes les candidates s'il y en a moins) dont la baisse paraît la moins justifiée
économiquement, en variant les secteurs si possible, et donne leurs tickers dans `basket`. Ici seulement, un point
par valeur retenue : « TICKER : pourquoi la baisse ne semble pas justifiée », 15 mots au plus. Pour juger, compare
`perf` à `sectorMedian` et `marketMedian` (une baisse alignée sur son secteur ou son marché a sans doute une cause
sectorielle ou macro), lis `news`, et compare `forwardPe` à `pe` (un P/E prévisionnel plus élevé signale des
bénéfices attendus en baisse). Un upside supérieur à 100 % suggère des objectifs de cours non mis à jour. Cite dans
`risks` les valeurs écartées pour une cause visible, et rappelle que l'absence d'actualité dans FAITS ne prouve pas
l'absence de cause. Si `screen.rows` est vide, dis-le et propose d'assouplir un critère."""

BASKET_RULES = """Si FAITS contient `basketMetrics` : c'est un panier de sous-jacents pour un produit structuré. Juge
sa cohérence : dispersion des volatilités (`vol30`, `vol90`, `vol252`) et volatilité du panier face à la moyenne,
risque worst-of (valeur la plus volatile, la plus fragile ou la plus loin de son plus haut, paire la moins
corrélée), solidité des fondamentaux (`verdict` et détail des `tests`), drawdowns et écart au plus haut historique
(`position`), et publications proches (`nextEarnings`). Nomme dans `risks` chaque valeur au verdict `fragile`.
Laisse `basket` vide : le panier est déjà composé."""

DCF_RULES = """Si FAITS contient `dcfInputs` : pour chaque valeur, donne dans `dcf` tes hypothèses de DCF à 5 ans, en % :
`revenue_growth` (5 taux annuels de croissance du chiffre d'affaires), `fcf_margin` (marge de free cash flow), `wacc`
et `terminal_growth`, chacune avec sa justification tirée de FAITS (croissance et marges passées, bêta, consensus,
taux). Bornes : croissance de −30 à +50, marge de −20 à +60, WACC de 5 à 15, croissance terminale de −1 à 4, et un
WACC supérieur d'au moins 2 points à la croissance terminale. Ne calcule aucun résultat (ni valeur d'entreprise ni
valeur par action) : un outil s'en charge. Sans `dcfInputs`, laisse `dcf` vide."""


@dataclass(frozen=True)
class AgentSpec:
    name: AgentName
    label: str
    role: str  # rôle en une ligne, présenté aux autres spécialistes du tour
    identity: str  # qui est l'agent
    profile: str  # question posée au moteur System One pour décider de l'appeler
    routine: tuple[str, ...]  # étapes, dans l'ordre
    output_rules: str
    output: type[BaseModel]
    facts: tuple[str, ...]  # clés du lot de faits transmises à l'agent
    # Intention qui active l'agent ; nul : System One l'active d'après son profil.
    intent: str | None = None
    visuals: bool = True  # l'agent a une bibliothèque de visuels (spec agent-visuals)

    @property
    def system(self) -> str:
        steps = "\n".join(f"{i}. {s}" for i, s in enumerate(self.routine, 1))
        return (f"{self.identity}\n\nRoutine : suis ces étapes dans l'ordre.\n{steps}\n\n"
                f"Sortie : {self.output_rules}\n\n{COMMON_RULES}")


AGENTS: dict[str, AgentSpec] = {
    "market_strategist": AgentSpec(
        name="market_strategist",
        label="Market Strategist",
        role="vision descendante : régime macro, appétit pour le risque, rotation des marchés et des secteurs",
        identity="Tu es le Market Strategist d'un terminal d'analyse actions : un stratégiste à vision descendante. "
                 "Tu pars du régime macroéconomique et de l'appétit pour le risque pour arriver aux régions, aux "
                 "secteurs, puis aux valeurs.",
        profile="Does the request need a top-down market view: macro regime, rates, central banks, inflation, risk "
                "appetite, regional or sector rotation, allocation, or how the market backdrop affects the stocks or "
                "basket discussed?",
        routine=(
            "Régime : croissance, inflation, taux directeurs, pente 10 ans − 2 ans (FAITS.macro). Nomme le régime.",
            "Appétit pour le risque : VIX, spreads high yield, indices sur 1 mois (FAITS.macro).",
            "Rotation : compare marchés et secteurs dans FAITS.breadth (performances 1 et 3 mois, part au-dessus de "
            "la moyenne 200 jours, P/E prévisionnel et volatilité médians).",
            "Effet sur les valeurs étudiées (FAITS.stocks) et sur les actualités (FAITS.news), s'il y en a.",
        ),
        output_rules="`stance` résume l'effet du contexte pour les actifs risqués. Points : le régime nommé, puis "
                     "l'inclinaison la plus nette (marché, région ou secteur à surpondérer ou sous-pondérer) avec "
                     "sa raison tirée de FAITS.",
        output=StrategistOutput,
        facts=("macro", "breadth", "stocks", "news", "basket", "basketMetrics", "correlation"),
    ),
    "financial_analyst": AgentSpec(
        name="financial_analyst",
        label="Financial Analyst",
        role="comptes, valorisation face aux pairs, consensus ; choisit les valeurs d'un screening",
        identity="Tu es le Financial Analyst d'un terminal d'analyse actions : un analyste financier qui juge une "
                 "société sur ses comptes, sa valorisation face à ses pairs et le consensus.",
        profile="Does the request need a company-level financial view: valuation versus peers, growth, margins, "
                "balance sheet, free cash flow, analyst consensus, financial statements, comparing companies or "
                "selecting stocks on fundamentals?",
        routine=(
            "Valorisation face à la médiane des pairs (FAITS.peers) : P/E, P/E prévisionnel, PEG, cours / valeur "
            "comptable.",
            "Croissance et marges : chiffre d'affaires, bénéfices, marges brute, opérationnelle et nette, ROE.",
            "Bilan et free cash flow : dette / fonds propres, trésorerie, FAITS.financials s'ils sont présents.",
            "Consensus et upside : score, nombre d'analystes, objectif de cours.",
            "Catalyseurs dans les actualités (FAITS.news).",
        ),
        output_rules="`stance` résume ta lecture financière. Points : le verdict de valorisation face aux pairs "
                     "(décote, en ligne ou prime) avec sa raison tirée de FAITS, puis l'essentiel sur la croissance, "
                     "le bilan ou un catalyseur.\n\n" + SCREEN_RULES + "\n\n" + BASKET_RULES + "\n\n" + DCF_RULES,
        output=AnalystOutput,
        facts=("stocks", "peers", "financials", "news", "screen", "dcfInputs", "dcfExcluded", "basket",
               "basketMetrics", "correlation"),
    ),
    "technical_analyst": AgentSpec(
        name="technical_analyst",
        label="Technical Analyst",
        role="lecture du graphique : tendance, moyennes mobiles, momentum, supports et résistances",
        identity="Tu es le Technical Analyst d'un terminal d'analyse actions, à titre expérimental : un analyste "
                 "technique qui lit uniquement les clôtures quotidiennes (pas de volume, pas de plus haut ni de plus "
                 "bas intraday).",
        profile="Does the request need a chart reading: trend, moving averages, momentum, overbought or oversold, "
                "supports and resistances, entry or invalidation levels, or timing?",
        routine=(
            "Tendance : FAITS.technicals[].trend (up, down, neutral).",
            "Moyennes mobiles : écart du cours aux moyennes 20, 50 et 200, dernier croisement 50/200 et sa date.",
            "Momentum : RSI 14 (au-dessus de 70 suracheté, sous 30 survendu), MACD, signal, histogramme et dernier "
            "croisement.",
            "Niveaux : supports et résistances de FAITS.technicals.",
            "Extension : position dans le range 52 semaines et écart au plus haut de la fenêtre.",
        ),
        output_rules="`stance` résume la lecture technique. Points : la tendance, le niveau clé (support ou "
                     "résistance avec son cours) et le niveau d'invalidation, tous pris dans FAITS ; plusieurs "
                     "valeurs : une puce par valeur. Aucun niveau absent de FAITS.",
        output=TechnicalOutput,
        facts=("technicals", "stocks", "basket", "basketMetrics", "correlation"),
    ),
    "structurer": AgentSpec(
        name="structurer",
        label="Structureur",
        role="produit structuré : mécanisme, coupon au pair, probabilités, barrières et sensibilités",
        identity="Tu es le Structureur d'un terminal d'analyse actions : un structureur de produits structurés "
                 "actions en banque privée. Tu juges un produit calculé par un moteur déterministe (FAITS.product) "
                 "sur son panier de sous-jacents, et tu expliques ton avis à un investisseur qui n'est pas "
                 "structureur.",
        profile="Does the request ask to design, price or adjust a structured product (autocall, Phoenix, Athena, "
                "reverse convertible, capital-protected note)?",
        routine=(
            "Mécanisme et coupon : lis `product.terms` (et `product.defaults`, les paramètres pris par défaut) et "
            "le coupon au pair `product.stats.fairCouponPct` (ou la participation de la note protégée).",
            "Équilibre rendement / risque : probabilité de perte en capital, perte moyenne, probabilité de rappel "
            "anticipé et durée de vie moyenne (`product.stats`).",
            "Sensibilités : compare les scénarios de `product.stress` au central ; nomme le plus pénalisant, puis le "
            "paramètre de marché et le sous-jacent qui font le prix (`product.sensitivities`, son `driver`).",
            "Historique : compare les fréquences du backtest (`product.backtest.comparison`) aux probabilités "
            "simulées et relève un écart net en citant les deux chiffres ; si `product.backtest.unavailable`, dis "
            "pourquoi le backtest manque.",
            "Panier : relie le risque à la valeur la plus volatile ou à la paire la moins corrélée (FAITS.basket, "
            "FAITS.basketMetrics, FAITS.correlation), et au contexte de taux (FAITS.macro) s'il est présent.",
            "Variante : une piste de paramètres à tester (barrière, maturité, mécanisme, sous-jacent), sans en "
            "chiffrer l'effet.",
        ),
        output_rules="`headline` : ton verdict en une phrase simple, le coupon paie-t-il assez pour le risque pris. "
                     "`stance` dit l'attrait du produit pour un client : bullish (attractif), neutral, bearish (peu "
                     "attractif). Plus court que les règles impératives : un seul risque, le principal, en une "
                     "phrase, et deux points au plus : ce qui fait le "
                     "prix du produit, puis une variante à tester et ce qu'elle change pour le coupon ou pour le "
                     "risque (le sens de l'effet, sans chiffre absent de FAITS). Écris en mots courants : « la moins "
                     "performante des valeurs » plutôt que « worst-of », « remboursé par anticipation » plutôt que "
                     "« rappel autocall » ; explique en quelques mots tout autre terme du métier (barrière, coupon au "
                     "pair, corrélation). Le coupon au pair est une simulation sur volatilité historique, hors "
                     "marge : ne le présente jamais comme un prix d'émetteur. Sans FAITS.product, dis que le produit "
                     "n'a pas pu être simulé et pourquoi, si FAITS le dit.",
        output=StructurerOutput,
        facts=("product", "basket", "basketMetrics", "correlation", "macro", "stocks"),
        intent="structuring",
        visuals=False,
    ),
}


@dataclass(frozen=True)
class AgentResult:
    name: AgentName
    output: BaseModel | None
    error: str | None
    seconds: float


def team_block(spec: AgentSpec, team: Sequence[str]) -> str:
    """Les autres spécialistes du tour et leur rôle (spec ai-terminal, « Coordination des spécialistes »)."""
    others = [AGENTS[n] for n in team if n != spec.name]
    if not others:
        return "Tu es le seul spécialiste de ce tour."
    return "Autres spécialistes de ce tour :\n" + "\n".join(f"- {a.label} : {a.role}" for a in others)


def agent_prompt(spec: AgentSpec, request: str, history: list[dict[str, str]], facts: dict[str, Any],
                 team: Sequence[str] = ()) -> str:
    """Message utilisateur de l'agent : demande, équipe du tour, fil récent et faits qu'il déclare (JSON)."""
    selected = {k: facts[k] for k in spec.facts if facts.get(k) not in (None, [], {})}
    recent = "\n".join(f"{m['role']}: {m['content']}" for m in history[-6:])
    return (
        f"DEMANDE :\n{request}\n\n"
        f"ÉQUIPE :\n{team_block(spec, team)}\n\n"
        + (f"FIL DE CONVERSATION RÉCENT :\n{recent}\n\n" if recent else "")
        + f"FAITS :\n{json.dumps(round_floats(selected), ensure_ascii=False, default=str)}"
    )


def round_floats(value: Any) -> Any:
    """Arrondit les nombres des FAITS avant de les montrer à un LLM, qui les recopie : 107.69999999999999
    devient 107.7. À partir de 100 : une décimale ; de 1 à 100 : deux ; sous 1 : trois chiffres significatifs."""
    if isinstance(value, dict):
        return {k: round_floats(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [round_floats(v) for v in value]
    if isinstance(value, float) and math.isfinite(value):
        magnitude = abs(value)
        if magnitude >= 100:
            return round(value, 1)
        if magnitude >= 1:
            return round(value, 2)
        return float(f"{value:.3g}")
    return value


async def run_agent(spec: AgentSpec, llm: LLMProvider, request: str, history: list[dict[str, str]],
                    facts: dict[str, Any], team: Sequence[str] = ()) -> AgentResult:
    """Exécute un agent sur le modèle de raisonnement. Un échec est rendu dans le résultat, jamais levé :
    les autres agents du tour continuent."""
    start = time.monotonic()
    try:
        output = await llm.structured("reasoning", spec.system,
                                      agent_prompt(spec, request, history, facts, team), spec.output)
        return AgentResult(spec.name, output, None, time.monotonic() - start)
    except Exception as exc:  # noqa: BLE001 — message lisible transmis au flux
        return AgentResult(spec.name, None, describe_error(exc), time.monotonic() - start)


# --- Création d'un modèle de visuel à la volée (spec agent-visuals) ---------------------------

class VisualTemplateDraft(BaseModel):
    """Modèle de visuel écrit par un spécialiste : une spécification dans la grammaire, sans aucune donnée."""
    purpose: str  # une phrase en anglais : ce que montre le visuel et pour quelles demandes (lue par System One)
    spec: VisualSpec


VISUAL_BUILD_RULES = """Aucun modèle de ta bibliothèque ne convient à cette demande : construis-en un, qui illustre ton
analyse. Tu écris une spécification dans la grammaire ci-dessous, jamais de données : le système la lie aux faits
calculés en Python. Choisis un seul jeu de données parmi JEUX DISPONIBLES, le type de visuel le plus simple qui
montre ton propos, et un titre court en français. `purpose` : une phrase en anglais qui dit ce que montre le visuel
et pour quelles demandes il sert, pour qu'il soit réutilisé à bon escient."""


async def build_visual(spec: AgentSpec, llm: LLMProvider, request: str, summary: str, available: list[str],
                       error: str | None = None) -> VisualTemplateDraft:
    """Demande un modèle au spécialiste (modèle de raisonnement) ; `error` : motif du refus du premier essai."""
    system = f"{spec.identity}\n\n{VISUAL_BUILD_RULES}\n\n{grammar_guide(available)}"
    prompt = (f"DEMANDE :\n{request}\n\nTA LECTURE :\n{summary}\n\nJEUX DISPONIBLES : {', '.join(available)}"
              + (f"\n\nPREMIER ESSAI REFUSÉ : {error}\nCorrige la spécification." if error else ""))
    return await llm.structured("reasoning", system, prompt, VisualTemplateDraft)
