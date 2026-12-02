import { PAGE_SIZE } from '../config'

interface Props {
  shown: number
  total: number
  onLoadMore: () => void
}

/** Pied du tableau : bouton centré pour charger les lignes suivantes, et décompte « N sur total ». */
export function LoadMore({ shown, total, onLoadMore }: Props) {
  return (
    <div className="load-more">
      {shown < total && (
        <button type="button" onClick={onLoadMore}>Afficher {PAGE_SIZE} de plus</button>
      )}
      <span className="micro num">{shown} sur {total}</span>
    </div>
  )
}
