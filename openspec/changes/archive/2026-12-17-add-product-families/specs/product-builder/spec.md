# Spec Delta

## MODIFIED Requirements

### Requirement: Mécanisme et mode de panier
Le formulaire SHALL proposer la famille du mécanisme, Rendement (par défaut), Protection ou Participation, puis le produit de cette famille (`product-mechanisms`), Autocall Phoenix par défaut. Changer de famille choisit le premier produit de la famille. Le formulaire SHALL aussi proposer le mode de panier, worst-of (par défaut) ou équipondéré. Avec un seul sous-jacent, le mode de panier n'est pas proposé et le produit porte sur la valeur seule.

#### Scenario: Un seul sous-jacent
- **WHEN** la liste ne compte que TTE.PA
- **THEN** le choix du mode de panier est masqué et le produit porte sur TTE.PA seule

#### Scenario: Passage en équipondéré
- **WHEN** l'utilisateur choisit « Équipondéré » sur un panier de trois valeurs
- **THEN** le produit est calculé sur la moyenne des performances des trois valeurs

#### Scenario: Changement de famille
- **WHEN** l'utilisateur passe de la famille Rendement à la famille Protection
- **THEN** le produit devient Capital protégé, avec ses paramètres par défaut

### Requirement: Paramètres du formulaire
Le formulaire SHALL proposer les paramètres du mécanisme choisi, préremplis de leurs valeurs par défaut (`product-mechanisms`) :
- Phoenix et Athena : maturité, fréquence d'observation, barrière de rappel, dégressivité et sa fréquence, barrière de protection et son observation, coupon annuel (facultatif). Le Phoenix ajoute la barrière de coupon et l'effet mémoire ;
- reverse convertible : maturité, fréquence du coupon, barrière de protection et son observation, coupon annuel (facultatif) ;
- capital protégé : maturité, plancher ;
- shark fin : maturité, plancher, barrière désactivante et son observation, rebate ;
- discount : maturité, cap ;
- bonus : maturité, barrière et son observation, bonus, cap.

Un paramètre déjà saisi et commun aux deux mécanismes SHALL être gardé quand on change de mécanisme.

#### Scenario: Formulaire d'un Phoenix
- **WHEN** l'utilisateur choisit Autocall Phoenix
- **THEN** le formulaire montre 36 mois, trimestrielle, rappel 100 %, dégressivité 0 par constat, coupon 70 % avec effet mémoire, protection 60 % européenne, et un coupon vide

#### Scenario: Passage à l'Athena
- **WHEN** l'utilisateur passe d'un Phoenix à une Athena
- **THEN** la barrière de coupon et l'effet mémoire disparaissent, la fréquence passe à annuelle, et les autres paramètres saisis sont gardés

#### Scenario: Formulaire d'un discount
- **WHEN** l'utilisateur choisit Discount
- **THEN** le formulaire montre seulement la maturité de 12 mois et le cap de 100 %, sans fréquence d'observation ni coupon

### Requirement: Fréquence et versement du coupon
La fréquence d'observation SHALL être mensuelle, trimestrielle, semestrielle ou annuelle, pour les mécanismes qui en ont une (Phoenix, Athena, reverse convertible). Le formulaire SHALL dire comment le coupon est versé : pour le Phoenix, à chaque observation où il est dû ; pour l'Athena, in fine, cumulé, au rappel ou à l'échéance ; pour la reverse convertible, à chaque observation, quoi qu'il arrive.

#### Scenario: Libellé du coupon de l'Athena
- **WHEN** le mécanisme est l'Athena
- **THEN** le champ du coupon indique « Versé in fine, cumulé, au rappel ou à l'échéance »

#### Scenario: Libellé du coupon de la reverse convertible
- **WHEN** le mécanisme est la reverse convertible à barrière
- **THEN** le champ du coupon indique « Versé à chaque observation, quoi qu'il arrive »

### Requirement: Bornes et cohérence des paramètres
Une valeur hors de ses bornes SHALL être signalée sous son champ, et le produit n'est pas recalculé tant qu'elle n'est pas corrigée. Il en va de même pour une maturité qui n'est pas un multiple de la période d'observation, une barrière de coupon au-dessus de la barrière de rappel, ou un cap sous le bonus. Les bornes sont celles de `product-structurer`, plus : cap de 50 à 200 %, bonus de 100 à 200 %, barrière désactivante de 101 à 200 %, rebate de 0 à 30 %.

#### Scenario: Maturité incompatible
- **WHEN** l'utilisateur saisit 20 mois avec des observations semestrielles
- **THEN** le champ de la maturité indique qu'elle doit être un multiple de 6 mois, et le dernier résultat reste affiché comme périmé

#### Scenario: Barrière de coupon trop haute
- **WHEN** l'utilisateur saisit une barrière de coupon de 105 % avec un rappel à 100 %
- **THEN** le champ de la barrière de coupon indique qu'elle ne peut dépasser la barrière de rappel

#### Scenario: Barrière désactivante trop basse
- **WHEN** l'utilisateur saisit une barrière désactivante de 100 % pour un shark fin
- **THEN** le champ indique « barrière désactivante : de 101 à 200 % »

#### Scenario: Maturité libre sans fréquence
- **WHEN** l'utilisateur saisit 20 mois pour un discount
- **THEN** la maturité est acceptée, le discount n'ayant pas de période d'observation

### Requirement: Calcul du produit
Le produit SHALL être recalculé après chaque modification valide, une fois la saisie arrêtée depuis 400 ms. Le résultat affiche la mesure au pair du mécanisme (`product-mechanisms`) et le taux sans risque retenu, puis l'échéancier. Pendant le calcul, l'ancien résultat est atténué. La mesure se lit selon le mécanisme :
- coupon : le coupon annuel au pair, le coupon par période et la valeur du produit au coupon saisi s'il y en a un ;
- participation : la participation au pair ;
- prix juste : le prix juste, sa décote ou sa prime, et le rendement maximal annualisé, celui d'un remboursement au cap.

#### Scenario: Coupon au pair mensuel
- **WHEN** un Phoenix mensuel est calculé avec un coupon au pair de 8,40 % par an
- **THEN** le résultat affiche « 8,40 % par an », « soit 0,70 % par mois »

#### Scenario: Coupon saisi
- **WHEN** l'utilisateur saisit un coupon de 8 % par an
- **THEN** le résultat affiche le coupon au pair et la valeur du produit avec un coupon de 8 %, en % du nominal

#### Scenario: Participation d'un shark fin
- **WHEN** un shark fin est calculé avec une participation au pair de 74 %
- **THEN** le résultat affiche « Participation au pair 74,00 % », sans coupon

#### Scenario: Prix juste d'un discount
- **WHEN** un discount d'un an au cap de 100 % est calculé avec un prix juste de 92,00 %
- **THEN** le résultat affiche le prix juste de 92,00 %, une décote de 8,00 % et un rendement maximal de 8,70 % par an

### Requirement: Échéancier du produit
L'échéancier SHALL lister chaque observation : son numéro, son mois, sa barrière de rappel (sauf à l'échéance) et, pour le Phoenix, sa barrière de coupon. La dernière ligne est l'échéance et rappelle les barrières du mécanisme à l'échéance : protection, barrière désactivante, barrière du bonus, avec leur observation, ou le cap. Un mécanisme observé à l'échéance seulement a une seule ligne.

#### Scenario: Échéancier d'une Athena annuelle de 3 ans
- **WHEN** une Athena annuelle de 36 mois au rappel de 100 % sans dégressivité est calculée
- **THEN** l'échéancier compte trois lignes : mois 12 et 24 avec un rappel à 100 %, puis l'échéance au mois 36 avec la protection de 60 % européenne

#### Scenario: Échéancier d'un bonus
- **WHEN** un bonus de 24 mois est calculé
- **THEN** l'échéancier compte une seule ligne, l'échéance au mois 24, avec la barrière de 70 % continue, le bonus de 115 % et le cap de 130 %

### Requirement: Produit impossible à calculer
Quand le produit ne peut être calculé, le résultat SHALL en donner la raison : aucun sous-jacent, données manquantes d'une valeur (nommée), paire de moins de 60 rendements communs (nommée), ou aucun coupon (ou aucune participation) positif ne ramène le produit au pair.

#### Scenario: Corrélation inconnue
- **WHEN** deux sous-jacents ont moins de 60 rendements communs
- **THEN** le résultat nomme la paire et dit que leur corrélation ne peut être estimée

#### Scenario: Pas de coupon au pair
- **WHEN** aucun coupon positif ne ramène le produit au pair
- **THEN** le résultat le dit, sans afficher de coupon

### Requirement: Endpoint de calcul d'un produit
`POST /api/products/price` SHALL recevoir les tickers dans l'ordre et les paramètres du produit, et rendre les données des sous-jacents, les paramètres retenus, la mesure au pair (coupon, participation ou prix juste), la valeur au coupon saisi, le taux et l'échéancier, avec leur `provenance`. Des paramètres invalides donnent une erreur 422 qui nomme les champs en cause.

#### Scenario: Même produit, même résultat
- **WHEN** le même produit est demandé deux fois sur le même cache
- **THEN** les deux réponses sont strictement identiques

#### Scenario: Paramètre hors bornes
- **WHEN** la requête demande une maturité de 120 mois
- **THEN** la réponse est une erreur 422 qui nomme la maturité et ses bornes, de 12 à 96 mois

#### Scenario: Mécanisme inconnu
- **WHEN** la requête demande un mécanisme qui n'est pas l'un des sept du formulaire
- **THEN** la réponse est une erreur 422 qui nomme le mécanisme
