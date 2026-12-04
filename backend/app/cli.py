"""Commande en ligne : python -m app.cli refresh <us|europe|asia|all|universe|macro|news>, ou eval-routing."""
import argparse
import asyncio
import logging
import sys
from pathlib import Path

from app.ai_clients import AISettings, JevDecisionClient, load_env, system_one_client
from app.cache import Cache
from app.markets import MARKETS, load_universe
from app.refresh import MacroRefresher, MarketNewsRefresher, Refresher, UniverseRefresher


def main(
    argv: list[str] | None = None,
    refresher: Refresher | None = None,
    universe_refresher: UniverseRefresher | None = None,
    macro_refresher: MacroRefresher | None = None,
    market_news_refresher: MarketNewsRefresher | None = None,
    system_one: JevDecisionClient | None = None,
) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    refresh = sub.add_parser("refresh", help="Rafraîchit immédiatement un marché, la couche légère de l'univers, "
                                             "les données macro ou les actualités marché, "
                                             "quelle que soit la fraîcheur du cache")
    refresh.add_argument("market", choices=[m.id for m in MARKETS] + ["all", "universe", "macro", "news"])
    evaluation = sub.add_parser("eval-routing", help="Évalue le routage System One sur un jeu de demandes types")
    evaluation.add_argument("--file", type=Path, default=None, help="jeu JSONL (evals/routing_structurer.jsonl)")
    args = parser.parse_args(argv)
    if args.command == "eval-routing":
        return eval_routing(args.file, system_one)

    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    if args.market == "news":
        news_refresher = market_news_refresher or MarketNewsRefresher(load_universe(), Cache())
        result = news_refresher.refresh_now()
        print(f"news : {result.ok} sources réussies, {result.failed} en échec")
        return 0 if result.ok > 0 else 1

    if args.market == "macro":
        result = (macro_refresher or MacroRefresher(Cache())).refresh_now()
        print(f"macro : {result.ok} séries réussies, {result.failed} en échec")
        return 0 if result.failed == 0 else 1

    if args.market == "universe":
        if universe_refresher is None:
            universe_refresher = UniverseRefresher(load_universe(), Cache())
        result = universe_refresher.refresh_now()
        print(f"universe : {result.ok} valeurs réussies, {result.failed} en échec")
        return 0 if result.failed == 0 else 1

    if refresher is None:
        universe = load_universe()
        refresher = Refresher(universe, Cache())
    markets = [m.id for m in MARKETS] if args.market == "all" else [args.market]
    total_failed = 0
    for market in markets:
        result = refresher.refresh_now(market)
        total_failed += result.failed
        print(f"{market} : {result.ok} valeurs réussies, {result.failed} en échec")
    return 0 if total_failed == 0 else 1


def eval_routing(path: Path | None, client: JevDecisionClient | None) -> int:
    """Taux d'intentions et de maintien des cartes corrects ; code 2 si le moteur est injoignable."""
    from app.routing_eval import DEFAULT_FILE, evaluate, format_report, read_rows

    if client is None:
        load_env()
        client = system_one_client(AISettings.from_env())
    unreachable = ("Moteur System One injoignable : lancez « laya-serve » (voir backend/README.md, "
                   "« Lancer Laya en local »), ou vérifiez SYSTEM_ONE et ses clés dans backend/.env.")
    if not client.configured or not client.available():
        print(unreachable, file=sys.stderr)
        return 2
    rows = read_rows(path or DEFAULT_FILE)
    try:
        report = asyncio.run(evaluate(client, rows))
    except Exception as exc:  # noqa: BLE001 — moteur tombé en cours d'évaluation : message lisible
        print(f"{unreachable} ({exc})", file=sys.stderr)
        return 2
    print(format_report(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
