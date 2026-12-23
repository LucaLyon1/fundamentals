"""Vue macro composée (spec macro-composer) : une phrase traduite par l'IA en cartes du catalogue de l'onglet Macro.
L'IA ne voit que la phrase et le catalogue ; un identifiant inconnu est rendu comme non couvert."""
import json

from pydantic import BaseModel, Field

from app.ai_clients import LLMProvider
from app.macro import ECONOMY_GROUPS, ECONOMY_SERIES, MARKET_GROUPS, MARKET_SERIES, VALUATION_GROUPS, VALUATION_SERIES
from app.models import ApiModel

MAX_TEXT = 500
MAX_CARDS = 12
YIELD_CURVE = "yield-curve"
# (identifiant, libellé, groupe) de chaque carte possible, dans l'ordre de l'API.
CATALOG: tuple[tuple[str, str, str], ...] = (
    *((d.id, d.label, VALUATION_GROUPS[d.group]) for d in VALUATION_SERIES),
    (YIELD_CURVE, "Courbe des taux américains (aujourd'hui, il y a 1 mois, il y a 1 an)", MARKET_GROUPS["rates"]),
    *((d.id, d.label, MARKET_GROUPS[d.group]) for d in MARKET_SERIES),
    *((d.id, d.label, ECONOMY_GROUPS[d.group]) for d in ECONOMY_SERIES),
)


class MacroViewOutput(BaseModel):
    cards: list[str] = Field(default_factory=list, description="identifiants du catalogue, dans l'ordre de lecture")
    understood: str = Field(description="la demande reformulée en une phrase, en français")
    unsupported: list[str] = Field(default_factory=list, description="parties de la demande sans carte")


class MacroViewIn(ApiModel):
    text: str = Field(min_length=1, max_length=MAX_TEXT)


class MacroViewOut(ApiModel):
    available: bool
    reason: str | None = None  # agent indisponible : la raison
    understood: str | None = None
    cards: list[str] = []
    unsupported: list[str] = []


def system_prompt() -> str:
    lines = "\n".join(f"- {i} : {label} ({group})" for i, label, group in CATALOG)
    return (
        "Un structureur de produits structurés compose sa vue macroéconomique. Traduis sa demande en cartes du "
        f"catalogue ci-dessous, au plus {MAX_CARDS}, dans l'ordre où il les lira. Ne rends que des identifiants du "
        "catalogue ; ce qui n'y figure pas va dans `unsupported`, sans carte inventée.\n"
        f"Catalogue (identifiant : libellé (groupe)) :\n{lines}\n"
        "understood : la demande reformulée en une phrase courte, en français."
    )


def check(out: MacroViewOutput) -> tuple[list[str], list[str]]:
    """Identifiants du catalogue, sans doublon, douze au plus ; les autres sont non couverts."""
    known = {i for i, _, _ in CATALOG}
    cards = list(dict.fromkeys(c for c in out.cards if c in known))[:MAX_CARDS]
    return cards, [*out.unsupported, *(c for c in out.cards if c not in known)]


async def compose(llm: LLMProvider, text: str) -> MacroViewOut:
    if not llm.configured:
        return MacroViewOut(available=False, reason="clé API Anthropic absente")
    try:
        out = await llm.structured("fast", system_prompt(), json.dumps({"demande": text}, ensure_ascii=False),
                                   MacroViewOutput)
    except Exception as e:  # l'agent est accessoire : le tableau de bord et l'ajout à la main restent utilisables
        return MacroViewOut(available=False, reason=f"la composition a échoué ({type(e).__name__})")
    cards, unsupported = check(out)
    return MacroViewOut(available=True, understood=out.understood, cards=cards, unsupported=unsupported)
