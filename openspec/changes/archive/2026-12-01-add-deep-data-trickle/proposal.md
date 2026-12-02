# Proposal

## Why

La couche légère (`add-universe-refresh`) couvre tout l'univers, mais pas les données qui font l'intérêt d'un screener avancé : PEG, objectif et potentiel, croissance, marges, ROE, dette, flux de trésorerie libre (FCF), bêta et secteur. Ces données ne s'obtiennent que valeur par valeur, à environ 4 appels chacune. Aujourd'hui, une valeur ne les a que si l'utilisateur a ouvert son marché dans les dernières 24 h. Le Screener écarterait donc la plupart des valeurs dès qu'un critère porte sur ces données.

Ce change rafraîchit ces données pour tout l'univers, au compte-gouttes, sans jamais déclencher de rafale.

## What Changes

- **Rafraîchissement au compte-gouttes** : un processus d'arrière-plan, lancé au démarrage du serveur, récupère la fiche complète d'une valeur à la fois. La fiche complète comprend la fiche du Dashboard et les données approfondies de la page d'une valeur. Il marque une pause de 3 s par défaut entre deux valeurs. Un passage complet sur les 542 valeurs prend donc environ 30 minutes, à environ 1,3 requête par seconde.
- **Ordre de passage** : les valeurs jamais récupérées d'abord, puis les fiches les plus anciennes. Une fiche de moins de 24 h n'est pas reprise. Quand tout est frais, le processus attend.
- **Priorité au marché ouvert** : tant qu'un rafraîchissement de marché est en cours, le compte-gouttes se met en pause. On évite ainsi d'ajouter ses appels à une rafale.
- **Pause après une limitation de débit** : si Yahoo limite encore après les nouvelles tentatives, le processus s'arrête 10 minutes avant de reprendre.
- **Mêmes fiches que le rafraîchissement par marché** : même construction, même cache, mêmes statuts (`ok`, `stale`, `unavailable`). Le Dashboard, les Secteurs, le Calendrier et la page d'une valeur profitent donc aussi de fiches plus fraîches.
- **Couverture visible** : la réponse de `GET /api/universe` indique combien de valeurs ont des données approfondies de moins de 24 h, et si le compte-gouttes tourne.
- **Réglages** par variables d'environnement :
  - `FUNDAMENTALS_TRICKLE=off` désactive le compte-gouttes (tests, commande en ligne) ;
  - `FUNDAMENTALS_TRICKLE_INTERVAL` règle la pause, en secondes, 3 au minimum.

## Capabilities

### New Capabilities
- `deep-data-trickle` : rafraîchissement continu et borné des fiches complètes de tout l'univers. La capacité couvre l'ordre de passage, la priorité au marché ouvert, la pause après limitation, la couverture et les réglages.

### Modified Capabilities
- Aucune : les fiches produites suivent les specs `stock-snapshot`, `stock-details` et `market-data-refresh` sans les changer. Le champ de couverture ajouté à `/api/universe` relève de la nouvelle capacité.

## Impact

- **Backend** :
  - nouveau module `trickle.py` (`DeepTrickle`) ;
  - `refresh.py` : on expose la construction d'une fiche unique et l'indicateur « un marché est en cours de rafraîchissement » ;
  - `cache.py` : lecture des dates de fiche de tout l'univers ;
  - `main.py` : démarrage et arrêt au cycle de vie de l'application, couverture dans `/api/universe` ;
  - tests.
- **Charge sur Yahoo** : environ 2 200 requêtes par jour, étalées sur la journée, au lieu de rafales de 600 à 900 requêtes à l'ouverture d'un marché.
- **Documentation** : `backend/README.md` (réglages) et PLAN.md (architecture, feuille de route).
- **Dépendance** : `add-universe-refresh` doit être archivé avant ce change, qui modifie la réponse de `/api/universe`.

## Hors périmètre

- Réduire le rafraîchissement par marché aux seules fiches de plus de 24 h. Ce serait le pendant naturel du compte-gouttes, à proposer à part.
- Un appel unique par valeur, regroupant les modules `quoteSummary` : on garde `fetch_raw`, éprouvé. L'optimisation pourra venir plus tard sans changer la spec.
- Les actualités, qui restent récupérées à l'ouverture de la page d'une valeur.
- Une interface de suivi du compte-gouttes au-delà du décompte de couverture.
