## ADDED Requirements

### Requirement: Fréquence de la dégressivité
La dégressivité de la barrière de rappel SHALL porter une fréquence : « par constat », à chaque observation (par défaut), ou « annuelle », une fois par an. La term sheet et l'échéancier SHALL indiquer cette fréquence.

#### Scenario: Fréquence absente
- **WHEN** un produit est demandé avec une dégressivité de 2 points sans fréquence
- **THEN** la dégressivité s'applique à chaque observation, et la term sheet liste la fréquence « par constat » parmi les valeurs par défaut

## MODIFIED Requirements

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
