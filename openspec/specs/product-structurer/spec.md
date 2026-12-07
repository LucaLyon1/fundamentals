# product-structurer Specification

## Purpose

Le Terminal transforme un panier de sous-jacents de l'univers en produit structuré (Autocall Phoenix, Athena, reverse convertible à barrière, note à capital protégé) : paramètres lus dans la demande, simulation déterministe, coupon au pair, trois cartes de faits et commentaire du spécialiste Structureur.

## Requirements

### Requirement: Intention de structuration
System One SHALL proposer l'intention `structuring`, distincte de `basket` : la demande porte sur le produit (mécanisme, barrières, coupon, maturité, probabilités). Le tour compose les sous-jacents comme un panier construit, ou retient une seule valeur pour un produit mono-sous-jacent, puis active toujours le Structureur et le Financial Analyst.

#### Scenario: Phoenix sur trois valeurs citées
- **WHEN** l'utilisateur demande « Structure-moi un Phoenix 3 ans worst-of sur ASML, SAP et LVMH »
- **THEN** le flux annonce l'intention `structuring`, puis une `BasketCard` de ces trois valeurs, une `TermSheetCard`, une `PayoffDiagramCard`, une `ScenarioStressCard` et la synthèse du Structureur

#### Scenario: Reverse convertible sur une seule valeur
- **WHEN** l'utilisateur demande « Price-moi une reverse convertible 1 an sur TotalEnergies »
- **THEN** le produit porte sur TotalEnergies seule, sans `BasketCard`

#### Scenario: Question sur le panier seulement
- **WHEN** l'utilisateur demande « Analyse le panier Airbus, Safran, Thales pour un autocall »
- **THEN** l'intention reste `basket` et aucune carte de produit n'est produite

### Requirement: Paramètres du produit
Le modèle léger SHALL lire dans la demande le mécanisme, le mode de panier, la maturité (12 à 96 mois), la fréquence d'observation, les barrières de rappel, de coupon et de protection, la dégressivité, l'effet mémoire, l'observation de la barrière, le coupon, le plancher. Chaque paramètre absent SHALL prendre la valeur par défaut de son mécanisme (design, décision 2), et la term sheet SHALL nommer ces paramètres par défaut.

#### Scenario: Phoenix sans autre précision
- **WHEN** la demande dit seulement « un Phoenix sur ce panier »
- **THEN** le produit dure 36 mois, observé chaque trimestre, avec rappel à 100 %, coupon à 70 %, protection à 60 % observée à maturité et effet mémoire, et la term sheet liste ces paramètres comme valeurs par défaut

### Requirement: Paiements des mécanismes
Python SHALL calculer les paiements selon le mécanisme (design, décision 3) sur la performance du panier : la plus faible (`worst_of`), la plus forte (`best_of`), la moyenne (`equally_weighted`) ou celle de la valeur seule (`single`). La barrière de rappel baisse de la dégressivité à chaque observation.

#### Scenario: Effet mémoire
- **WHEN** un Phoenix à mémoire manque deux coupons puis termine une observation au-dessus de la barrière de coupon
- **THEN** cette observation verse trois coupons

#### Scenario: Barrière américaine touchée
- **WHEN** la trajectoire d'une BRC à barrière américaine de 60 % passe sous 60 % puis finit à 90 % du niveau initial
- **THEN** le remboursement à maturité est de 90 % du nominal, plus le dernier coupon

### Requirement: Données de marché du produit
Le niveau initial SHALL être la dernière clôture de l'historique complet, la volatilité la volatilité 252 jours, le dividende son rendement (0 si inconnu), la corrélation celle du panier. Le taux sans risque suit la devise de la première valeur : Trésor américain proche de la maturité en USD, taux de dépôt de la BCE en EUR, sinon 3,0 % avec une note.

#### Scenario: Corrélation inconnue
- **WHEN** une paire du panier compte moins de 60 rendements communs
- **THEN** aucune carte de produit n'est produite et la réponse nomme la paire et le motif

### Requirement: Simulation déterministe
Python SHALL simuler 5 000 trajectoires corrélées neutres au risque (Cholesky, graine 42) aux dates d'observation, avec des sous-pas hebdomadaires approchés pour une barrière américaine. Les mêmes paramètres sur le même cache SHALL donner exactement les mêmes résultats.

#### Scenario: Reproductibilité
- **WHEN** le même produit est simulé deux fois sur le même cache
- **THEN** coupon au pair, probabilités et quantiles sont strictement identiques

### Requirement: Coupon au pair
Python SHALL calculer le coupon annuel (ou, pour la note protégée, la participation) qui ramène la valeur actualisée du produit à 100 % du nominal, hors marge. Si l'utilisateur donne un coupon, la term sheet SHALL montrer aussi la valeur du produit à ce coupon. Sans coupon positif au pair, la term sheet SHALL le dire.

#### Scenario: Coupon donné par l'utilisateur
- **WHEN** l'utilisateur demande un Phoenix à 8 % par an
- **THEN** la term sheet affiche le coupon au pair calculé et la valeur du produit avec un coupon de 8 %, en % du nominal

### Requirement: Indicateurs simulés
La simulation SHALL donner, par observation, la probabilité de rappel et de coupon, puis la durée de vie moyenne, la probabilité de perte en capital, la perte moyenne en cas de perte, la probabilité de barrière franchie, la part moyenne des coupons versés et les quantiles P10, P50, P90 du total remboursé.

#### Scenario: Probabilités de rappel
- **WHEN** un Phoenix trimestriel de 3 ans est simulé
- **THEN** la term sheet montre 12 observations : les 11 premières avec leur barrière et leur probabilité de rappel, la dernière avec la probabilité d'aller à maturité, et le total vaut 100 %

### Requirement: Carte term sheet
La `TermSheetCard` SHALL afficher le mécanisme, les sous-jacents avec leur niveau initial, le mode de panier, la devise et le taux utilisé, les paramètres et ceux pris par défaut, le coupon au pair (ou la participation), les indicateurs simulés et l'échéancier des observations.

#### Scenario: Échéancier
- **WHEN** la term sheet d'un Phoenix est affichée
- **THEN** chaque ligne de l'échéancier montre le mois, la barrière de rappel, la barrière de coupon et les probabilités de rappel et de coupon

### Requirement: Carte payoff
La `PayoffDiagramCard` SHALL tracer le remboursement à maturité, dernier coupon compris, pour une performance finale de −80 % à +60 %, avec les repères du nominal et des barrières, et une seconde courbe « barrière touchée » pour une barrière américaine.

#### Scenario: Payoff d'une BRC
- **WHEN** la `PayoffDiagramCard` d'une BRC à protection de 60 % est affichée
- **THEN** la courbe vaut 100 % plus le coupon au-dessus de −40 %, puis la performance finale plus le coupon en dessous

### Requirement: Carte de stress
La `ScenarioStressCard` SHALL comparer, au coupon de référence et avec la même graine, cinq scénarios : central, volatilités × 1,5, corrélations − 0,2, choc initial de −20 %, taux − 1 point. Pour chacun : valeur du produit, probabilité de rappel anticipé, probabilité de perte en capital et durée de vie moyenne.

#### Scenario: Choc initial
- **WHEN** la carte de stress d'un Phoenix est affichée
- **THEN** la ligne « Choc initial −20 % » montre une probabilité de perte en capital supérieure à celle du scénario central

### Requirement: Avertissement de simulation indicative
Chaque carte de produit SHALL afficher, en Texte 3, que les chiffres sont une simulation indicative sur paramètres historiques, ni cotation d'émetteur ni conseil, hors marge de structuration, volatilité implicite, coûts de financement et ajustement quanto.

#### Scenario: Mention présente
- **WHEN** une `TermSheetCard`, une `PayoffDiagramCard` ou une `ScenarioStressCard` est affichée
- **THEN** la carte porte la mention de simulation indicative

### Requirement: Spécialiste Structureur
Le Structureur SHALL recevoir le produit, le panier, ses agrégats, sa matrice de corrélation et le contexte macro, et rendre une opinion succincte sur l'attrait du produit (`stance` : attractif, neutre ou peu attractif), ses risques et une variante de paramètres, sans aucun chiffre absent de ses faits.

#### Scenario: Carte du Structureur
- **WHEN** un tour de structuration se termine
- **THEN** une `ThesisSynthesisCard` badgée « Opinion IA · Structureur » est affichée, sans visuel de spécialiste

### Requirement: Sélection des cartes du produit
Pour l'intention `structuring`, Jev SHALL toujours retenir la `TermSheetCard`, la `PayoffDiagramCard`, la `ScenarioStressCard` et la `BasketCard`, et la `TermSheetCard` SHALL passer en tête du canvas.

#### Scenario: Ordre du canvas
- **WHEN** un tour de structuration affiche ses cartes
- **THEN** la `TermSheetCard` est la première carte, suivie de la `BasketCard`

### Requirement: Ajustement d'un produit affiché
Une demande qui change les paramètres d'un produit affiché SHALL relancer la simulation sur le panier courant et remplacer ses trois cartes sur place, sans spécialiste. Une modification de la `BasketCard` SHALL aussi recalculer les cartes du produit de ce panier.

#### Scenario: Barrière et fréquence
- **WHEN** l'utilisateur répond « Baisse la barrière de protection à 50 % et passe en mensuel »
- **THEN** les trois cartes gardent leur identifiant, la term sheet montre une protection à 50 % et 36 observations mensuelles, et la réponse liste ces changements

#### Scenario: Valeur remplacée dans le panier
- **WHEN** l'utilisateur remplace une valeur du panier d'un produit affiché
- **THEN** la `BasketCard` et les trois cartes du produit sont recalculées sur le nouveau panier
