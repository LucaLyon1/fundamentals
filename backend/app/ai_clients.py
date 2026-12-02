"""Clients IA du Terminal (spec ai-terminal) : décisions System One par Laya (modèle local, par défaut) ou
TypeSafe Jev (`SYSTEM_ONE`), rédaction par Anthropic Claude.

Le reste du Terminal ne dépend que des protocoles `JevDecisionClient` et `LLMProvider`. Les adaptateurs
`ReplayJevClient` et `ReplayLLMClient` rejouent des réponses écrites à l'avance : les tests tournent sans
réseau ni clé.
"""
import os
from collections.abc import AsyncIterator, Callable, Mapping
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any, Literal, Protocol, TypeVar

import httpx
from dotenv import load_dotenv
from pydantic import BaseModel
from typesafe_sdk import Choice, Noul, Question, Score

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"

DEFAULT_JEV_MODEL = "jev-latest"
# Laya : serveur local `laya-serve`, sur un autre port que l'API (8000). Le modèle multilingue lit le français.
DEFAULT_LAYA_URL = "http://127.0.0.1:8001"
DEFAULT_LAYA_MODEL = "multilingual"
DEFAULT_LAYA_TIMEOUT = 60.0  # le premier appel peut charger le modèle
DEFAULT_FAST_MODEL = "claude-haiku-5-5"
DEFAULT_REASONING_MODEL = "claude-sonnet-5-5"
# Modèles qui acceptent le repli serveur en cas de refus (`fallbacks: "default"`).
FALLBACK_MODELS = {"claude-sonnet-5-5", "claude-opus-5-5", "claude-opus-5", "claude-fable-5-1", "claude-fable-5-2"}
FALLBACK_BETA = "server-side-fallback-2026-07-01"

Tier = Literal["fast", "reasoning"]
SystemOne = Literal["laya", "jev"]
T = TypeVar("T", bound=BaseModel)


def load_env() -> None:
    """Charge `backend/.env` sans écraser les variables déjà définies dans l'environnement."""
    load_dotenv(ENV_FILE, override=False)


def _env(name: str) -> str | None:
    return (os.environ.get(name) or "").strip() or None


@dataclass(frozen=True)
class AISettings:
    anthropic_api_key: str | None = field(default=None, repr=False)
    typesafe_api_key: str | None = field(default=None, repr=False)
    jev_model: str = DEFAULT_JEV_MODEL
    fast_model: str = DEFAULT_FAST_MODEL
    reasoning_model: str = DEFAULT_REASONING_MODEL
    system_one: SystemOne = "laya"
    laya_url: str = DEFAULT_LAYA_URL
    laya_api_key: str | None = field(default=None, repr=False)
    laya_model: str = DEFAULT_LAYA_MODEL

    @classmethod
    def from_env(cls) -> "AISettings":
        system_one = (_env("SYSTEM_ONE") or "laya").lower()
        if system_one not in ("laya", "jev"):
            raise ValueError(f"SYSTEM_ONE doit valoir « laya » ou « jev », pas « {system_one} ».")
        return cls(
            anthropic_api_key=_env("ANTHROPIC_API_KEY"),
            typesafe_api_key=_env("TYPESAFE_API_KEY"),
            jev_model=_env("JEV_MODEL") or DEFAULT_JEV_MODEL,
            fast_model=_env("TERMINAL_FAST_MODEL") or DEFAULT_FAST_MODEL,
            reasoning_model=_env("TERMINAL_REASONING_MODEL") or DEFAULT_REASONING_MODEL,
            system_one=system_one,  # type: ignore[arg-type]
            laya_url=(_env("LAYA_URL") or DEFAULT_LAYA_URL).rstrip("/"),
            laya_api_key=_env("LAYA_API_KEY"),
            laya_model=_env("LAYA_MODEL") or DEFAULT_LAYA_MODEL,
        )

    @property
    def system_one_model(self) -> str:
        return self.laya_model if self.system_one == "laya" else self.jev_model


class AIConfigError(RuntimeError):
    """Une clé nécessaire au Terminal manque dans l'environnement."""

    def __init__(self, variable: str):
        super().__init__(f"Variable {variable} manquante : ajoutez-la dans backend/.env puis relancez le serveur.")
        self.variable = variable


class LLMRefusalError(RuntimeError):
    """Le modèle a décliné la demande (`stop_reason: refusal`)."""


# --- Jev (System One) -------------------------------------------------------------

@dataclass(frozen=True)
class JevAnswers:
    nouls: dict[str, float] = field(default_factory=dict)  # probabilité du « oui », de 0 à 1
    choices: dict[str, str] = field(default_factory=dict)  # libellé retenu
    scores: dict[str, float] = field(default_factory=dict)  # score espéré sur l'échelle de la question


class JevDecisionClient(Protocol):
    """Moteur System One : Jev (TypeSafe) ou Laya (local)."""

    @property
    def configured(self) -> bool: ...

    def available(self) -> bool:
        """Prêt à répondre maintenant (clé présente, ou serveur local joignable)."""
        ...

    async def decide(self, state: str, questions: Mapping[str, Question]) -> JevAnswers: ...


class TypeSafeJevClient:
    def __init__(self, api_key: str | None, model: str = DEFAULT_JEV_MODEL):
        self._api_key = api_key
        self.model = model

    @property
    def configured(self) -> bool:
        return bool(self._api_key)

    def available(self) -> bool:
        return self.configured

    async def decide(self, state: str, questions: Mapping[str, Question]) -> JevAnswers:
        if not self._api_key:
            raise AIConfigError("TYPESAFE_API_KEY")
        from typesafe_sdk import AsyncTypeSafeClient

        async with AsyncTypeSafeClient(api_key=self._api_key, model=self.model) as client:
            response = await client.system_one(state=state, questions=questions)
        return JevAnswers(
            nouls={k: float(a.noul) for k, a in response.nouls.items()},
            choices={k: str(a.choice) for k, a in response.choices.items()},
            scores={k: float(a.score) for k, a in response.scores.items()},
        )


class LayaError(RuntimeError):
    """Laya n'a pas pu répondre ; le message est lisible par l'utilisateur."""


class LayaClient:
    """Laya (https://laya-ai.com), modèle System One local servi par `laya-serve` : `POST /v1/systemone`.

    Les questions ont le format de Jev (`noul`, `choice`, `score`) et les réponses aussi : `noul` est la probabilité
    du « oui », `choice` le libellé retenu, `score` l'indice espéré sur l'échelle (0 = premier niveau). Au-delà de
    64 questions, l'appel est découpé en plusieurs requêtes sur le même état."""

    MAX_QUESTIONS = 64

    def __init__(self, url: str = DEFAULT_LAYA_URL, api_key: str | None = None, model: str | None = DEFAULT_LAYA_MODEL,
                 timeout: float = DEFAULT_LAYA_TIMEOUT, transport: httpx.AsyncBaseTransport | httpx.BaseTransport | None = None):
        self.url = url.rstrip("/")
        self._api_key = api_key
        self.model = model
        self.timeout = timeout
        self._transport = transport  # tests : httpx.MockTransport

    @property
    def configured(self) -> bool:
        return bool(self.url)

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._api_key}"} if self._api_key else {}

    def available(self) -> bool:
        """Le serveur répond (n'importe quel statut HTTP) en moins de 2 s."""
        try:
            with httpx.Client(transport=self._transport, timeout=2.0) as client:  # type: ignore[arg-type]
                client.get(f"{self.url}/models", headers=self._headers())
            return True
        except httpx.HTTPError:
            return False

    def _payloads(self, state: str, questions: Mapping[str, Question]) -> list[tuple[dict[str, Question], dict]]:
        items = list(questions.items())
        out = []
        for i in range(0, len(items), self.MAX_QUESTIONS):
            chunk = dict(items[i:i + self.MAX_QUESTIONS])
            body: dict[str, Any] = {"state": state, "questions": {k: _laya_question(q) for k, q in chunk.items()}}
            if self.model:
                body["model"] = self.model
            out.append((chunk, body))
        return out

    def _error(self, exc: Exception) -> LayaError:
        if isinstance(exc, httpx.HTTPStatusError):
            status = exc.response.status_code
            if status == 401:
                return LayaError("Clé LAYA_API_KEY refusée par Laya.")
            if status == 503:
                return LayaError("Laya est occupé : réessayez dans un instant.")
            return LayaError(f"Erreur Laya ({status}).")
        if isinstance(exc, httpx.TimeoutException):
            return LayaError(f"Laya ne répond pas dans le délai ({self.timeout:.0f} s).")
        return LayaError(f"Laya est injoignable à {self.url} : lancez « laya-serve » (voir backend/README.md).")

    async def decide(self, state: str, questions: Mapping[str, Question]) -> JevAnswers:
        out = JevAnswers()
        try:
            async with httpx.AsyncClient(transport=self._transport, timeout=self.timeout) as client:  # type: ignore[arg-type]
                for chunk, body in self._payloads(state, questions):
                    response = await client.post(f"{self.url}/v1/systemone", json=body, headers=self._headers())
                    response.raise_for_status()
                    _merge_answers(out, chunk, response.json())
        except httpx.HTTPError as exc:
            raise self._error(exc) from exc
        return out

    def decide_sync(self, state: str, questions: Mapping[str, Question]) -> JevAnswers:
        """Variante synchrone, pour les rafraîchissements en arrière-plan (scoring des news)."""
        out = JevAnswers()
        try:
            with httpx.Client(transport=self._transport, timeout=self.timeout) as client:  # type: ignore[arg-type]
                for chunk, body in self._payloads(state, questions):
                    response = client.post(f"{self.url}/v1/systemone", json=body, headers=self._headers())
                    response.raise_for_status()
                    _merge_answers(out, chunk, response.json())
        except httpx.HTTPError as exc:
            raise self._error(exc) from exc
        return out


def _laya_question(question: Question) -> dict[str, Any]:
    data = question.model_dump(exclude_none=True)
    if data.get("type") == "noul":  # Laya n'attend pas de critères pour un noul
        data.pop("criteria", None)
    return data


def _merge_answers(out: JevAnswers, questions: Mapping[str, Question], payload: Any) -> None:
    answers = payload.get("answers") if isinstance(payload, dict) else None
    if not isinstance(answers, dict):
        raise LayaError("Réponse de Laya illisible.")
    for name, question in questions.items():
        answer = answers.get(name)
        if not isinstance(answer, dict):
            raise LayaError(f"Laya n'a pas répondu à la question « {name} ».")
        try:
            if isinstance(question, Noul):
                out.nouls[name] = float(answer["noul"])
            elif isinstance(question, Choice):
                out.choices[name] = str(answer["choice"])
            elif isinstance(question, Score):
                out.scores[name] = float(answer["score"])
        except (KeyError, TypeError, ValueError) as exc:
            raise LayaError(f"Réponse de Laya illisible pour « {name} ».") from exc


def system_one_client(settings: AISettings) -> "LayaClient | TypeSafeJevClient":
    """Moteur System One choisi par `SYSTEM_ONE` : Laya (local, par défaut) ou Jev (TypeSafe)."""
    if settings.system_one == "laya":
        return LayaClient(settings.laya_url, settings.laya_api_key, settings.laya_model)
    return TypeSafeJevClient(settings.typesafe_api_key, settings.jev_model)


JevScript = Mapping[str, float | str]


class ReplayJevClient:
    """Rejoue des réponses Jev. Les clés du script acceptent les jokers (`keep_card_*`).

    Une question absente du script reçoit une valeur neutre : noul `default_noul`, choix = premier libellé,
    score = 0. `script` peut être une fonction `(state, questions) -> réponses` pour décider selon le prompt."""

    def __init__(self, script: JevScript | Callable[[str, Mapping[str, Question]], JevScript] | None = None,
                 default_noul: float = 0.0):
        self._script = script or {}
        self.default_noul = default_noul
        self.calls: list[tuple[str, dict[str, Question]]] = []

    @property
    def configured(self) -> bool:
        return True

    def available(self) -> bool:
        return True

    async def decide(self, state: str, questions: Mapping[str, Question]) -> JevAnswers:
        self.calls.append((state, dict(questions)))
        script = self._script(state, questions) if callable(self._script) else self._script
        out = JevAnswers()
        for name, question in questions.items():
            value = _scripted(script, name)
            if isinstance(question, Noul):
                out.nouls[name] = float(value) if value is not None else self.default_noul
            elif isinstance(question, Choice):
                out.choices[name] = str(value) if value is not None else next(iter(question.criteria))
            elif isinstance(question, Score):
                out.scores[name] = float(value) if value is not None else 0.0
        return out


def _scripted(script: JevScript, name: str) -> float | str | None:
    if name in script:
        return script[name]
    return next((v for pattern, v in script.items() if fnmatchcase(name, pattern)), None)


# --- Anthropic Claude --------------------------------------------------------------

class LLMProvider(Protocol):
    @property
    def configured(self) -> bool: ...

    async def structured(self, tier: Tier, system: str, prompt: str, output: type[T]) -> T: ...

    def stream_text(self, tier: Tier, system: str, prompt: str) -> AsyncIterator[str]: ...


class AnthropicLLMClient:
    """Deux niveaux : `fast` (utilitaire, extraction, réponse courte) et `reasoning` (agents spécialisés)."""

    def __init__(self, api_key: str | None, fast_model: str = DEFAULT_FAST_MODEL,
                 reasoning_model: str = DEFAULT_REASONING_MODEL):
        self._api_key = api_key
        self.models: dict[Tier, str] = {"fast": fast_model, "reasoning": reasoning_model}
        self._client: Any = None

    @property
    def configured(self) -> bool:
        return bool(self._api_key)

    def _anthropic(self) -> Any:
        if not self._api_key:
            raise AIConfigError("ANTHROPIC_API_KEY")
        if self._client is None:
            import anthropic

            self._client = anthropic.AsyncAnthropic(api_key=self._api_key)
        return self._client

    async def structured(self, tier: Tier, system: str, prompt: str, output: type[T]) -> T:
        client = self._anthropic()
        model = self.models[tier]
        kwargs: dict[str, Any] = dict(
            model=model,
            max_tokens=16000,
            system=system,
            messages=[{"role": "user", "content": prompt}],
            output_format=output,
            output_config={"effort": "low" if tier == "fast" else "medium"},
        )
        if model in FALLBACK_MODELS:
            response = await client.beta.messages.parse(betas=[FALLBACK_BETA], fallbacks="default", **kwargs)
        else:
            response = await client.messages.parse(**kwargs)
        if response.stop_reason == "refusal":
            raise LLMRefusalError("Le modèle a décliné cette demande.")
        if response.parsed_output is None:
            raise ValueError(f"Réponse structurée illisible ({response.stop_reason})")
        return response.parsed_output

    async def stream_text(self, tier: Tier, system: str, prompt: str) -> AsyncIterator[str]:
        client = self._anthropic()
        async with client.messages.stream(
            model=self.models[tier],
            max_tokens=4000,
            system=system,
            messages=[{"role": "user", "content": prompt}],
            output_config={"effort": "low"},
        ) as stream:
            async for text in stream.text_stream:
                yield text


class ReplayLLMClient:
    """Rejoue des sorties structurées, indexées par nom du modèle Pydantic attendu.

    Une valeur peut être un modèle, un dict, une exception (levée) ou une fonction `(system, prompt) -> valeur`."""

    def __init__(self, outputs: Mapping[str, Any] | None = None, reply: list[str] | None = None):
        self.outputs = dict(outputs or {})
        self.reply = reply if reply is not None else ["Analyse terminée."]
        self.calls: list[tuple[Tier, str, str]] = []

    @property
    def configured(self) -> bool:
        return True

    async def structured(self, tier: Tier, system: str, prompt: str, output: type[T]) -> T:
        self.calls.append((tier, output.__name__, prompt))
        if output.__name__ not in self.outputs:
            raise LookupError(f"Aucune sortie rejouée pour {output.__name__}")
        value = self.outputs[output.__name__]
        if callable(value) and not isinstance(value, (BaseModel, type)):
            value = value(system, prompt)
        if isinstance(value, Exception):
            raise value
        return value if isinstance(value, output) else output.model_validate(value)

    async def stream_text(self, tier: Tier, system: str, prompt: str) -> AsyncIterator[str]:
        self.calls.append((tier, "stream", prompt))
        for chunk in self.reply:
            yield chunk


def describe_error(exc: BaseException) -> str:
    """Message d'erreur lisible pour l'utilisateur, sans détail technique ni secret."""
    if isinstance(exc, (AIConfigError, LLMRefusalError, LayaError)):
        return str(exc)
    import anthropic
    import typesafe_sdk

    if isinstance(exc, anthropic.AuthenticationError):
        return "Clé ANTHROPIC_API_KEY refusée par Anthropic."
    if isinstance(exc, anthropic.RateLimitError):
        return "Limite de débit Anthropic atteinte : réessayez dans un instant."
    if isinstance(exc, anthropic.APIConnectionError):
        return "Anthropic est injoignable."
    if isinstance(exc, anthropic.APIStatusError):
        return f"Erreur Anthropic ({exc.status_code})."
    if isinstance(exc, typesafe_sdk.TypeSafeAuthenticationError):
        return "Clé TYPESAFE_API_KEY refusée par TypeSafe."
    if isinstance(exc, typesafe_sdk.TypeSafeRateLimitError):
        return "Limite de débit TypeSafe atteinte : réessayez dans un instant."
    if isinstance(exc, typesafe_sdk.TypeSafeError):
        return "TypeSafe Jev est indisponible."
    return "Erreur inattendue du Terminal."
