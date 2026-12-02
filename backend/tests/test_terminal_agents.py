"""Agents spécialisés du Terminal (spec ai-terminal)."""
import asyncio
import json

from app.ai_clients import LLMRefusalError, ReplayLLMClient
from app.terminal_agents import AGENTS, MentorOutput, ThesisOutput, agent_prompt, run_agent

FACTS = {
    "stocks": [{"row": {"ticker": "NVDA", "pe": 52.1}, "provenance": {"stale": False}}],
    "macro": {"markets": [{"id": "us10y", "last": 4.2}]},
    "risk": [],
    "financials": None,
    "news": [],
}
THESIS = {"headline": "Croissance forte", "stance": "bullish", "points": ["Marges élevées"], "risks": ["Valorisation"]}


def test_registry_covers_the_three_agents():
    assert set(AGENTS) == {"analyst", "economist", "trader_mentor"}
    assert AGENTS["trader_mentor"].output is MentorOutput
    assert all("FAITS" in spec.system for spec in AGENTS.values())


def test_agent_receives_only_its_declared_facts():
    prompt = agent_prompt(AGENTS["economist"], "Taux US ?", [{"role": "user", "content": "Bonjour"}], FACTS)
    facts = json.loads(prompt.split("FAITS :\n", 1)[1])
    # Faits vides ou absents omis ; les états financiers ne sont pas transmis à l'Economist.
    assert set(facts) == {"macro", "stocks"}
    assert facts["stocks"][0]["row"]["pe"] == 52.1
    assert "user: Bonjour" in prompt


def test_facts_are_rounded_before_reaching_the_agent():
    facts = {"stocks": [{"row": {"ticker": "NVDA", "pe": 107.69999999999999, "upside": 12.3456,
                                 "yield": 0.0045678, "volume": 1200, "flag": True}}]}
    prompt = agent_prompt(AGENTS["analyst"], "NVDA ?", [], facts)
    assert "107.69999999999999" not in prompt
    row = json.loads(prompt.split("FAITS :\n", 1)[1])["stocks"][0]["row"]
    assert row == {"ticker": "NVDA", "pe": 107.7, "upside": 12.35, "yield": 0.00457, "volume": 1200, "flag": True}


def test_run_agent_returns_structured_output_on_reasoning_tier():
    llm = ReplayLLMClient({"ThesisOutput": THESIS})
    result = asyncio.run(run_agent(AGENTS["analyst"], llm, "NVDA ?", [], FACTS))
    assert result.error is None and result.output == ThesisOutput(**THESIS)
    assert llm.calls[0][:2] == ("reasoning", "ThesisOutput")


def test_failure_is_reported_not_raised():
    llm = ReplayLLMClient({"MentorOutput": LLMRefusalError("Le modèle a décliné cette demande.")})
    result = asyncio.run(run_agent(AGENTS["trader_mentor"], llm, "?", [], FACTS))
    assert result.output is None and result.error == "Le modèle a décliné cette demande."
