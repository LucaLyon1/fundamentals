/** Pied de tableau : définitions brèves et source (spec screener-table). */
export function TableFooter() {
  return (
    <footer className="table-footer">
      <dl>
        <dt>PER, EPS</dt>
        <dd>Trailing, sur les 12 derniers mois publiés ; EPS dans la devise des comptes.</dd>
        <dt>PEG</dt>
        <dd>PER rapporté à la croissance attendue des bénéfices.</dd>
        <dt>Vol.</dt>
        <dd>Volatilité historique annualisée : écart-type des rendements log journaliers × √252.</dd>
        <dt>Consensus</dt>
        <dd>Score moyen des analystes, de 1 (Strong Buy) à 5 (Strong Sell).</dd>
        <dt>Potentiel</dt>
        <dd>Écart entre l’objectif de cours moyen et la clôture.</dd>
        <dt>Clôture</dt>
        <dd>Dernière séance terminée. Montants sans conversion de devise.</dd>
      </dl>
      <p className="micro">Source : Yahoo Finance</p>
    </footer>
  )
}
