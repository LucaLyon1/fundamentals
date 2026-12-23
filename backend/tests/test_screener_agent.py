"""Agent du Screener (spec screener-agent) : conversion vérifiée, endpoint, indices."""
import json
from typing import get_args

import pytest
from fastapi.testclient import TestClient

from app.ai_clients import ReplayLLMClient
from app.main import create_app
from app.models import MetricId
from app.screener_agent import ScreenerAgentOutput, system_prompt, to_query
from tests.test_api_products import NOW, UNIVERSE, FakeHistory, make_client


def output(**kw):
    return ScreenerAgentOutput(**{"universe": "stocks", "understood": "…", **kw})


def test_peg_region_et_tri():
    # Scénario « PEG et région ».
    q, unsupported = to_query(output(criteria=[{"field": "market", "values": ["europe"]}, {"field": "peg", "max": 1.5}],
                                     sort="vol252", order="asc"))
    dumped = [c.model_dump(by_alias=True, exclude_none=True) for c in q.criteria]
    assert dumped == [{"kind": "list", "field": "market", "values": ["europe"]},
                      {"kind": "range", "metric": "peg", "max": 1.5}]
    assert (q.sort, q.order, unsupported) == ("vol252", "asc", [])


def test_capitalisation_en_milliards():
    # Scénario « Capitalisation ».
    q, _ = to_query(output(criteria=[{"field": "marketCapEur", "min": 50}]))
    assert q.criteria[0].min == 50e9
    assert (q.sort, q.order) == ("marketCapEur", "desc")  # sans tri demandé


def test_criteres_invalides_non_couverts():
    # Scénarios « Secteur inconnu » et « Demande ESG ».
    q, unsupported = to_query(output(
        criteria=[{"field": "sector", "values": ["Cryptomonnaies"]}, {"field": "sector", "values": ["technology"]},
                  {"field": "esgScore", "min": 70}, {"field": "peg", "min": 3, "max": 1}, {"field": "pe"}],
        unsupported=["notation ESG"], sort="esgScore"))
    assert [c.model_dump(by_alias=True, exclude_none=True) for c in q.criteria] == [
        {"kind": "list", "field": "sector", "values": ["Technology"]}]
    assert unsupported == ["notation ESG", "secteur : Cryptomonnaies", "esgScore ≥ 70", "PEG ≥ 3 ≤ 1", "PER"]
    assert q.sort == "marketCapEur"


def test_indices_sans_objet_non_couverts():
    # Scénario « Indicateur sans objet pour un indice ».
    q, unsupported = to_query(output(universe="indices", criteria=[{"field": "peg", "max": 2},
                                                                  {"field": "vol252", "max": 18}], sort="peg"))
    assert [c.metric for c in q.criteria] == ["vol252"] and unsupported == ["PEG"]
    assert (q.sort, q.order) == ("vol252", "asc")


def test_catalogue_complet_dans_le_prompt():
    prompt = system_prompt()
    assert all(f"- {m} :" in prompt for m in get_args(MetricId))


def agent_client(tmp_path, llm, history=None):
    client, _, _ = make_client(tmp_path, history=history)
    return TestClient(create_app(UNIVERSE, client.cache, clock=lambda: NOW, products=client.products, llm=llm))


def ask(client, text, status=200):
    response = client.post("/api/screener/agent", json={"text": text})
    assert response.status_code == status, response.text
    return response.json()


def test_requete_d_actions(tmp_path):
    llm = ReplayLLMClient({"ScreenerAgentOutput": {
        "universe": "stocks", "criteria": [{"field": "dividendYield", "min": 3}], "understood": "Dividende ≥ 3 %.",
        "unsupported": ["notation ESG"]}})
    out = ask(agent_client(tmp_path, llm), "actions avec plus de 3 % de dividende et bien notées ESG")
    assert out["available"] and out["universe"] == "stocks" and out["unsupported"] == ["notation ESG"]
    assert out["query"]["criteria"] == [{"kind": "range", "metric": "dividendYield", "min": 3.0, "max": None}]
    assert out["indices"] is None
    assert json.loads(llm.calls[0][2]) == {"demande": "actions avec plus de 3 % de dividende et bien notées ESG"}


def test_indices_filtres_et_tries(tmp_path):
    # Scénarios « Indices peu volatils » et « Décompte » : historiques synthétiques à 25 % de volatilité.
    llm = ReplayLLMClient({"ScreenerAgentOutput": {
        "universe": "indices", "criteria": [{"field": "market", "values": ["europe"]}], "sort": "vol252",
        "order": "asc", "understood": "Indices européens."}})
    out = ask(agent_client(tmp_path, llm, FakeHistory(fail={"^IBEX"})), "indices européens les moins volatils")
    names = [r["name"] for r in out["indices"]]
    assert "IBEX 35" not in names and out["indexMissing"] == ["IBEX 35"] and out["indexTotal"] == 17
    assert set(names) == {"Euro Stoxx 50", "CAC 40", "DAX", "FTSE 100", "SMI", "AEX", "FTSE MIB"}
    vols = [r["vol252"] for r in out["indices"]]
    assert vols == sorted(vols) and all(15 < v < 35 for v in vols)
    first = out["indices"][0]
    assert first["fromHigh52w"] <= 0 <= first["fromLow52w"] and first["perf3m"] is not None
    assert out["query"] is None


def test_indisponible_sans_cle_ou_sur_echec(tmp_path):
    # Scénario « Clé absente » (les tests vident ANTHROPIC_API_KEY).
    client, _, _ = make_client(tmp_path)
    assert ask(client, "valeurs peu volatiles") == {**ask(client, "valeurs peu volatiles"), "available": False,
                                                     "reason": "clé API Anthropic absente"}
    failing = ReplayLLMClient({"ScreenerAgentOutput": TimeoutError("trop lent")})
    out = ask(agent_client(tmp_path, failing), "valeurs peu volatiles")
    assert out["available"] is False and "TimeoutError" in out["reason"]


@pytest.mark.parametrize("text", ["", "x" * 501])
def test_phrase_refusee(tmp_path, text):
    # Scénario « Phrase vide ».
    client, _, _ = make_client(tmp_path)
    ask(client, text, status=422)
