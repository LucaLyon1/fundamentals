# Spec Delta

## MODIFIED Requirements

### Requirement: Ouverture depuis le formulaire
Les champs chiffrés du mécanisme, hors coupon saisi et hors fréquences, SHALL porter en coin une icône « Sensibilité » (bouton nommé « Sensibilité de <paramètre> ») :
- Phoenix : barrières de protection, de rappel et de coupon, dégressivité, maturité ;
- Athena : les mêmes sans la barrière de coupon ;
- reverse convertible : protection, maturité ;
- capital protégé : plancher, maturité ;
- shark fin : plancher, barrière désactivante, rebate, maturité ;
- discount : cap, maturité ;
- bonus : barrière, bonus, cap, maturité.

L'icône ouvre une modale de matrice pour ce paramètre. Elle SHALL être désactivée tant que le produit ne peut pas être calculé (saisie invalide, aucun sous-jacent, erreur de calcul).

#### Scenario: Icône d'un champ
- **WHEN** le produit Phoenix est calculé et le structureur clique l'icône du champ barrière de protection
- **THEN** une modale « Sensibilité · Barrière de protection » s'ouvre sur la matrice de ce paramètre

#### Scenario: Produit incalculable
- **WHEN** la maturité saisie n'est pas un multiple de la période d'observation
- **THEN** les icônes sont désactivées et aucune modale ne s'ouvre

#### Scenario: Athena
- **WHEN** le mécanisme est l'Athena
- **THEN** le champ barrière de coupon n'existe pas et aucune icône ne le propose

#### Scenario: Paramètre d'un autre mécanisme
- **WHEN** une requête de sensibilité d'un discount demande la barrière de protection en lignes
- **THEN** la réponse est une erreur 422 qui dit que le discount n'a pas ce paramètre

### Requirement: Axes de la matrice
Les lignes SHALL donner cinq valeurs du paramètre cliqué, centrées sur la valeur saisie puis décalées d'un nombre entier de pas pour rester dans ses bornes. Le pas est de 5 points pour une barrière, un plancher, un cap ou un bonus, de 1 point pour la dégressivité et le rebate, de 12 mois pour la maturité. Les colonnes SHALL suivre un axe choisi dans la modale, parmi les autres paramètres de l'icône et la volatilité. L'axe par défaut est la maturité ; pour des lignes de maturité, c'est le premier autre paramètre du mécanisme, dans l'ordre de l'icône.

#### Scenario: Lignes centrées puis décalées
- **WHEN** la barrière de protection saisie vaut 15 %
- **THEN** les lignes valent 10, 15, 20, 25 et 30 %

#### Scenario: Axe des colonnes par défaut
- **WHEN** la modale s'ouvre sur la barrière de coupon d'un produit de 5 ans
- **THEN** les colonnes sont les maturités 3, 4, 5, 6 et 7 ans

#### Scenario: Changer d'axe
- **WHEN** le structureur choisit « Barrière de rappel » comme axe des colonnes
- **THEN** la matrice est recalculée avec cinq barrières de rappel en colonnes ; le paramètre des lignes n'est pas proposé comme axe des colonnes

#### Scenario: Lignes de maturité d'un discount
- **WHEN** la modale s'ouvre sur la maturité d'un discount
- **THEN** les colonnes sont cinq caps, centrés sur le cap saisi

### Requirement: Cases de la matrice
Chaque case SHALL donner la mesure au pair du mécanisme (`product-mechanisms`) pour la combinaison, coupon, participation ou prix juste, et, en second, sa probabilité de perte en capital. La teinte de la case SHALL être proportionnelle à la mesure dans l'étendue de la matrice, sans connotation de bon ou de mauvais. La case du produit saisi SHALL être encadrée et redonner exactement la mesure au pair affichée dans le résultat.

#### Scenario: Case du produit
- **WHEN** le résultat affiche un coupon au pair de 9,21 %
- **THEN** la case encadrée de la matrice affiche 9,21 %

#### Scenario: Combinaison impossible
- **WHEN** une case combine une barrière de coupon au-dessus de la barrière de rappel
- **THEN** elle affiche un tiret, et son infobulle dit « combinaison impossible : barrière de coupon au-dessus de la barrière de rappel »

#### Scenario: Aucun coupon positif
- **WHEN** aucun coupon positif ne ramène au pair la combinaison d'une case
- **THEN** la case affiche un tiret, sans teinte

#### Scenario: Prix juste d'un bonus
- **WHEN** la matrice d'un bonus est affichée
- **THEN** chaque case donne le prix juste de sa combinaison, et une case au cap sous le bonus affiche un tiret, « combinaison impossible : cap sous le bonus »
