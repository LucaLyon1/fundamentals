# product-analytics Specification

## Purpose

Le Terminal complète le pricing d'un produit structuré (`product-structurer`) par trois analyses de structureur : un backtest sur l'historique réel du panier, une grille de sensibilité du coupon au pair avec un solveur inverse, et les sensibilités du prix aux paramètres de marché.

## Requirements

### Requirement: Historique du backtest
Le backtest SHALL utiliser les clôtures quotidiennes de l'historique complet en cache de chaque sous-jacent, non ajustées des dividendes (rendement prix, comme le sous-jacent d'un produit), restreintes aux séances où tous les sous-jacents ont une clôture. Il SHALL n'appeler aucune source pendant le tour.

#### Scenario: Panier Europe et Japon
- **WHEN** le backtest porte sur un panier ASML et Toyota
- **THEN** seules les séances où les deux valeurs ont une clôture servent de dates de lancement, d'observation et de suivi de la barrière

### Requirement: Dates de lancement et d'observation
Le backtest SHALL lancer le produit à la première séance commune de chaque semaine, de la première séance commune à la dernière date de lancement dont la maturité est échue à la dernière clôture. L'observation `k` SHALL avoir lieu à la première séance commune à partir de la date de lancement plus `k` périodes calendaires.

#### Scenario: Phoenix trimestriel lancé en mars 2008
- **WHEN** un Phoenix trimestriel de 3 ans est lancé le lundi 3 mars 2008
- **THEN** sa première observation est la première séance commune à partir du 3 juin 2008, et sa dernière la première à partir du 3 mars 2011

#### Scenario: Lancement trop récent
- **WHEN** la maturité d'un lancement tombe après la dernière clôture
- **THEN** ce lancement n'entre pas dans le backtest, même si le produit aurait déjà été rappelé

### Requirement: Paiements du backtest
Chaque lancement SHALL suivre les paiements du mécanisme (`product-structurer`) sur les performances réelles du panier, au coupon de référence : celui de l'utilisateur, sinon le coupon au pair simulé (participation au pair pour la note protégée). Une barrière américaine SHALL être suivie sur toutes les séances communes de la vie du produit.

#### Scenario: Barrière américaine franchie en séance
- **WHEN** le worst-of d'une BRC à barrière américaine de 60 % clôture une séance à 58 % entre deux observations, puis finit à 95 %
- **THEN** ce lancement rembourse 95 % du nominal plus son dernier coupon

#### Scenario: Coupon de référence
- **WHEN** l'utilisateur a demandé un Phoenix à 8 % par an
- **THEN** le backtest verse des coupons de 8 % par an, et la carte le dit

### Requirement: Indicateurs du backtest
Python SHALL calculer le nombre de lancements et leur période, la fréquence de rappel à chaque observation, la fréquence d'aller à maturité, la fréquence de perte en capital, la perte moyenne en cas de perte, le pire total remboursé avec sa date de lancement, la durée de vie moyenne et le rendement annualisé moyen (simple, non composé).

#### Scenario: Somme des fréquences
- **WHEN** le backtest d'un Phoenix trimestriel de 3 ans est affiché
- **THEN** les fréquences de rappel des 11 premières observations et la fréquence d'aller à maturité totalisent 100 %

### Requirement: Comparaison au simulé
Le backtest SHALL mettre en regard, pour le même produit et le même coupon, la probabilité simulée et la fréquence historique du rappel anticipé et de la perte en capital, ainsi que la durée de vie moyenne simulée et historique.

#### Scenario: Deux colonnes
- **WHEN** la `BacktestCard` est affichée
- **THEN** elle montre côte à côte « Simulé » et « Historique » pour le rappel anticipé, la perte en capital et la durée de vie moyenne

### Requirement: Historique insuffisant
Le backtest SHALL compter au moins 52 lancements. En dessous, aucune `BacktestCard` n'est produite et la réponse SHALL donner le nombre de lancements disponibles et la maturité en cause ; les autres cartes du produit restent affichées.

#### Scenario: Introduction en Bourse récente
- **WHEN** un sous-jacent d'un Phoenix de 5 ans n'a que 5 ans et demi d'historique
- **THEN** il n'y a pas de `BacktestCard`, et la réponse donne le nombre de lancements disponibles (environ 26) pour une maturité de 5 ans

### Requirement: Carte backtest
La `BacktestCard` SHALL afficher les indicateurs du backtest, la comparaison au simulé et une frise : pour chaque date de lancement, le total remboursé, coloré selon l'issue (rappelé, échu sans perte, échu avec perte).

#### Scenario: Frise
- **WHEN** le backtest compte 900 lancements
- **THEN** la frise montre 900 points dans l'ordre des dates, chacun coloré selon son issue

### Requirement: Avertissement du backtest
La `BacktestCard` SHALL afficher, en Texte 3, que les performances passées ne préjugent pas des performances futures, que le panier est celui d'aujourd'hui (biais du survivant), que les lancements se chevauchent et ne sont pas indépendants, et que le coupon d'aujourd'hui est appliqué au passé.

#### Scenario: Mention présente
- **WHEN** une `BacktestCard` est affichée
- **THEN** elle porte ces quatre mises en garde

### Requirement: Grille de sensibilité
Python SHALL calculer le coupon au pair et la probabilité de perte en capital sur une grille de 5 × 5 : en lignes, cinq barrières de protection espacées de 5 points ; en colonnes, cinq maturités espacées de 12 mois. Les deux axes sont centrés sur le produit affiché, puis décalés pour rester dans les bornes des paramètres.

#### Scenario: Phoenix par défaut
- **WHEN** la grille d'un Phoenix de 36 mois à protection de 60 % est calculée
- **THEN** les lignes valent 50, 55, 60, 65 et 70 %, et les colonnes 12, 24, 36, 48 et 60 mois

#### Scenario: Axe décalé
- **WHEN** le produit a une maturité de 12 mois et une protection de 100 %
- **THEN** les colonnes valent 12, 24, 36, 48 et 60 mois, et les lignes 80, 85, 90, 95 et 100 %

### Requirement: Grille de la note protégée
Pour une note à capital protégé, la grille SHALL porter le plancher en lignes et donner la participation au pair au lieu du coupon au pair.

#### Scenario: Plancher à 100 %
- **WHEN** la grille d'une note protégée à plancher de 100 % est calculée
- **THEN** les lignes valent 80, 85, 90, 95 et 100 %, et chaque cellule donne une participation au pair

### Requirement: Cohérence de la grille
La cellule du produit affiché SHALL donner exactement le coupon au pair (ou la participation) de la term sheet. Une cellule sans coupon positif au pair SHALL afficher un tiret.

#### Scenario: Cellule centrale
- **WHEN** la `PricingGridCard` et la `TermSheetCard` d'un même produit sont affichées
- **THEN** la cellule mise en évidence montre le même coupon au pair que la term sheet

### Requirement: Carte grille
La `PricingGridCard` SHALL afficher la grille en carte de chaleur du coupon au pair, la probabilité de perte en second dans chaque cellule, et mettre en évidence la cellule du produit affiché.

#### Scenario: Lecture d'une cellule
- **WHEN** l'utilisateur lit la cellule « 65 % · 48 mois »
- **THEN** elle montre le coupon au pair annuel et la probabilité de perte en capital de ce produit

### Requirement: Demande de résolution
Le modèle léger SHALL lire une demande de résolution : une cible chiffrée de coupon annuel (de participation pour la note) et le paramètre à faire varier, sur un produit affiché ou dans une demande de nouveau produit. Sans paramètre nommé, la barrière de protection est retenue (le plancher pour la note).

#### Scenario: Produit affiché
- **WHEN** un Phoenix est affiché et l'utilisateur demande « Quelle barrière me donne 8 % ? »
- **THEN** la demande est lue comme une résolution sur la barrière de protection avec une cible de 8 %, sans nouvelle analyse

#### Scenario: Nouveau produit
- **WHEN** l'utilisateur demande « Phoenix worst-of sur ASML, SAP et LVMH, trouve la maturité la plus courte qui paie 9 % »
- **THEN** l'intention est `structuring` et la résolution porte sur la maturité avec une cible de 9 %

### Requirement: Paramètres résolubles
La résolution SHALL porter sur la barrière de protection (Phoenix, Athena, BRC), la barrière de coupon (Phoenix, au plus la barrière de rappel), la maturité (tous les mécanismes) ou le plancher (note). Les barrières et le plancher sont cherchés en points entiers dans leurs bornes, la maturité en nombre entier de périodes de 12 à 96 mois.

#### Scenario: Paramètre sans objet
- **WHEN** l'utilisateur demande de résoudre la barrière de coupon d'une BRC
- **THEN** aucune résolution n'est lancée, le produit reste inchangé et la réponse dit que la BRC n'a pas de barrière de coupon

### Requirement: Résultat de la résolution
La résolution SHALL retenir la valeur la plus protectrice qui atteint la cible : la barrière la plus basse, la maturité la plus courte ou le plancher le plus haut dont le coupon (ou la participation) au pair est au moins égal à la cible. Le produit SHALL être ajusté sur place à cette valeur, au coupon cible.

#### Scenario: Barrière trouvée
- **WHEN** l'utilisateur demande la barrière de protection qui donne 8 % et que 66 % est la plus basse qui y parvient
- **THEN** les cartes du produit sont remplacées sur place avec une protection de 66 % et un coupon de 8 %, et la réponse donne la barrière trouvée et son coupon au pair

### Requirement: Cible hors d'atteinte
Si aucune valeur du paramètre n'atteint la cible, le produit SHALL rester inchangé et la réponse SHALL donner le meilleur coupon (ou la meilleure participation) au pair possible et la valeur du paramètre qui le donne.

#### Scenario: Coupon trop élevé
- **WHEN** l'utilisateur demande la barrière de protection qui donne 25 % sur un panier peu volatil
- **THEN** les cartes restent inchangées et la réponse donne le coupon au pair le plus haut atteint et la barrière correspondante

### Requirement: Sensibilités du produit
Python SHALL calculer, pour des chocs de ±10 points sur toutes les corrélations, de ±2 points sur toutes les volatilités et de ±0,5 point sur tous les dividendes, le coupon au pair (ou la participation) et la valeur au coupon de référence, avec leur écart au scénario central.

#### Scenario: Corrélation d'un worst-of
- **WHEN** les sensibilités d'un Phoenix worst-of sont affichées
- **THEN** la ligne « Corrélations − 10 points » montre un coupon au pair supérieur à celui du central

### Requirement: Sensibilité par sous-jacent
Pour un produit sur au moins deux valeurs, Python SHALL calculer l'écart de coupon au pair (ou de participation) quand la volatilité d'un seul sous-jacent monte de 2 points, pour chaque sous-jacent, et nommer celui dont l'écart est le plus grand en valeur absolue.

#### Scenario: Sous-jacent qui fait le prix
- **WHEN** un Phoenix worst-of porte sur une valeur à 45 % de volatilité et deux valeurs à 20 %, toutes corrélées à 0,5
- **THEN** la carte classe les sous-jacents par écart décroissant et nomme la valeur la plus volatile comme celle qui fait le prix

#### Scenario: Valeur seule
- **WHEN** le produit porte sur une seule valeur
- **THEN** la carte ne montre pas de sensibilité par sous-jacent

### Requirement: Carte des sensibilités
La `SensitivityCard` SHALL afficher les six chocs de marché avec le coupon au pair, la valeur au coupon de référence et leurs écarts au central, puis la sensibilité par sous-jacent.

#### Scenario: Valeur au pair
- **WHEN** l'utilisateur n'a pas donné de coupon
- **THEN** la valeur au coupon de référence vaut 100 % au central, et chaque choc montre l'écart à 100 %

### Requirement: Déterminisme des analyses
La grille, la résolution et les sensibilités SHALL utiliser la même graine et le même nombre de trajectoires que la term sheet, avec les mêmes tirages pour tous les scénarios. Les mêmes paramètres sur le même cache SHALL donner exactement les mêmes chiffres, backtest compris.

#### Scenario: Reproductibilité
- **WHEN** le même produit est analysé deux fois sur le même cache
- **THEN** le backtest, la grille et les sensibilités sont strictement identiques

### Requirement: Avertissement des analyses simulées
La `PricingGridCard` et la `SensitivityCard` SHALL porter la même mention de simulation indicative que les cartes du produit.

#### Scenario: Mention présente
- **WHEN** une `PricingGridCard` ou une `SensitivityCard` est affichée
- **THEN** la carte porte la mention de simulation indicative

### Requirement: Cartes d'analyse dans le canvas
Tout tour de structuration qui produit une term sheet SHALL produire aussi la `BacktestCard` (si l'historique suffit), la `PricingGridCard` et la `SensitivityCard`. Jev SHALL toujours les retenir, et elles SHALL suivre la `ScenarioStressCard` dans cet ordre : backtest, grille, sensibilités.

#### Scenario: Tour complet
- **WHEN** l'utilisateur demande un Phoenix worst-of sur trois valeurs à long historique
- **THEN** le canvas montre, après la carte de stress, la `BacktestCard`, la `PricingGridCard` puis la `SensitivityCard`

### Requirement: Ajustement des cartes d'analyse
Un ajustement du produit, une résolution ou une modification de son panier SHALL recalculer les cartes d'analyse affichées et les remplacer sur place, avec le même identifiant. Une carte devenue incalculable SHALL être retirée, et la réponse SHALL donner le motif.

#### Scenario: Maturité allongée
- **WHEN** l'utilisateur passe un produit de 3 à 5 ans et que l'historique ne donne plus 52 lancements
- **THEN** la `BacktestCard` est retirée avec ce motif, et la grille et les sensibilités sont remplacées sur place

### Requirement: Faits du Structureur
Le Structureur SHALL recevoir aussi les indicateurs du backtest et la comparaison au simulé (sans la frise), la grille et les sensibilités, et pouvoir les commenter sans citer de chiffre absent de ses faits.

#### Scenario: Écart entre simulé et historique
- **WHEN** la fréquence historique de perte est très supérieure à la probabilité simulée
- **THEN** le Structureur peut le relever en citant les deux chiffres de ses faits
