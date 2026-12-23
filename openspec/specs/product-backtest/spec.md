# product-backtest Specification

## Purpose

Montre au structureur comment le produit composé se serait comporté sur l'historique réel de son panier, détenu comme un investissement unique relancé à chaque rappel ou échéance, face au panier détenu sur la même période.

## Requirements

### Requirement: Sous-onglet Backtest
L'onglet Structuration SHALL proposer, après « Monte Carlo », le sous-onglet « Backtest » à l'URL `/structuration/backtest`. Il propose l'horizon (5 ans, 10 ans par défaut, 20 ans, « Tout l'historique ») et un bouton « Lancer le backtest ». Le backtest ne part qu'à la demande. Un produit incalculable désactive le bouton, avec une infobulle qui dit pourquoi.

#### Scenario: Ouverture du sous-onglet
- **WHEN** l'utilisateur ouvre le sous-onglet Backtest pour la première fois
- **THEN** l'horizon de 10 ans est proposé, aucun résultat n'est affiché et aucun calcul n'est lancé

#### Scenario: Produit incalculable
- **WHEN** le produit n'a aucun sous-jacent
- **THEN** le bouton « Lancer le backtest » est inactif et son infobulle donne la raison

### Requirement: Historique du backtest
Le backtest SHALL utiliser les clôtures quotidiennes de l'historique complet en cache de chaque sous-jacent, non ajustées des dividendes, restreintes aux séances où tous les sous-jacents ont une clôture. Il SHALL partir de la première séance commune à partir de la dernière séance commune moins l'horizon ; si l'historique commun est plus court, il part de la première séance commune et le résultat SHALL l'indiquer.

#### Scenario: Historique plus court que l'horizon
- **WHEN** l'utilisateur demande 20 ans sur un panier dont l'historique commun commence en 2014
- **THEN** le backtest part de la première séance commune de 2014, et le résultat dit « historique disponible depuis » cette date au lieu de 20 ans

### Requirement: Roulement continu
Le backtest SHALL investir 100 dans le produit à la première séance de l'horizon. À chaque rappel anticipé ou échéance, il SHALL relancer le produit à cette même séance, avec les mêmes termes et un niveau initial égal aux clôtures de ce jour. Le total remboursé (capital et coupons versés pendant la vie du produit) SHALL être réinvesti en entier à la relance.

#### Scenario: Rappel puis relance
- **WHEN** un Phoenix lancé le 3 janvier 2017 est rappelé à l'observation du 3 janvier 2018 avec un total remboursé de 108 % du nominal
- **THEN** un nouveau produit est lancé le 3 janvier 2018, aux clôtures de ce jour, avec 1,08 fois la valeur investie au lancement précédent

#### Scenario: Échéance avec perte
- **WHEN** un produit arrive à échéance avec un remboursement de 62 % du nominal et 4 % de coupons versés
- **THEN** le produit suivant est lancé à cette séance avec 66 % de la valeur investie au lancement précédent

### Requirement: Observations et paiements d'un roll
Chaque roll SHALL suivre les règles de paiement du mécanisme du produit (rappel, coupons, protection, barrière américaine, participation, cap), sur les clôtures réelles. L'observation `k` d'un roll SHALL avoir lieu à la première séance commune à partir de sa date de lancement plus `k` périodes calendaires.

#### Scenario: Barrière américaine touchée
- **WHEN** le panier d'un roll à barrière américaine de 60 % clôture une séance à 58 % de son niveau initial, puis remonte à 90 % à l'échéance
- **THEN** ce roll est remboursé à 90 % du nominal, comme le prévoit le mécanisme

### Requirement: Coupon de référence
Tous les rolls SHALL appliquer le même coupon de référence : le coupon (ou la participation) saisi au formulaire, à défaut la mesure au pair de la simulation de référence du produit. Pour un mécanisme mesuré par son prix juste, chaque roll SHALL être acheté à ce prix. Le résultat SHALL afficher la référence appliquée. Sans mesure au pair, le backtest SHALL être refusé avec la raison.

#### Scenario: Coupon non saisi
- **WHEN** le coupon d'un Phoenix n'est pas saisi et son coupon au pair vaut 9,4 % par an
- **THEN** tous les rolls versent des coupons de 9,4 % par an, et le résultat affiche « coupon appliqué : 9,4 % par an (au pair) »

#### Scenario: Bonus au prix juste
- **WHEN** le prix juste d'un bonus vaut 96 %
- **THEN** chaque roll est acheté à 96 % du nominal, et son total remboursé est rapporté à ce prix

### Requirement: Roll en cours
Le dernier roll, dont l'échéance tombe après la dernière séance commune et qui n'a pas été rappelé, SHALL être marqué « en cours » avec sa date de lancement et le niveau du panier à la dernière séance en % de son niveau initial. Il n'est pas valorisé, et la courbe s'arrête à son lancement. Un historique qui ne couvre aucun roll terminé SHALL donner un refus qui le dit.

#### Scenario: Produit lancé il y a huit mois
- **WHEN** le dernier roll d'un Phoenix de 3 ans a été lancé il y a huit mois sans rappel
- **THEN** la table le marque « en cours », avec sa date de lancement et le niveau actuel du panier, et les indicateurs s'arrêtent à ce lancement

#### Scenario: Aucun roll terminé
- **WHEN** l'historique commun du panier couvre moins d'une maturité et le produit n'est jamais rappelé
- **THEN** le backtest est refusé, avec la date de début de l'historique et la maturité en cause

### Requirement: Courbe de valeur
Le résultat SHALL tracer la valeur du produit roulé (base 100) à chaque date de paiement (coupon, rappel ou échéance). Entre deux dates, la valeur ne change pas : le produit n'est pas valorisé en cours de vie. La courbe SHALL être tracée face au panier équipondéré détenu sur la même période (base 100, clôtures quotidiennes, sans dividendes). Chaque fin de roll SHALL être marquée selon son issue : rappelé, échu sans perte, échu avec perte.

#### Scenario: Courbe d'un Phoenix trimestriel
- **WHEN** la courbe d'un Phoenix trimestriel roulé sur 10 ans est affichée
- **THEN** elle avance par paliers aux dates de paiement, chaque fin de roll porte la couleur de son issue, et la courbe du panier détenu est tracée chaque jour

### Requirement: Indicateurs du backtest
Le résultat SHALL afficher, pour le produit roulé et le panier détenu, la valeur finale, le rendement annualisé et la pire baisse ; puis la période, les nombres de rolls terminés, de rappels, d'échéances sans et avec perte, et le pire roll (lancement, total remboursé). Les deux rendements SHALL courir jusqu'à la fin du dernier roll terminé.

#### Scenario: Comparaison sur la même période
- **WHEN** le dernier roll terminé d'un backtest de 10 ans prend fin le 2 mars 2026
- **THEN** les deux rendements annualisés (produit et panier détenu) sont calculés du début de l'horizon au 2 mars 2026

### Requirement: Durée de vie moyenne
Les indicateurs SHALL comprendre la durée de vie moyenne des rolls terminés, en années et en mois, avec le nombre de rolls sur lequel elle porte.

#### Scenario: Rolls d'un an
- **WHEN** chacun des rolls terminés vit un an
- **THEN** la durée de vie moyenne affichée est « 1,0 an », « 12 mois »

### Requirement: Crises marquées
Le backtest SHALL marquer d'une bande sur la courbe de valeur chaque crise qui recoupe sa fenêtre, prise dans une liste fixe datée du plus haut au plus bas du S&P 500 : bulle internet (24/03/2000 – 09/10/2002), crise financière (09/10/2007 – 09/03/2009), dette européenne (29/04/2011 – 03/10/2011), Covid-19 (19/02/2020 – 23/03/2020), inflation et hausse des taux (03/01/2022 – 12/10/2022).

#### Scenario: Aucune crise dans la fenêtre
- **WHEN** la fenêtre du backtest ne recoupe aucune crise de la liste
- **THEN** ni bande, ni table des crises, ni indicateur « Pertes en crise » ne sont affichés

### Requirement: Crises traversées
Une table « Crises traversées » SHALL donner pour chaque crise marquée : dates bornées à la fenêtre, variation du panier détenu pendant la crise, rolls en vie pendant la crise, ceux finis avec perte, pire total remboursé parmi eux, puis le produit roulé du début de la crise à la fin du dernier de ces rolls, face au panier détenu sur les mêmes dates (« roll en cours » si l'un d'eux n'est pas terminé).

#### Scenario: Covid traversé
- **WHEN** un reverse convertible d'un an lancé le 1er janvier 2020 voit son panier tomber de 45 % sous sa barrière américaine puis finir à 90 %
- **THEN** la ligne Covid-19 montre un panier à −45 %, 1 roll touché, 1 avec perte, et le produit du début de la crise à la fin de ce roll face au panier sur les mêmes dates

### Requirement: Pertes en crise
Un indicateur « Pertes en crise » SHALL donner le nombre de rolls terminés avec perte parmi ceux en vie pendant au moins une crise, face au même décompte pour les autres rolls terminés.

#### Scenario: Une perte en crise
- **WHEN** un seul roll, en vie pendant le Covid, finit avec perte parmi quatre rolls terminés dont deux touchés par une crise
- **THEN** l'indicateur affiche « 1 sur 2 » et « hors crise : 0 sur 2 »

### Requirement: Table des rolls
Le résultat SHALL lister les rolls dans l'ordre : date de lancement, issue (rappelé à l'observation n, échu sans perte, échu avec perte, en cours), date de fin, durée, total remboursé en % du nominal et valeur du produit roulé à la fin du roll.

#### Scenario: Roll rappelé
- **WHEN** un roll est rappelé à sa deuxième observation annuelle
- **THEN** sa ligne indique « rappelé (obs. 2) », la date de fin, une durée de 2 ans et son total remboursé

### Requirement: Commentaire IA du backtest
Après les chiffres, le résultat SHALL afficher un commentaire de 120 mots au plus, rédigé par l'IA à partir des seuls indicateurs et rolls calculés. Il cite les chiffres sans en inventer et ne donne aucun conseil d'investissement. Le commentaire SHALL être signalé comme rédigé par l'IA. Sans clé API ou en cas d'échec, l'écran SHALL rester complet et dire que le commentaire est indisponible.

#### Scenario: Clé API absente
- **WHEN** le backend n'a pas de clé Anthropic
- **THEN** les indicateurs, la courbe et la table sont affichés, et la place du commentaire dit « Commentaire IA indisponible »

#### Scenario: Commentaire rédigé
- **WHEN** le backtest se termine et l'IA répond
- **THEN** les chiffres s'affichent d'abord, puis le commentaire, marqué « Rédigé par l'IA », qui cite le rendement annualisé affiché

### Requirement: Avertissements du backtest
Le résultat SHALL dire, en Texte 3 : les performances passées ne préjugent pas des performances futures ; le panier est celui d'aujourd'hui (biais du survivant) ; les termes d'aujourd'hui sont appliqués à tout l'historique ; le produit n'est pas valorisé entre deux paiements ; la performance du panier détenu est hors dividendes ; ni frais ni risque de l'émetteur ne sont comptés.

#### Scenario: Résultat affiché
- **WHEN** un résultat de backtest est affiché
- **THEN** les avertissements sont visibles sous la courbe et la table

### Requirement: Résultat périmé du backtest
Quand le produit ou l'horizon change après un backtest, le résultat SHALL rester affiché, atténué, marqué « Produit modifié depuis le backtest », avec le bouton « Relancer le backtest ».

#### Scenario: Coupon modifié
- **WHEN** l'utilisateur change le coupon après un backtest, puis revient au sous-onglet Backtest
- **THEN** l'ancien résultat est atténué, marqué périmé, et le bouton propose de relancer

### Requirement: Endpoints du backtest
`POST /api/products/backtest` SHALL recevoir le corps de `POST /api/products/price` et un horizon parmi 5, 10, 20 ans et « max », et rendre le résultat, ou le motif d'un refus. Il SHALL n'ajouter aucun appel aux sources : il lit l'historique déjà assuré par le calcul du produit. `POST /api/products/backtest/commentary` SHALL recevoir le même corps, recalculer le backtest et rendre le commentaire, ou son indisponibilité. Un autre horizon donne une erreur 422.

#### Scenario: Horizon refusé
- **WHEN** la requête demande un horizon de 7 ans
- **THEN** la réponse est une erreur 422 qui liste les horizons acceptés

#### Scenario: Même résultat à chaque appel
- **WHEN** le même produit et le même horizon sont envoyés deux fois, le même jour
- **THEN** les deux réponses sont identiques
