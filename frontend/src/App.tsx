import { useCallback, useMemo, useState } from 'react'
import {
  hasActiveFilter, NO_FILTERS, type CalendarDays, type Filters, type Match, type NewsCategory,
  type ScreenerSort, type SortOrder,
} from './api'
import { DEFAULT_SORT, currencyContext, sortKeyOf, type ColumnId, type CurrencyContext, type SortState } from './columns'
import { CorporateCalendar } from './components/CorporateCalendar'
import { FilterBar } from './components/FilterBar'
import { LoadMore } from './components/LoadMore'
import { MacroPage } from './components/MacroPage'
import { NewsPage } from './components/NewsPage'
import { ScreenerPage } from './components/ScreenerPage'
import { ScreensMenu } from './components/ScreensMenu'
import { SectorsTable } from './components/SectorsTable'
import { StockPage } from './components/StockPage'
import { StocksTable } from './components/StocksTable'
import { SummaryBand } from './components/SummaryBand'
import { TableFooter } from './components/TableFooter'
import { TabNav } from './components/TabNav'
import { TerminalPage } from './components/terminal/TerminalPage'
import { TopBar } from './components/TopBar'
import { criteriaKey, DEBOUNCE_MS, useDebounced, useScreener } from './useScreener'
import { toCriteria, type CriterionDraft } from './criteria'
import { fromCriteria, loadScreens, saveScreens, screenKey, type SavedScreen, type ScreenDef } from './screens'
import { isIndexTab, isTab, navigate, parseRoute, TABS, useRoute } from './router'
import { useIndexCalendar } from './useIndexCalendar'
import { useIndexSectors } from './useIndexSectors'
import { useIndexStocks } from './useIndexStocks'
import { useMacro } from './useMacro'
import { useMarketNews } from './useMarketNews'
import { useNavigation } from './useNavigation'
import { useTerminal, type Prefill } from './useTerminal'

interface SectorsTabProps {
  market: string
  index: string
  filters: Filters
  onClearFilters: () => void
  onOpenSector: (name: string) => void
}

/** Contenu de l'onglet Secteurs : monté seulement sur cet onglet, son interrogation s'arrête quand on le quitte. */
function SectorsTab({ market, index, filters, onClearFilters, onOpenSector }: SectorsTabProps) {
  const { data, error, retry } = useIndexSectors(market, index, filters)
  return (
    <>
      {error && <p className="topbar-error" role="alert">Données indisponibles : {error} <button type="button" onClick={retry}>Réessayer</button></p>}
      {data
        ? <SectorsTable sectors={data.sectors} filtered={hasActiveFilter(filters)} onClearFilters={onClearFilters} onOpenSector={onOpenSector} />
        : !error && <p className="empty" role="status">Chargement…</p>}
    </>
  )
}

interface CalendarTabProps {
  market: string
  index: string
  filters: Filters
  days: CalendarDays
  onDaysChange: (days: CalendarDays) => void
  currency: CurrencyContext
  onClearFilters: () => void
}

/** Contenu de l'onglet Calendrier corporate : monté seulement sur cet onglet, son interrogation s'arrête quand on le quitte. */
function CalendarTab({ market, index, filters, days, onDaysChange, currency, onClearFilters }: CalendarTabProps) {
  const { data, error, retry } = useIndexCalendar(market, index, filters, days)
  return (
    <>
      {error && <p className="topbar-error" role="alert">Données indisponibles : {error} <button type="button" onClick={retry}>Réessayer</button></p>}
      {data
        ? <CorporateCalendar data={data} days={days} onDaysChange={onDaysChange} currency={currency}
            filtered={hasActiveFilter(filters)} onClearFilters={onClearFilters} />
        : !error && <p className="empty" role="status">Chargement…</p>}
    </>
  )
}

export default function App() {
  const route = useRoute()
  // Un onglet (spec index-tabs) ; sinon, page d'une valeur. Les onglets de l'indice ont en plus synthèse et filtres.
  const onTab = isTab(route)
  const onIndexTab = isIndexTab(route)
  const onScreener = route.name === 'screener'
  const onMacro = route.name === 'macro'
  const onNews = route.name === 'news'
  const onTerminal = route.name === 'terminal'
  const macro = useMacro(onMacro)
  const [newsCategories, setNewsCategories] = useState<NewsCategory[]>([])
  const [newsMinImportance, setNewsMinImportance] = useState(3)
  const marketNews = useMarketNews(onNews, newsCategories, newsMinImportance)
  const nav = useNavigation()
  // Terminal (spec ai-terminal) : fil, canvas et tour en cours conservés au changement d'onglet.
  const terminal = useTerminal(onTerminal)
  // Passerelles : prompt et contexte préchargés, exécutés quand l'utilisateur envoie.
  const openTerminal = (prefill: Prefill) => {
    terminal.prefill(prefill)
    navigate('/terminal')
  }

  // Screener : critères, combinaison, tri et pages conservés au changement d'onglet et au passage par une valeur.
  const [drafts, setDrafts] = useState<CriterionDraft[]>([])
  const [match, setMatch] = useState<Match>('all')
  const [screenerSort, setScreenerSort] = useState<{ sort: ScreenerSort; order: SortOrder }>(
    { sort: 'marketCapEur', order: 'desc' })
  const { criteria, errors } = useMemo(() => toCriteria(drafts), [drafts])
  const sentKey = useDebounced(criteriaKey(match, criteria), DEBOUNCE_MS)
  const screener = useScreener(sentKey, screenerSort.sort, screenerSort.order, onScreener)
  const toggleScreenerSort = (sort: ScreenerSort) => setScreenerSort((s) => (
    s.sort === sort ? { sort, order: s.order === 'asc' ? 'desc' : 'asc' } : { sort, order: 'asc' }))

  // Screens (spec screener-presets) : enregistrés dans le navigateur ; le screen ouvert garde la clé de son
  // contenu, et « modifié » s'affiche tant que la clé courante en diffère.
  const [savedScreens, setSavedScreens] = useState<SavedScreen[]>(loadScreens)
  const [currentScreen, setCurrentScreen] = useState<{ id: string; name: string; key: string } | null>(null)
  const [ignoredCriteria, setIgnoredCriteria] = useState(0)
  const [storageError, setStorageError] = useState(false)
  const current = { match, criteria, sort: screenerSort.sort, order: screenerSort.order }
  const currentKey = screenKey(current)
  const persistScreens = (list: SavedScreen[]) => {
    setSavedScreens(list)
    setStorageError(!saveScreens(list))
  }
  const openScreen = (s: ScreenDef & { ignored?: number }) => {
    setDrafts(fromCriteria(s.criteria))
    setMatch(s.match)
    setScreenerSort({ sort: s.sort, order: s.order })
    setCurrentScreen({ id: s.id, name: s.name, key: screenKey(s) })
    setIgnoredCriteria(s.ignored ?? 0)
  }
  const saveScreen = (name: string, replaceId?: string) => {
    const screen: SavedScreen = { id: replaceId ?? crypto.randomUUID(), name, ...current, savedAt: new Date().toISOString() }
    persistScreens([screen, ...savedScreens.filter((s) => s.id !== screen.id)])
    setCurrentScreen({ id: screen.id, name, key: currentKey })
    setIgnoredCriteria(0)
  }
  const renameScreen = (id: string, name: string) => {
    persistScreens(savedScreens.map((s) => (s.id === id ? { ...s, name } : s)))
    if (currentScreen?.id === id) setCurrentScreen({ ...currentScreen, name })
  }
  const deleteScreen = (id: string) => {
    persistScreens(savedScreens.filter((s) => s.id !== id))
    // Le screen ouvert supprimé : ses critères restent dans le constructeur, sans nom.
    if (currentScreen?.id === id) setCurrentScreen(null)
  }
  const screenModified = currentScreen !== null && currentScreen.key !== currentKey

  const [sort, setSort] = useState<SortState>(DEFAULT_SORT)
  // Conservés au changement d'indice et au retour depuis la page d'une valeur (spec index-filters).
  const [filters, setFilters] = useState<Filters>(NO_FILTERS)
  // Horizon du calendrier : conservé au changement d'onglet, d'indice et au retour depuis une valeur (spec corporate-calendar).
  const [calendarDays, setCalendarDays] = useState<CalendarDays>(30)
  // Interrogé sur tous les onglets : il fournit la synthèse, la barre supérieure et le décompte des filtres.
  // Sur la page d'une valeur, l'indice passe à null : la liste n'est plus interrogée, mais son état
  // (données, pages, tri, filtres) est conservé pour le retour.
  // Sur le Screener aussi, l'indice passe à null : l'état de l'indice est conservé pour le retour.
  const stocks = useIndexStocks(
    nav.market?.id ?? null, onIndexTab ? nav.index?.id ?? null : null, sortKeyOf(sort.column), sort.direction, filters)
  const clearFilters = () => setFilters(NO_FILTERS)

  // Dernier onglet affiché : cible du lien de retour et des changements d'indice depuis la page d'une valeur.
  const [lastTabPath, setLastTabPath] = useState('/')
  const tabPath = onTab ? TABS.find((t) => t.route === route.name)!.path : null
  if (tabPath && tabPath !== lastTabPath) setLastTabPath(tabPath)

  // Un onglet a-t-il déjà été affiché ? Sinon, la page d'une valeur a été ouverte directement par son URL.
  const [tableSeen, setTableSeen] = useState(onTab)
  if (onTab && !tableSeen) setTableSeen(true)

  const { select } = nav
  const onStockLoaded = useCallback((market: string, indices: string[]) => {
    // Ouverture directe : le lien de retour mène au premier indice de la valeur.
    if (!tableSeen && indices[0]) select(market, indices[0])
  }, [tableSeen, select])

  // Même colonne : on inverse le sens ; autre colonne : tri croissant.
  const toggleSort = (column: ColumnId) =>
    setSort((s) => (s.column === column ? { column, direction: s.direction === 'asc' ? 'desc' : 'asc' } : { column, direction: 'asc' }))

  // Changer d'indice rouvre le dernier onglet de l'indice ; le Screener et Macro n'ont pas d'indice : Dashboard.
  const indexTabPath = isIndexTab(parseRoute(lastTabPath)) ? lastTabPath : '/'
  const backLabels: Record<string, string> = { '/screener': 'Screener', '/macro': 'Macro', '/news': 'News', '/terminal': 'Terminal' }

  return (
    <div className="app">
      <TopBar
        markets={nav.markets}
        market={nav.market}
        index={nav.index}
        data={onIndexTab ? stocks.data : null}
        error={nav.error ?? (onIndexTab ? stocks.error : onMacro ? macro.error : onNews ? marketNews.error : null)}
        onMarketChange={(id) => { nav.selectMarket(id); navigate(indexTabPath) }}
        onIndexChange={(id) => { nav.selectIndex(id); navigate(indexTabPath) }}
        onRetry={nav.error ? nav.retry : onMacro ? macro.retry : onNews ? marketNews.retry : stocks.retry}
        universe={onScreener ? { status: screener.data?.universe ?? null } : undefined}
        macro={onMacro ? { status: macro.data } : undefined}
        news={onNews ? { status: marketNews.data } : undefined}
        terminal={onTerminal ? { status: terminal.status, viewTitle: terminal.view?.title ?? null } : undefined}
      />
      {route.name === 'stock' && (
        <main>
          <StockPage ticker={route.ticker} backTo={lastTabPath}
            backLabel={backLabels[lastTabPath] ?? nav.index?.label ?? null} onLoaded={onStockLoaded}
            onAnalyzeInTerminal={(s) => openTerminal({
              prompt: `Analyse ${s.name} (${s.ticker}) : valorisation, consensus et risques`,
              context: { source: 'stock', tickers: [s.ticker] },
            })} />
        </main>
      )}
      {onScreener && (
        <main>
          <TabNav current="screener" />
          <ScreenerPage
            data={screener.data}
            error={screener.error}
            onRetry={screener.retry}
            drafts={drafts}
            match={match}
            errors={errors}
            markets={nav.markets}
            sort={screenerSort.sort}
            order={screenerSort.order}
            onDraftsChange={setDrafts}
            onMatchChange={setMatch}
            onReset={() => { setDrafts([]); setMatch('all'); setCurrentScreen(null); setIgnoredCriteria(0) }}
            onSort={toggleScreenerSort}
            onLoadMore={screener.loadMore}
            currentScreen={currentScreen && { name: currentScreen.name, modified: screenModified }}
            ignoredCriteria={ignoredCriteria}
            onAnalyzeInTerminal={(tickers) => openTerminal({
              prompt: `Compare ${tickers.join(', ')} : valorisation, croissance et risques`,
              context: { source: 'screener', tickers },
            })}
            screensMenu={
              <ScreensMenu
                saved={savedScreens}
                current={currentScreen}
                modified={screenModified}
                storageError={storageError}
                onOpen={openScreen}
                onSave={saveScreen}
                onUpdate={() => currentScreen && saveScreen(currentScreen.name, currentScreen.id)}
                onRename={renameScreen}
                onDelete={deleteScreen}
              />
            }
          />
        </main>
      )}
      {onMacro && (
        <main>
          <TabNav current="macro" />
          {macro.data
            ? <MacroPage data={macro.data} onInterpret={() => openTerminal({
                prompt: 'Interprète le régime macro actuel : taux, inflation, banques centrales et implications pour les actions',
                context: { source: 'macro', tickers: [] },
              })} />
            : !macro.error && <p className="empty" role="status">Chargement…</p>}
        </main>
      )}
      {onNews && (
        <main>
          <TabNav current="news" />
          <NewsPage
            data={marketNews.data}
            error={marketNews.error}
            categories={newsCategories}
            minImportance={newsMinImportance}
            onCategoriesChange={setNewsCategories}
            onMinImportanceChange={setNewsMinImportance}
            onRetry={marketNews.retry}
            onAnalyzeInTerminal={(item) => openTerminal({
              prompt: `Analyse l’impact de l’actualité « ${item.title} » sur les marchés`
                + (item.relatedTickers.length > 0 ? ` et sur ${item.relatedTickers.slice(0, 5).join(', ')}` : ''),
              context: { source: 'news', tickers: item.relatedTickers.slice(0, 20) },
            })}
          />
        </main>
      )}
      {onTerminal && (
        <main>
          <TabNav current="terminal" />
          <TerminalPage terminal={terminal} />
        </main>
      )}
      {onIndexTab && nav.market && nav.index && stocks.data && (
        <main>
          <SummaryBand summary={stocks.data.summary} />
          <TabNav current={route.name} />
          <FilterBar
            filters={filters}
            onChange={setFilters}
            sectors={stocks.data.sectors}
            matchCount={stocks.data.matchCount}
            total={stocks.data.total}
          />
          {route.name === 'table' && (
            <>
              <StocksTable
                stocks={stocks.data.stocks}
                refreshing={stocks.data.refreshing}
                currency={currencyContext(nav.index.currency)}
                sort={sort}
                onSort={toggleSort}
                noMatch={stocks.data.matchCount === 0}
                onClearFilters={clearFilters}
              />
              <LoadMore shown={stocks.data.stocks.length} total={stocks.data.matchCount} onLoadMore={stocks.loadMore} />
            </>
          )}
          {route.name === 'sectors' && (
            <SectorsTab
              market={nav.market.id}
              index={nav.index.id}
              filters={filters}
              onClearFilters={clearFilters}
              // Ouvre le Dashboard sur ce seul secteur ; les autres filtres restent (spec sector-overview).
              onOpenSector={(name) => setFilters((f) => ({ ...f, sectors: [name] }))}
            />
          )}
          {route.name === 'calendar' && (
            <CalendarTab
              market={nav.market.id}
              index={nav.index.id}
              filters={filters}
              days={calendarDays}
              onDaysChange={setCalendarDays}
              currency={currencyContext(nav.index.currency)}
              onClearFilters={clearFilters}
            />
          )}
          {/* Le calendrier porte sa propre mention de source. */}
          {route.name !== 'calendar' && <TableFooter />}
        </main>
      )}
    </div>
  )
}
