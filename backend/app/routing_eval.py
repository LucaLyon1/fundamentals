"""Évaluation du routage System One sur un jeu de demandes types de structureurs (spec ai-terminal).

Chaque ligne du jeu (JSONL) a le format de `laya-train` (`state`, `questions`, `expected`) et un bloc `meta` : la
demande, le fil récent et le canvas. L'évaluation reconstruit l'état et les questions depuis `meta` avec le code du
Terminal : un libellé d'intention ou un profil modifié est évalué tel quel, sans régénérer le fichier.
"""
import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.ai_clients import JevDecisionClient, _laya_question
from app.models import TerminalStreamRequest
from app.terminal_service import PRUNE_THRESHOLD, TerminalService

DEFAULT_FILE = Path(__file__).resolve().parent.parent / "evals" / "routing_structurer.jsonl"


def request_of(meta: dict[str, Any]) -> TerminalStreamRequest:
    return TerminalStreamRequest.model_validate(
        {"prompt": meta["prompt"], "history": meta.get("history", []), "cards": meta.get("cards", [])})


def laya_row(meta: dict[str, Any], expected: dict[str, Any]) -> dict[str, Any]:
    """Ligne du jeu : état et questions évaluées (intention, maintien des cartes), au format de `laya-train`."""
    req = request_of(meta)
    questions = TerminalService._routing_questions(req)
    return {"state": TerminalService._routing_state(req),
            "questions": {k: _laya_question(questions[k]) for k in expected},
            "expected": expected, "meta": meta}


def read_rows(path: Path) -> list[dict[str, Any]]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            rows.append(json.loads(line))
    return rows


@dataclass
class EvalError:
    prompt: str
    question: str  # « intent » ou « keep_card_<id> »
    expected: Any
    got: Any


@dataclass
class EvalReport:
    count: int = 0
    intents_ok: int = 0
    keeps: int = 0
    keeps_ok: int = 0
    seconds: list[float] = field(default_factory=list)
    errors: list[EvalError] = field(default_factory=list)


async def evaluate(client: JevDecisionClient, rows: list[dict[str, Any]]) -> EvalReport:
    """Un appel par demande, avec toutes les questions du routage, comme un tour du Terminal."""
    report = EvalReport()
    for row in rows:
        req = request_of(row["meta"])
        started = time.perf_counter()
        answers = await client.decide(TerminalService._routing_state(req), TerminalService._routing_questions(req))
        report.seconds.append(time.perf_counter() - started)
        report.count += 1
        for qid, expected in row["expected"].items():
            if qid == "intent":
                got = answers.choices.get("intent")
                if got == expected:
                    report.intents_ok += 1
                else:
                    report.errors.append(EvalError(req.prompt, qid, expected, got))
            elif qid.startswith("keep_card_"):
                p = answers.nouls.get(qid, 0.0)
                report.keeps += 1
                if (p >= PRUNE_THRESHOLD) == bool(expected):
                    report.keeps_ok += 1
                else:
                    report.errors.append(EvalError(req.prompt, qid, "garder" if expected else "élaguer",
                                                   f"{p:.2f}"))
    return report


def format_report(report: EvalReport) -> str:
    def rate(ok: int, n: int) -> str:
        return f"{ok}/{n} ({ok / n:.0%})" if n else "—"

    mean = sum(report.seconds) / len(report.seconds) if report.seconds else 0.0
    lines = [f"Demandes : {report.count}",
             f"Intentions correctes : {rate(report.intents_ok, report.count)}",
             f"Maintien des cartes correct : {rate(report.keeps_ok, report.keeps)} (élagage sous {PRUNE_THRESHOLD})",
             f"Durée moyenne par appel : {mean:.2f} s"]
    if report.errors:
        lines.append("Erreurs :")
        lines += [f"- « {e.prompt} » · {e.question} : attendu {e.expected}, obtenu {e.got}" for e in report.errors]
    return "\n".join(lines)
