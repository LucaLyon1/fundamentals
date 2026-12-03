# stock-page Specification

## Purpose

Présente une valeur en détail, sur une page à elle, ouverte depuis le tableau : ses indicateurs, sa trajectoire de cours, le consensus des analystes dans le temps, ses données approfondies et son actualité.

## Requirements

### Requirement: URL de la page
La page d'une valeur SHALL avoir l'URL `/valeur/{ticker}`, avec le ticker encodé pour l'URL. Ouvrir cette URL directement, recharger la page ou la partager affiche la page de la valeur.

#### Scenario: Ouverture directe
- **WHEN** l'utilisateur ouvre `http://localhost:5173/valeur/HSBA.L` dans un nouvel onglet
- **THEN** la page de HSBC s'affiche

#### Scenario: Titre de l'onglet
- **WHEN** la page de `AAPL` est affichée
- **THEN** le titre de l'onglet est « Apple Inc. (AAPL) · Fundamentals »

### Requirement: Retour au tableau
La page SHALL proposer, en haut, un lien « ← » suivi du nom de l'indice, ou de « Screener » quand on vient du Screener. Ce lien, comme le bouton retour du navigateur, ramène à l'onglet quitté (spec `index-tabs`) dans l'état où l'utilisateur l'a laissé : onglet, marché, indice, filtres, critères, tri et nombre de lignes chargées. Si la page a été ouverte directement, le lien mène au Dashboard du premier indice de la valeur, dans le tri par défaut.

#### Scenario: Retour après consultation
- **WHEN** l'utilisateur a chargé 40 lignes du Nasdaq 100 triées par PER, ouvre la page de `AMD`, puis clique sur « ← Nasdaq 100 »
- **THEN** le tableau du Nasdaq 100 réapparaît, trié par PER, avec 40 lignes

#### Scenario: Retour après ouverture directe
- **WHEN** l'utilisateur a ouvert `/valeur/AAPL` directement, puis clique sur le lien de retour
- **THEN** le tableau du S&P 100 s'affiche, trié par capitalisation décroissante

#### Scenario: Changement d'indice depuis la page
- **WHEN** l'utilisateur, sur la page d'une valeur, choisit un autre indice dans la barre supérieure
- **THEN** le dernier onglet consulté s'affiche pour cet indice

#### Scenario: Retour vers un autre onglet
- **WHEN** l'utilisateur ouvre la page d'une valeur depuis un onglet autre que le Dashboard, puis clique sur le lien de retour
- **THEN** cet onglet réapparaît

#### Scenario: Retour au Screener
- **WHEN** l'utilisateur ouvre la page de `SAP.DE` depuis le Screener
- **THEN** le lien de retour s'intitule « ← Screener » et ramène au Screener, avec ses critères

### Requirement: Valeur introuvable
Pour un ticker absent de l'univers, la page SHALL afficher « Valeur introuvable » et le lien de retour au tableau.

#### Scenario: Ticker inconnu
- **WHEN** l'utilisateur ouvre `/valeur/ZZZZ`
- **THEN** la page affiche « Valeur introuvable » et un lien vers le tableau

### Requirement: En-tête de la valeur
L'en-tête SHALL afficher le nom (titre d'écran, 24 px), le ticker en micro, le secteur, la dernière clôture en chiffre clé suivie du code de sa devise, la variation du jour au format de la colonne Var. j, et la date de clôture.

#### Scenario: En-tête d'Apple
- **WHEN** la page de `AAPL` est affichée, avec une clôture à 355,58 USD au 2026-11-25 en hausse de 0,43 %
- **THEN** l'en-tête montre « Apple Inc. », « AAPL », « Technology », « 355,58 USD », « ▲ +0,4 % » et « Clôture du 25 nov 26 »

### Requirement: Indicateurs de la valeur
La page SHALL reprendre, groupés par famille, les indicateurs du tableau, dans l'ordre de ses familles : Cap. ; PER, EPS, PEG ; Consensus, Objectif, Potentiel ; volatilités 10, 30 et 50 j ; DIV%, EX-DIV ; Résultats. Formats, précision, cellule de consensus, valeurs absentes et échelle de couleur sont ceux du tableau. Les montants sont suivis du code de la devise de la valeur.

#### Scenario: Indicateurs colorés
- **WHEN** la page d'une valeur au PEG de 0,8 est affichée
- **THEN** son PEG s'affiche « 0,8 » dans le cran « très favorable »

### Requirement: Graphique de cours
La page SHALL tracer les clôtures de `history` en une ligne de 2 px, avec un lavis à 10 % dessous. La ligne est verte Hausse `#4CCB8A` si la dernière clôture est supérieure ou égale à la première, rouge Baisse `#F26B5E` sinon. Le titre du graphique indique la variation sur la période, par exemple « +12,4 % sur 6 mois ».

#### Scenario: Valeur en hausse sur 6 mois
- **WHEN** la première clôture de l'historique vaut 200 et la dernière 224,80
- **THEN** la ligne est verte et le titre indique « +12,4 % sur 6 mois »

#### Scenario: Historique indisponible
- **WHEN** `history` est vide
- **THEN** la zone du graphique affiche « Historique indisponible jusqu'au prochain rafraîchissement du marché »

### Requirement: Axes et grille du graphique
Le graphique SHALL porter un axe des cours de 4 à 6 graduations rondes, et un axe des dates graduées par mois (« juin », « juil. »…), en Texte 3. Les lignes de grille sont des traits pleins de 1 px en Filet `#232A31`. La dernière clôture est marquée d'un point de 8 px et de sa valeur.

#### Scenario: Graduations
- **WHEN** les clôtures vont de 243 à 361
- **THEN** l'axe des cours porte des graduations rondes, par exemple 250, 275, 300, 325, 350

### Requirement: Lecture du graphique au survol et au clavier
Au survol, un réticule vertical SHALL se caler sur la séance la plus proche et une infobulle afficher sa date (format « JJ mmm AA » de `screener-table`) et sa clôture. Le graphique est focalisable ; les flèches gauche et droite déplacent le réticule de séance en séance. Un lien « Voir les données » déplie le tableau des clôtures.

#### Scenario: Survol
- **WHEN** l'utilisateur survole le graphique au niveau de la séance du 2026-10-14
- **THEN** le réticule se place sur cette séance, et l'infobulle affiche « 14 oct 26 » et la clôture de ce jour

#### Scenario: Clavier
- **WHEN** le graphique a le focus et l'utilisateur appuie sur la flèche gauche
- **THEN** le réticule passe à la séance précédente, et l'infobulle est mise à jour

### Requirement: Évolution du consensus
La section Consensus SHALL afficher, pour chaque mois de `consensusTrend`, une barre empilée Buy / Hold / Sell (mêmes regroupements et couleurs que la barre du tableau), avec le libellé du mois (« Mois en cours », « −1 mois »…) et les nombres de votes (« 26 buy · 13 hold · 6 sell »).

#### Scenario: Quatre mois
- **WHEN** `consensusTrend` contient 4 mois
- **THEN** la section affiche 4 barres, de « −3 mois » à « Mois en cours »

### Requirement: Fourchette des objectifs
La section Consensus SHALL représenter `targetRange` sur un axe horizontal allant de l'objectif bas à l'objectif haut, avec un repère pour l'objectif moyen et un pour la dernière clôture, chacun étiqueté de sa valeur. Si la fourchette est incomplète, elle n'est pas tracée et les valeurs connues sont listées.

#### Scenario: Clôture dans la fourchette
- **WHEN** `targetRange` vaut 250 / 345,63 / 355 / 425 et la clôture 355,58
- **THEN** l'axe va de 250 à 425, avec un repère « Objectif moyen 345,63 » et un repère « Clôture 355,58 »

### Requirement: Données approfondies
La section Données approfondies SHALL afficher les champs de `details`, groupés en Croissance (CA, bénéfices), Rentabilité (marges brute, opérationnelle, nette ; ROE), Bilan (CA total, dette, trésorerie, dette / fonds propres, free cash flow) et Risque (bêta, plus haut et plus bas 52 semaines). Les montants s'affichent en milliards, à 1 décimale, avec le code de la devise des comptes.

#### Scenario: Données affichées
- **WHEN** `details.totalRevenue` vaut 478 834 000 000 et la devise des comptes est USD
- **THEN** la ligne CA affiche « 478,8 Md USD »

#### Scenario: Données indisponibles
- **WHEN** `details` vaut `null`
- **THEN** la section affiche « Données indisponibles jusqu'au prochain rafraîchissement du marché »

### Requirement: Seuils de la croissance et des marges
La croissance du CA et des bénéfices, la marge opérationnelle, la marge nette et le ROE SHALL être colorés selon ces seuils (en %). La marge brute n'est pas colorée.

| Cran | Croissance | Marge opé. | Marge nette | ROE |
|---|---|---|---|---|
| Très favorable | ≥ 15 | ≥ 25 | ≥ 20 | ≥ 20 |
| Favorable | ≥ 5 | ≥ 15 | ≥ 10 | ≥ 12 |
| Neutre | ≥ 0 | ≥ 5 | ≥ 3 | ≥ 5 |
| Défavorable | ≥ −10 | ≥ 0 | ≥ 0 | ≥ 0 |
| Très défavorable | < −10 | < 0 | < 0 | < 0 |

#### Scenario: Marge opérationnelle élevée
- **WHEN** `details.operatingMargin` vaut 33,0
- **THEN** elle s'affiche dans le cran « très favorable »

#### Scenario: Chiffre d'affaires en recul
- **WHEN** `details.revenueGrowth` vaut −4,0
- **THEN** elle s'affiche dans le cran « défavorable »

### Requirement: Seuils du bilan et du risque
La dette / fonds propres, le free cash flow et le bêta SHALL être colorés ainsi :
- dette / fonds propres : favorable de 0 à 0,5, neutre jusqu'à 1,5, défavorable jusqu'à 3, très défavorable au-delà ou si négatif ;
- free cash flow : défavorable s'il est négatif, neutre sinon ;
- bêta : favorable sous 0,8, neutre de 0,8 à moins de 1,3, défavorable de 1,3 à moins de 1,8, très défavorable à partir de 1,8.

#### Scenario: Endettement modéré
- **WHEN** `details.debtToEquity` vaut 0,84
- **THEN** il s'affiche « 0,84 » dans le cran « neutre »

#### Scenario: Fonds propres négatifs
- **WHEN** `details.debtToEquity` vaut −2,1
- **THEN** il s'affiche dans le cran « très défavorable »

### Requirement: Actualités
La section Actualités SHALL lister `news.items`. Chaque article montre son titre en lien (nouvel onglet, `rel="noopener noreferrer"`), sa source, sa date et heure locales (« JJ mmm AA HH:MM ») et son résumé tronqué à deux lignes. Pendant une récupération, la section indique « Chargement des actualités… ». Sans article, elle indique « Aucune actualité récente ».

#### Scenario: Article
- **WHEN** `news.items` contient un article de « Yahoo Finance » publié le 2026-11-27 à 13:41 UTC
- **THEN** la section affiche son titre en lien, « Yahoo Finance » et « 27 nov 26 14:41 » à Paris

#### Scenario: Liste vide
- **WHEN** `news.items` est vide et `news.refreshing` vaut `false`
- **THEN** la section indique « Aucune actualité récente »

### Requirement: Chargement de la page
Tant que la dernière réponse a `refreshing` = `true`, `news.refreshing` = `true` ou `revisions.refreshing` = `true`, la page SHALL redemander l'endpoint de la valeur toutes les 2,5 s, et mettre à jour ses sections. L'interrogation s'arrête quand les trois valent `false`, ou quand l'utilisateur quitte la page.

#### Scenario: Actualités qui arrivent
- **WHEN** la page s'ouvre avec `news.refreshing` = `true`
- **THEN** la page interroge l'API jusqu'à ce que `news.refreshing` vaille `false`, puis affiche les articles sans action de l'utilisateur

#### Scenario: Révisions qui arrivent
- **WHEN** la page s'ouvre avec `revisions.refreshing` = `true`, alors que `refreshing` et `news.refreshing` valent `false`
- **THEN** la page interroge l'API jusqu'à ce que `revisions.refreshing` vaille `false`, puis affiche les révisions sans action de l'utilisateur

#### Scenario: Départ de la page
- **WHEN** l'utilisateur revient au tableau pendant une interrogation
- **THEN** plus aucune requête n'est envoyée pour cette valeur

### Requirement: Section Révisions des analystes
La page SHALL afficher une section « Révisions des analystes » sur toute la largeur, entre le graphique et le consensus, d'une part, et les données approfondies, d'autre part. Sous le titre, une ligne en micro : « Dérivée seconde : comment évolue le jugement des analystes ». La section a trois groupes titrés, dans cet ordre : Votes, Actions des courtiers, Révisions de BPA.

#### Scenario: Ordre des sections
- **WHEN** l'utilisateur ouvre la page de `AAPL`
- **THEN** la section « Révisions des analystes » apparaît sous le graphique et le consensus, et au-dessus des données approfondies

### Requirement: Révisions en cours de chargement
Tant que `revisions.actions` et `revisions.eps` valent `null`, les groupes Actions des courtiers et Révisions de BPA SHALL indiquer « Chargement des révisions… » si `revisions.refreshing` vaut `true`, et « Révisions indisponibles » sinon. Le groupe Votes ne dépend pas de la récupération et s'affiche toujours.

#### Scenario: Première ouverture
- **WHEN** la page s'ouvre avec `revisions.actions` = `null` et `revisions.refreshing` = `true`
- **THEN** le groupe Votes est affiché, et les deux autres groupes indiquent « Chargement des révisions… »

#### Scenario: Récupération échouée
- **WHEN** `revisions.actions` vaut `null` et `revisions.refreshing` vaut `false`
- **THEN** les groupes Actions des courtiers et Révisions de BPA indiquent « Révisions indisponibles »

### Requirement: Affichage de la variation des votes
Le groupe Votes SHALL afficher une ligne par élément de `revisions.votes` (« Depuis −1 mois », « Depuis −3 mois ») avec les écarts Buy, Hold et Sell signés (« +2 », « −2 », « 0 ») et le score « 2,10 → 2,00 ». Un écart Buy positif ou Sell négatif est favorable, l'inverse défavorable ; Hold n'est pas coloré ; un score qui baisse est favorable, qui monte défavorable. Sans élément : « Votes indisponibles ».

#### Scenario: Amélioration du consensus
- **WHEN** l'élément `since` = `-1m` vaut `buy` = 2, `hold` = −2, `sell` = 0, `scoreFrom` = 2,10 et `scoreTo` = 2,00
- **THEN** la ligne « Depuis −1 mois » affiche « +2 » en couleur favorable, « −2 » sans couleur, « 0 » sans couleur et « 2,10 → 2,00 » en couleur favorable

#### Scenario: Score inconnu
- **WHEN** `scoreFrom` vaut `null`
- **THEN** la colonne du score affiche « — »

### Requirement: Affichage des actions des courtiers
Le groupe Actions des courtiers SHALL afficher un tableau de deux lignes (« 30 jours », « 90 jours ») et des colonnes Relèvements, Abaissements, Initiations, Maintiens, Objectifs relevés et Objectifs abaissés. Un relèvement ou un objectif relevé non nul est favorable ; un abaissement ou un objectif abaissé non nul est défavorable ; les autres colonnes et les zéros ne sont pas colorés.

#### Scenario: Décompte affiché
- **WHEN** la fenêtre de 30 jours compte 2 relèvements et 0 abaissement
- **THEN** la ligne « 30 jours » affiche « 2 » en couleur favorable dans Relèvements et « 0 » sans couleur dans Abaissements

### Requirement: Liste des actions récentes
Sous le décompte, le groupe Actions des courtiers SHALL lister `revisions.actions.recent` : date (« 12 nov 26 »), courtier, type d'action (Relèvement, Abaissement, Initiation, Maintien, Réitération), opinion avant → après et objectif avant → après, avec la devise de cotation. Relèvement est en couleur favorable, Abaissement en défavorable. Une donnée absente n'est pas affichée. Sans action : « Aucune action de courtier sur 90 jours ».

#### Scenario: Relèvement listé
- **WHEN** `recent` contient l'action de Morgan Stanley du 2026-11-12, `upgrade`, de Equal-Weight à Overweight, objectif de 140 à 165, sur une valeur cotée en USD
- **THEN** la ligne affiche « 12 nov 26 », « Morgan Stanley », « Relèvement » en couleur favorable, « Equal-Weight → Overweight » et « 140,00 → 165,00 USD »

#### Scenario: Initiation sans opinion d'avant
- **WHEN** une action `init` n'a pas de `fromGrade` ni de `priorTarget`
- **THEN** la ligne affiche seulement l'opinion après et l'objectif après

#### Scenario: Aucune action
- **WHEN** `revisions.actions.recent` est vide
- **THEN** le groupe affiche le décompte à zéro, puis « Aucune action de courtier sur 90 jours »

### Requirement: Affichage des révisions de BPA
Le groupe Révisions de BPA SHALL afficher une ligne par élément de `revisions.eps` (Trimestre en cours, Trimestre suivant, Exercice en cours, Exercice suivant) : BPA attendu à 2 décimales avec sa devise, variations 7 j, 30 j et 90 j signées à 1 décimale (« +3,3 % »), et révisions sur 30 jours (« ↑ 5 · ↓ 1 »). Une variation inconnue affiche « — ». Sans élément : « Estimations de BPA indisponibles ».

#### Scenario: Ligne de l'exercice en cours
- **WHEN** l'élément `0y` vaut `current` = 6,20, `change30d` = 3,33, `upLast30d` = 5, `downLast30d` = 1, en USD
- **THEN** la ligne « Exercice en cours » affiche « 6,20 USD », « +3,3 % » dans la colonne 30 j et « ↑ 5 · ↓ 1 »

### Requirement: Seuils de la variation du BPA
La couleur des variations du BPA attendu SHALL suivre l'échelle de connotation : +5 % ou plus très favorable, de +1 % à moins de +5 % favorable, entre −1 % et +1 % (exclus) neutre, de −5 % (exclu) à −1 % défavorable, −5 % ou moins très défavorable.

#### Scenario: Révision forte à la baisse
- **WHEN** `change90d` vaut −7,2
- **THEN** il s'affiche « −7,2 % » dans le cran « très défavorable »

#### Scenario: Variation faible
- **WHEN** `change7d` vaut 0,4
- **THEN** il s'affiche « +0,4 % » dans le cran « neutre »
