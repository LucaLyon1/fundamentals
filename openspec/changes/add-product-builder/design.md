# Design

> **Consigne : les specs ont toujours la priorité.** En cas d'écart entre ce document (ou `DESIGN.md`) et les specs (`specs/`), ce sont les specs qui font foi.

## Context

- Le pricing existe et ne dépend pas de l'IA : `structurer.py` (paramètres, défauts, bornes, Monte Carlo à 5 000 trajectoires et graine 42, coupon au pair, échéancier, payoff, stress) et `product_analytics.py` (backtest, grille, sensibilités).
- Ses données de marché viennent du panier du Terminal : historique complet par `on_demand_cache`, volatilités et corrélations par `basket.py`, taux selon la devise du premier sous-jacent.
- Un panier du Terminal ne peut contenir que des valeurs de l'univers : `StockInputs` part d'une ligne du Screener (`ScreenerStock`).
- Le Terminal est en pause (`pause-terminal`). Ce change ne passe pas par `terminal_service`.

## Goals / Non-Goals

**Goals :**
- Un service de produit sans IA, appelé par un endpoint, qui réutilise le moteur tel quel.
- Des sous-jacents hors univers, sans rafale d'appels Yahoo.
- Un formulaire qui recalcule vite, sans bouton « Calculer ».

**Non-Goals :**
- Modèle de volatilité implicite ou locale, calibration sur des options.
- Retoucher le Terminal pour la nouvelle fréquence de dégressivité, au-delà du champ et de sa valeur par défaut.

## Decisions

### 1. Un service de produit neutre, à côté du Terminal
Nouveau module (par exemple `product_service.py`), qui :
1. résout chaque ticker en entrée de panier : ligne du Screener pour une valeur de l'univers, fiche récupérée à la demande sinon (décision 2) ;
2. charge l'historique complet de chaque valeur par le même chemin que le Terminal (`on_demand_cache`, 24 h) ;
3. calcule volatilités, corrélations et taux avec `basket.py` et les règles de `product-structurer` ;
4. appelle `structurer.resolve_terms`, la simulation, `stats` et l'échéancier.

Les fonctions utiles qui vivent aujourd'hui dans `TerminalTools` (historique d'un panier, entrées d'un panier) sont déplacées dans un module neutre que les deux appelants partagent. On n'instancie pas les outils du Terminal depuis le service.
Alternative écartée : appeler `TerminalTools` directement. Le service dépendrait d'un code en sommeil et de son univers de correspondance des noms.

### 2. Valeur hors univers : fiche et historique à la demande, une à la fois
- Fiche : la récupération unitaire de la couche approfondie (`fetch_raw` puis `normalize`), qui donne nom, place, devise, secteur, PEG, dividende et objectif de cours.
- Historique : `max`, comme pour un panier.
- Les deux sont gardés 24 h dans `on_demand_cache`, sous un verrou par clé, avec `with_retry`.
- Les ajouts sont traités l'un après l'autre : jamais plus d'une valeur hors univers récupérée à la fois.
- La ligne du sous-jacent est construite au format d'une ligne du Screener, champs inconnus à `null`. Le reste du pipeline ne fait pas la différence.

### 3. Recherche de ticker par `yfinance.Search`
- `yf.Search(q, max_results=20).quotes`, filtrées sur `quoteType == "EQUITY"`, places hors marché écartées (`PNK`, `OQB`, `OQX`, `OEM`, `OGM`, `OBB`), puis les 8 premières.
- La place affichée est `exchDisp` (« Paris », « NASDAQ »).
- Le cache SQLite est indexé par texte normalisé, gardé 24 h.
- Essai du 11 décembre 2026 : « lvmh » rend MC.PA, LVMUY (PNK), LVMHF (PNK), MOH.DE, MC.VI. Le filtre garde MC.PA, MOH.DE et MC.VI.

### 4. Dégressivité annuelle dans le moteur
- Nouveau champ `autocall_step_down_frequency` : `"observation"` (défaut) ou `"annual"`, dans `ProductParams` et `ProductTerms`.
- `autocall_barriers` et `final_autocall_level` calculent la baisse par observation : `k × step` par constat, `⌊(mois − 1) / 12⌋ × step` en annuel.
- Le backtest et la grille passent par ces fonctions et suivent sans autre changement.
- Avec des observations annuelles, les deux fréquences donnent le même échéancier.

Règle retenue : la barrière baisse au premier constat de chaque nouvelle année. Le constat du mois 12 appartient encore à la première année.

### 5. Calcul synchrone, déclenché par le formulaire
- `POST /api/products/price` calcule en une requête (5 000 trajectoires, de l'ordre de la seconde au pire : 10 sous-jacents, 8 ans, barrière américaine).
- Le frontend attend 400 ms d'arrêt de saisie, annule la requête précédente (`AbortController`) et atténue l'ancien résultat.
- Les erreurs de champ sont vérifiées côté client avant l'envoi, avec les mêmes bornes que le moteur, servies par l'API pour éviter deux sources de vérité. Le serveur revérifie et répond 422.
- La réponse ne contient que ce que le sous-onglet Produit affiche. `add-product-diagnosis` l'enrichira.

### 6. État du produit dans le navigateur
- Un hook `useProduct` garde sous-jacents et paramètres dans `localStorage`, sous une clé versionnée.
- Une valeur illisible ou d'une autre version donne le produit par défaut.
- Le hook vit au niveau d'`App`, comme les autres états conservés entre onglets.

### 7. Volatilité 1 an, celle du pricing
- La volatilité affichée dans la ligne d'un sous-jacent est la volatilité 252 séances de l'historique complet. C'est celle que le pricing utilise.
- On écarte la volatilité implicite :
  - Yahoo n'a de chaînes d'options que pour les cotations américaines ;
  - essai du 11 décembre 2026 : aucune échéance pour ASML.AS, MC.PA, SAP.DE ou 7203.T ;
  - même sur l'ADR ASML, la volatilité implicite médiane lue (12,5 %) est inexploitable.
- Le libellé dit « Vol. 1 an (historique) ».

## Risks / Trade-offs

- [`yfinance.Search` change de format ou est limité] → réponse 503 claire dans le champ, résultats déjà en cache toujours servis, tests sur une réponse enregistrée.
- [Fiche hors univers incomplète (pas de PEG, pas d'objectif)] → champs à `null`, affichés « — ». Le pricing n'a besoin que de l'historique, du dividende et de la devise.
- [Devise exotique] → taux de repli 3,0 % avec une note, règle actuelle de `product-structurer`.
- [Recalcul fréquent] → anti-rebond, annulation, résultat en cache mémoire par produit identique côté serveur (clé : tickers, paramètres, date des historiques).
- [Données périmées affichées comme fraîches] → la `provenance` de la réponse donne la date des historiques ; le résultat l'affiche.

## Migration Plan

- Archiver `pause-terminal` avant ce change : les deltas `index-tabs` et `index-navigation` partent de l'état à six onglets.
- Aucun schéma de cache existant ne change ; la table de recherche est créée à l'ouverture du cache si elle manque.

## Open Questions

- Le structureur veut-il une période sans rappel (non-call) ? Non retenu ici, ajout possible dans le moteur sans changer le formulaire existant.
