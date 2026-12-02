# Proposal

## Why

L'outil montre les valeurs une à une, mais pas le contexte dans lequel elles évoluent. Un analyste ouvre sa journée par un tour d'horizon : les indices, les taux, le dollar, le pétrole, la volatilité, puis les derniers chiffres d'inflation, d'emploi et les taux directeurs. Ces données expliquent souvent mieux un mouvement de cours que les fondamentaux de la société. Aujourd'hui, il faut les chercher ailleurs.

Un onglet « Macro » réunit ces repères sur un seul écran, avec la même règle que le reste de l'outil : des données rafraîchies une fois par jour et servies depuis le cache.

## What Changes

- **Onglet « Macro »**, dernier onglet, à l'URL `/macro`. L'ordre devient : Dashboard, Screener, Secteurs, Calendrier corporate, Macro.
- **Indépendant de l'indice**, comme le Screener : ni synthèse, ni barre de filtres. La barre supérieure masque les sélecteurs de marché et d'indice, et affiche la fraîcheur des données macro.
- **Marchés**, 26 séries en cinq groupes. Pour chacune : le dernier niveau et sa date, puis les variations sur 1 jour, 1 semaine, 1 mois, depuis le 1er janvier (YTD) et sur 1 an, et une courbe sur 1 an. Les variations des taux et des écarts de taux sont en points de base (pb), les autres en %.
  - **Indices actions** : S&P 500, Nasdaq 100, Euro Stoxx 50, CAC 40, DAX, FTSE 100, Nikkei 225.
  - **Taux américains** : 3 mois, 2 ans, 5 ans, 10 ans, 30 ans, et la pente 10 ans – 2 ans.
  - **Devises et crypto** : Dollar Index, EUR/USD, GBP/USD, USD/JPY, Bitcoin.
  - **Matières premières** : pétrole WTI et Brent, gaz naturel, or, argent, cuivre.
  - **Risque** : VIX et écart de crédit high yield américain.
- **Économie**, 10 indicateurs en trois groupes. Pour chacun : la dernière publication et sa période, la précédente, l'écart entre les deux, la valeur d'il y a un an, et une courbe sur 2 ans.
  - **Croissance et emploi (États-Unis)** : PIB réel, créations d'emplois non agricoles, taux de chômage, confiance des consommateurs.
  - **Inflation** : CPI, CPI sous-jacent et PCE sous-jacent américains, sur 1 an ; HICP de la zone euro, sur 1 an.
  - **Politique monétaire** : taux des Fed funds (borne haute) et taux de dépôt de la BCE, avec la date du dernier changement.
- **Deux sources** :
  - **Yahoo Finance** pour les cours, indices, devises et taux de marché : une cotation groupée et deux historiques groupés, soit 3 requêtes par jour ;
  - **FRED** (Réserve fédérale de Saint-Louis) pour l'économie, le taux à 2 ans, la pente et l'écart high yield. Ce sont des CSV publics, sans clé, demandés l'un après l'autre : FRED coupe les rafales.
- **Fraîcheur** : les données macro sont périmées au bout de 24 h. La requête suivante lance alors un rafraîchissement en arrière-plan et répond aussitôt avec le cache. Une série en échec garde sa valeur précédente et passe en `stale`, sans bloquer les autres.
- **Infobulles** : chaque série explique pourquoi les analystes la suivent et comment elle est calculée.
- **API** : `GET /api/macro`. **CLI** : `python -m app.cli refresh macro`.

## Capabilities

### New Capabilities
- `macro-dashboard` : catalogue des séries macro, récupération auprès de Yahoo et de FRED, calcul des variations et transformations, fraîcheur, endpoint, et onglet Macro (groupes, colonnes, courbes, infobulles).

### Modified Capabilities
- `index-tabs` :
  - l'onglet Macro s'ajoute en dernière position, à l'URL `/macro` ;
  - comme le Screener, il n'a ni synthèse ni barre de filtres.
- `index-navigation` : sur l'onglet Macro, la barre supérieure masque les sélecteurs et affiche la fraîcheur des données macro, avec un indicateur de chargement.

## Impact

- **Backend** :
  - nouveau module `source_fred.py`, seul module qui appelle FRED : téléchargement et lecture du CSV ;
  - nouveau module pur `macro.py` : catalogue, variations, transformations (glissement sur 1 an, variation mensuelle, date du dernier changement d'un taux directeur) ;
  - `refresh.py` : `MacroRefresher`, avec son propre verrou ;
  - `cache.py` : table `macro_series`, fraîcheur sous la clé `macro` ;
  - `models.py`, `main.py` (`GET /api/macro`) et `cli.py` ;
  - tests et fixtures (réponses Yahoo et CSV FRED enregistrés).
- **Frontend** :
  - `router.ts` : route `/macro` ;
  - `TabNav` ;
  - `TopBar` : variante pour Macro ;
  - nouveaux composants `MacroPage`, `MarketsTable`, `EconomyTable` et `Sparkline` ;
  - nouveau hook `useMacro` ;
  - aides de chaque série dans `help.ts` ;
  - `App.tsx` et `app.css`.
- **Documentation** : DESIGN.md (onglet Macro), PLAN.md (API, feuille de route) et `backend/README.md`.
- **Dépendances** : aucune nouvelle bibliothèque. FRED est appelé avec la bibliothèque standard de Python.
- **Réseau** : une nouvelle source externe, FRED, à environ 13 requêtes par jour. Yahoo reçoit 3 requêtes de plus par jour.

## Hors périmètre

- **Calendrier des publications économiques** (dates à venir, consensus des économistes, surprise) : aucune source gratuite et fiable.
- **PMI** (ISM, S&P Global) : données propriétaires, absentes de FRED.
- **Autres zones** : Royaume-Uni, Japon, Chine, ainsi que les taux directeurs de la BoE et de la BoJ. Le chômage de la zone euro est aussi exclu, car sa série FRED est arrêtée depuis 2023.
- **Temps réel et intraday** : les données restent rafraîchies une fois par jour.
- **Page détaillée d'une série** : graphique plein écran, choix de la période, comparaison de séries, courbe des taux.
- **Personnalisation** : choix des séries affichées, réordonnancement, alertes de seuil.
- **Lien entre macro et valeurs** : sensibilité d'une valeur aux taux ou au pétrole, bêta macro, etc.
- **Conversion en euros** : chaque série reste dans son unité d'origine.
