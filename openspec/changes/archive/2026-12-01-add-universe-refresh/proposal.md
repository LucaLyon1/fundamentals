# Proposal

## Why

Le futur Screener cherche dans l'univers complet : les 542 valeurs distinctes des trois marchés. Aujourd'hui, une valeur n'a de données que si l'utilisateur a ouvert son marché, et chaque valeur coûte environ 4 appels à Yahoo. Rafraîchir tout l'univers demanderait environ 2 200 appels, et les rafales de cet ordre déclenchent le rate-limit de Yahoo.

Des mesures faites le 30/11/2026 montrent qu'environ 30 requêtes suffisent pour les données essentielles :
- la cotation groupée renvoie les 542 valeurs en un appel, en 0,5 s ;
- les historiques groupés renvoient 20 valeurs par appel, en 0,04 s.

C'est la couche légère, premier des quatre changes du Screener.

## What Changes

- **Couche légère de tout l'univers** : un rafraîchissement qui interroge en un appel la cotation groupée de Yahoo pour les 542 valeurs, plus les taux de change de l'euro. Il récupère aussi 3 mois de clôtures par historiques groupés, par paquets de 20 valeurs.
- **Champs par valeur** :
  - devise, dernière clôture, variation du jour, capitalisation, et capitalisation convertie en euros ;
  - PER, PER prévisionnel, cours / valeur comptable, rendement du dividende ;
  - score et étiquette du consensus, prochaine date de résultats ;
  - plus haut et plus bas sur 52 semaines, avec l'écart de la clôture à ces bornes ;
  - écart de la clôture à la moyenne mobile 200 jours ;
  - volatilités 10, 30 et 50 jours ;
  - performances sur 1 et 3 mois.
- **Conversion en euros** : la capitalisation est convertie au taux du jour du rafraîchissement, et la réponse indique les taux et leur date, pour que l'interface puisse toujours l'afficher. Les pence (GBp) sont ramenés aux livres (GBP).
- **Fraîcheur** :
  - l'univers est périmé au bout de 24 h ;
  - une requête sur l'univers lance alors un rafraîchissement en arrière-plan et répond aussitôt avec le cache ;
  - un seul rafraîchissement de l'univers tourne à la fois ;
  - un échec ne vide pas le cache.
- **Nouvel endpoint** `GET /api/universe` : toutes les valeurs de l'univers, dédoublonnées, avec leurs indices et leur marché, les champs de la couche légère, les taux de change, la date du dernier rafraîchissement et `refreshing`.
- **Commande en ligne** : `python -m app.cli refresh universe` rafraîchit l'univers à la demande.
- **Contexte projet** : la règle « on ne récupère que le marché ouvert » est amendée dans `openspec/config.yaml`. La couche légère couvre tout l'univers ; la couche approfondie reste découpée.

## Capabilities

### New Capabilities
- `universe-quotes` : couche légère de l'univers complet, avec sa récupération groupée, ses champs, sa conversion en euros, sa fraîcheur et son endpoint.

### Modified Capabilities
- `market-data-refresh` : la commande de rafraîchissement forcé accepte aussi `universe`.

## Impact

- **Backend** :
  - `source_yahoo.py` : appels groupés de cotation et d'historiques, isolés comme le reste de l'accès à Yahoo ;
  - nouveau module `universe.py` : normalisation et calculs, en fonctions pures ;
  - `cache.py` : tables `universe_quotes` et `fx_rates`, et fraîcheur de l'univers ;
  - nouveau `UniverseRefresher` ;
  - `main.py` : endpoint `/api/universe` ;
  - `cli.py` : option `universe` ;
  - `models.py` ;
  - tests et fixtures enregistrées.
- **Frontend** : aucun changement. Le Screener viendra avec `add-stock-screener`.
- **Documentation** : `backend/README.md`, PLAN.md (architecture, API, feuille de route) et `openspec/config.yaml` (déjà amendé).
- **Charge sur Yahoo** : environ 30 requêtes par jour pour tout l'univers, sans parallélisme.

## Hors périmètre

- Les données approfondies (PEG, objectif et potentiel, répartition des votes, croissance, marges, ROE, dette, FCF, bêta, secteur) : change `add-deep-data-trickle`.
- L'onglet Screener et ses critères : changes `add-stock-screener` et `add-screener-presets`.
- L'usage de la couche légère par le Dashboard, les Secteurs ou le Calendrier : ils restent servis par le rafraîchissement par marché.
- Le screener de Yahoo (`/v1/finance/screener`) : il ne se limite pas à nos indices et ne renvoie pas les valeurs de ses critères.
- Un rafraîchissement planifié (cron) : le rafraîchissement se lance à la demande, quand le cache est périmé.
- La conversion en euros d'autres montants que la capitalisation : les cours et l'EPS ne se comparent pas d'une valeur à l'autre, et les ratios n'ont pas de devise.
