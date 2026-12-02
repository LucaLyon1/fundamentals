import { useEffect, useId, useRef, type ReactNode } from 'react'

interface Props {
  /** Nom du menu, annoncé comme nom du groupe de choix. */
  label: string
  summary: string
  /** Le menu a une sélection : le bouton se distingue. */
  active: boolean
  open: boolean
  onOpenChange: (open: boolean) => void
  children: ReactNode
}

/**
 * Menu déroulant de filtre, motif « disclosure » (spec index-filters, « Menus déroulants ») : un bouton
 * `aria-expanded` et un panneau de cases natives, qui reste ouvert pendant les choix. Il se ferme au second
 * clic, à Échap (focus rendu au bouton) ou à un clic en dehors.
 */
export function FilterMenu({ label, summary, active, open, onOpenChange, children }: Props) {
  const rootRef = useRef<HTMLDivElement>(null)
  const buttonRef = useRef<HTMLButtonElement>(null)
  const panelId = useId()

  useEffect(() => {
    if (!open) return
    const onPointerDown = (e: Event) => {
      if (!rootRef.current?.contains(e.target as Node)) onOpenChange(false)
    }
    document.addEventListener('pointerdown', onPointerDown)
    return () => document.removeEventListener('pointerdown', onPointerDown)
  }, [open, onOpenChange])

  return (
    <div
      ref={rootRef}
      className="filter-menu"
      onKeyDown={(e) => {
        if (e.key !== 'Escape' || !open) return
        e.stopPropagation()
        onOpenChange(false)
        buttonRef.current?.focus()
      }}
    >
      <button
        ref={buttonRef}
        type="button"
        className={`filter-trigger${active ? ' is-on' : ''}`}
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => onOpenChange(!open)}
      >
        {summary}
        <svg className="filter-chevron" width="10" height="6" viewBox="0 0 10 6" aria-hidden="true">
          <path d="M1 1l4 4 4-4" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </button>
      <div id={panelId} className="filter-panel" role="group" aria-label={label} hidden={!open}>
        {children}
      </div>
    </div>
  )
}
