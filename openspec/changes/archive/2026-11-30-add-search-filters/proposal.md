# Proposal

## Why

Le tableau liste jusqu'à 225 valeurs (Nikkei 225), affichées 20 par 20. Pour retrouver une société, ou pour isoler un sous-ensemble (« les valeurs technologiques à l'achat qui ont du potentiel »), l'utilisateur doit trier puis faire défiler. C'est l'étape 3 de la feuille de route, « Recherche et filtres ». Elle prépare aussi les onglets Secteurs et Calendrier corporate des changes suivants, qui partageront la même barre.

## What Changes

- **Barre de recherche et de filtres**, entre la synthèse et le tableau :
  - un champ de recherche sur le nom et le ticker, sans tenir compte de la casse ni des accents ;
  - un menu déroulant Secteur, à cases à cocher, avec le nombre de valeurs de l'indice dans chaque secteur ;
  - un menu déroulant Consensus (Strong Buy à Strong Sell), à cases à cocher ;
  - un menu déroulant Potentiel, « Tous » ou « Positif », ce dernier ne gardant que les valeurs dont l'objectif moyen est au-dessus de la clôture ;
  - le décompte « N valeurs sur total », et un bouton « Effacer les filtres » quand un filtre est actif.
- **Logique de combinaison** : les choix d'une même famille s'additionnent (OU), les familles se cumulent (ET).
- **Filtrage côté serveur.** L'endpoint de l'indice accepte les paramètres `q`, `sector`, `consensus` et `positiveUpside`. Il filtre toute la liste de l'indice avant le tri et la pagination. Filtrer côté navigateur ne porterait que sur les lignes déjà chargées, ce qui serait faux.
- **Nouveaux champs de réponse** : `matchCount`, le nombre de valeurs retenues par les filtres, et `sectors`, les secteurs de l'indice avec leur nombre de valeurs.
- **La synthèse, `total` et `okCount` portent toujours sur tout l'indice.** La synthèse reste un repère fixe, et la progression du chargement ne dépend pas des filtres.
- **Pagination** : le décompte sous le tableau devient « N sur `matchCount` ». Modifier un filtre ramène à 20 lignes.
- **Conservation** : les filtres sont conservés au changement d'indice et au retour depuis la page d'une valeur. Les noms de secteur sont ceux de Yahoo, communs à tous les indices.
- **État vide** : « Aucune valeur ne correspond à ces filtres », avec un bouton pour les effacer.

## Capabilities

### New Capabilities
- `index-filters` : recherche et filtres simples sur les valeurs d'un indice. La capacité couvre les paramètres de l'API, les secteurs disponibles et la barre de filtres de l'interface.

### Modified Capabilities
- `stock-snapshot` : la pagination porte sur la liste filtrée, et la réponse ajoute `matchCount` à `total`.
- `screener-table` : l'affichage par pages de 20 compte les valeurs filtrées, et revient à 20 lignes quand un filtre change.

## Impact

- **Backend** :
  - `main.py` : nouveaux paramètres de l'endpoint de l'indice ;
  - nouveau module pur `filtering.py`, sur le modèle de `sorting.py` ;
  - `models.py` : `matchCount` et `sectors` ;
  - nouveaux tests.
- **Frontend** :
  - `api.ts` et `useIndexStocks.ts` : paramètres de filtre, et retour à une page quand un filtre change ;
  - nouveau composant `FilterBar` ;
  - `App.tsx` : état des filtres conservé ;
  - `LoadMore` ;
  - `app.css`.
- **Documentation** :
  - DESIGN.md : zone 3 « Filtres » de l'écran de référence ;
  - PLAN.md : API et feuille de route.
- Aucun appel Yahoo supplémentaire, et aucun changement du cache.

## Hors périmètre

- Les onglets Screener, Secteurs et Calendrier corporate : ils viennent avec les changes `add-tabs-sectors` et `add-corporate-calendar`.
- Les filtres avancés : plages de PER, de DIV%, de capitalisation ou de volatilité, et le filtre « verse un dividende ».
- La recalculation de la synthèse sur les valeurs filtrées : elle porte toujours sur tout l'indice.
- La recherche globale, sur tous les indices ou tous les marchés, et l'autocomplétion.
- La conservation des filtres dans l'URL ou d'une session à l'autre, et les filtres enregistrés (baskets).
- La traduction des noms de secteur : ils restent ceux de Yahoo, en anglais, comme dans la colonne Secteur.
