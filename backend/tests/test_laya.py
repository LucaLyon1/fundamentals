"""Client Laya (System One local, `laya-serve`) : format des requêtes, lecture des réponses, erreurs lisibles.

Aucun serveur Laya n'est lancé : `httpx.MockTransport` joue son rôle."""
import asyncio
import json

import httpx
import pytest
from typesafe_sdk import Choice, Noul, Score

from app.ai_clients import AISettings, LayaClient, LayaError, TypeSafeJevClient, describe_error, system_one_client

QUESTIONS = {
    "intent": Choice(instructions="Intention ?", criteria={"macro": "Macro", "stock_analysis": "Valeur"}),
    "needs_economist": Noul(instructions="Economist ?"),
    "priority": Score(instructions="Priorité ?", criteria=["bas", "moyen", "haut"]),
}

ANSWERS = {
    "intent": {"type": "choice", "choice": "macro", "probabilities": {"macro": 0.9, "stock_analysis": 0.1},
               "confidence": 0.45, "answer_confidence": 0.93},
    "needs_economist": {"type": "noul", "noul": 0.97},
    "priority": {"type": "score", "score": 1.64, "legend": {"0": "bas", "1": "moyen", "2": "haut"}},
}


def server(handler):
    """Faux `laya-serve` : enregistre les requêtes reçues."""
    requests: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return handler(request)

    return httpx.MockTransport(respond), requests


def answering(request: httpx.Request) -> httpx.Response:
    asked = json.loads(request.content)["questions"]
    return httpx.Response(200, json={"model": "laya-rl-agent", "answers": {k: ANSWERS[k] for k in asked}})


def test_decide_posts_jev_format_and_reads_answers():
    transport, requests = server(answering)
    laya = LayaClient("http://127.0.0.1:8001/", api_key="lk-secret", transport=transport)
    answers = asyncio.run(laya.decide("Résume l'inflation US", QUESTIONS))

    assert answers.choices == {"intent": "macro"}
    assert answers.nouls == {"needs_economist": 0.97}
    assert answers.scores == {"priority": 1.64}
    (request,) = requests
    assert str(request.url) == "http://127.0.0.1:8001/v1/systemone"
    assert request.headers["authorization"] == "Bearer lk-secret"
    assert json.loads(request.content) == {
        "state": "Résume l'inflation US",
        "model": "multilingual",
        "questions": {
            "intent": {"type": "choice", "instructions": "Intention ?",
                       "criteria": {"macro": "Macro", "stock_analysis": "Valeur"}},
            "needs_economist": {"type": "noul", "instructions": "Economist ?"},
            "priority": {"type": "score", "instructions": "Priorité ?", "criteria": ["bas", "moyen", "haut"]},
        },
    }


def test_noul_criteria_are_not_sent_and_no_key_means_no_header():
    transport, requests = server(lambda r: httpx.Response(200, json={"answers": {"q": {"type": "noul", "noul": 0.2}}}))
    laya = LayaClient(transport=transport, model=None)
    asyncio.run(laya.decide("s", {"q": Noul(instructions="?", criteria={"true": "oui", "false": "non"})}))
    body = json.loads(requests[0].content)
    assert body["questions"]["q"] == {"type": "noul", "instructions": "?"}
    assert "model" not in body and "authorization" not in requests[0].headers


def test_more_than_64_questions_are_split_on_the_same_state():
    questions = {f"keep_card_{i}": Noul(instructions="Garder ?") for i in range(70)}
    transport, requests = server(lambda r: httpx.Response(200, json={"answers": {
        k: {"type": "noul", "noul": 0.5} for k in json.loads(r.content)["questions"]}}))
    answers = asyncio.run(LayaClient(transport=transport).decide("état", questions))
    assert len(answers.nouls) == 70
    assert [len(json.loads(r.content)["questions"]) for r in requests] == [64, 6]
    assert {json.loads(r.content)["state"] for r in requests} == {"état"}


def test_decide_sync_for_background_jobs():
    transport, _ = server(answering)
    answers = LayaClient(transport=transport).decide_sync("s", QUESTIONS)
    assert answers.choices["intent"] == "macro"


@pytest.mark.parametrize(("handler", "message"), [
    (lambda r: (_ for _ in ()).throw(httpx.ConnectError("refused")),
     "Laya est injoignable à http://127.0.0.1:8001 : lancez « laya-serve »"),
    (lambda r: httpx.Response(401, json={}), "Clé LAYA_API_KEY refusée par Laya."),
    (lambda r: httpx.Response(503, json={}), "Laya est occupé : réessayez dans un instant."),
    (lambda r: httpx.Response(422, json={}), "Erreur Laya (422)."),
    (lambda r: httpx.Response(200, json={"answers": {}}), "Laya n'a pas répondu à la question « intent »."),
    (lambda r: httpx.Response(200, json={"oops": 1}), "Réponse de Laya illisible."),
])
def test_errors_are_readable(handler, message):
    transport, _ = server(handler)
    with pytest.raises(LayaError) as err:
        asyncio.run(LayaClient(transport=transport).decide("s", QUESTIONS))
    assert describe_error(err.value).startswith(message)


def test_available_means_the_server_answers():
    up, requests = server(lambda r: httpx.Response(404))
    assert LayaClient(transport=up).available() is True
    assert requests[0].url.path == "/models"
    down, _ = server(lambda r: (_ for _ in ()).throw(httpx.ConnectError("refused")))
    assert LayaClient(transport=down).available() is False


def test_system_one_is_chosen_by_configuration():
    laya = system_one_client(AISettings(system_one="laya", laya_url="http://gpu:9000", laya_model="english"))
    assert isinstance(laya, LayaClient) and (laya.url, laya.model) == ("http://gpu:9000", "english")
    assert isinstance(system_one_client(AISettings(system_one="jev", typesafe_api_key="ts")), TypeSafeJevClient)


def test_unknown_system_one_is_rejected(monkeypatch):
    monkeypatch.setenv("SYSTEM_ONE", "gpt")
    with pytest.raises(ValueError, match="SYSTEM_ONE"):
        AISettings.from_env()
