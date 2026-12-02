"""Clients IA du Terminal : configuration, adaptateurs rejoués, clé manquante (spec ai-terminal)."""
import asyncio

import pytest
from pydantic import BaseModel
from typesafe_sdk import Choice, Noul, Score

from app.ai_clients import (
    DEFAULT_FAST_MODEL, DEFAULT_JEV_MODEL, DEFAULT_REASONING_MODEL, AIConfigError, AISettings,
    AnthropicLLMClient, LLMRefusalError, ReplayJevClient, ReplayLLMClient, TypeSafeJevClient, describe_error,
)


class Verdict(BaseModel):
    headline: str


QUESTIONS = {
    "needs_analyst": Noul(instructions="Analyst ?"),
    "keep_card_a1": Noul(instructions="Garder ?"),
    "keep_card_b2": Noul(instructions="Garder ?"),
    "intent": Choice(criteria={"stock_analysis": None, "macro": None}),
    "priority": Score(criteria=["bas", "moyen", "haut"]),
}


def test_settings_from_env(monkeypatch):
    for var in ("ANTHROPIC_API_KEY", "TYPESAFE_API_KEY", "JEV_MODEL", "TERMINAL_FAST_MODEL",
                "TERMINAL_REASONING_MODEL", "SYSTEM_ONE", "LAYA_URL", "LAYA_API_KEY", "LAYA_MODEL"):
        monkeypatch.delenv(var, raising=False)
    s = AISettings.from_env()
    assert (s.anthropic_api_key, s.typesafe_api_key) == (None, None)
    assert (s.jev_model, s.fast_model, s.reasoning_model) == (
        DEFAULT_JEV_MODEL, DEFAULT_FAST_MODEL, DEFAULT_REASONING_MODEL)
    # Laya, local, est le moteur System One par défaut.
    assert (s.system_one, s.laya_url, s.laya_model, s.system_one_model) == (
        "laya", "http://127.0.0.1:8001", "multilingual", "multilingual")

    monkeypatch.setenv("ANTHROPIC_API_KEY", " sk-ant-test ")
    monkeypatch.setenv("TYPESAFE_API_KEY", "ts-test")
    monkeypatch.setenv("TERMINAL_REASONING_MODEL", "claude-opus-5-5")
    s = AISettings.from_env()
    assert s.anthropic_api_key == "sk-ant-test" and s.typesafe_api_key == "ts-test"
    assert s.reasoning_model == "claude-opus-5-5"
    # Les clés n'apparaissent jamais dans la représentation (journaux).
    assert "sk-ant-test" not in repr(s) and "ts-test" not in repr(s)


def test_replay_jev_defaults_and_wildcards():
    jev = ReplayJevClient({"needs_analyst": 0.9, "keep_card_*": 0.2, "intent": "macro"})
    answers = asyncio.run(jev.decide("état", QUESTIONS))
    assert answers.nouls == {"needs_analyst": 0.9, "keep_card_a1": 0.2, "keep_card_b2": 0.2}
    assert answers.choices == {"intent": "macro"}
    assert answers.scores == {"priority": 0.0}
    assert jev.calls[0][0] == "état"


def test_replay_jev_neutral_values_and_callable_script():
    answers = asyncio.run(ReplayJevClient().decide("x", QUESTIONS))
    assert answers.choices["intent"] == "stock_analysis"  # premier libellé
    assert answers.nouls["needs_analyst"] == 0.0

    jev = ReplayJevClient(lambda state, _: {"needs_analyst": 1.0 if "NVDA" in state else 0.0})
    assert asyncio.run(jev.decide("NVDA ?", QUESTIONS)).nouls["needs_analyst"] == 1.0
    assert asyncio.run(jev.decide("Taux ?", QUESTIONS)).nouls["needs_analyst"] == 0.0


def test_replay_llm_structured_and_stream():
    llm = ReplayLLMClient({"Verdict": {"headline": "Solide"}}, reply=["Bon", "jour"])
    assert asyncio.run(llm.structured("reasoning", "sys", "prompt", Verdict)) == Verdict(headline="Solide")

    async def collect():
        return [c async for c in llm.stream_text("fast", "sys", "prompt")]

    assert asyncio.run(collect()) == ["Bon", "jour"]
    assert [c[:2] for c in llm.calls] == [("reasoning", "Verdict"), ("fast", "stream")]


def test_replay_llm_raises_scripted_errors():
    llm = ReplayLLMClient({"Verdict": LLMRefusalError("non")})
    with pytest.raises(LLMRefusalError):
        asyncio.run(llm.structured("reasoning", "s", "p", Verdict))
    with pytest.raises(LookupError):
        asyncio.run(ReplayLLMClient().structured("fast", "s", "p", Verdict))


def test_missing_keys_raise_explicit_errors():
    # Scénario « Clé manquante au lancement d'une requête » : l'erreur nomme la variable.
    llm = AnthropicLLMClient(api_key=None)
    jev = TypeSafeJevClient(api_key=None)
    assert not llm.configured and not jev.configured
    with pytest.raises(AIConfigError, match="ANTHROPIC_API_KEY") as err:
        asyncio.run(llm.structured("fast", "s", "p", Verdict))
    assert err.value.variable == "ANTHROPIC_API_KEY"
    with pytest.raises(AIConfigError, match="TYPESAFE_API_KEY"):
        asyncio.run(jev.decide("s", QUESTIONS))
    assert "ANTHROPIC_API_KEY" in describe_error(err.value)


def test_describe_error_hides_details():
    assert describe_error(RuntimeError("secret sk-ant-123")) == "Erreur inattendue du Terminal."
