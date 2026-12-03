# Proposal

## Why

La page d'une valeur montre le niveau du consensus (score, votes des 4 derniers mois, objectifs de cours), mais pas son mouvement. Or ce qui fait bouger un titre, c'est souvent la « dérivée seconde » : les analystes qui relèvent ou abaissent leur opinion, leur objectif de cours ou leurs estimations de BPA. Aujourd'hui, l'utilisateur doit comparer de tête quatre barres de votes, et il ne voit ni les actions des courtiers ni les révisions de BPA.

## What Changes

- Nouvelle section **Révisions des analystes** sur la page d'une valeur, entre « Graphique et consensus » et « Données approfondies ». Elle montre des variations (pas d'accélération), en trois groupes :
  - **Votes** : variation des votes Buy / Hold / Sell et du score moyen depuis −1 mois et depuis −3 mois, calculée sur `consensusTrend` déjà en cache.
  - **Actions des courtiers** : sur 30 et 90 jours, le nombre de relèvements, d'abaissements, d'initiations et de maintiens d'opinion, et d'objectifs de cours relevés ou abaissés. Puis les 10 actions les plus récentes sur 90 jours (date, courtier, opinion avant → après, objectif avant → après).
  - **Révisions de BPA** : pour le trimestre en cours, le trimestre suivant, l'exercice en cours et l'exercice suivant, le BPA attendu, sa variation sur 7, 30 et 90 jours, et le nombre de révisions à la hausse et à la baisse sur 30 jours.
- **Deux nouvelles données Yahoo**, récupérées **à la demande** à l'ouverture de la page, en arrière-plan, comme les actualités : l'historique des actions des courtiers (`upgradeDowngradeHistory`) et la tendance des estimations de BPA (`earningsTrend`). Soit 2 appels Yahoo par valeur ouverte, au plus une fois par 24 h, gardés en cache SQLite. La couche légère, la couche approfondie et le compte-gouttes ne changent pas.
- `GET /api/stocks/{ticker}` renvoie un nouveau bloc `revisions`, avec son propre `refreshing`. La page continue d'interroger l'API tant qu'il vaut `true`.

**Hors périmètre** :
- l'accélération des révisions (variation de la variation) : on montre la variation seulement ;
- les révisions dans le Screener (colonne, tri, critère), le Terminal ou le tableau de l'indice ;
- un historique des votes au-delà des 4 mois fournis par Yahoo (pas d'archivage mois par mois) ;
- les révisions de chiffre d'affaires, et le choix entre BPA GAAP et normalisé (on garde la méthode par défaut de Yahoo) ;
- la récupération des révisions pour tout l'univers : seulement pour les valeurs dont on ouvre la page.

## Capabilities

### New Capabilities
- `analyst-revisions` : variations du jugement des analystes sur une valeur (votes, actions des courtiers, révisions de BPA) : calcul, récupération à la demande auprès de Yahoo, cache et forme du bloc `revisions`.

### Modified Capabilities
- `stock-details` : l'endpoint d'une valeur renvoie aussi `revisions`.
- `stock-page` : nouvelle section « Révisions des analystes » ; l'interrogation périodique de la page attend aussi la fin de la récupération des révisions.

## Impact

- **Backend** : `source_yahoo.py` (deux lectures Yahoo et leur normalisation), nouveau module de récupération à la demande (sur le modèle de `news.py`), nouvelle table SQLite dans `cache.py`, modèles dans `models.py`, endpoint `GET /api/stocks/{ticker}` dans `main.py`.
- **Frontend** : `api.ts` (types), `StockPage.tsx` (section et interrogation), un nouveau composant de section, styles dans `app.css`.
- **Documentation** : `DESIGN.md` (page d'une valeur), `backend/README.md`, `PLAN.md`.
- **Yahoo** : 2 appels de plus par valeur ouverte et par jour, jamais pendant la requête HTTP, avec la politique de tentatives existante.
