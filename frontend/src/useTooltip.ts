import { useId, useRef, useState, type CSSProperties } from 'react'

const TOOLTIP_WIDTH = 340
const MARGIN = 8

/**
 * Infobulle positionnée en `fixed` sous l'élément ancre et bornée à la fenêtre, pour ne pas être coupée
 * par un défilement horizontal. `open` / `close` se branchent sur survol et focus ; Échap ferme.
 */
export function useTooltip<T extends HTMLElement>() {
  const [style, setStyle] = useState<CSSProperties | null>(null)
  const anchorRef = useRef<T>(null)
  const id = useId()

  const open = () => {
    const rect = anchorRef.current?.getBoundingClientRect()
    if (!rect) return
    const left = Math.min(Math.max(rect.left, MARGIN), window.innerWidth - TOOLTIP_WIDTH - MARGIN)
    setStyle({ top: rect.bottom + 6, left: Math.max(left, MARGIN), width: TOOLTIP_WIDTH })
  }
  const close = () => setStyle(null)
  const onKeyDown = (e: { key: string }) => e.key === 'Escape' && close()

  return { anchorRef, id, open, close, onKeyDown, style }
}
