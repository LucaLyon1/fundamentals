# Tasks

## 1. Recherche des indices

- [ ] 1.1 `source_yahoo.py` : `normalize_search` garde `EQUITY` et `INDEX` et rend `kind` ; `INFO_KEYS` lit `quoteType`. `SearchResultOut` gagne `kind`, et la clé de cache passe à `search:v2:` (design, décision 2). Vérifier par `test_ticker_search.py` : sur les résultats bruts de « euro stoxx 50 », ^STOXX50E est rendu de type `index` et les ETF FEZ et XESC.DE sont écartés ; une recherche en cache sous l'ancienne clé n'est pas relue
- [ ] 1.2 `TickerSearchField` : marque « Indice », libellé « Aucune valeur trouvée », et `kind` transmis au choix ; `api.ts` et les fixtures typent `kind`. Vérifier par `TickerSearchField.test.tsx` : la ligne de ^FCHI porte « Indice », et la recherche vide affiche « Aucune valeur trouvée »
- [ ] 1.3 Spec principale `ticker-search` : Purpose élargi aux indices (« action ou indice »), sans attendre l'archive. Vérifier que `openspec validate add-index-underlyings --strict` passe

## 2. Type et dividende des sous-jacents (backend)

- [ ] 2.1 `markets.Index` : champ `yahoo` des cinq indices (design, décision 5) ; fonction pure `index_dividend(rows)`, moyenne pondérée par `market_cap_eur`. Vérifier par des tests : un constituant sans dividende compte pour 0 %, un constituant sans capitalisation est écarté, aucune ligne utilisable rend `None`
- [ ] 2.2 `product_service._profile` : rend la ligne et le type, gardés sous `underlying:<ticker>` (design, décision 1). Vérifier par `test_api_products.py` avec une fiche factice `quoteType = "INDEX"` : le sous-jacent est rendu `kind: "index"`, une valeur de l'univers `kind: "stock"`, et une seconde requête n'appelle pas Yahoo
- [ ] 2.3 `ProductParams.dividends` et `field_errors` : bornes de 0 à 15 %, champ `dividends.<ticker>`, tickers normalisés (design, décision 3). Vérifier par des tests : 422 qui nomme `dividends.^STOXX50E` pour 20 %, un ticker absent des sous-jacents ignoré, et `resolve_terms` sans `dividends` dans les `ProductTerms`
- [ ] 2.4 `_context` : dividende retenu et sa source, posés sur des copies des lignes avant `build_basket` ; `ProductUnderlyingOut.kind` et `dividendSource` (design, décision 4). Vérifier par `test_api_products.py` :
  - ^STOXX50E prend l'estimation des constituants factices (`constituents`) ;
  - ^FCHI prend 0 % (`unknown`) ;
  - une action garde son dividende Yahoo (`yahoo`) ;
  - un dividende saisi de 5 % donne `override` et change le coupon au pair, et le même produit demandé deux fois rend deux réponses identiques
- [ ] 2.5 Diagnostic : `BasketSummary.index_count`, dividende moyen sur les dividendes retenus. Vérifier par `test_product_diagnosis.py` : un panier ^STOXX50E + ASML.AS donne 1 secteur et 1 indice

## 3. Rapport PDF

- [ ] 3.1 `product_report.py` et gabarit : fiche d'un indice sans PEG, note ni potentiel, avec « Indice » à la place du secteur ; dividende retenu et sa source sur chaque fiche ; carte « Secteurs » avec « · N indice(s) » ; ligne « Dividende retenu » de la grille des paramètres quand un dividende est saisi ou inconnu. Vérifier par `test_product_report.py` : le rapport d'un Phoenix sur ^STOXX50E à 5 % saisi contient « 5,00 % (saisi) » et aucune ligne PEG sur la fiche de l'indice, et le PDF est généré

## 4. Formulaire et Diagnostic (frontend)

- [ ] 4.1 `product.ts` : `UnderlyingPick.kind` et `dividendPct` ; `params.dividends` dans `productRequest` ; erreur de saisie hors bornes ; `validProduct` compatible avec un produit déjà stocké (design, décision 7). Vérifier par `product.test.ts` : une saisie de 5 % entre dans la requête, 20 % la rend nulle avec l'erreur « dividende : de 0 à 15 % », un produit stocké sans ces champs se relit, et un sous-jacent retiré emporte son dividende saisi
- [ ] 4.2 `StructuringPage` : ligne d'un indice (« Indice », PEG et potentiel « — ») ; cellule du dividende en champ, préremplie de l'estimation, avec sa source ; alerte « Dividende de <ticker> inconnu : 0 % retenu, saisissez-le » dans le résultat. Vérifier par `StructuringPage.test.tsx` sur ^FCHI : l'alerte s'affiche, puis disparaît après une saisie de 0 %
- [ ] 4.3 `ProductDiagnosis` : ligne d'un indice, dividende retenu avec sa source, « · N indice(s) » dans la section Panier. Vérifier par `ProductDiagnosis.test.tsx` : le panier ^STOXX50E + ASML.AS affiche « 1 secteur : Technology · 1 indice »
- [ ] 4.4 `DESIGN.md` : champ compact du dividende dans une cellule de tableau, et marque « Indice ». Vérifier par une capture headless du sous-onglet Produit avec ^STOXX50E et ASML.AS, conforme au thème Graphite

## 5. Intégration

- [ ] 5.1 Bout en bout sur Yahoo réel : un Phoenix worst-of sur ^STOXX50E et ASML.AS est calculé ; puis Diagnostic, Monte Carlo, sensibilité, Comparaison de deux variantes (dividende saisi différent) et rapport PDF. Vérifier que le coupon au pair suit le dividende saisi dans chaque vue, et que `pytest` et `npm test` passent

## Workflow follow-up

- Faire valider par le structureur : l'estimation par les constituants, le champ de saisie et la mention dans le rapport.
- Archiver le change après revue (`openspec archive add-index-underlyings`).
