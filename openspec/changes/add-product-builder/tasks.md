# Tasks

## 1. Moteur : dégressivité annuelle

- [ ] 1.1 `structurer.py` : champ `autocall_step_down_frequency` (`observation` par défaut, `annual`), libellé et valeur de term sheet ; `autocall_barriers` et `final_autocall_level` selon la règle du design (décision 4). Vérifier par des tests : par constat 100/98/96, annuelle 100 aux mois 3 à 12 puis 98, niveau final de l'Athena à 90 %, échéanciers identiques en observations annuelles
- [ ] 1.2 Vérifier que le backtest et la grille (`product_analytics.py`) suivent la nouvelle règle : un test de backtest avec dégressivité annuelle sur un historique synthétique

## 2. Recherche de ticker

- [ ] 2.1 `source_yahoo.py` : recherche via `yf.Search`, filtre actions et places hors marché, 8 résultats, `exchDisp`. Vérifier par un test sur une réponse enregistrée de « lvmh » (MC.PA gardée, LVMUY et LVMHF écartées)
- [ ] 2.2 Cache SQLite des recherches (24 h, texte normalisé) et `GET /api/search` : liste vide sous 2 caractères, `inUniverse`, 503 sur échec. Vérifier par `test_api_search.py` : une seule requête Yahoo pour « ASML » puis « asml », aucun appel pour « a »
- [ ] 2.3 Composant de champ de recherche (anti-rebond 300 ms, clavier, « Aucune action trouvée », « Recherche indisponible, réessayez »). Vérifier par un test de composant : flèche bas + Entrée choisit le deuxième résultat, Échap ferme

## 3. Service et endpoint du produit

- [ ] 3.1 Déplacer dans un module neutre les fonctions d'historique et d'entrées de panier aujourd'hui dans `TerminalTools`, sans changer leur comportement. Vérifier : les tests du Terminal passent sans modification
- [ ] 3.2 Résolution d'un sous-jacent : ligne du Screener pour l'univers ; fiche et historique `max` à la demande sinon, une valeur à la fois, cache 24 h, verrou par clé. Vérifier par des tests : RMS.PA hors univers récupérée une fois, échec Yahoo signalé sans planter le service
- [ ] 3.3 `POST /api/products/price` : sous-jacents, paramètres retenus, coupon au pair et par période, valeur au coupon saisi, taux, échéancier, `provenance` ; 422 qui nomme les champs ; erreurs de calcul nommées (données manquantes, paire sans corrélation, pas de coupon au pair) ; bornes servies pour le client. Vérifier par `test_api_products.py` : deux appels identiques donnent la même réponse, maturité 120 mois donne 422

## 4. Onglet Structuration, sous-onglet Produit

- [ ] 4.1 `router.ts` et `TabNav` : onglet Structuration après News, route `/structuration` et sous-routes, sous-onglet inconnu ramené à Produit ; sélecteurs masqués. Vérifier par `router.test.tsx` et `tabs.test.tsx`
- [ ] 4.2 Hook `useProduct` : état du produit, `localStorage` versionné, « Nouveau produit ». Vérifier par un test : rechargement simulé qui retrouve sous-jacents et paramètres ; valeur illisible qui donne les défauts
- [ ] 4.3 Liste des sous-jacents : ajout par le champ de recherche, doublon refusé, limite de dix, retrait, ligne de données (PEG coloré, « Vol. 1 an (historique) », dividende à 0 %), chargement et « Données indisponibles » avec réessai. Vérifier par des tests de composant
- [ ] 4.4 Formulaire : mécanisme, mode de panier (masqué avec un sous-jacent), paramètres et défauts par mécanisme, libellé du coupon de l'Athena, dégressivité et sa fréquence, erreurs de champ. Vérifier par des tests : passage Phoenix → Athena, maturité 20 mois en semestriel, coupon 105 % au-dessus du rappel
- [ ] 4.5 Résultat : calcul après 400 ms, annulation de la requête précédente, ancien résultat atténué, coupon par an et par période, valeur au coupon saisi, taux, échéancier, raisons d'impossibilité, avertissement. Vérifier par des tests avec un client API simulé
- [ ] 4.6 Mise en page conforme à `DESIGN.md` (formulaire, liste, résultat, sous-onglets). Vérifier par une capture à 1 440 × 900 px d'un Phoenix sur trois valeurs

## 5. Documentation et essai réel

- [ ] 5.1 `DESIGN.md` : onglet Structuration, sous-onglets, formulaire et résultat ; `PLAN.md` : ligne du change ; README backend : endpoints. Vérifier à la relecture
- [ ] 5.2 Essai réel avec `.\start.ps1` : Phoenix worst-of trimestriel sur ASML.AS, SAP.DE et une valeur hors univers (RMS.PA), puis Athena avec dégressivité annuelle. Vérifier le coupon au pair, l'échéancier, le rechargement, et noter les temps de calcul

## Workflow follow-up

- Archiver `pause-terminal` avant ce change.
- Montrer l'onglet au structureur avant d'appliquer `add-product-diagnosis`.
