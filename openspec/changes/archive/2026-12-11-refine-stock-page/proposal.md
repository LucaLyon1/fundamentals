# Proposal

## Why

La page d'une valeur sert d'abord à juger le sous-jacent : sa solidité, sa rentabilité, puis sa croissance. Trois points nuisent à sa lecture :
- la fourchette des objectifs de cours, sous le consensus, double l'objectif et le potentiel déjà donnés dans les indicateurs ;
- la famille Marché ne compte qu'une ligne (Cap.), ce qui laisse un grand vide au-dessus des familles Dividende et Agenda, renvoyées à une seconde rangée sur un écran large ;
- la section Actualités liste tous les articles reçus, trop nombreux pour un coup d'œil.

## What Changes

- **Consensus sans fourchette des objectifs** : la section Consensus ne garde que l'évolution des votes. Le titre « Objectifs de cours » et la fourchette (axe ou liste des valeurs connues) sont retirés.
- **Marché, Dividende et Agenda réunis** : sur la page d'une valeur, DIV%, EX-DIV et Résultats rejoignent la famille Marché, sous Cap. Les familles Dividende et Agenda n'y apparaissent plus, et les quatre familles restantes tiennent sur une rangée. Le tableau des valeurs garde ses groupes de colonnes « Dividende » et « Agenda ».
- **Données approfondies réordonnées** : Bilan, Rentabilité, Croissance, puis Risque.
- **Cinq actualités** : la section Actualités ne montre que les cinq premiers articles de `news.items`, dans l'ordre servi.

## Capabilities

### New Capabilities

Aucune.

### Modified Capabilities

- `stock-page` :
  - « Indicateurs de la valeur » : DIV%, EX-DIV et Résultats dans la famille Marché ;
  - « Fourchette des objectifs » : retirée ;
  - « Données approfondies » : ordre des groupes ;
  - « Actualités » : cinq articles au plus.

## Impact

- **Frontend** :
  - `StockPage.tsx` : familles Dividende et Agenda fondues dans Marché ;
  - `ConsensusDetail.tsx` : fourchette et ses propriétés retirées ;
  - `Fundamentals.tsx` : ordre des groupes ;
  - `NewsList.tsx` : cinq articles ;
  - `app.css` : styles de la fourchette retirés ;
  - `StockPage.test.tsx` mis à jour.
- **Backend et API** : aucun changement. `targetRange` reste servi, il n'est plus affiché.
- **Documentation** : page d'une valeur dans `DESIGN.md`, nouvelle ligne dans `PLAN.md`.

## Hors périmètre

- Retirer `targetRange` de l'API ou de sa récupération.
- Changer le tableau des valeurs, le Screener ou leurs groupes de colonnes.
- Un lien « Voir plus » vers les autres actualités, ou un tri différent des articles.
- Le contenu des groupes de Données approfondies, leurs seuils et leurs couleurs.
