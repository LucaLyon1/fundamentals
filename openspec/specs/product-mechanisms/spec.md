# product-mechanisms Specification

## Purpose

Définit les mécanismes du sous-onglet Produit, leur famille, leurs paramètres par défaut, leurs paiements et la mesure au pair que le structureur cherche pour chacun.

## Requirements

### Requirement: Familles des mécanismes
Les mécanismes du sous-onglet Produit SHALL se ranger en trois familles, dans cet ordre :
- **Rendement** : Autocall Phoenix, Athena, Reverse convertible à barrière, Discount ;
- **Protection** : Capital protégé, Shark fin ;
- **Participation** : Bonus.

Aucun produit à levier n'est proposé.

#### Scenario: Produits de la famille Protection
- **WHEN** le structureur choisit la famille Protection
- **THEN** les produits proposés sont « Capital protégé » et « Shark fin », dans cet ordre

#### Scenario: Famille d'un produit existant
- **WHEN** le produit conservé dans le navigateur est une Athena
- **THEN** la famille affichée est Rendement et le produit Athena

### Requirement: Mesure au pair
Chaque mécanisme SHALL avoir une mesure au pair, la valeur qui ramène la valeur actualisée du produit à 100 % du nominal, hors marge :
- **coupon** annuel pour Phoenix, Athena et reverse convertible ;
- **participation** à la hausse pour capital protégé et shark fin ;
- **prix juste** pour discount et bonus : la valeur actualisée du remboursement, en % du niveau initial. Il est donné avec sa **décote** (100 − prix) s'il est sous 100 %, ou sa **prime** (prix − 100) au-dessus.

#### Scenario: Prix juste d'un bonus au-dessus du pair
- **WHEN** la valeur actualisée simulée du remboursement d'un bonus vaut 102,3 %
- **THEN** le prix juste affiché est 102,30 %, avec une prime de 2,30 %

#### Scenario: Pas de participation au pair
- **WHEN** le plancher d'une note à capital protégé coûte à lui seul plus que le nominal
- **THEN** le résultat dit qu'aucune participation positive ne ramène le produit au pair

### Requirement: Paramètres par défaut des mécanismes
Chaque mécanisme SHALL avoir ses valeurs par défaut. Phoenix et Athena gardent celles de `product-structurer`. Les autres :
- reverse convertible : 12 mois, coupon trimestriel, protection 60 % observée à maturité ;
- capital protégé : 60 mois, plancher 100 % ;
- shark fin : 36 mois, plancher 100 %, barrière désactivante 130 % observée à maturité, rebate 5 % ;
- discount : 12 mois, cap 100 % ;
- bonus : 24 mois, barrière 70 % observée en continu, bonus 115 %, cap 130 %.

#### Scenario: Shark fin par défaut
- **WHEN** le structureur choisit Shark fin
- **THEN** le formulaire montre 36 mois, un plancher de 100 %, une barrière désactivante de 130 % observée à maturité et un rebate de 5 %

### Requirement: Observation à l'échéance seulement
Capital protégé, shark fin, discount et bonus SHALL n'avoir qu'une observation, l'échéance, et pas de fréquence d'observation. Leur durée de vie est la maturité. Une barrière observée en continu SHALL être suivie par sous-pas hebdomadaires sur toute la maturité.

#### Scenario: Barrière du bonus touchée en cours de vie
- **WHEN** la trajectoire d'un bonus de 24 mois à barrière continue de 70 % passe à 65 % au mois 8, puis finit à 110 %
- **THEN** la barrière est touchée, et le remboursement est de 110 % du nominal, sans bonus

### Requirement: Paiement de la reverse convertible
La reverse convertible à barrière SHALL verser son coupon à chaque observation quoi qu'il arrive. À l'échéance, elle rembourse 100 % du nominal si la protection n'est pas franchie, sinon la performance finale du sous-jacent (`product-structurer`).

#### Scenario: Protection franchie
- **WHEN** une reverse convertible à protection européenne de 60 % finit à 50 % du niveau initial
- **THEN** elle rembourse 50 % du nominal, plus le dernier coupon

### Requirement: Paiement du capital protégé
La note à capital protégé SHALL rembourser à l'échéance son plancher plus la participation à la hausse du sous-jacent : plancher + participation × max(performance finale, 0).

#### Scenario: Hausse de 20 %
- **WHEN** une note à plancher 100 % et participation 60 % finit à +20 %
- **THEN** elle rembourse 112 % du nominal

### Requirement: Paiement du shark fin
Le shark fin SHALL rembourser à l'échéance son plancher plus la participation à la hausse, comme une note à capital protégé, tant que la barrière désactivante n'est pas touchée. Une fois touchée, il rembourse le plancher plus le rebate, versé à l'échéance. La barrière est observée à maturité (par défaut) ou en continu.

#### Scenario: Barrière non touchée
- **WHEN** un shark fin à plancher 100 %, participation 80 %, barrière 130 % observée à maturité finit à +25 %
- **THEN** il rembourse 120 % du nominal

#### Scenario: Barrière touchée
- **WHEN** le même shark fin, rebate 5 %, finit à +40 %
- **THEN** il rembourse 105 % du nominal

#### Scenario: Barrière continue touchée puis retombée
- **WHEN** un shark fin à barrière continue de 130 % passe à 135 % en cours de vie, puis finit à +10 %
- **THEN** il rembourse le plancher plus le rebate, et non la participation

### Requirement: Paiement du discount
Le discount SHALL rembourser à l'échéance la performance finale du sous-jacent plafonnée au cap : 100 × min(niveau final, cap), en % du niveau initial. Il n'a ni coupon ni protection ; son rendement vient de la décote du prix d'achat.

#### Scenario: Fin au-dessus du cap
- **WHEN** un discount au cap de 100 % finit à +15 %
- **THEN** il rembourse 100 % du niveau initial

#### Scenario: Fin en baisse
- **WHEN** le même discount finit à −30 %
- **THEN** il rembourse 70 % du niveau initial

### Requirement: Paiement du bonus
Le bonus SHALL rembourser à l'échéance, si la barrière n'a jamais été touchée, la plus grande valeur entre le niveau final et le bonus, plafonnée au cap. Si la barrière a été touchée, il rembourse le niveau final plafonné au cap. Le cap SHALL être au moins égal au bonus.

#### Scenario: Barrière jamais touchée, fin en légère baisse
- **WHEN** un bonus à barrière 70 %, bonus 115 % et cap 130 % finit à −10 % sans avoir touché la barrière
- **THEN** il rembourse 115 % du niveau initial

#### Scenario: Fin au-dessus du cap
- **WHEN** le même bonus finit à +45 %
- **THEN** il rembourse 130 % du niveau initial

#### Scenario: Cap sous le bonus
- **WHEN** le structureur saisit un cap de 110 % avec un bonus de 115 %
- **THEN** le champ du cap indique qu'il ne peut être sous le bonus, et le produit n'est pas recalculé

### Requirement: Perte en capital des certificats
Pour le discount et le bonus, achetés à leur prix juste, le total remboursé, la perte en capital et la perte moyenne SHALL être exprimés pour 100 investis au prix juste : un remboursement R pour un prix P donne 100 × R / P. Il y a perte quand ce montant est sous 100.

#### Scenario: Discount remboursé sous son prix
- **WHEN** un discount de prix juste 92 % rembourse 87,4 % du niveau initial
- **THEN** cette trajectoire compte en perte, avec un total remboursé de 95 % pour 100 investis
