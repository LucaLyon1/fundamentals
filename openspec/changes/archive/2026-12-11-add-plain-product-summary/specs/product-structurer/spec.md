# Spec Delta

## ADDED Requirements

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

## MODIFIED Requirements

### Requirement: Avertissement de simulation indicative
Chaque carte de produit SHALL afficher, en Texte 3, que les chiffres sont une simulation indicative sur paramètres historiques, ni cotation d'émetteur ni conseil, hors marge de structuration, volatilité implicite, coûts de financement et ajustement quanto.

#### Scenario: Mention présente
- **WHEN** une `TermSheetCard`, une `PayoffDiagramCard`, une `ScenarioStressCard` ou une `ProductSummaryCard` est affichée
- **THEN** la carte porte la mention de simulation indicative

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
