"""Spécialistes du Terminal (spec terminal-specialists)."""
import asyncio
import json

from app.ai_clients import LLMRefusalError, ReplayLLMClient
from app.terminal_agents import (
    AGENTS, AnalystOutput, StrategistOutput, StructurerOutput, TechnicalOutput, agent_prompt, run_agent,
)

FACTS = {
    "stocks": [{"row": {"ticker": "NVDA", "pe": 52.1}, "provenance": {"stale": False}}],
    "macro": {"markets": [{"id": "us10y", "last": 4.2}]},
    "breadth": {"markets": [{"key": "us", "perf1m": 1.2}]},
    "technicals": [{"ticker": "NVDA", "trend": "up", "supports": [120.5]}],
    "risk": [{"ticker": "NVDA"}],
    "financials": None,
    "news": [],
}
ANALYST = {"headline": "Croissance forte", "stance": "bullish", "points": ["Marges élevées"], "risks": ["Valorisation"]}


def test_registry_covers_the_four_specialists():
    assert set(AGENTS) == {"market_strategist", "financial_analyst", "technical_analyst", "structurer"}
    assert AGENTS["market_strategist"].output is StrategistOutput
    assert AGENTS["financial_analyst"].output is AnalystOutput
    assert AGENTS["technical_analyst"].output is TechnicalOutput
    assert AGENTS["structurer"].output is StructurerOutput
    assert all("FAITS" in spec.system and spec.profile.endswith("?") for spec in AGENTS.values())
    # Le Structureur suit l'intention `structuring`, sans visuel ; les autres, leur profil (spec terminal-specialists).
    assert [n for n, spec in AGENTS.items() if spec.intent] == ["structurer"]
    assert not AGENTS["structurer"].visuals and "product" in AGENTS["structurer"].facts


def test_system_prompt_states_identity_then_numbered_routine():
    for spec in AGENTS.values():
        system = spec.system
        assert system.startswith(spec.identity)
        positions = [system.index(f"{i}. {step}") for i, step in enumerate(spec.routine, 1)]
        assert positions == sorted(positions)
        assert system.index("Routine") < system.index("Sortie :") < system.index("Règles impératives")


def test_screen_rules_ask_for_the_requested_count():
    assert "exactement\n`screen.count` valeurs" in AGENTS["financial_analyst"].system


def test_each_specialist_receives_only_its_declared_facts():
    def facts_of(name):
        prompt = agent_prompt(AGENTS[name], "?", [{"role": "user", "content": "Bonjour"}], FACTS)
        return set(json.loads(prompt.split("FAITS :\n", 1)[1]))

    # Faits vides ou absents omis ; le profil de risque n'est transmis à aucun spécialiste.
    assert facts_of("market_strategist") == {"macro", "breadth", "stocks"}
    assert facts_of("financial_analyst") == {"stocks"}
    assert facts_of("technical_analyst") == {"technicals", "stocks"}


def test_team_block_names_the_other_specialists():
    # Scénario « Équipe transmise ».
    team = ["market_strategist", "technical_analyst"]
    prompt = agent_prompt(AGENTS["market_strategist"], "?", [], FACTS, team)
    assert "ÉQUIPE :\nAutres spécialistes de ce tour :\n- Technical Analyst : lecture du graphique" in prompt
    assert "- Market Strategist" not in prompt
    alone = agent_prompt(AGENTS["technical_analyst"], "?", [], FACTS, ["technical_analyst"])
    assert "Tu es le seul spécialiste de ce tour." in alone
    assert all("ne dis jamais que tu ne peux pas le faire" in spec.system for spec in AGENTS.values())


def test_basket_reaches_the_other_specialists():
    facts = {**FACTS, "basket": [{"ticker": "NVDA", "perf": -24.0}]}

    def keys(name):
        return set(json.loads(agent_prompt(AGENTS[name], "?", [], facts).split("FAITS :\n", 1)[1]))

    assert "basket" in keys("market_strategist") and "basket" in keys("technical_analyst")


def test_built_basket_reaches_every_specialist():
    # Scénario « Financial Analyst non choisi par le moteur » : panier, agrégats et matrice pour chacun. (Au
    # screening, le Financial Analyst passe avant que le panier existe : il ne le reçoit pas.)
    facts = {**FACTS, "basket": [{"ticker": "ASML.AS"}], "basketMetrics": {"count": 2}, "correlation": {"tickers": []}}
    for name in AGENTS:
        keys = set(json.loads(agent_prompt(AGENTS[name], "?", [], facts).split("FAITS :\n", 1)[1]))
        assert {"basket", "basketMetrics", "correlation"} <= keys, name
    assert "Nomme dans `risks` chaque valeur au verdict `fragile`" in AGENTS["financial_analyst"].system


def test_history_is_included():
    prompt = agent_prompt(AGENTS["market_strategist"], "Taux US ?", [{"role": "user", "content": "Bonjour"}], FACTS)
    assert "user: Bonjour" in prompt


def test_facts_are_rounded_before_reaching_the_agent():
    facts = {"stocks": [{"row": {"ticker": "NVDA", "pe": 107.69999999999999, "upside": 12.3456,
                                 "yield": 0.0045678, "volume": 1200, "flag": True}}]}
    prompt = agent_prompt(AGENTS["financial_analyst"], "NVDA ?", [], facts)
    assert "107.69999999999999" not in prompt
    row = json.loads(prompt.split("FAITS :\n", 1)[1])["stocks"][0]["row"]
    assert row == {"ticker": "NVDA", "pe": 107.7, "upside": 12.35, "yield": 0.00457, "volume": 1200, "flag": True}


def test_run_agent_returns_structured_output_on_reasoning_tier():
    llm = ReplayLLMClient({"AnalystOutput": ANALYST})
    result = asyncio.run(run_agent(AGENTS["financial_analyst"], llm, "NVDA ?", [], FACTS))
    assert result.error is None and result.output == AnalystOutput(**ANALYST)
    assert llm.calls[0][:2] == ("reasoning", "AnalystOutput")


def test_failure_is_reported_not_raised():
    llm = ReplayLLMClient({"TechnicalOutput": LLMRefusalError("Le modèle a décliné cette demande.")})
    result = asyncio.run(run_agent(AGENTS["technical_analyst"], llm, "?", [], FACTS))
    assert result.output is None and result.error == "Le modèle a décliné cette demande."


def test_structurer_writes_for_a_non_specialist():
    # Spec product-structurer, « Avis du Structureur en clair » : verdict, un risque, deux points dont la variante,
    # mots courants.
    system = AGENTS["structurer"].system
    assert "investisseur qui n'est pas structureur" in AGENTS["structurer"].identity
    for rule in ("ton verdict en une phrase", "un seul risque", "deux points au plus", "une variante à tester",
                 "« la moins performante des valeurs » plutôt que « worst-of »"):
        assert rule in system, rule
