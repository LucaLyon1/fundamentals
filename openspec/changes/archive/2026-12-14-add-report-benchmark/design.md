# Design

Rappel : les specs font foi sur tout autre document (ce design, DESIGN.md, PLAN.md, README).

## Context

- `simulate_paths` tire des trajectoires neutres au risque : chaque sous-jacent dérive à `r − q − σ²/2`. Avec `keep_assets=True`, il garde le niveau de chaque sous-jacent à chaque observation (`asset_levels`, trajectoires × observations × sous-jacents). `ProductService._simulate` ne le demande aujourd'hui que pour un worst-of (pour `worst_of_risk`).
- `cashflows` donne, par trajectoire : `redemption` (remboursement non actualisé, en % du nominal), `unit` (coupons non actualisés pour un coupon de 1 % par an), `life` (durée de vie en années) et `lived` (observations vécues ; l'indice de fin de vie est `lived − 1`).
- `_simulate` met en mémoire, par produit, ce que lisent le calcul, le Diagnostic et le rapport (`stats`, `risk`, `sample`) ; le rapport l'obtient par `report_parts` (`ReportParts`).
- `product_report.py` met en forme chaque section en dictionnaires simples pour le gabarit Jinja `product_report.html` ; `out_of_ten` y donne déjà les fréquences sur 10.

## Goals / Non-Goals

**Goals:** des chiffres calculés une seule fois, sur la simulation de référence déjà en mémoire, sans tirage supplémentaire ; un calcul pur, testable sans réseau.

**Non-Goals:** pas de nouveau modèle de l'API publique, pas de calcul à l'écran.

## Decisions

**1. Calcul pur `benchmark(terms, sim, flows, market, coupon_pct)` dans `product_diagnosis.py`.** La valeur du produit se calcule sur `redemption_pv` et `unit_pv`, sans argument de plus. À côté de `worst_of_risk`, qui lit déjà `sim` et `flows`. Il rend un modèle `Benchmark` : trois lignes (`product`, `direct`, `deposit`) avec `p5`, `p50`, `p95` (rendement annualisé, en %) et `loss_probability`, puis `beats_direct` et `beats_deposit` (en %) et `value_pct` (valeur du produit en % du nominal ; 100 au coupon au pair).

**2. Multiples par trajectoire, à l'échéance `T` du produit (en années), durée de vie `L = flows.life`.**
- Produit : `M = (redemption + c × unit) / 100 × exp(r (T − L))`, `c` le coupon saisi, sinon le coupon au pair. Coupons sans réinvestissement en cours de vie ; le montant reçu au rappel est placé au taux sans risque jusqu'à l'échéance.
- Investissement direct : `M = moyenne_j(asset_levels[p, −1, j] × exp(q_j × T))`. Le niveau simulé est le cours (dérive `r − q`) ; `exp(q_j T)` y ajoute les dividendes réinvestis. Achat équipondéré au départ, sans rééquilibrage : moyenne des multiples, pas des rendements logarithmiques.
- Compte à terme : `M = exp(r T)`.
- Rendement annualisé `M^(1/T) − 1` ; perte : `M < 1` ; « fait mieux » : rendement annualisé strictement supérieur sur la même trajectoire (même `T`, donc comparer les multiples suffit).
Le compte à terme a le même rendement annualisé `e^r − 1` sur toutes les trajectoires : ses trois centiles sont égaux (scénario de la spec).
Alternative écartée : détenir chaque placement le temps de vie du produit sur la trajectoire. Un rappel survient quand les actions ont monté ; annualiser un gain de trois mois donnait un 95e centile de l'investissement direct de +106 % à +325 % par an sur des paniers réels, écrasait l'échelle commune et se lisait mal. L'horizon fixe est la présentation d'usage.

**3. Simulation de référence avec `keep_assets=True` pour tous les paniers.** Le surcoût mémoire est transitoire (5 000 × observations × sous-jacents flottants pendant le calcul, 38 Mo pour 10 valeurs et 96 observations mensuelles ; temps de calcul inchangé), et seul le résultat agrégé est gardé en mémoire (`entry["benchmark"]`). Les tirages ne changent pas : la graine et la grille sont les mêmes, donc les chiffres déjà affichés restent identiques. Alternative écartée : une seconde simulation pour le rapport, qui ne serait plus « les mêmes trajectoires ».

**4. Coupon du produit.** `_simulate` a déjà le taux au pair (`_fair(flows)`) : coupon au pair, ou participation au pair pour la note à capital protégé (`unit` vaut alors une participation de 1 %). Le calcul prend le coupon saisi s'il existe et que le produit n'est pas une note (valeur = `stats.value_at_coupon_pct`), sinon le taux au pair s'il est positif (valeur = 100) ; sans l'un ni l'autre, pas de comparaison (`None`) et la section est omise. C'est la même règle que le coupon de référence de `stats`.

**5. Mise en forme.** `product_report.benchmark_rows(parts)` rend les trois lignes avec leurs libellés (« Ce produit », « Investissement direct dans le panier » ou « … dans ASML », « Compte à terme à 2,53 % »), les positions de la barre en % d'une échelle commune (du plus petit 5e centile, borné à 0 s'il est positif, au plus grand 95e centile, borné à 0 s'il est négatif ; repère du zéro), le constat (`out_of_ten`) et la note. Gabarit : un tableau à quatre colonnes de chiffres (5e centile, médiane, 95e centile, perte en capital) et une colonne de barre, en CSS positionné comme la barre des facteurs du profil ; une section `<section id="placements-simples">` après `#profil-de-remboursement`.

## Risks / Trade-offs

- [Placement au taux sans risque après un rappel] → hypothèse simple et neutre ; dans la réalité, le client réinvestit souvent dans un nouveau produit. La note le dit.
- [Lecture « le produit rapporte autant que les actions » mal comprise] → la note dit pourquoi la valeur moyenne est la même (simulation de valorisation) et que la comparaison porte sur la dispersion.
- [Panier multidevise] → même simplification que le pricing : tout est lu dans la devise du produit, sans effet de change.

## Migration Plan

Ajout pur : une section du PDF. Retour arrière : la retirer, et rendre `keep_assets` au worst-of seul.
