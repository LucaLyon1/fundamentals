# Tasks

## 1. Backend : variation du jour

- [x] 1.1 Ajouter `metrics.day_change(closes)` et les champs `day_change` / `day_change_pct` à `StockSnapshot`, remplis par `build_snapshot`. Vérifier par des tests unitaires les scénarios « Hausse » et « Une seule séance », et par le test sur fixture `AAPL.json` que `dayChangePct` est renseigné.

## 2. Backend : synthèse, tri et pagination

- [x] 2.1 Créer `app/summary.py` (fonctions pures) : moyenne harmonique des PER > 0, rendement (0 inclus, `null` exclu), score moyen et étiquette, Vol. 30 j, potentiel, chacun avec son décompte. Seules les fiches `ok` ou `stale` comptent. Vérifier par des tests les scénarios « PER harmonique », « Société sans dividende », « PER négatif ou absent », « Consensus moyen à l'achat » et « Démarrage à froid ».
- [x] 2.2 Ajouter le tri côté serveur (clés `Literal` de la spec, valeurs nulles en fin de liste dans les deux sens, ex æquo dans l'ordre de l'indice, `name` et `sector` sans casse ni accents). Vérifier par des tests unitaires le tri `asc` et `desc` avec des valeurs nulles, la stabilité et un nom accentué.
- [x] 2.3 Étendre `IndexStocksOut` (`total`, `okCount`, `lastCloseDate`, `summary`) et `list_stocks` (`offset`, `limit`, `sort`, `order` validés par FastAPI). Vérifier par des tests `TestClient` :
  - « Première page », « Dernière page incomplète », « Sans paramètre » ;
  - 422 pour `limit=0`, `sort=foo` et `order=up` ;
  - « Plus fortes capitalisations » ;
  - `okCount` et `lastCloseDate` calculés hors de la page demandée ;
  - `summary` sur tout l'indice.

  Vérifier aussi que toute la suite `pytest` passe.
- [x] 2.4 Mettre à jour `backend/README.md` (paramètres de l'endpoint, nouveaux champs). Vérifier qu'un exemple `curl` documenté renvoie bien 20 fiches avec le serveur lancé.

## 3. Frontend : contrat et chargement paginé

- [x] 3.1 Mettre à jour `api.ts` (types `dayChange`, `dayChangePct`, `total`, `okCount`, `lastCloseDate`, `summary` ; `fetchIndexStocks` avec `limit`, `sort` et `order`) et régénérer les fixtures `src/__fixtures__/` depuis l'API. Vérifier que le test « clés du contrat » passe sur les nouvelles fixtures.
- [x] 3.2 Faire évoluer `useIndexStocks(market, index, sort)` : `pages`, `loadMore`, requête `offset=0&limit=pages × 20`, nouvelle requête au changement de tri, retour à une page au changement d'indice, interrogation périodique des lignes chargées. Vérifier par des tests avec faux timers :
  - « Interrogation limitée aux lignes chargées » ;
  - `loadMore` passe à `limit=40` ;
  - le changement de tri ignore la réponse obsolète ;
  - « Changement d'indice » ;
  - les tests existants (fin de l'interrogation, indice abandonné, erreur) passent toujours.
- [x] 3.3 Remplacer `sortValue` et `sortStocks` par `sortKey` dans `columns.tsx`, et brancher le tri d'`App` sur le hook. Ajouter sous le tableau le bouton « Afficher 20 de plus » et le décompte « N sur total ». Vérifier par des tests de composant les scénarios « Ajout de lignes », « Fin de l'indice » et « Tri sur tout l'indice » (requête envoyée avec `sort=pe&order=asc`).
- [x] 3.4 Faire lire à `TopBar` `okCount`, `total` et `lastCloseDate` dans la réponse. Vérifier par le test du scénario « Premier chargement à mi-parcours » (« 40 / 101 » avec 20 lignes affichées) et par celui de « Date de clôture sur tout l'indice ».

## 4. Frontend : couleurs

- [x] 4.1 Créer `colorScale.ts` (crans et seuils de PER, PEG, EPS, Rendement, Vol. et Potentiel) et les jetons `--tone-*` dans `tokens.css`. Vérifier par des tests unitaires chaque frontière des trois exigences « Seuils… », ainsi que `null`, qui donne `null`.
- [x] 4.2 Ajouter `tone` aux colonnes concernées et la classe de cran dans `StocksTable`. Supprimer la règle ambre du Potentiel. Vérifier par des tests les scénarios « PEG raisonnable », « Objectif sous le cours » (neutre), « Fort potentiel », « Pas de dividende » et « Colonne sans connotation ».
- [x] 4.3 Ajouter la colonne Var. j (`dayChangePct`, famille Marché, après Clôture) : flèches, couleurs Hausse, Baisse et Stable, et pastille à partir de 3 %. Décaler la règle CSS de chasse des volatilités (colonnes 6 à 9). Vérifier :
  - par des tests les scénarios « Hausse », « Forte baisse » et « Stable », et le passage à 18 colonnes ;
  - dans le navigateur, à 1 440 px, que le tableau reste lisible.
- [x] 4.4 Compléter `help.ts` : infobulle de Var. j, et seuils de chaque colonne colorée, lus dans les constantes de `colorScale.ts`. Vérifier par le test des scénarios « Infobulle du PEG » et « Infobulle de volatilité ».

## 5. Frontend : bandeau de synthèse

- [x] 5.1 Extraire de `HeaderCell` un hook `useTooltip` (positionnement fixe borné à la fenêtre, Échap). Vérifier que les tests existants de `HeaderCell` passent sans modification.
- [x] 5.2 Créer `SummaryBand.tsx` : cinq tuiles (PER, Rendement, Consensus, Vol. 30 j, Potentiel), chiffre clé à 24 px coloré par cran, « sur N valeurs », « — » si `null`, infobulle de méthode. L'insérer entre `TopBar` et le tableau. Vérifier :
  - par des tests les scénarios « Indice chargé », « Moyenne inconnue », « Consensus moyen », « Potentiel moyen élevé » et « Infobulle du PER » ;
  - dans le navigateur, l'espacement entre la barre supérieure, le bandeau et le tableau.

## 6. Documents

- [x] 6.1 Mettre à jour DESIGN.md : règle 7, section « Échelle de connotation » (jetons et contrastes), écran de référence à 18 colonnes avec Var. j, contenu des tuiles, points à vérifier. Mettre à jour PLAN.md : API paginée, nouveaux champs, feuille de route (change n° 4 livré ici). Vérifier que DESIGN.md ne contredit plus les specs du change, en relisant les règles 7 et 9 et la table des colonnes.

## 7. Vérification d'ensemble

- [x] 7.1 Avec le cache réel, lancer `python -m app.cli refresh us`, puis ouvrir l'application. Vérifier :
  - 20 lignes, puis 40 après un clic ;
  - un tri par PER qui porte sur tout l'indice ;
  - Var. j renseignée et colorée ;
  - un bandeau cohérent avec un calcul à la main sur 3 valeurs ;
  - une progression juste pendant un rafraîchissement ;
  - `pytest`, `npm test`, `npm run lint` et `npm run build` sans erreur.

## Workflow follow-up

- Archiver d'abord `add-screener-table`, pour que `screener-table` et `index-navigation` existent dans `openspec/specs/`. Sinon l'archivage de ce change sera refusé.
- Archiver ensuite ce change, puis vérifier que `openspec validate --specs --strict` passe.
