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
Le modèle léger SHALL lire dans la demande le mécanisme, le mode de panier, la maturité (12 à 96 mois), la fréquence d'observation, les barrières de rappel, de coupon et de protection, la dégressivité et sa fréquence, l'effet mémoire, l'observation de la barrière, le coupon, le plancher. Chaque paramètre absent SHALL prendre la valeur par défaut de son mécanisme (design, décision 2), et la term sheet SHALL nommer ces paramètres par défaut.

#### Scenario: Phoenix sans autre précision
- **WHEN** la demande dit seulement « un Phoenix sur ce panier »
- **THEN** le produit dure 36 mois, observé chaque trimestre, avec rappel à 100 %, coupon à 70 %, protection à 60 % observée à maturité et effet mémoire, et la term sheet liste ces paramètres comme valeurs par défaut

### Requirement: Paiements des mécanismes
Python SHALL calculer les paiements selon le mécanisme (design, décision 3) sur la performance du panier : la plus faible (`worst_of`), la plus forte (`best_of`), la moyenne (`equally_weighted`) ou celle de la valeur seule (`single`). La barrière de rappel baisse de la dégressivité à chaque observation (fréquence « par constat »), ou une fois par an (fréquence « annuelle ») : une observation au mois `m` a alors la barrière initiale diminuée de `⌊(m − 1) / 12⌋` fois la dégressivité.

#### Scenario: Effet mémoire
- **WHEN** un Phoenix à mémoire manque deux coupons puis termine une observation au-dessus de la barrière de coupon
- **THEN** cette observation verse trois coupons

#### Scenario: Barrière américaine touchée
- **WHEN** la trajectoire d'une BRC à barrière américaine de 60 % passe sous 60 % puis finit à 90 % du niveau initial
- **THEN** le remboursement à maturité est de 90 % du nominal, plus le dernier coupon

#### Scenario: Dégressivité par constat
- **WHEN** un Phoenix trimestriel a un rappel initial de 100 % et une dégressivité de 2 points par constat
- **THEN** sa barrière de rappel vaut 100 % au mois 3, 98 % au mois 6 et 96 % au mois 9

#### Scenario: Dégressivité annuelle
- **WHEN** le même Phoenix a une dégressivité de 2 points annuelle
- **THEN** sa barrière de rappel vaut 100 % aux mois 3 à 12, puis 98 % aux mois 15 à 24

#### Scenario: Niveau final de l'Athena
- **WHEN** une Athena trimestrielle de 3 ans a un rappel initial de 100 % et une dégressivité de 5 points annuelle
- **THEN** le coupon cumulé est versé à l'échéance si le panier finit à 90 % ou plus, le niveau de la barrière prolongé au mois 36

### Requirement: Données de marché du produit
Le niveau initial SHALL être la dernière clôture de l'historique complet, la volatilité la volatilité 252 jours, le dividende le dividende retenu (`product-builder` : saisi, sinon l'estimation par les constituants pour un indice de l'application, sinon le rendement Yahoo, sinon 0), la corrélation celle du panier. Le taux sans risque suit la devise de la première valeur : Trésor américain proche de la maturité en USD, taux de dépôt de la BCE en EUR, sinon 3,0 % avec une note.

#### Scenario: Corrélation inconnue
- **WHEN** une paire du panier compte moins de 60 rendements communs
- **THEN** aucune carte de produit n'est produite et la réponse nomme la paire et le motif

#### Scenario: Dividende saisi d'un indice
- **WHEN** un Phoenix porte sur ^STOXX50E avec un dividende saisi de 5 %
- **THEN** la simulation utilise un dividende de 5 % pour l'indice, et le coupon au pair diffère de celui calculé avec l'estimation par les constituants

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
- **WHEN** une `TermSheetCard`, une `PayoffDiagramCard`, une `ScenarioStressCard` ou une `ProductSummaryCard` est affichée
- **THEN** la carte porte la mention de simulation indicative

### Requirement: Spécialiste Structureur
Le Structureur SHALL recevoir le produit, le panier, ses agrégats, sa matrice de corrélation et le contexte macro, et rendre une opinion succincte sur l'attrait du produit (`stance` : attractif, neutre ou peu attractif), ses risques et une variante de paramètres, sans aucun chiffre absent de ses faits.

#### Scenario: Carte du Structureur
- **WHEN** un tour de structuration se termine
- **THEN** une `ThesisSynthesisCard` badgée « Opinion IA · Structureur » est affichée, sans visuel de spécialiste

### Requirement: Sélection des cartes du produit
Pour l'intention `structuring`, Jev SHALL toujours retenir la `TermSheetCard`, la `PayoffDiagramCard`, la `ScenarioStressCard` et la `BasketCard`, et la `TermSheetCard` SHALL passer en tête du canvas. Sur le canvas, les cartes du produit du dernier tour SHALL former un groupe « Produit », sous le groupe « Valeurs » et au-dessus de « Synthèse IA », dans cet ordre : term sheet, payoff, stress, backtest, grille, sensibilités, puis la carte « Le produit en clair » si elle est affichée.

#### Scenario: Ordre du canvas
- **WHEN** un tour de structuration affiche ses cartes
- **THEN** la `TermSheetCard` est la première carte, suivie de la `BasketCard`

#### Scenario: Groupe « Produit »
- **WHEN** le canvas affiche les cartes d'un tour de structuration sur un panier de trois valeurs
- **THEN** il montre le groupe « Valeurs » avec la `BasketCard`, puis le groupe « Produit », qui commence par la `TermSheetCard`, puis « Synthèse IA » avec l'avis du Structureur

#### Scenario: Carte en clair dans le groupe
- **WHEN** la carte « Le produit en clair » est affichée avec les autres cartes du produit
- **THEN** elle est la dernière carte du groupe « Produit »

### Requirement: Ajustement d'un produit affiché
Une demande qui change les paramètres d'un produit affiché SHALL relancer la simulation sur le panier courant et remplacer sur place toutes les cartes affichées de ce produit, sans spécialiste, quelle que soit la carte du produit encore à l'écran. La term sheet porte la liste des changements, ou à défaut la carte « Le produit en clair ». Une modification de la `BasketCard` SHALL aussi recalculer les cartes du produit de ce panier.

#### Scenario: Barrière et fréquence
- **WHEN** l'utilisateur répond « Baisse la barrière de protection à 50 % et passe en mensuel »
- **THEN** les cartes affichées du produit gardent leur identifiant, la term sheet montre une protection à 50 % et 36 observations mensuelles, et la réponse liste ces changements

#### Scenario: Term sheet élaguée
- **WHEN** la term sheet d'un produit a été retirée du canvas, son payoff et sa carte en clair restant affichés, et que l'utilisateur demande « Quelle barrière me donne 8 % ? »
- **THEN** la résolution porte sur ce produit, et son payoff et sa carte en clair sont remplacés sur place

#### Scenario: Valeur remplacée dans le panier
- **WHEN** l'utilisateur remplace une valeur du panier d'un produit affiché
- **THEN** la `BasketCard` et les cartes du produit sont recalculées sur le nouveau panier

### Requirement: Carte « Le produit en clair »
La `ProductSummaryCard`, titrée « Le produit en clair », SHALL répondre en phrases courtes à quatre questions : ce que l'on reçoit, ce que l'on peut perdre, le prix du coupon, et le comportement passé du produit. Elle reprend les chiffres de la simulation et du backtest du même produit, sans en calculer d'autres que l'exemple de perte. Elle sert au structureur pour expliquer un produit à un conseiller ou à un client.

#### Scenario: Phoenix worst-of
- **WHEN** la carte d'un Phoenix worst-of trimestriel de 3 ans sur trois valeurs est affichée, au coupon juste de 8,2 %, coupon à 70 %, rappel à 100 % et protection à 60 % à maturité
- **THEN** elle dit que l'on reçoit 8,2 % par an, versé chaque trimestre tant que la moins performante des trois valeurs reste au-dessus de 70 % de son niveau de départ, que le produit s'arrête avec le coupon dès qu'elle revient à 100 % à une date d'observation, et qu'il dure au plus 3 ans

#### Scenario: Ce que l'on peut perdre
- **WHEN** la probabilité simulée de perte en capital vaut 18 % et la perte moyenne en cas de perte 31 %
- **THEN** la carte affiche « 18 % » de risque de perte en capital et « −31 % » de perte moyenne dans ce cas

#### Scenario: Durée de vie probable
- **WHEN** la durée de vie moyenne simulée vaut 1,4 an
- **THEN** la carte affiche une durée de vie probable de 1,4 an

### Requirement: Carte en clair sur demande
Un tour de structuration SHALL n'afficher la carte « Le produit en clair » que si l'utilisateur la demande : dans la demande qui crée le produit, ou ensuite pour un produit affiché. Pour un produit affiché, la carte est ajoutée au canvas, calculée sur ses paramètres, sans nouvelle analyse ni spécialiste ; déjà affichée, elle n'est pas dupliquée.

#### Scenario: Tour sans demande d'explication
- **WHEN** l'utilisateur demande « Structure-moi un Phoenix worst-of sur ASML, SAP et LVMH »
- **THEN** le canvas ne montre pas de carte « Le produit en clair »

#### Scenario: Explication demandée d'emblée
- **WHEN** l'utilisateur demande « Structure-moi un Phoenix worst-of sur ASML, SAP et LVMH, et explique-le en clair »
- **THEN** le canvas montre les cartes habituelles du produit et, en plus, la carte « Le produit en clair »

#### Scenario: Explication demandée ensuite
- **WHEN** un Phoenix est affiché sans carte en clair et que l'utilisateur demande « Explique-moi ce produit en clair »
- **THEN** la carte « Le produit en clair » de ce produit est ajoutée au canvas, avec les chiffres de sa term sheet, et aucun spécialiste n'est relancé

#### Scenario: Carte déjà affichée
- **WHEN** la carte « Le produit en clair » d'un produit est affichée et que l'utilisateur la redemande
- **THEN** aucune carte n'est ajoutée

### Requirement: Ce que l'on reçoit, par mécanisme
La phrase « ce que vous recevez » SHALL suivre le mécanisme : Phoenix (coupon conditionnel à chaque observation, mémoire nommée), Athena (coupons cumulés versés au remboursement anticipé), reverse convertible à barrière (coupon versé quoi qu'il arrive, durée fixe), note à capital protégé (plancher à l'échéance et participation à la hausse).

#### Scenario: Note à capital protégé
- **WHEN** la carte d'une note à capital protégé de 5 ans, plancher 95 %, participation au pair de 62 %, sur un panier équipondéré est affichée
- **THEN** elle dit que l'on récupère au moins 95 % du nominal dans 5 ans, plus 62 % de la hausse du panier

#### Scenario: Effet mémoire
- **WHEN** le Phoenix a l'effet mémoire
- **THEN** la phrase précise qu'un coupon manqué est rattrapé à la date suivante où la condition est remplie

### Requirement: Sous-jacent nommé en clair
Les phrases de la carte SHALL nommer le sous-jacent selon le mode de panier : « la moins performante des N valeurs » en worst-of, « la plus performante des N valeurs » en best-of, « le panier » en équipondéré, et le nom de la valeur pour un produit sur une seule valeur.

#### Scenario: Reverse convertible sur une valeur
- **WHEN** la carte d'une reverse convertible sur TotalEnergies est affichée
- **THEN** ses phrases nomment TotalEnergies, et jamais « la moins performante »

### Requirement: Exemple de perte
La carte SHALL donner un exemple chiffré du mauvais cas : la performance finale située 10 points sous la barrière de protection, et le remboursement correspondant lu sur la courbe du payoff du même produit. Pour une note à capital protégé, l'exemple est le plancher. Pour une barrière américaine, la carte précise que la perte s'applique si la barrière a été touchée pendant la vie du produit.

#### Scenario: Protection à 60 %
- **WHEN** la protection d'un Phoenix est à 60 % à maturité
- **THEN** la carte dit « si la moins performante finit à −50 %, vous récupérez 50 % du nominal »

#### Scenario: Note protégée
- **WHEN** le plancher d'une note vaut 95 %
- **THEN** la carte dit qu'au pire on récupère 95 % du nominal à l'échéance

### Requirement: Prix du coupon
La carte SHALL situer le coupon. Sans coupon donné par l'utilisateur, elle présente le coupon au pair comme un coupon juste, hors marge, qu'une offre réelle paiera en général moins. Avec un coupon donné, elle donne la valeur du produit à ce coupon et le coupon juste, et dit si le coupon demandé est au-dessus ou en dessous du coupon juste. Sans coupon positif au pair, elle le dit.

#### Scenario: Coupon demandé trop élevé
- **WHEN** l'utilisateur demande un coupon de 10 % et que le coupon juste vaut 8,2 %
- **THEN** la carte dit que 10 % est au-dessus du coupon juste de 8,2 %, et que le produit vaut alors moins de 100 % du nominal, avec sa valeur

### Requirement: Le produit dans le passé
La carte SHALL donner, si le backtest existe, le nombre de lancements et leur période, la fréquence historique des pertes en capital et celle des remboursements anticipés. Sans backtest, elle en donne la raison.

#### Scenario: Backtest disponible
- **WHEN** le backtest compte 900 lancements de 2008 à 2023, dont 12 % en perte et 71 % remboursés par anticipation
- **THEN** la carte dit que, lancé chaque semaine de 2008 à 2023, le produit aurait fait perdre du capital 12 fois sur 100 et se serait arrêté par anticipation 71 fois sur 100

#### Scenario: Historique trop court
- **WHEN** le backtest n'a pas pu être calculé faute d'historique
- **THEN** la carte le dit, avec la raison, à la place de ces fréquences

### Requirement: Termes expliqués
Dans la carte « Le produit en clair », les termes barrière, remboursement anticipé, worst-of, effet mémoire et coupon juste SHALL porter une infobulle atteignable au clavier, en langage courant, sans autre terme technique.

#### Scenario: Infobulle de la barrière
- **WHEN** l'utilisateur survole ou focalise « barrière » dans la carte
- **THEN** l'infobulle explique que c'est le niveau, en % du niveau de départ, sous lequel un coupon n'est pas versé ou le capital n'est plus protégé

### Requirement: Fréquence de la dégressivité
La dégressivité de la barrière de rappel SHALL porter une fréquence : « par constat », à chaque observation (par défaut), ou « annuelle », une fois par an. La term sheet et l'échéancier SHALL indiquer cette fréquence.

#### Scenario: Fréquence absente
- **WHEN** un produit est demandé avec une dégressivité de 2 points sans fréquence
- **THEN** la dégressivité s'applique à chaque observation, et la term sheet liste la fréquence « par constat » parmi les valeurs par défaut
