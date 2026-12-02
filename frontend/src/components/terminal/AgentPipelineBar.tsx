import { formatNumber } from '../../format'
import { INTENT_LABELS } from '../../terminalLabels'
import { STAGES, type Stage, type Turn } from '../../useTerminal'

type StepState = 'idle' | 'active' | 'done' | 'failed' | 'stopped'

const STATE_LABELS: Record<StepState, string> = {
  idle: 'en attente', active: 'en cours', done: 'terminé', failed: 'échec', stopped: 'interrompu',
}

/** État d'une étape : passée, en cours, ou à venir ; l'étape atteinte porte l'échec ou l'interruption. */
function stepState(turn: Turn, step: Stage): StepState {
  const at = STAGES.indexOf(turn.stage)
  const index = STAGES.indexOf(step)
  if (turn.stage === 'done' || index < at) return 'done'
  if (index > at) return 'idle'
  if (turn.running) return 'active'
  return turn.error ? 'failed' : turn.stopped ? 'stopped' : 'done'
}

const seconds = (s: number | null) => (s == null ? '' : `${formatNumber(s, 1)} s`)

/**
 * Télémétrie du tour (spec ai-terminal, « Streaming SSE et retour visuel progressif ») : routage System One, données,
 * agents, sélection de l'interface, chacun avec son état et ses détails en direct.
 */
export function AgentPipelineBar({ turn, engine }: { turn: Turn; engine: string }) {
  const steps: { id: Stage; label: string; detail: string[] }[] = [
    { id: 'routing', label: `Routage ${engine}`, detail: turn.intent ? [INTENT_LABELS[turn.intent], ...turn.tickers] : [] },
    {
      id: 'data', label: 'Données',
      detail: turn.fetches.length === 0
        ? (STAGES.indexOf(turn.stage) > 1 ? ['Cache local'] : [])
        : turn.fetches.map((f) => `${f.label}${f.status === 'started' ? '…' : f.status === 'failed' ? ' : échec' : ''}`),
    },
    {
      id: 'agents', label: 'Agents',
      detail: turn.agents.length === 0
        ? (STAGES.indexOf(turn.stage) > 2 ? ['Aucun agent'] : [])
        : turn.agents.map((a) => `${a.label}${a.status === 'running' ? '…' : a.status === 'failed' ? ' : échec' : ` · ${seconds(a.seconds)}`}`),
    },
    {
      id: 'ui', label: 'Sélection UI',
      detail: turn.candidates == null ? [] : [
        `${turn.candidates} candidate${turn.candidates > 1 ? 's' : ''}`,
        ...(turn.cardIds.length > 0 ? [`${turn.cardIds.length} retenue${turn.cardIds.length > 1 ? 's' : ''}`] : []),
      ],
    },
  ]
  return (
    <ol className="term-pipeline" aria-label="Avancement du tour">
      {steps.map((s, i) => {
        const state = stepState(turn, s.id)
        return (
          <li key={s.id} className={`term-step ${state}`}>
            <span className="term-step-head">
              <span className="term-step-index num" aria-hidden="true">{i + 1}</span>
              <span className="term-step-label">{s.label}</span>
              <span className="micro term-step-state">{STATE_LABELS[state]}</span>
            </span>
            {s.detail.length > 0 && <span className="micro term-step-detail">{s.detail.join(' · ')}</span>}
          </li>
        )
      })}
    </ol>
  )
}

/** Tour terminé : la télémétrie se replie en une ligne (routage, données, agents, cartes retenues). */
export function TurnSummary({ turn, engine }: { turn: Turn; engine: string }) {
  const n = turn.cardIds.length
  const parts = [
    ...(turn.intent
      ? [`${engine} : ${INTENT_LABELS[turn.intent]}${turn.tickers.length > 0 ? ` (${turn.tickers.join(', ')})` : ''}`]
      : []),
    turn.fetches.length === 0 ? 'Cache local' : turn.fetches.map((f) => `${f.label}${f.status === 'failed' ? ' : échec' : ''}`).join(', '),
    ...turn.agents.map((a) => `${a.label} ${a.status === 'failed' ? 'échec' : seconds(a.seconds)}`.trim()),
    `${n} carte${n > 1 ? 's' : ''}${turn.candidates == null ? '' : ` retenue${n > 1 ? 's' : ''} sur ${turn.candidates}`}`,
  ]
  return <p className="micro term-summary">{parts.join(' · ')}</p>
}
