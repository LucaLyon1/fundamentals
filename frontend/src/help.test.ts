import { describe, expect, it } from 'vitest'
import { COLUMNS } from './columns'
import { HELP } from './help'

describe('textes des infobulles', () => {
  it('chaque colonne a une aide en deux parties non vides', () => {
    for (const c of COLUMNS) {
      expect(HELP[c.id].why.length, c.id).toBeGreaterThan(10)
      expect(HELP[c.id].choices.length, c.id).toBeGreaterThan(10)
    }
  })

  it('mentions obligatoires de la spec « Contenu des infobulles »', () => {
    expect(HELP.pe.choices).toMatch(/[Tt]railing/)
    expect(HELP.pe.choices).toMatch(/12 derniers mois publiés/)
    expect(HELP.eps.choices).toMatch(/[Tt]railing/)
    expect(HELP.eps.choices).toMatch(/devise des comptes/)
    expect(HELP.lastClose.choices).toMatch(/dernière séance terminée/)
    expect(HELP.lastClose.choices).toMatch(/« Previous Close »/)
    for (const id of ['vol10', 'vol30', 'vol50'] as const) {
      expect(HELP[id].choices).toMatch(/rendements log journaliers/)
      expect(HELP[id].choices).toMatch(/√252/)
    }
    expect(HELP.vol10.choices).toMatch(/10 derniers/)
    expect(HELP.dividendYield.choices).toMatch(/0 %/)
    expect(HELP.consensus.choices).toMatch(/1,5.*2,5.*3,5.*4,5/)
    expect(HELP.marketCap.choices).toMatch(/sans conversion/)
    expect(HELP.dayChangePct.choices).toMatch(/séance précédente/)
  })

  it('infobulle du PEG : seuils de couleur', () => {
    expect(HELP.peg.choices).toMatch(/vert foncé sous 1 ;/)
    expect(HELP.peg.choices).toMatch(/rouge à partir de 3, ou si nul ou négatif/)
  })

  it('infobulle de la volatilité 1 an : 252 séances, volatilité du pricing', () => {
    expect(HELP.vol252.choices).toMatch(/252 dernières séances/)
    expect(HELP.vol252.choices).toMatch(/comme les autres volatilités/)
    expect(HELP.vol252.why).toMatch(/pricer un produit dans l’onglet Structuration/)
  })

  it('infobulle de volatilité : non colorée', () => {
    expect(HELP.vol10.choices).toMatch(/Non colorée/)
    expect(HELP.vol10.choices).not.toMatch(/Couleur/)
  })

  it('seuils du PER et du potentiel ; rendement non coloré', () => {
    expect(HELP.pe.choices).toMatch(/neutre de 18 à 25 ;/)
    expect(HELP.dividendYield.choices).toMatch(/Non coloré./)
    expect(HELP.upside.choices).toMatch(/neutre entre −5 et \+5 %/)
    expect(HELP.upside.choices).not.toMatch(/ambre/)
  })
})
