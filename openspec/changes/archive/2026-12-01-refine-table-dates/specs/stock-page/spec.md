## MODIFIED Requirements

### Requirement: En-tête de la valeur
L'en-tête SHALL afficher le nom (titre d'écran, 24 px), le ticker en micro, le secteur, la dernière clôture en chiffre clé suivie du code de sa devise, la variation du jour au format de la colonne Var. j, et la date de clôture.

#### Scenario: En-tête d'Apple
- **WHEN** la page de `AAPL` est affichée, avec une clôture à 355,58 USD au 2026-11-25 en hausse de 0,43 %
- **THEN** l'en-tête montre « Apple Inc. », « AAPL », « Technology », « 355,58 USD », « ▲ +0,4 % » et « Clôture du 25 nov 26 »

### Requirement: Lecture du graphique au survol et au clavier
Au survol, un réticule vertical SHALL se caler sur la séance la plus proche et une infobulle afficher sa date (format « JJ mmm AA » de `screener-table`) et sa clôture. Le graphique est focalisable ; les flèches gauche et droite déplacent le réticule de séance en séance. Un lien « Voir les données » déplie le tableau des clôtures.

#### Scenario: Survol
- **WHEN** l'utilisateur survole le graphique au niveau de la séance du 2026-10-14
- **THEN** le réticule se place sur cette séance, et l'infobulle affiche « 14 oct 26 » et la clôture de ce jour

#### Scenario: Clavier
- **WHEN** le graphique a le focus et l'utilisateur appuie sur la flèche gauche
- **THEN** le réticule passe à la séance précédente, et l'infobulle est mise à jour

### Requirement: Actualités
La section Actualités SHALL lister `news.items`. Chaque article montre son titre en lien (nouvel onglet, `rel="noopener noreferrer"`), sa source, sa date et heure locales (« JJ mmm AA HH:MM ») et son résumé tronqué à deux lignes. Pendant une récupération, la section indique « Chargement des actualités… ». Sans article, elle indique « Aucune actualité récente ».

#### Scenario: Article
- **WHEN** `news.items` contient un article de « Yahoo Finance » publié le 2026-11-27 à 13:41 UTC
- **THEN** la section affiche son titre en lien, « Yahoo Finance » et « 27 nov 26 14:41 » à Paris

#### Scenario: Liste vide
- **WHEN** `news.items` est vide et `news.refreshing` vaut `false`
- **THEN** la section indique « Aucune actualité récente »
