# Tasks

## 1. Backend : devises dans le contrat d'API

- [x] 1.1 Ajouter `financial_currency` à `RawQuote` (lu dans `info.financialCurrency`), puis à `StockSnapshot` et à `build_snapshot`. Vérifier par les tests sur fixtures que `HSBA.L` a `financialCurrency` = `USD` et `AAPL` a `USD`, et que le test des noms de champs inclut `financialCurrency`.
- [x] 1.2 Ajouter la devise de référence à chaque `Index` dans `markets.py` (`sp100`/`nasdaq100` USD, `eurostoxx50` EUR, `ftse100` GBp, `nikkei225` JPY) et le champ `currency` à `IndexOut`. Vérifier par le test `TestClient` du scénario « Devises de référence ».
- [x] 1.3 Ajouter un test sur la fixture `HSBA_L.json` pour le scénario « Capitalisation d'une valeur cotée en pence » (`marketCap` de l'ordre de 2 × 10¹¹). Vérifier que toute la suite `pytest` passe.

## 2. Mise en place du frontend

- [x] 2.1 Créer `frontend/` avec Vite (template React + TypeScript), et ajouter `@fontsource-variable/archivo`, `vitest`, `jsdom`, `@testing-library/react` et `@testing-library/user-event`. Vérifier que `npm install` puis `npm run build` réussissent.
- [x] 2.2 Configurer le proxy Vite `/api` vers `http://127.0.0.1:8000`, et créer `config.ts` (`APP_NAME` provisoire, `POLL_INTERVAL_MS` = 2500). Vérifier qu'avec uvicorn lancé, `http://localhost:5173/api/markets` répond depuis le serveur Vite.
- [x] 2.3 Créer `styles/tokens.css` (jetons de DESIGN.md) et `app.css` de base (fond, police Archivo, chiffres tabulaires). Vérifier dans le navigateur que la police chargée est Archivo, auto-hébergée, et que `tnum` aligne les chiffres.
- [x] 2.4 Rédiger `frontend/README.md` (installation, `npm run dev` avec le backend, `npm test`, `npm run build`). Vérifier que les commandes documentées fonctionnent telles qu'elles sont écrites.

## 3. Formatage

- [x] 3.1 Implémenter `format.ts` :
  - nombres fr-FR à précision fixe, avec U+202F et U+2212 forcés ;
  - pourcentages ;
  - milliards ;
  - dates `JJ/MM/AAAA` et date-heure locale ;
  - symbole d'en-tête et devise des comptes (GBp vers GBP).

  Vérifier par des tests Vitest couvrant les scénarios « Grand nombre négatif » et « Capitalisation », `null` qui donne « — », 0 qui donne « 0,0 % », et les symboles des 5 devises.

## 4. Données et interrogation périodique

- [x] 4.1 Écrire `api.ts` : types du contrat (marchés et indices avec `currency`, fiche, réponse d'indice) et fonctions `fetchMarkets` / `fetchIndexStocks` avec `AbortSignal`. Vérifier par un test que les clés d'une fixture réelle de l'API (enregistrée depuis le backend dans `src/__fixtures__/`) correspondent exactement aux champs des types.
- [x] 4.2 Implémenter `useIndexStocks(market, index)` :
  - chargement initial ;
  - réinterrogation toutes les 2,5 s tant que `refreshing` vaut true (`setTimeout` après chaque réponse) ;
  - arrêt quand `refreshing` vaut false ;
  - annulation et réponses obsolètes ignorées au changement d'indice ;
  - erreur exposée sans effacer les données.

  Vérifier par des tests avec faux timers couvrant les scénarios « Fin de l'interrogation » et « Réponse d'un indice abandonné », la conservation des données en cas d'erreur, et l'absence de toute requête vers un autre indice.

## 5. Barre supérieure (spec `index-navigation`)

- [x] 5.1 Implémenter `TopBar` :
  - nom de l'application ;
  - sélecteurs de marché et d'indice alimentés par `/api/markets` (défaut : US puis S&P 100 ; au changement de marché, le premier indice est sélectionné) ;
  - fraîcheur : dernière clôture et dernier rafraîchissement ;
  - progression « N / total » pendant `refreshing` ;
  - message d'erreur avec « Réessayer ».

  Vérifier par des tests de composant couvrant les scénarios « Ouverture de l'écran », « Changement de marché », « Données en cache », « Jamais rafraîchi », « Premier chargement à mi-parcours » et « Backend arrêté ».

## 6. Tableau (spec `screener-table`)

- [x] 6.1 Définir les 17 colonnes dans `columns.tsx` (famille, en-tête avec unité, alignement, rendu, `sortValue`, clé d'aide) et la règle de comparaison des devises pour les exceptions. Vérifier par des tests couvrant les scénarios « Indice en pence », « Indice en dollars », « Valeur du FTSE cotée en dollars », « EPS en devise de reporting » et « Devise des comptes inconnue ».
- [x] 6.2 Implémenter `StocksTable` :
  - surtitres de familles ;
  - lignes ;
  - « — » en Texte 3 ;
  - colonne Société figée, avec ticker et mention « au JJ/MM/AAAA » si `stale` ;
  - tri par clic sur le libellé (défaut : capitalisation décroissante ; valeurs nulles en fin de tableau ; flèche et Texte 1 sur la colonne triée) ;
  - survol de ligne.

  Vérifier par des tests couvrant les scénarios « Indice complet », « PEG inconnu », « Société sans dividende », « Données anciennes », « Tri par défaut », « Tri avec valeurs absentes » et « Tri du consensus », ainsi que la conservation du tri après une mise à jour des données.
- [x] 6.3 Implémenter `ConsensusCell` (barre 64 × 6 px à trois segments, libellé français coloré selon le cran, nombre d'analystes) et le rendu de Potentiel (% plus absolu en micro, ambre si négatif). Vérifier par des tests couvrant les scénarios « Consensus à l'achat », « Pas de répartition » et « Objectif sous le cours ».
- [x] 6.4 Assembler `App` : barre supérieure, tableau et données de `useIndexStocks`, tri conservé entre deux réponses. Vérifier dans le navigateur, avec le backend réel, que le S&P 100 s'affiche trié par capitalisation, et que la colonne Société reste visible au défilement horizontal (scénario « Défilement horizontal »).

## 7. Infobulles

- [x] 7.1 Rédiger `help.ts` avec les 17 textes du design, en deux parties (« Pourquoi c'est important » et « Nos choix »). Vérifier par un test que chaque colonne a une aide non vide en deux parties, et que les mentions obligatoires de la spec « Contenu des infobulles » sont présentes (trailing, « Previous Close », √252, 0 %, seuils 1,5 / 2,5 / 3,5 / 4,5, sans conversion).
- [x] 7.2 Implémenter `HeaderHelp` : ouverture au survol et au focus, `role="tooltip"` et `aria-describedby`, fermeture par Échap, aucun tri au clic sur l'aide, alignement à droite pour les dernières colonnes. Vérifier par des tests couvrant les scénarios « Survol d'un en-tête » et « Navigation au clavier », et vérifier à l'œil qu'aucune infobulle ne déborde de l'écran à 1 440 px.

## 8. Pied de tableau

- [x] 8.1 Implémenter `TableFooter` : définitions brèves des indicateurs et « Source : Yahoo Finance ». Vérifier par le test du scénario « Pied affiché ».

## 9. Skeleton (basse priorité)

- [x] 9.1 Afficher des cellules de chargement animées pour les lignes `unavailable` pendant `refreshing`, et des « — » sinon, en respectant `prefers-reduced-motion`. Vérifier par un test couvrant le scénario « Ligne en attente » et le cas hors chargement.

## 10. Vérification de bout en bout

- [x] 10.1 Avec une base de cache vide (`FUNDAMENTALS_DB` temporaire), ouvrir le front sur l'Euro Stoxx 50. Vérifier à l'œil le chargement progressif : skeleton, progression « N / 50 », lignes qui se remplissent, arrêt de l'interrogation à la fin (onglet Réseau). Vérifier aussi qu'aucune requête n'est envoyée vers un autre indice (scénario « Pas de préchargement »).
- [x] 10.2 Après `python -m app.cli refresh europe`, consulter le FTSE 100. Contrôler à l'œil : en-têtes en GBp et £, « USD » sur CPG.L et IHG.L, « EUR » sur MTLN.L, EPS de HSBA.L en USD, Rendement de BRBY.L à « 0,0 % ». Consulter ensuite chaque indice une fois, en passant d'un marché à l'autre à quelques minutes d'intervalle pour ne pas déclencher le rate-limit Yahoo, et confirmer la conformité à DESIGN.md (couleurs, alignements, précisions, surtitres).
- [x] 10.3 Mettre à jour `PLAN.md` (statut du change n° 2, lancement du front) et le « Points à vérifier » de DESIGN.md (`tnum` d'Archivo, nom de l'app toujours provisoire). Vérifier que les liens de PLAN.md pointent vers des fichiers existants.

## Workflow follow-up

- Archiver le change après revue (`openspec archive add-screener-table`).
- Change suivant de la feuille de route : recherche et filtres avancés (n° 3).
