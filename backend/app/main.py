"""Application FastAPI : routes de l'API en lecture seule."""
import uuid
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import Depends, FastAPI, HTTPException, Query, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse

from app.ai_clients import AISettings, AnthropicLLMClient, LLMProvider, load_env, system_one_client

# Avant tout module qui lit l'environnement : `backend/.env` (clés IA, modèles).
load_env()

from app.cache import MACRO_KEY, MARKET_NEWS_KEY, UNIVERSE_KEY, Cache
from app.corporate_calendar import horizon, upcoming_events
from app.filtering import filter_stocks, index_sectors
from app.macro import (
    ECONOMY_GROUPS, ECONOMY_SERIES, MARKET_GROUPS, MARKET_SERIES, VALUATION_GROUPS, VALUATION_SERIES, identity_economy,
    identity_market, identity_valuation,
)
from app.macro_view import MacroViewIn, MacroViewOut, compose as compose_macro_view
from app.markets import MARKETS, Index, Universe, find_market, load_universe
from app.models import (
    IndexCalendarOut, IndexOut, IndexSectorsOut, IndexStocksOut, MarketNewsItemOut, MarketNewsOut, MarketOut,
    NewsCategory, NewsTickerOut, RecommendationLabel, RevisionsOut, StockPageOut, StockSnapshot, DeepCoverageOut, EconomyGroupOut, MacroOut, MarketGroupOut, ValuationGroupOut,
    ScreenerOut, ScreenerPoint, ScreenerQuery, SearchResultOut, TerminalStreamRequest, UniverseOut, UniverseStatusOut,
)
from app.basket_data import BasketData
from app.news import NewsFetcher
from app.product_diagnosis import MONTE_CARLO_PATHS
from app.product_optimizer import check as check_objective, translate as translate_objective
from app.product_service import (
    HORIZONS, BacktestCommentaryOut, BacktestIn, BacktestOut, ContributionOut, FieldError, OptimizeIn, OptimizeOut, backtest_commentary,
    normalize_tickers, MonteCarloIn, MonteCarloOut, ProductConfigOut, ProductDiagnosisOut, ProductPriceIn, ProductPriceOut,
    SENSITIVITY_PARAMS, ProductService, ReportIn, SensitivityIn, SensitivityOut, SuggestionsIn, SuggestionsOut, field_errors,
    product_config,
)
from app import product_report
from app.structurer import ARCHETYPE_LABELS, FIELD_LABELS, resolve_terms
from app.revisions import month_score_change_pct, vote_changes
from app.refresh import MacroRefresher, MarketNewsRefresher, Refresher, UniverseRefresher, utcnow
from app.screener import screen, screener_rows, sort_rows
from app.screener_agent import ScreenerAgentIn, ScreenerAgentOut, screen_indices, to_query, translate
from app.sectors import sector_stats
from app.snapshot import identity_snapshot
from app.sorting import SortKey, SortOrder, sort_stocks
from app.suggestions import INDEX_CANDIDATES
from app.summary import index_summary
from app.terminal_service import TerminalService, sse
from app.theme_basket import ThemeIn, ThemeOut, pick_theme
from app.terminal_tools import TerminalTools
from app.ticker_search import SearchUnavailable, TickerSearch
from app.terminal_ui import (
    TerminalStatusOut, TerminalViewIn, TerminalViewOut, TerminalViewPatch, TerminalViewSummaryOut, dump_card,
)
from app.trickle import DeepTrickle, settings_from_env
from app.universe import identity_quote, members as universe_members
from app.visual_library import SPECIALISTS, BuiltinTemplateError, VisualTemplate

STALE_AFTER = timedelta(hours=24)
MARKET_NEWS_STALE_AFTER = timedelta(hours=2)
# Date du jour du calendrier corporate : celle de l'utilisateur, en France (design de add-corporate-calendar).
CALENDAR_TZ = ZoneInfo("Europe/Paris")
# Horizons proposés par l'onglet Calendrier corporate, en jours.
CALENDAR_HORIZONS = (7, 30, 90)


@dataclass(frozen=True)
class StockFilters:
    """Recherche et filtres simples d'une liste d'indice (spec index-filters)."""
    q: str | None
    sectors: list[str]
    labels: list[RecommendationLabel]
    positive_upside: bool

    def apply(self, stocks: list[StockSnapshot]) -> list[StockSnapshot]:
        return filter_stocks(stocks, self.q, self.sectors, self.labels, self.positive_upside)


def stock_filters(
    q: str | None = Query(None, max_length=100),
    sector: list[str] = Query([]),
    consensus: list[RecommendationLabel] = Query([]),
    positive_upside: bool = Query(False, alias="positiveUpside"),
) -> StockFilters:
    """Dépendance commune aux endpoints de liste d'un indice."""
    return StockFilters(q, sector, consensus, positive_upside)


@dataclass(frozen=True)
class IndexList:
    """Liste complète d'un indice, dans l'ordre de l'indice, et sa fraîcheur."""
    market_id: str
    index: Index
    last_refreshed_at: datetime | None
    stocks: list[StockSnapshot]


def create_app(
    universe: Universe | None = None,
    cache: Cache | None = None,
    refresher: Refresher | None = None,
    clock: Callable[[], datetime] = utcnow,
    news_fetcher: NewsFetcher | None = None,
    universe_refresher: UniverseRefresher | None = None,
    trickle: DeepTrickle | None = None,
    macro_refresher: MacroRefresher | None = None,
    market_news_refresher: MarketNewsRefresher | None = None,
    ai_settings: AISettings | None = None,
    terminal: TerminalService | None = None,
    ticker_search: TickerSearch | None = None,
    products: ProductService | None = None,
    llm: LLMProvider | None = None,
) -> FastAPI:
    universe = universe or load_universe()
    cache = cache or Cache()
    refresher = refresher or Refresher(universe, cache)
    news_fetcher = news_fetcher or NewsFetcher(cache)
    universe_refresher = universe_refresher or UniverseRefresher(universe, cache)
    macro_refresher = macro_refresher or MacroRefresher(cache)
    market_news_refresher = market_news_refresher or MarketNewsRefresher(universe, cache)
    ai_settings = ai_settings or AISettings.from_env()
    ticker_search = ticker_search or TickerSearch(cache, {c.ticker for _, c in universe_members(universe)})
    products = products or ProductService(BasketData(universe, cache, clock=clock))
    llm = llm or AnthropicLLMClient(ai_settings.anthropic_api_key, ai_settings.fast_model, ai_settings.reasoning_model)
    if terminal is None:
        terminal = TerminalService(TerminalTools(universe, cache, refresher, clock=clock), system_one_client(ai_settings),
                                   llm, clock=clock)
    if trickle is None:
        enabled, interval = settings_from_env()
        trickle = DeepTrickle(universe, cache, refresher, interval=interval, enabled=enabled, clock=clock)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        # Le compte-gouttes vit avec le serveur (un seul par processus, y compris avec --reload).
        trickle.start()
        yield
        trickle.stop()

    app = FastAPI(title="Fundamentals API", lifespan=lifespan)

    def ensure_fresh(market_id: str) -> datetime | None:
        """Lance le rafraîchissement du marché en arrière-plan s'il est périmé ; renvoie sa date de fraîcheur."""
        last = cache.last_refreshed_at(market_id)
        if last is None or clock() - last > STALE_AFTER:
            refresher.start_background(market_id)
        return last

    def ensure_universe_fresh() -> datetime | None:
        """Même règle pour la couche légère de l'univers (spec universe-quotes)."""
        last = cache.last_refreshed_at(UNIVERSE_KEY)
        if last is None or clock() - last > STALE_AFTER:
            universe_refresher.start_background()
        return last

    def ensure_macro_fresh() -> datetime | None:
        """Même règle pour les données macro (spec macro-dashboard)."""
        last = cache.last_refreshed_at(MACRO_KEY)
        if last is None or clock() - last > STALE_AFTER:
            macro_refresher.start_background()
        return last

    def ensure_market_news_fresh() -> datetime | None:
        """Fraîcheur de 2 h pour les actualités marché (spec market-news)."""
        last = cache.last_refreshed_at(MARKET_NEWS_KEY)
        if last is None or clock() - last > MARKET_NEWS_STALE_AFTER:
            market_news_refresher.start_background()
        return last

    def index_list(market_id: str, index_id: str) -> IndexList:
        """Dépendance commune : 404 si l'indice n'appartient pas au marché, rafraîchissement si périmé, liste complète."""
        market = find_market(market_id)
        if market is None:
            raise HTTPException(404, f"Marché inconnu : {market_id}")
        index = next((i for i in market.indices if i.id == index_id), None)
        if index is None:
            raise HTTPException(404, f"L'indice {index_id} n'appartient pas au marché {market_id}")
        last = ensure_fresh(market_id)
        cached = cache.read_market(market_id)
        members = universe.market_members[market_id]
        stocks = [cached.get(t) or identity_snapshot(members[t]) for t in universe.index_members[index_id]]
        return IndexList(market_id, index, last, stocks)

    @app.get("/api/markets", response_model=list[MarketOut])
    def list_markets() -> list[MarketOut]:
        return [
            MarketOut(
                id=m.id,
                label=m.label,
                indices=[IndexOut(id=i.id, label=i.label, count=len(universe.index_members[i.id]), currency=i.currency) for i in m.indices],
            )
            for m in MARKETS
        ]

    @app.get("/api/markets/{market_id}/indices/{index_id}/stocks", response_model=IndexStocksOut)
    def list_stocks(
        listing: Annotated[IndexList, Depends(index_list)],
        filters: Annotated[StockFilters, Depends(stock_filters)],
        offset: int = Query(0, ge=0),
        limit: int | None = Query(None, ge=1, le=500),
        sort: SortKey | None = None,
        order: SortOrder = "asc",
    ) -> IndexStocksOut:
        # Volatilité 1 an reprise de la couche légère (spec stock-snapshot) : les fiches n'ont que 6 mois d'historique.
        quotes = cache.read_universe()
        stocks = [s.model_copy(update={"vol252": quotes[s.ticker].vol252 if s.ticker in quotes else None})
                  for s in listing.stocks]
        close_dates = [s.last_close_date for s in stocks if s.last_close_date is not None]
        # Métadonnées sur tout l'indice, avant le filtre ; puis filtre, tri et découpe.
        matched = filters.apply(stocks)
        if sort is not None:
            matched = sort_stocks(matched, sort, order)
        page = matched[offset:offset + limit if limit is not None else None]
        # Variation du score sur un mois, calculée à la lecture sur les votes en cache, comme les révisions.
        details = cache.read_details_of(listing.market_id, [s.ticker for s in page])
        page = [s.model_copy(update={"recommendation_score_change_pct": month_score_change_pct(
            details[s.ticker].consensus_trend if s.ticker in details else None)}) for s in page]
        return IndexStocksOut(
            market=listing.market_id,
            index=listing.index.id,
            last_refreshed_at=listing.last_refreshed_at,
            refreshing=refresher.is_refreshing(listing.market_id),
            total=len(stocks),
            ok_count=sum(s.data_status == "ok" for s in stocks),
            last_close_date=max(close_dates, default=None),
            summary=index_summary(stocks),
            sectors=index_sectors(stocks),
            match_count=len(matched),
            stocks=page,
        )

    @app.get("/api/markets/{market_id}/indices/{index_id}/sectors", response_model=IndexSectorsOut)
    def list_sectors(
        listing: Annotated[IndexList, Depends(index_list)],
        filters: Annotated[StockFilters, Depends(stock_filters)],
    ) -> IndexSectorsOut:
        return IndexSectorsOut(
            market=listing.market_id,
            index=listing.index.id,
            refreshing=refresher.is_refreshing(listing.market_id),
            sectors=sector_stats(listing.stocks, filters.apply(listing.stocks), listing.index.currency),
        )

    @app.get("/api/markets/{market_id}/indices/{index_id}/calendar", response_model=IndexCalendarOut)
    def list_calendar(
        listing: Annotated[IndexList, Depends(index_list)],
        filters: Annotated[StockFilters, Depends(stock_filters)],
        days: int = 30,
    ) -> IndexCalendarOut:
        # Un `Literal[7, 30, 90]` refuserait la chaîne « 7 » de la query : on valide l'entier à la main.
        if days not in CALENDAR_HORIZONS:
            raise HTTPException(422, f"Horizon invalide : {days} (attendu : 7, 30 ou 90)")
        today = clock().astimezone(CALENDAR_TZ).date()
        first, last = horizon(today, days)
        return IndexCalendarOut(
            market=listing.market_id,
            index=listing.index.id,
            refreshing=refresher.is_refreshing(listing.market_id),
            from_=first,
            to=last,
            events=upcoming_events(filters.apply(listing.stocks), today, days),
        )

    @app.get("/api/stocks/{ticker}", response_model=StockPageOut)
    def stock_page(ticker: str) -> StockPageOut:
        market_id = next((m for m, members in universe.market_members.items() if ticker in members), None)
        if market_id is None:
            raise HTTPException(404, f"Valeur inconnue : {ticker}")
        constituent = universe.market_members[market_id][ticker]
        last = ensure_fresh(market_id)
        stock = cache.read_market(market_id).get(ticker) or identity_snapshot(constituent)
        record = cache.read_details(market_id, ticker)
        return StockPageOut(
            market=market_id,
            indices=list(constituent.indices),
            last_refreshed_at=last,
            refreshing=refresher.is_refreshing(market_id),
            stock=stock,
            history=record.history if record else [],
            details=record.details if record else None,
            consensus_trend=record.consensus_trend if record else None,
            target_range=record.target_range if record else None,
            news=news_fetcher.news_for(ticker),
            revisions=RevisionsOut(votes=vote_changes(record.consensus_trend if record else None)),
        )

    @app.get("/api/universe", response_model=UniverseOut)
    def list_universe() -> UniverseOut:
        last = ensure_universe_fresh()
        cached = cache.read_universe()
        stocks = [cached.get(c.ticker) or identity_quote(market, c) for market, c in universe_members(universe)]
        return UniverseOut(
            last_refreshed_at=last,
            refreshing=universe_refresher.is_refreshing(),
            total=len(stocks),
            ok_count=sum(s.data_status == "ok" for s in stocks),
            fx=cache.read_fx(),
            deep=DeepCoverageOut(fresh=trickle.fresh_count(), total=len(stocks), running=trickle.running),
            stocks=stocks,
        )

    @app.post("/api/screener", response_model=ScreenerOut)
    def run_screener(query: ScreenerQuery) -> ScreenerOut:
        last = ensure_universe_fresh()
        rows = screener_rows(universe, cache.read_universe(), cache.read_all_snapshots(), cache.read_all_details())
        matched, missing = screen(rows, query.match, query.criteria)
        points = None
        if query.view == "points":  # toutes les valeurs retenues, sans tri ni pagination
            points = [ScreenerPoint(ticker=r.ticker, name=r.name, peg=r.peg, vol252=r.vol252) for r in matched]
        else:
            matched = sort_rows(matched, query.sort, query.order)
        return ScreenerOut(
            total=len(rows),
            match_count=len(matched),
            missing_data=missing,
            universe=UniverseStatusOut(
                last_refreshed_at=last,
                refreshing=universe_refresher.is_refreshing(),
                fx=cache.read_fx(),
                deep=DeepCoverageOut(fresh=trickle.fresh_count(), total=len(rows), running=trickle.running),
            ),
            stocks=[] if points is not None else matched[query.offset:query.offset + query.limit],
            points=points,
        )

    @app.post("/api/screener/agent", response_model=ScreenerAgentOut)
    async def screener_agent(request: ScreenerAgentIn) -> ScreenerAgentOut:
        """Phrase traduite par l'IA en critères vérifiés (actions) ou filtre des grands indices (spec screener-agent)."""
        out = await translate(llm, request.text)
        if isinstance(out, str):
            return ScreenerAgentOut(available=False, reason=out)
        query, unsupported = to_query(out)
        base = ScreenerAgentOut(available=True, universe=out.universe, understood=out.understood, unsupported=unsupported)
        if out.universe == "stocks":
            return base.model_copy(update={"query": query})
        rows, missing = await run_in_threadpool(products.index_rows)
        return base.model_copy(update={"indices": screen_indices(rows, query), "index_total": len(INDEX_CANDIDATES),
                                       "index_missing": missing})

    @app.post("/api/products/theme", response_model=ThemeOut)
    async def products_theme(request: ThemeIn) -> ThemeOut:
        """Valeurs de l'univers choisies par l'IA pour un thème, vérifiées contre l'univers (spec theme-basket)."""
        rows = screener_rows(universe, cache.read_universe(), cache.read_all_snapshots(), cache.read_all_details())
        return await pick_theme(llm, request.text, rows)

    @app.get("/api/search", response_model=list[SearchResultOut])
    def search(q: str = Query("", max_length=100)) -> list[SearchResultOut]:
        """Actions trouvées par Yahoo Finance (spec ticker-search) ; 503 si Yahoo ne répond pas."""
        try:
            return ticker_search.search(q)
        except SearchUnavailable:
            raise HTTPException(status_code=503, detail="Recherche indisponible, réessayez")

    @app.get("/api/products/config", response_model=ProductConfigOut)
    def products_config() -> ProductConfigOut:
        """Bornes et défauts des paramètres du formulaire de l'onglet Structuration (spec product-builder)."""
        return product_config()

    @app.post("/api/products/price", response_model=ProductPriceOut)
    def products_price(request: ProductPriceIn) -> ProductPriceOut:
        """Coupon au pair, valeur au coupon saisi et échéancier d'un produit ; 422 qui nomme les champs en cause."""
        errors = field_errors(request.params, request.tickers)
        if errors:
            raise HTTPException(status_code=422, detail=[e.model_dump(by_alias=True) for e in errors])
        return products.price(request)

    @app.post("/api/products/contribution", response_model=ContributionOut)
    def products_contribution(request: ProductPriceIn) -> ContributionOut:
        """Apport de chaque valeur au produit (spec basket-contribution) ; mêmes erreurs que le calcul."""
        errors = field_errors(request.params, request.tickers)
        if errors:
            raise HTTPException(status_code=422, detail=[e.model_dump(by_alias=True) for e in errors])
        return products.contribution(request)

    @app.post("/api/products/diagnosis", response_model=ProductDiagnosisOut)
    def products_diagnosis(request: ProductPriceIn) -> ProductDiagnosisOut:
        """Diagnostic du produit sur la simulation de référence (spec product-diagnosis) ; mêmes erreurs que le calcul."""
        errors = field_errors(request.params, request.tickers)
        if errors:
            raise HTTPException(status_code=422, detail=[e.model_dump(by_alias=True) for e in errors])
        return products.diagnosis(request)

    @app.post("/api/products/monte-carlo", response_model=MonteCarloOut)
    def products_monte_carlo(request: MonteCarloIn) -> MonteCarloOut:
        """Monte Carlo à la demande, par blocs de 5 000 trajectoires (spec product-monte-carlo)."""
        errors = field_errors(request.params, request.tickers)
        if request.paths not in MONTE_CARLO_PATHS:
            errors.append(FieldError(field="paths", message="trajectoires : 5 000, 20 000 ou 50 000"))
        if errors:
            raise HTTPException(status_code=422, detail=[e.model_dump(by_alias=True) for e in errors])
        return products.monte_carlo(request)

    @app.post("/api/products/sensitivity", response_model=SensitivityOut)
    def products_sensitivity(request: SensitivityIn) -> SensitivityOut:
        """Matrice de sensibilité du coupon au pair (spec product-sensitivity) ; 422 par champ."""
        errors = field_errors(request.params, request.tickers)
        if request.column == request.row:
            errors.append(FieldError(field="column", message="axe des colonnes : pas le paramètre des lignes"))
        archetype = request.params.archetype or "autocall_phoenix"
        if archetype in SENSITIVITY_PARAMS:
            errors += [FieldError(field=f, message=f"{ARCHETYPE_LABELS[archetype]} : pas de {FIELD_LABELS[axis]}")
                       for f, axis in (("row", request.row), ("column", request.column))
                       if axis != "vol" and axis not in SENSITIVITY_PARAMS[archetype]]
        if errors:
            raise HTTPException(status_code=422, detail=[e.model_dump(by_alias=True) for e in errors])
        return products.sensitivity(request)

    def backtest_request(request: BacktestIn) -> None:
        errors = field_errors(request.params, request.tickers)
        if request.horizon not in HORIZONS:
            errors.append(FieldError(field="horizon", message="horizon : 5, 10 ou 20 ans, ou max"))
        if errors:
            raise HTTPException(status_code=422, detail=[e.model_dump(by_alias=True) for e in errors])

    @app.post("/api/products/backtest", response_model=BacktestOut)
    def products_backtest(request: BacktestIn) -> BacktestOut:
        """Backtest roulé du produit (spec product-backtest) ; 422 par champ."""
        backtest_request(request)
        return products.backtest(request)

    @app.post("/api/products/backtest/commentary", response_model=BacktestCommentaryOut)
    async def products_backtest_commentary(request: BacktestIn) -> BacktestCommentaryOut:
        """Commentaire IA du backtest, recalculé par le serveur : jamais sur des chiffres envoyés par le client."""
        backtest_request(request)
        return await backtest_commentary(llm, await run_in_threadpool(products.backtest, request))

    @app.post("/api/products/optimize", response_model=OptimizeOut)
    async def products_optimize(request: OptimizeIn) -> OptimizeOut:
        """Objectif traduit par l'IA, vérifié, puis recherche sur grille (spec product-optimizer) ; 422 par champ."""
        errors = field_errors(request.params, request.tickers)
        if errors:
            raise HTTPException(status_code=422, detail=[e.model_dump(by_alias=True) for e in errors])
        terms, _ = resolve_terms(request.params, max(1, len(normalize_tickers(request.tickers))))
        allowed = SENSITIVITY_PARAMS.get(terms.archetype, ())
        spec = await translate_objective(llm, request.objective, terms, allowed)
        if isinstance(spec, str):
            return OptimizeOut(available=False, reason=spec)
        base = OptimizeOut(available=True, understood=spec.understood)
        checked = check_objective(spec, terms, allowed)
        if isinstance(checked, tuple):
            return base.model_copy(update={"error": checked[0], "unsupported": checked[1]})
        return await run_in_threadpool(products.optimize, request, checked, base)

    @app.post("/api/products/suggestions", response_model=SuggestionsOut)
    def products_suggestions(request: SuggestionsIn) -> SuggestionsOut:
        """Suggestions de sous-jacents à ajouter au panier (spec underlying-suggestions) ; 422 par la validation."""
        return products.suggestions(request)

    @app.post("/api/products/report", response_class=Response,
              responses={200: {"content": {"application/pdf": {}}}})
    def products_report(request: ReportIn) -> Response:
        """Rapport PDF du produit (spec product-report) : 422 pour un produit invalide, 503 sans navigateur de rendu."""
        errors = field_errors(request.params, request.tickers)
        if request.paths is not None and request.paths not in MONTE_CARLO_PATHS:
            errors.append(FieldError(field="paths", message="trajectoires : 5 000, 20 000 ou 50 000"))
        if request.horizon not in HORIZONS:
            errors.append(FieldError(field="horizon", message="horizon : 5, 10 ou 20 ans, ou max"))
        if errors:
            raise HTTPException(status_code=422, detail=[e.model_dump(by_alias=True) for e in errors])
        parts = products.report_parts(request, request.paths, request.horizon)
        if parts.price.error:
            raise HTTPException(status_code=422, detail=f"Produit impossible à calculer : {parts.price.error}")
        try:
            pdf, name = product_report.product_report(parts)
        except product_report.ReportUnavailable as e:
            raise HTTPException(status_code=503, detail=f"Génération du PDF indisponible : {e}")
        return Response(content=pdf, media_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="{name}"'})

    @app.post("/api/macro/view", response_model=MacroViewOut)
    async def macro_view(request: MacroViewIn) -> MacroViewOut:
        """Phrase traduite par l'IA en cartes du catalogue de l'onglet Macro (spec macro-composer)."""
        return await compose_macro_view(llm, request.text)

    @app.get("/api/macro", response_model=MacroOut)
    def macro() -> MacroOut:
        last = ensure_macro_fresh()
        markets, economy, valuation = cache.read_macro()
        return MacroOut(
            last_refreshed_at=last,
            refreshing=macro_refresher.is_refreshing(),
            valuation=[
                ValuationGroupOut(id=group, label=label, series=[
                    valuation.get(d.id) or identity_valuation(d) for d in VALUATION_SERIES if d.group == group])
                for group, label in VALUATION_GROUPS.items()
            ],
            markets=[
                MarketGroupOut(id=group, label=label, series=[
                    markets.get(d.id) or identity_market(d) for d in MARKET_SERIES if d.group == group])
                for group, label in MARKET_GROUPS.items()
            ],
            economy=[
                EconomyGroupOut(id=group, label=label, series=[
                    economy.get(d.id) or identity_economy(d) for d in ECONOMY_SERIES if d.group == group])
                for group, label in ECONOMY_GROUPS.items()
            ],
        )

    @app.get("/api/news", response_model=MarketNewsOut)
    def market_news(
        category: list[NewsCategory] = Query([]),
        min_importance: int = Query(3, ge=1, le=5, alias="minImportance"),
        limit: int = Query(30, ge=1, le=100),
    ) -> MarketNewsOut:
        last = ensure_market_news_fresh()
        all_items = cache.read_market_news()
        filtered = [
            item for item in all_items
            if item.importance >= min_importance and (not category or item.category in category)
        ]
        return MarketNewsOut(
            last_refreshed_at=last,
            refreshing=market_news_refresher.is_refreshing(),
            total_count=len(all_items),
            match_count=len(filtered),
            items=with_ticker_quotes(filtered[:limit]),
        )

    def with_ticker_quotes(items: list[MarketNewsItemOut]) -> list[MarketNewsItemOut]:
        """Joint aux articles la cotation du jour de leurs valeurs liées (couche légère de l'univers)."""
        if not any(item.related_tickers for item in items):
            return items
        quotes = cache.read_universe()
        names = {c.ticker: c.name for _, c in universe_members(universe)}
        out: list[MarketNewsItemOut] = []
        for item in items:
            tickers = []
            for t in item.related_tickers:
                q = quotes.get(t)
                tickers.append(NewsTickerOut(
                    ticker=t,
                    name=q.name if q else names.get(t, t),
                    currency=q.currency if q else None,
                    last_close=q.last_close if q else None,
                    day_change_pct=q.day_change_pct if q else None,
                ))
            out.append(item.model_copy(update={"tickers": tickers}))
        return out

    # --- Terminal (spec ai-terminal) ----------------------------------------------------

    @app.get("/api/terminal/status", response_model=TerminalStatusOut)
    def terminal_status() -> TerminalStatusOut:
        anthropic, system_one = terminal.llm.configured, terminal.jev.available()
        return TerminalStatusOut(
            anthropic_configured=anthropic, jev_configured=system_one, ready=anthropic and system_one,
            fast_model=ai_settings.fast_model, reasoning_model=ai_settings.reasoning_model,
            jev_model=ai_settings.system_one_model, system_one=ai_settings.system_one,
            laya_url=ai_settings.laya_url if ai_settings.system_one == "laya" else None,
        )

    @app.post("/api/terminal/stream")
    def terminal_stream(request: TerminalStreamRequest) -> StreamingResponse:
        async def events() -> AsyncIterator[str]:
            async for event in terminal.run_turn(request):
                yield sse(event)

        return StreamingResponse(events(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    def view_out(view_id: str) -> TerminalViewOut:
        record = cache.read_terminal_view(view_id)
        if record is None:
            raise HTTPException(404, f"Vue inconnue : {view_id}")
        return TerminalViewOut(id=record.id, title=record.title, created_at=record.created_at,
                               updated_at=record.updated_at, **record.payload)

    def view_payload(messages, cards) -> dict:
        return {"messages": [m.model_dump(mode="json") for m in messages], "cards": [dump_card(c) for c in cards]}

    @app.get("/api/terminal/views", response_model=list[TerminalViewSummaryOut])
    def list_terminal_views() -> list[TerminalViewSummaryOut]:
        return [TerminalViewSummaryOut(id=v.id, title=v.title, created_at=v.created_at, updated_at=v.updated_at)
                for v in cache.list_terminal_views()]

    @app.post("/api/terminal/views", response_model=TerminalViewOut, status_code=201)
    def create_terminal_view(view: TerminalViewIn) -> TerminalViewOut:
        view_id = uuid.uuid4().hex[:12]
        cache.create_terminal_view(view_id, view.title, view_payload(view.messages, view.cards), clock())
        return view_out(view_id)

    @app.get("/api/terminal/views/{view_id}", response_model=TerminalViewOut)
    def read_terminal_view(view_id: str) -> TerminalViewOut:
        return view_out(view_id)

    @app.patch("/api/terminal/views/{view_id}", response_model=TerminalViewOut)
    def update_terminal_view(view_id: str, patch: TerminalViewPatch) -> TerminalViewOut:
        current = view_out(view_id)
        payload = None
        if patch.messages is not None or patch.cards is not None:
            payload = view_payload(patch.messages if patch.messages is not None else current.messages,
                                   patch.cards if patch.cards is not None else current.cards)
        cache.update_terminal_view(view_id, clock(), title=patch.title, payload=payload)
        return view_out(view_id)

    @app.delete("/api/terminal/views/{view_id}", status_code=204)
    def delete_terminal_view(view_id: str) -> Response:
        if not cache.delete_terminal_view(view_id):
            raise HTTPException(404, f"Vue inconnue : {view_id}")
        return Response(status_code=204)

    # --- Bibliothèque des visuels des spécialistes (spec agent-visuals) -------------------

    @app.get("/api/terminal/visuals/templates", response_model=list[VisualTemplate])
    def list_visual_templates() -> list[VisualTemplate]:
        return [t for agent in SPECIALISTS for t in terminal.library.templates(agent)]

    @app.post("/api/terminal/visuals/templates/{template_id}/keep", response_model=VisualTemplate)
    def keep_visual_template(template_id: str) -> VisualTemplate:
        try:
            return terminal.library.keep(template_id)
        except KeyError:
            raise HTTPException(404, f"Modèle inconnu : {template_id}") from None

    @app.delete("/api/terminal/visuals/templates/{template_id}", status_code=204)
    def delete_visual_template(template_id: str) -> Response:
        try:
            terminal.library.remove(template_id)
        except BuiltinTemplateError:
            raise HTTPException(409, "Un modèle intégré ne se retire pas.") from None
        except KeyError:
            raise HTTPException(404, f"Modèle inconnu : {template_id}") from None
        return Response(status_code=204)

    return app


app = create_app()
