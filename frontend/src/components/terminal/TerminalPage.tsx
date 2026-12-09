import { useMemo, type FormEvent, type KeyboardEvent } from 'react'
import { SUGGESTIONS, systemOneLabel } from '../../terminalLabels'
import type { TerminalContext } from '../../terminalTypes'
import { STAGES, type TerminalHandle } from '../../useTerminal'
import { AgentPipelineBar, TurnSummary } from './AgentPipelineBar'
import { SavedViewsMenu } from './SavedViewsMenu'
import { TerminalActionsContext, type TerminalActions } from './structuring'
import { TerminalCanvas } from './TerminalCanvas'
import { VisualLibraryMenu } from './VisualLibraryMenu'

const CONTEXT_LABELS: Record<NonNullable<TerminalContext['source']>, string> = {
  stock: 'Fiche valeur', screener: 'Screener', macro: 'Macro', news: 'News',
}

const SKELETONS = 3

/**
 * Onglet Terminal (spec ai-terminal) : à gauche les échanges précédents et le prompt ; à droite la réponse du dernier
 * tour avec sa télémétrie, puis le canvas de cartes groupées.
 */
export function TerminalPage({ terminal }: { terminal: TerminalHandle }) {
  const { state, draft, context, status, view } = terminal
  const { turn } = state
  const running = turn?.running ?? false
  const waitingForCards = running && turn !== null && turn.cardIds.length === 0 && STAGES.indexOf(turn.stage) < STAGES.indexOf('writing')
  const empty = state.cards.length === 0 && !waitingForCards
  const engine = systemOneLabel(status)
  // Le dernier échange passe en tête du canvas ; le fil de gauche ne garde que les échanges précédents.
  const lastUser = state.messages.findLastIndex((m) => m.role === 'user')
  const split = lastUser >= 0 ? lastUser : state.messages.length
  const earlier = state.messages.slice(0, split)
  const question = lastUser >= 0 ? state.messages[lastUser].content : null
  const answer = state.messages.slice(split).findLast((m) => m.role === 'assistant')?.content ?? null
  const { submit } = terminal
  const actions = useMemo<TerminalActions>(
    () => ({ submit: (text) => void submit(text), running, cards: state.cards }), [submit, running, state.cards])

  const send = (e?: FormEvent) => {
    e?.preventDefault()
    void terminal.submit()
  }
  const onKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) send(e)
  }

  return (
    <div className="term-page">
      <header className="term-head">
        <h1 className="term-title">Terminal</h1>
        {view && <span className="micro">Vue « {view.title} »</span>}
        <span className="term-head-actions">
          <SavedViewsMenu
            views={terminal.views}
            error={terminal.viewsError}
            current={view}
            canSave={state.cards.length > 0 || state.messages.length > 0}
            onRefresh={() => void terminal.refreshViews()}
            onOpen={(id) => void terminal.openView(id)}
            onSave={(title) => void terminal.saveView(title)}
            onUpdate={() => void terminal.updateView()}
            onRename={(id, title) => void terminal.renameView(id, title)}
            onDelete={(id) => void terminal.deleteView(id)}
          />
          <VisualLibraryMenu />
          <button type="button" className="filter-trigger" onClick={terminal.reset}>Nouveau canvas</button>
        </span>
      </header>

      {terminal.statusError && (
        <p className="term-notice" role="alert">
          État des moteurs IA indisponible : {terminal.statusError}
          <button type="button" className="filter-clear" onClick={terminal.retryStatus}>Réessayer</button>
        </p>
      )}
      {status && !status.ready && (
        <div className="term-notice" role="status">
          {!status.anthropicConfigured && (
            <p>Ajoutez <code>ANTHROPIC_API_KEY</code> dans <code>backend/.env</code>, puis redémarrez le serveur.</p>
          )}
          {!status.jevConfigured && (status.systemOne === 'laya'
            ? <p>Laya ne répond pas à <code>{status.layaUrl}</code> : lancez <code>laya-serve</code> (voir <code>backend/README.md</code>).</p>
            : <p>Ajoutez <code>TYPESAFE_API_KEY</code> dans <code>backend/.env</code>, puis redémarrez le serveur.</p>)}
          <button type="button" className="filter-clear" onClick={terminal.retryStatus}>Revérifier</button>
        </div>
      )}

      <div className="term-layout">
        <aside className="term-thread panel" aria-label="Conversation">
          {state.messages.length === 0
            ? <p className="empty">Posez une question sur une valeur, un secteur ou le régime macro.</p>
            : earlier.length > 0 && (
              <>
                <h2 className="group-title term-thread-title">Échanges précédents</h2>
                <ol className="term-messages">
                  {earlier.map((m, i) => (
                    <li key={i} className={`term-message ${m.role}`}>
                      <span className="micro">{m.role === 'user' ? 'Vous' : 'Terminal'}</span>
                      <p>{m.content}</p>
                    </li>
                  ))}
                </ol>
              </>
            )}

          <form className="term-prompt" onSubmit={send}>
            {context && (
              <p className="term-context micro">
                <span>
                  Contexte : {context.source ? CONTEXT_LABELS[context.source] : 'Terminal'}
                  {context.tickers.length > 0 && ` · ${context.tickers.join(', ')}`}
                </span>
                <button type="button" className="screen-action" aria-label="Retirer le contexte"
                  onClick={() => terminal.setContext(null)}>×</button>
              </p>
            )}
            <textarea
              className="term-input"
              aria-label="Demande au Terminal"
              placeholder="Ex. : Compare NVDA et AMD compte tenu des taux US"
              rows={3}
              maxLength={2000}
              value={draft}
              onChange={(e) => terminal.setDraft(e.target.value)}
              onKeyDown={onKeyDown}
            />
            <span className="term-prompt-actions">
              <span className="micro">Entrée pour envoyer, Maj + Entrée pour un saut de ligne</span>
              {running
                ? <button type="button" className="filter-trigger" onClick={terminal.stop}>Arrêter</button>
                : <button type="submit" className="filter-trigger is-on" disabled={draft.trim() === ''}>Envoyer</button>}
            </span>
          </form>
        </aside>

        <div className="term-main">
          {(question !== null || turn) && (
            <section className="term-answer panel" aria-label="Réponse">
              {question !== null && (
                <p className="term-question"><span className="micro">Vous</span>{question}</p>
              )}
              <div aria-live="polite">
                {answer !== null
                  ? <p className="term-answer-text">{answer}</p>
                  : running && <p className="micro">Réponse en cours…</p>}
              </div>
              {turn?.error && <p className="term-error" role="alert">{turn.error.message}</p>}
              {turn?.stopped && <p className="micro">Tour interrompu.</p>}
              {turn && (turn.running || turn.error || turn.stopped
                ? <AgentPipelineBar turn={turn} engine={engine} />
                : <TurnSummary turn={turn} engine={engine} />)}
            </section>
          )}
          {empty ? (
            <section className="term-empty panel" aria-label="Suggestions">
              <h2 className="section-title">Canvas vide</h2>
              <p className="empty">Les cartes de faits et d’opinion IA s’afficheront ici. Pour commencer :</p>
              <ul className="term-suggestions">
                {SUGGESTIONS.map((s) => (
                  <li key={s}>
                    <button type="button" className="news-pill" disabled={running} onClick={() => void terminal.submit(s)}>{s}</button>
                  </li>
                ))}
              </ul>
            </section>
          ) : (
            <TerminalActionsContext.Provider value={actions}>
              <TerminalCanvas
                cards={state.cards}
                currentIds={turn ? turn.cardIds : null}
                pruning={state.pruning}
                skeletons={waitingForCards ? SKELETONS : 0}
                building={turn?.building ?? []}
                onTogglePin={terminal.togglePin}
                onRemove={terminal.removeCard}
              />
            </TerminalActionsContext.Provider>
          )}
        </div>
      </div>
    </div>
  )
}
