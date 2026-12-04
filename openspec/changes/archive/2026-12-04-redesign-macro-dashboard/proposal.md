# Proposal

## Why

L'onglet Macro présente ses 36 séries en deux grands tableaux de 9 et 8 colonnes. On lit une ligne à la fois, mais on ne voit pas d'un coup d'œil le contexte : où en sont les indices, la forme de la courbe des taux, la tendance de l'inflation face à la cible, l'écart entre Fed et BCE. Un tableau de bord, fait de panneaux, de tuiles et de quelques graphiques qui croisent les séries, répond mieux à cet usage de repérage quotidien.

Il manque aussi à l'onglet ce que regarde un investisseur pour situer le cycle : la valorisation du marché américain face à sa propre histoire (CAPE de Shiller, indicateur de Buffett, Q de Tobin, S&P 500 rapporté à la masse monétaire), la liquidité (bilan de la Fed, M2, conditions financières) et les signaux avancés de récession (pente 10 ans − 3 mois, règle de Sahm, taux réels, écarts de crédit). Une valorisation ne se lit qu'en regard de son historique : ces indicateurs sont montrés avec leur centile et leur médiane depuis le début de leur série.

## What Changes

- **BREAKING (interface)** : les deux tableaux « Marchés » et « Économie » sont remplacés par un tableau de bord. Les sections et les groupes restent, mais chaque groupe devient un panneau, et chaque série une tuile.
- **Tuile d'une série de marché** : libellé avec son infobulle, niveau en grand, variation sur 1 jour, petite courbe sur 1 an, puis les variations sur 1 semaine, 1 mois, YTD et 1 an, et la date. Aucune donnée du tableau actuel n'est perdue.
- **Tuile d'un indicateur économique** : libellé et zone, dernière valeur et période, écart avec la publication précédente, valeur d'il y a un an, petite courbe sur 2 ans.
- **Nouvelle section « Valorisation »**, en tête de l'onglet, avec cinq indicateurs du marché américain : CAPE de Shiller, Excess CAPE Yield, indicateur de Buffett (capitalisation des sociétés non financières / PIB), Q de Tobin et S&P 500 / M2. Chaque tuile montre la dernière valeur et sa période, son centile sur tout l'historique de la série, sa médiane historique et sa courbe depuis le début de la série. Pour Buffett et Tobin, publiés avec un trimestre de retard, une estimation à date ajuste la dernière valeur officielle de la variation du S&P 500 depuis la fin du trimestre.
- **Nouvelles séries de marché** (FRED) : taux réel à 10 ans, point mort d'inflation à 10 ans et pente 10 ans − 3 mois dans « Taux américains » ; écart de crédit investment grade dans « Risque ». L'onglet passe de 26 à 30 séries de marché.
- **Nouveaux indicateurs économiques** (FRED) : règle de Sahm dans « Croissance et emploi » ; un nouveau panneau « Liquidité » avec la liquidité nette de la Fed (bilan − compte du Trésor − reverse repo), M2 en glissement sur 1 an et l'indice des conditions financières de la Fed de Chicago (NFCI). L'onglet passe de 10 à 14 indicateurs, dont des séries hebdomadaires.
- **Nouvelle source** : le fichier de données de Robert Shiller (`ie_data.xls`, shillerdata.com), pour le CAPE, l'Excess CAPE Yield et le cours mensuel du S&P 500 depuis 1871. `GET /api/macro` gagne une liste `valuation`.
- **Trois graphiques**, chacun dans le panneau de son groupe, construits à partir des données servies par `GET /api/macro` :
  - la courbe des taux américains (3 mois, 2, 5, 10 et 30 ans), aujourd'hui, il y a 1 mois et il y a 1 an ;
  - l'inflation : CPI, CPI sous-jacent, PCE sous-jacent et HICP sur 2 ans, avec la cible de 2 % ;
  - les taux directeurs : Fed funds et facilité de dépôt de la BCE sur 2 ans, en marches.
- Chaque graphique a un réticule, au survol et au clavier, dont l'infobulle donne la valeur de chaque courbe. Il a aussi un bouton « Voir les données » qui déplie le tableau de ses valeurs.
- Les règles actuelles restent :
  - les couleurs (seuls les cours sont colorés ; centiles, taux, écarts et indicateurs restent sans couleur) ;
  - les infobulles des séries, étendues aux nouvelles ;
  - les états `unavailable`, `stale` et le chargement ;
  - l'interrogation toutes les 2,5 s pendant un rafraîchissement ;
  - la mention des sources, qui cite désormais Robert Shiller ;
  - le bouton « Interpréter le régime macro ».
- Mise à jour de `DESIGN.md` (section Macro) : grille des panneaux, rendu des tuiles et des graphiques.

**Hors périmètre :**
- la transmission des nouveaux indicateurs au Market Strategist du Terminal, et les cartes Macro du Terminal ;
- la part des actions dans le patrimoine des ménages (série FRED non disponible) et les indicateurs sans source publique gratuite (marge de crédit FINRA, P/E prévisionnel du S&P 500, ISM) ;
- le centile des écarts de crédit sur longue période : FRED n'en publie que 3 ans d'historique ;
- toute présentation au choix (bascule tableau / tableau de bord), réglage de période ou personnalisation des panneaux (choix, ordre, taille) ;
- les alertes, les seuils colorés et les commentaires générés par l'IA dans l'onglet (le Terminal reste accessible par « Interpréter le régime macro ») ;
- un calendrier des publications économiques.

## Capabilities

### New Capabilities

Aucune.

### Modified Capabilities

- `macro-dashboard` :
  - l'exigence « Tableaux de l'onglet Macro » est remplacée par un tableau de bord en panneaux et en tuiles ;
  - les exigences de séries de marché, d'indicateurs économiques, de transformations, de comparaison, de courbes, de récupération FRED, de fraîcheur, d'endpoint et de rafraîchissement manuel intègrent les nouvelles séries ;
  - des exigences sont ajoutées pour la section Valorisation (indicateurs, centile et médiane, estimation à date), la source Shiller, les séries hebdomadaires et les trois graphiques ;
  - les exigences « Séries sans données » et « Mention des sources » sont adaptées aux tuiles et à la nouvelle source.

## Impact

- **Backend** :
  - `macro.py` : catalogue étendu, fréquence hebdomadaire, liquidité nette, calcul des indicateurs de valorisation (centile, médiane, estimation) ;
  - nouveau module `source_shiller.py`, seul à appeler shillerdata.com ;
  - rafraîchissement macro, cache, modèles et `GET /api/macro` étendus (liste `valuation`) ;
  - nouvelle dépendance `xlrd` pour lire le fichier `.xls` de Shiller ;
  - tests et fixtures (CSV FRED, extrait du fichier Shiller).
- **Frontend** :
  - `MacroPage.tsx` est réécrit en sections, panneaux et tuiles, avec une tuile de valorisation ;
  - un nouveau composant `MacroChart` trace les courbes temporelles et la courbe des taux, avec les aides de `chart.ts` ;
  - `macroFormat.ts` gagne le calcul de la courbe des taux à une date passée et les formats des nouvelles unités ;
  - les infobulles (`MACRO_HELP`) couvrent les nouvelles séries ;
  - les styles de `app.css` sont adaptés ;
  - `MacroPage.test.tsx` et la fixture `__fixtures__/macro.json` sont réécrits.
- **Documentation** : section Macro de `DESIGN.md`, README du backend (sources et séries), ligne Macro de `PLAN.md`.
