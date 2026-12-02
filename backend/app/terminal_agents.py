"""Agents spécialisés du Terminal (spec ai-terminal) : Analyst, Economist, Trader Mentor.

Chaque agent reçoit exclusivement les résultats des outils déterministes qu'il déclare (`facts`) et rend une
sortie structurée de texte : opinion et synthèse, jamais de nouvelle métrique. Le registre est ouvert : un
change ultérieur (`add-product-structurer`) y ajoute son agent sans toucher à l'orchestrateur.
"""
import json
import math
import time
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel

from app.ai_clients import LLMProvider, describe_error

AgentName = Literal["analyst", "economist", "trader_mentor"]
Stance = Literal["bullish", "neutral", "bearish"]


class ThesisOutput(BaseModel):
    """Synthèse de l'Analyst ou de l'Economist."""
    headline: str
    stance: Stance
    points: list[str]
    risks: list[str]
    # Screening seulement : tickers du panier retenu, pris dans FAITS.screen.rows. Vide sinon.
    basket: list[str] = []


class MentorOutput(BaseModel):
    """Critique du Trader Mentor."""
    headline: str
    strengths: list[str]
    biases: list[str]
    invalidation_criteria: list[str]
    risk_reward: str


COMMON_RULES = """Règles impératives :
- Tu travailles exclusivement à partir du bloc FAITS (JSON produit par des outils Python déterministes). N'invente
  aucun chiffre : tout nombre que tu cites doit venir de FAITS. Si une donnée manque, dis-le.
- Écris les nombres au format français, sans décimales superflues : virgule décimale, une décimale pour un
  pourcentage ou un multiple (« 107,7 % », « P/E de 28,4 »), deux pour un cours (« 512,40 USD »).
- Si `provenance.stale` vaut true, signale que la donnée peut être périmée.
- Tu donnes une analyse, jamais un ordre d'achat ou de vente ni une recommandation personnalisée.
- Réponds en français, avec des puces courtes (25 mots au plus chacune), sans markdown.
- Termes financiers d'usage conservés : P/E, EPS, PEG, upside, drawdown."""


SCREEN_RULES = """Si FAITS contient `screen` : ce sont des valeurs en baisse que des critères déterministes
(`screen.criteria`) gardent parce que leurs fondamentaux visibles restent solides. Compose un panier de 4 à 6 valeurs
dont la baisse paraît la moins justifiée économiquement, en variant les secteurs si possible, et donne leurs tickers
dans `basket`. Un point par valeur retenue : « TICKER : baisse, ce qui reste solide, pourquoi la baisse ne semble pas
justifiée ». Pour juger, compare `perf` à `sectorMedian` et `marketMedian` (une baisse alignée sur son secteur ou son
marché a sans doute une cause sectorielle ou macro), lis `news`, et compare `forwardPe` à `pe` (un P/E prévisionnel
plus élevé signale des bénéfices attendus en baisse). Un upside supérieur à 100 % suggère des objectifs de cours
non mis à jour. Cite dans `risks` les valeurs écartées pour une cause visible, et rappelle que l'absence
d'actualité dans FAITS ne prouve pas l'absence de cause. Si `screen.rows` est vide, dis-le et propose
d'assouplir un critère. `stance` résume la lecture du panier."""


@dataclass(frozen=True)
class AgentSpec:
    name: AgentName
    label: str
    routing: str  # question posée à Jev pour décider d'activer l'agent
    system: str
    output: type[BaseModel]
    facts: tuple[str, ...]  # clés du lot de faits transmises à l'agent


AGENTS: dict[str, AgentSpec] = {
    "analyst": AgentSpec(
        name="analyst",
        label="Analyst",
        routing="Does answering this request require fundamental analysis of one or more companies "
                "(valuation, growth, margins, balance sheet, peers, financial statements, analyst consensus)?",
        system="Tu es l'Analyst d'un terminal d'analyse fondamentale. Tu évalues valorisation, croissance, marges, "
               "bilan, consensus et positionnement face aux pairs des valeurs présentes dans FAITS. `stance` "
               "résume ta lecture fondamentale (bullish, neutral, bearish). 3 à 6 points, 1 à 4 risques.\n\n"
               + SCREEN_RULES + "\n\n" + COMMON_RULES,
        output=ThesisOutput,
        facts=("stocks", "peers", "financials", "news", "screen"),
    ),
    "economist": AgentSpec(
        name="economist",
        label="Economist",
        routing="Does answering this request require reading the macroeconomic context (interest rates, yield "
                "curve, inflation, central banks, growth, FX, commodities)?",
        system="Tu es l'Economist d'un terminal d'analyse. Tu lis le régime macroéconomique dans FAITS : taux, pente "
               "de la courbe, inflation, banques centrales, emploi, devises, matières premières, et son effet sur "
               "les valeurs éventuellement présentes. `stance` résume l'effet du contexte pour les actifs risqués. "
               "3 à 6 points, 1 à 4 risques.\n\n" + COMMON_RULES,
        output=ThesisOutput,
        facts=("macro", "stocks", "news"),
    ),
    "trader_mentor": AgentSpec(
        name="trader_mentor",
        label="Trader Mentor",
        routing="Does the user present a trading idea, a position or a thesis to challenge, or ask about risk, "
                "timing, volatility or what would prove them wrong?",
        system="Tu es le Trader Mentor d'un terminal d'analyse. Tu critiques l'idée ou la thèse de l'utilisateur : "
               "forces, biais comportementaux probables (confirmation, ancrage, FOMO…), critères d'invalidation "
               "concrets et observables, et rapport risque/rendement à partir de la volatilité et du drawdown "
               "présents dans FAITS. Sois exigeant et factuel.\n\n" + COMMON_RULES,
        output=MentorOutput,
        facts=("stocks", "risk", "macro", "screen"),
    ),
}


@dataclass(frozen=True)
class AgentResult:
    name: AgentName
    output: BaseModel | None
    error: str | None
    seconds: float


def agent_prompt(spec: AgentSpec, request: str, history: list[dict[str, str]], facts: dict[str, Any]) -> str:
    """Message utilisateur de l'agent : demande, fil récent et faits qu'il déclare (JSON)."""
    selected = {k: facts[k] for k in spec.facts if facts.get(k) not in (None, [], {})}
    recent = "\n".join(f"{m['role']}: {m['content']}" for m in history[-6:])
    return (
        f"DEMANDE :\n{request}\n\n"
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
                    facts: dict[str, Any]) -> AgentResult:
    """Exécute un agent sur le modèle de raisonnement. Un échec est rendu dans le résultat, jamais levé :
    les autres agents du tour continuent."""
    start = time.monotonic()
    try:
        output = await llm.structured("reasoning", spec.system, agent_prompt(spec, request, history, facts),
                                      spec.output)
        return AgentResult(spec.name, output, None, time.monotonic() - start)
    except Exception as exc:  # noqa: BLE001 — message lisible transmis au flux
        return AgentResult(spec.name, None, describe_error(exc), time.monotonic() - start)
