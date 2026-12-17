# Design

> **Consigne : les specs ont toujours la priorité.** En cas d'écart entre ce document (ou `DESIGN.md`) et les specs (`specs/`), ce sont les specs qui font foi.

## Context

- Le moteur (`structurer.py`) simule des trajectoires aux dates d'observation (`simulate_paths`), puis `cashflows` donne par trajectoire un remboursement et un « flux unitaire » (coupon de 1 % par an, ou participation de 1 %). La mesure au pair est la solution d'une équation linéaire, `_fair_of` : (100 − remboursement actualisé) / flux unitaire actualisé.
- Quatre archétypes existent déjà : `autocall_phoenix`, `athena`, `barrier_reverse_convertible`, `capital_protected_note`. Seuls les deux premiers passent la validation du formulaire (`BUILDER_ARCHETYPES`, `field_errors`).
- Plusieurs endroits testent l'archétype en dur :
  - `note = archetype == "capital_protected_note"` dans `stats`, `structure` et le rapport ;
  - `FILE_ARCHETYPES` du rapport, limité à Phoenix et Athena : un rapport de reverse convertible lèverait une `KeyError` ;
  - le refus de la barrière de coupon d'une Athena dans `main.py` ;
  - `Measure = Literal["coupon", "participation"]` dans `product_analytics`.
- Une barrière américaine est suivie par sous-pas hebdomadaires, mais seulement quand le produit a une fréquence d'observation. Sans fréquence, elle ne serait vue qu'à l'échéance.
- Seul le minimum courant est suivi (barrière basse). Le shark fin a besoin d'un maximum courant.
- `worst_of_risk` rend `None` sans barrière de protection : le bloc Risque worst-of disparaît déjà de lui-même pour ces mécanismes.

## Goals / Non-Goals

**Goals :**
- Un seul moteur et un seul chemin de calcul pour les sept mécanismes. Diagnostic, Monte Carlo, sensibilité, Comparaison et rapport les prennent tous sans code propre à chacun, sauf les libellés.
- Ne rien changer aux chiffres des quatre mécanismes existants : mêmes graines, mêmes trajectoires, mêmes résultats au centième.

**Non-Goals :**
- Remanier `cashflows` en briques composables (coupon, rappel, protection, participation).
- Toucher au Terminal, qui partage le moteur mais reste sur ses quatre mécanismes.

## Decisions

### 1. Trois archétypes de plus, mêmes champs autant que possible

`shark_fin`, `discount_certificate` et `bonus_certificate` rejoignent le type `Archetype`. On réutilise les champs existants quand le sens est le même :
- `capital_protection_floor_pct` : plancher du shark fin ;
- `protection_barrier_pct` et `barrier_observation` : barrière du bonus et son observation ;
- `barrier_observation` : aussi l'observation de la barrière désactivante du shark fin, qui n'a pas de protection.

Quatre champs nouveaux, nuls hors de leur mécanisme : `cap_pct`, `bonus_level_pct`, `knock_out_barrier_pct`, `rebate_pct`. Défauts et bornes vont dans `DEFAULTS` et `BOUNDS`, qui restent la source unique servie au front par la configuration du produit.

*Alternative écartée* : des champs dédiés par mécanisme (`bonus_barrier_pct`…). Plus explicites, mais il faudrait dupliquer la logique de barrière américaine, le risque worst-of et le repère des graphiques.

### 2. La famille est une table, pas un champ

`FAMILIES = {"yield": [...], "protection": [...], "participation": [...]}`, côté front seulement. La famille se déduit de l'archétype, et rien de nouveau n'est conservé ni envoyé. Un produit conservé dans le navigateur garde sa famille sans migration.

### 3. Trois mesures, une fonction

`Measure = Literal["coupon", "participation", "price"]`, donnée par une table d'archétype à mesure. Une fonction `measure_value(terms, flows)` remplace les appels `_positive(_fair(flows))` de la matrice, de la convergence par blocs et des suggestions :
- **coupon** et **participation** : la résolution linéaire existante, positive ou nulle ;
- **price** : la moyenne du remboursement actualisé, sans résolution. Le flux unitaire d'un certificat est nul.

*Alternative écartée* : faire passer le prix par l'équation linéaire, avec un flux unitaire de 1 versé d'avance, ce qui donne la décote. Ça marche, mais une prime de bonus (décote négative) se ferait éliminer par le filtre « positif », et le code y perd en clarté.

`ProductStats` et `ProductPriceOut` gagnent `fair_price_pct`. `fair_coupon_pct` et `fair_participation_pct` gardent leur sens. Le booléen `note` de `stats` et de `structure` devient un test sur la mesure (`participation`). Le shark fin hérite ainsi de tout le traitement de la note à capital protégé.

### 4. Paiements (`cashflows`)

On ajoute une branche par nouvel archétype, à côté de celle de la note protégée. Toutes paient à l'échéance seulement, avec `x` le niveau final :
- shark fin : `redemption = plancher + rebate × ko`, `unit = max(x − 1, 0) × (1 − ko)`. `ko` vaut `touched_up` en observation continue, sinon `x ≥ barrière`. Le rebate est versé à l'échéance, même si la barrière est touchée avant.
- discount : `redemption = 100 × min(x, cap)`, `unit = 0`.
- bonus : `redemption = 100 × min(max(x, bonus), cap)` si la barrière n'est pas touchée, sinon `100 × min(x, cap)`. « Touchée » se lit comme pour la protection d'une BRC : `sim.touched` en continu, sinon `x < barrière`. `unit = 0`.

`breached` vaut « barrière touchée » pour le bonus, et `False` pour les trois autres. Le shark fin expose `ko` à part, pour l'indicateur du Diagnostic.

### 5. Trajectoires (`simulate_paths`)

- **Sous-pas sans fréquence** : avec une barrière continue et pas de fréquence, `sub = ceil(52 × maturité / 12)` sous-pas sur l'unique pas. Le calcul est inchangé pour les produits qui ont une fréquence : leurs graines et leurs résultats ne bougent pas.
- **Maximum courant** : seulement pour une barrière désactivante continue, il donne `Paths.touched_up`. Le tableau du minimum courant reste tel quel.
- Le test `american` couvre aussi le cas « barrière désactivante en continu ».

### 6. Pertes des certificats pour 100 investis

`stats` met à l'échelle le remboursement d'un certificat par `100 / prix juste` avant de calculer la perte, la perte moyenne et les quantiles (`product-mechanisms`, « Perte en capital des certificats »). Le benchmark du rapport fait de même. Les autres mécanismes ne changent pas.

### 7. Payoff à l'échéance

`payoff_point` gagne les trois branches. La seconde courbe, `redemption_touched`, déjà tracée pour une barrière américaine, sert à :
- le bonus en continu (barrière touchée : `min(x, cap)`) ;
- le shark fin en continu (désactivé : plancher + rebate, plat).

Les repères de barrières du graphique viennent d'une table par mécanisme (`_barriers` du rapport, et son équivalent front s'il existe).

### 8. Sensibilité

Une table `SENSITIVITY_PARAMS[archetype]` donne les paramètres d'icône, dans l'ordre (`product-sensitivity`). Elle remplace le refus en dur de l'Athena dans `main.py` : un axe absent de la table donne une 422 qui nomme le mécanisme. Le pas d'un paramètre se lit dans une table `STEPS` (barrières, plancher, cap et bonus à 5 points ; dégressivité et rebate à 1 point ; maturité à 12 mois). La combinaison impossible « cap sous le bonus » rejoint celle de la barrière de coupon.

### 9. Formulaire

- Deux `Toggle` : la famille, puis le produit de la famille, quatre boutons au plus. Le `select` à sept options est écarté : il cache les familles, alors que c'est justement ce qu'on veut montrer.
- Les champs affichés suivent une table `FIELDS[archetype]`, à la place des tests `phoenix` en dur.
- `switchArchetype` garde déjà les valeurs communes ; un champ sans objet pour le nouveau mécanisme est mis à nul.

### 10. Rapport

Les tests d'archétype passent dans de petites tables : mot du fichier, ligne des termes, paramètres de la grille, cartes des résultats, paragraphe de perte en capital. Sans barrière de rappel, on omet ce qui en dépend (lecture du rappel, cartes de rappel). Sans observation intermédiaire, on omet le graphique de l'échéancier et les trajectoires (`product-report`).

## Risks / Trade-offs

- [Le Terminal partage le type `Archetype` : son modèle léger pourrait choisir un nouveau mécanisme] → Le Terminal est en pause et caché. Ses paramètres sont validés contre `DEFAULTS` : rien ne plante. Si l'on reprend le Terminal, il faudra restreindre son schéma.
- [Sous-pas hebdomadaires sur 24 mois et 50 000 trajectoires pour un bonus panier : 104 pas × 50 000 × n] → C'est le même ordre de grandeur qu'un Phoenix mensuel de 8 ans à barrière américaine, qui existe déjà. Le Monte Carlo par blocs borne la mémoire.
- [Un discount ou un bonus n'a pas de prix « au pair » au sens d'un coupon : le structureur pourrait chercher le cap qui donne une décote voulue] → Le pricer inverse est hors périmètre. La matrice de sensibilité sur le cap donne la même lecture.
- [Barrière continue approchée chaque semaine] → La probabilité de toucher est un peu sous-estimée, déjà dite pour la BRC. On garde la même mention.
- [Les chiffres des mécanismes existants doivent rester identiques] → Des tests de non-régression comparent, avant et après, le coupon au pair et les probabilités d'un Phoenix, d'une Athena, d'une BRC et d'une note sur un marché figé.

## Migration Plan

Aucune migration de données. Un produit conservé dans le navigateur est complété par les valeurs par défaut de son mécanisme, comme aujourd'hui. Retour arrière : revenir au commit précédent.

## Open Questions

- Les valeurs par défaut des nouveaux mécanismes (bonus 115 %, cap 130 %, désactivation 130 %, rebate 5 %) sont des valeurs de marché courantes, à faire confirmer par le structureur. Elles ne changent ni l'approche ni les tâches.
