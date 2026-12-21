# Proposal

## Why

Une grande part des produits structurés vendus porte sur des indices (Euro Stoxx 50, CAC 40, S&P 500), seuls ou mêlés à des actions. Aujourd'hui, le sous-onglet Produit n'accepte que des actions : la recherche écarte les indices. Le reste du chemin existe déjà. Un indice est un sous-jacent hors univers comme un autre, et Yahoo donne son nom, sa devise, son fuseau et son historique complet. Il manque une chose : Yahoo ne donne aucun rendement du dividende pour un indice. Sans lui, l'indice serait pricé à 0 %, et le coupon au pair d'un Phoenix sur l'Euro Stoxx 50 (environ 3 % de dividende) serait trop bas.

## What Changes

- La recherche de valeurs (`ticker-search`) rend aussi les **indices** trouvés par Yahoo, marqués « Indice ». Les ETF, fonds, devises et contrats à terme restent écartés.
- Un indice s'ajoute aux sous-jacents comme une action, seul ou mêlé à des actions, dans la limite de dix.
- La ligne d'un indice affiche « Indice » à la place du secteur, et « — » pour le PEG et le potentiel.
- **Dividende d'un indice** :
  - pour les cinq indices de l'application (S&P 100 `^OEX`, Nasdaq 100 `^NDX`, Euro Stoxx 50 `^STOXX50E`, FTSE 100 `^FTSE`, Nikkei 225 `^N225`), une estimation : la moyenne des rendements du dividende de ses constituants en cache, pondérée par leur capitalisation ;
  - pour tout autre indice, 0 %, signalé : la ligne et le résultat disent que le dividende n'est pas connu.
- **Dividende saisi** : le structureur peut saisir le dividende de chaque sous-jacent, indice ou action. Exemples : un dividende implicite, un décrément de 5 %, ou 0 % pour un indice dividendes réinvestis comme le DAX. Le dividende saisi remplace l'estimation dans le calcul, le Diagnostic, la sensibilité, le Monte Carlo, la Comparaison et le rapport PDF. Il est gardé avec le produit et ses variantes.
- La ligne de chaque sous-jacent dit d'où vient son dividende : Yahoo, constituants, saisi, ou inconnu.
- Le Diagnostic et le rapport PDF traitent l'indice sans les données d'une action. Ils n'affichent ni secteur, ni PEG, ni note des analystes, ni potentiel, et l'indice ne compte pas dans le nombre de secteurs.

## Hors périmètre

- Les indices à décrément et les indices maison des émetteurs (iEdge, Solactive…) absents de Yahoo. Le dividende saisi permet d'approcher un décrément sur l'indice standard.
- L'ajustement quanto d'un indice coté dans une autre devise que celle du produit (déjà hors périmètre pour les actions).
- Une liste d'indices proposés en raccourci : on passe par la recherche.
- La composition, la page ou les fondamentaux d'un indice hors des cinq de l'application.
- Les suggestions d'indices : les suggestions restent des actions de l'univers, même quand le panier contient un indice.
- Un dividende saisi par échéance (courbe de dividendes) : un seul rendement par sous-jacent.
- Le Terminal (en pause).

## Capabilities

### New Capabilities

Aucune.

### Modified Capabilities

- `ticker-search` : la recherche rend aussi les indices, avec leur type ; « Aucune valeur trouvée » sans résultat.
- `product-builder` : indices parmi les sous-jacents ; ligne d'un indice ; dividende estimé, inconnu ou saisi, et sa source ; dividende saisi gardé avec le produit, et nommé dans les erreurs 422.
- `product-structurer` : le dividende retenu pour la simulation est le dividende saisi, sinon l'estimation par les constituants pour un indice de l'application, sinon le rendement Yahoo, sinon 0.
- `product-diagnosis` : ligne d'un indice dans la section Panier ; un indice ne compte pas dans le nombre de secteurs.
- `product-report` : fiche d'un indice ; dividende retenu et sa source dans le rapport.

## Impact

- Backend :
  - `source_yahoo.normalize_search` garde `quoteType == "INDEX"` et rend le type ; `INFO_KEYS` lit `quoteType` ;
  - `markets.Index` gagne le ticker Yahoo de l'indice ;
  - `product_service` : type du sous-jacent, dividende estimé ou saisi, sa source ;
  - `structurer.ProductParams` : dividendes saisis par ticker, et leurs bornes ;
  - `product_report` : fiche d'un indice.
- API :
  - `GET /api/search` rend `kind` (`stock` ou `index`) ;
  - `POST /api/products/*` accepte `params.dividends` (ticker → %) ;
  - `ProductUnderlyingOut` gagne `kind` et `dividendSource`.
- Frontend :
  - `TickerSearchField` : marque « Indice », libellé sans résultat ;
  - `StructuringPage` : ligne d'un indice, champ du dividende saisi ;
  - `product.ts` : dividendes saisis dans l'état, la requête et le stockage ;
  - Diagnostic.
- Cache : les recherches et les fiches hors univers déjà en cache (24 h) sont relues sous une nouvelle clé, pour avoir le type.
