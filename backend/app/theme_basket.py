"""Panier thématique (spec theme-basket) : un thème en texte libre, l'IA choisit des valeurs de l'univers d'après leur
nom, leur secteur et leur marché. Chaque ticker rendu est vérifié contre l'univers ; un ticker inconnu est écarté."""
import json

from pydantic import BaseModel, Field

from app.ai_clients import LLMProvider
from app.models import ApiModel, ScreenerStock

MAX_THEME = 200
MAX_PICKS = 10


class ThemePickOutput(BaseModel):
    ticker: str
    reason: str = Field(description="en quelques mots, le lien de la société avec le thème, en français")


class ThemeOutput(BaseModel):
    understood: str = Field(description="le thème reformulé en une phrase courte, en français")
    picks: list[ThemePickOutput] = Field(default_factory=list)


class ThemeIn(ApiModel):
    text: str = Field(min_length=1, max_length=MAX_THEME)


class ThemePick(ApiModel):
    ticker: str
    name: str
    sector: str | None = None
    currency: str | None = None
    market_cap_eur: float | None = None
    reason: str


class ThemeOut(ApiModel):
    available: bool
    reason: str | None = None  # agent indisponible : la raison
    understood: str | None = None
    picks: list[ThemePick] = []


def system_prompt(rows: list[ScreenerStock]) -> str:
    lines = "\n".join(f"{r.ticker} | {r.name} | {r.sector or '—'} | {r.market}" for r in rows)
    return (
        "Un structureur de produits structurés veut un panier de sous-jacents sur un thème. Choisis dans l'univers "
        f"ci-dessous, et seulement là, au plus {MAX_PICKS} actions dont l'activité relève le plus directement du thème, "
        "les plus emblématiques d'abord. Rends le ticker exact de la liste. Ne complète pas la liste pour atteindre "
        f"{MAX_PICKS} : trois valeurs au cœur du thème valent mieux que dix approximatives ; n'écris jamais une valeur "
        "que tu juges hors thème. Si aucune ne convient, ne rends rien.\n"
        "understood : le thème reformulé en une phrase courte, en français.\n"
        f"Univers (ticker | nom | secteur | marché) :\n{lines}"
    )


def check(out: ThemeOutput, rows: list[ScreenerStock]) -> list[ThemePick]:
    """Tickers de l'univers seulement, sans doublon, dix au plus, dans l'ordre de l'IA."""
    known = {r.ticker.upper(): r for r in rows}
    picks: dict[str, ThemePick] = {}
    for p in out.picks:
        r = known.get(p.ticker.strip().upper())
        if r is not None and r.ticker not in picks:
            picks[r.ticker] = ThemePick(ticker=r.ticker, name=r.name, sector=r.sector, currency=r.currency,
                                        market_cap_eur=r.market_cap_eur, reason=p.reason)
    return list(picks.values())[:MAX_PICKS]


async def pick_theme(llm: LLMProvider, text: str, rows: list[ScreenerStock]) -> ThemeOut:
    if not llm.configured:
        return ThemeOut(available=False, reason="clé API Anthropic absente")
    try:
        out = await llm.structured("fast", system_prompt(rows), json.dumps({"theme": text}, ensure_ascii=False),
                                   ThemeOutput)
    except Exception as e:  # l'agent est accessoire : la recherche et les suggestions restent utilisables
        return ThemeOut(available=False, reason=f"la sélection a échoué ({type(e).__name__})")
    return ThemeOut(available=True, understood=out.understood, picks=check(out, rows))
