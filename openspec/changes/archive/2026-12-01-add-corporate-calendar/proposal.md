# Proposal

## Why

Les dates de résultats et de détachement du dividende figurent déjà dans le Dashboard, mais une colonne par valeur ne dit pas ce qui arrive cette semaine sur l'indice. Pour préparer une publication ou un détachement, l'utilisateur doit trier deux colonnes et parcourir les pages. C'est l'étape 5 de la feuille de route, « Calendrier corporate ». Elle devient le troisième onglet de l'écran d'un indice.

## What Changes

- **Onglet « Calendrier corporate »**, troisième onglet, à l'URL `/calendrier`.
- **Liste chronologique des événements à venir** de l'indice, regroupés par jour :
  - publications de résultats (`nextEarningsDate`) ;
  - détachements de dividende (`exDividendDate`), seulement si la date est à venir.
- **Horizon** au choix : 7, 30 ou 90 jours, 30 par défaut. Il est conservé quand on change d'onglet ou d'indice.
- **Une ligne par événement** :
  - Société et ticker, avec un lien vers la page de la valeur ;
  - Secteur ;
  - type d'événement ;
  - Cap., Consensus, Potentiel et DIV%, au rendu du Dashboard.

  Dans un jour, les lignes sont classées par capitalisation décroissante.
- **En-tête de chaque jour** : « Aujourd'hui », « Demain » ou le jour de la semaine, puis la date, et l'écart en jours en micro.
- **Filtres** : la barre de filtres commune s'applique. Le calendrier ne montre que les événements des valeurs retenues.
- **Nouvel endpoint** `GET /api/markets/{market}/indices/{index}/calendar`, avec `days` et les paramètres de filtre.
- **Retour** : depuis la page d'une valeur ouverte depuis le calendrier, le lien de retour ramène au calendrier, grâce au mécanisme de `add-tabs-sectors`.

## Capabilities

### New Capabilities
- `corporate-calendar` : événements à venir d'un indice (résultats et ex-dividende), côté API et dans l'onglet Calendrier corporate.

### Modified Capabilities
- `index-tabs` (créée par `add-tabs-sectors`) : troisième onglet et URL `/calendrier`.

## Impact

- **Backend** :
  - `main.py` : nouvel endpoint, qui réutilise les dépendances de liste et de filtres de `add-tabs-sectors` ;
  - nouveau module pur `calendar.py` ;
  - `models.py` ;
  - nouveaux tests.
- **Frontend** :
  - `router.ts` : route `calendar` ;
  - `TabNav` ;
  - nouveaux composants `CorporateCalendar` et `useIndexCalendar` ;
  - `App.tsx` : état de l'horizon ;
  - `app.css`.
- **Documentation** : DESIGN.md (onglet Calendrier corporate) et PLAN.md (API, feuille de route, avec l'étape 5 faite).
- **Données** : aucun appel Yahoo supplémentaire. On n'utilise que les dates déjà en cache.
- **Dépendance** : `add-search-filters`, puis `add-tabs-sectors`, doivent être implémentés et archivés avant ce change.

## Hors périmètre

- Les événements passés, et les dates de détachement antérieures à aujourd'hui.
- Les autres événements corporate : assemblées générales, splits, paiement du dividende, journées investisseurs. Yahoo ne les fournit pas de façon fiable via les données en cache.
- Le montant du dividende détaché et le consensus d'EPS attendu pour la publication.
- La vue en grille mensuelle, l'export iCal et les rappels ou notifications.
- Un filtre par type d'événement, au-delà de la barre de filtres commune.
- L'heure de publication (avant ou après l'ouverture), que Yahoo ne fournit pas dans les données en cache.
