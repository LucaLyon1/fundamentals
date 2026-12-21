## MODIFIED Requirements

### Requirement: Indicateurs clés du rapport
Les indicateurs clés SHALL donner les moyennes du panier : volatilité 1 an, corrélation, PEG (sur les valeurs dont il est connu), dividende retenu et potentiel, et le nombre de secteurs. Un indice ne compte pas dans le nombre de secteurs ; l'indicateur dit combien d'indices le panier contient.

#### Scenario: PEG inconnu
- **WHEN** une valeur sur trois n'a pas de PEG
- **THEN** le PEG moyen est celui des deux autres, avec la mention « sur 2 valeurs »

#### Scenario: Panier avec un indice
- **WHEN** le rapport porte sur ^STOXX50E, ASML.AS et SAP.DE (Technology)
- **THEN** l'indicateur des secteurs vaut 1, avec la mention « Technology · 1 indice », et le PEG moyen porte « sur 2 valeurs »

### Requirement: Détails par actif
Chaque sous-jacent SHALL avoir sa fiche : nom, ticker, dernier cours, secteur, place, devise ; fourchettes 52 semaines et 4 semaines (plus bas, cours, plus haut) ; moyennes mobiles 20 et 50 séances, marquées quand le cours est dessous ; volatilité 30 jours et 1 an, PEG, note des analystes (1 achat fort à 5 vente), potentiel, dividende retenu avec sa source. La fiche d'un indice dit « Indice » à la place du secteur, et n'affiche ni PEG, ni note des analystes, ni potentiel.

#### Scenario: Cours sous ses moyennes
- **WHEN** le cours d'une valeur est sous ses moyennes mobiles 20 et 50 séances
- **THEN** sa fiche marque les deux moyennes comme dépassées à la baisse, en mots et pas seulement en couleur

#### Scenario: Position dans la fourchette
- **WHEN** le dernier cours est dans le tiers haut de sa fourchette 52 semaines
- **THEN** la barre de la fourchette place le point du cours dans ce tiers, avec le plus bas, le cours et le plus haut écrits en chiffres

#### Scenario: Fiche d'un indice
- **WHEN** le rapport d'un Phoenix sur ^STOXX50E avec un dividende saisi de 5 % est généré
- **THEN** la fiche de ^STOXX50E donne ses fourchettes, ses moyennes mobiles et ses volatilités, « Indice » à la place du secteur, un dividende de 5 % « saisi », et aucune ligne PEG, note des analystes ou potentiel

### Requirement: Paramètres du rapport
La partie Paramètres et diagnostic SHALL commencer par une grille de tous les paramètres du produit, dont la dégressivité et sa fréquence pour un autocall, puis la mesure de référence du mécanisme : le coupon (au pair, ou saisi avec le coupon au pair à côté), la participation au pair, ou le prix juste avec sa décote ou sa prime. Quand un dividende a été saisi ou est inconnu, la grille le dit, sous-jacent par sous-jacent.

#### Scenario: Coupon saisi
- **WHEN** l'utilisateur a saisi un coupon de 8 % par an
- **THEN** la grille donne le coupon de 8 % par an et, à côté, le coupon au pair

#### Scenario: Prix juste d'un discount
- **WHEN** le rapport d'un discount au prix juste de 92,00 % est généré
- **THEN** la grille donne la maturité, le cap, puis le prix juste de 92,00 % et la décote de 8,00 %

#### Scenario: Dividende saisi dans la grille
- **WHEN** le rapport d'un produit sur ^STOXX50E avec un dividende saisi de 5 % est généré
- **THEN** la grille donne « Dividende retenu · ^STOXX50E : 5,00 % (saisi) »
