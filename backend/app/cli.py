"""Commande en ligne : python -m app.cli refresh <us|europe|asia|all|universe|macro|news>"""
import argparse
import logging
import sys

from app.cache import Cache
from app.markets import MARKETS, load_universe
from app.refresh import MacroRefresher, MarketNewsRefresher, Refresher, UniverseRefresher


def main(
    argv: list[str] | None = None,
    refresher: Refresher | None = None,
    universe_refresher: UniverseRefresher | None = None,
    macro_refresher: MacroRefresher | None = None,
    market_news_refresher: MarketNewsRefresher | None = None,
) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    refresh = sub.add_parser("refresh", help="Rafraîchit immédiatement un marché, la couche légère de l'univers, "
                                             "les données macro ou les actualités marché, "
                                             "quelle que soit la fraîcheur du cache")
    refresh.add_argument("market", choices=[m.id for m in MARKETS] + ["all", "universe", "macro", "news"])
    args = parser.parse_args(argv)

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


if __name__ == "__main__":
    sys.exit(main())
