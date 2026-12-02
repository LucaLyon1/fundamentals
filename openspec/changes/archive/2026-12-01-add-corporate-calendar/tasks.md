# Tasks

## 1. Backend : calendrier

- [x] 1.1 Créer `app/corporate_calendar.py` (nom retenu pour ne pas masquer le module standard `calendar`), qui contient la fonction pure `upcoming_events(stocks, today, days)`, et `CalendarEventOut`. Vérifier par des tests unitaires (`tests/test_corporate_calendar.py`), avec `today` = 2026-11-30 :
  - « Résultats dans l'horizon » ;
  - « Ex-dividende passé » ;
  - « Deux événements le même jour » ;
  - « Même jour » (capitalisation décroissante, `None` en dernier) ;
  - bornes de l'horizon : J + 6 inclus, J + 7 exclu pour `days=7` ;
  - dates `None` ignorées.
- [x] 1.2 Ajouter `IndexCalendarOut` et l'endpoint `GET /api/markets/{market}/indices/{index}/calendar`. Il réutilise les dépendances de liste et de filtres, `days` est contrôlé contre (7, 30, 90), et la date du jour est celle de `clock()` en Europe/Paris. Vérifier par des tests `TestClient` avec une horloge injectée :
  - « Horizon de 7 jours » (`from`, `to`) ;
  - « Horizon invalide » (422) ;
  - « Indice inconnu » (404) ;
  - « Filtre de secteur » ;
  - à 23 h 30 UTC le 29/11, `from` vaut `2026-11-30`.

  Vérifier aussi que toute la suite `pytest` passe.
- [x] 1.3 Documenter l'endpoint dans `backend/README.md`. Vérifier, serveur lancé, qu'un exemple `curl` documenté renvoie des événements du S&P 100.

## 2. Frontend : onglet Calendrier corporate

- [x] 2.1 Ajouter la route `calendar` (`/calendrier`) à `router.ts` et à `isIndexTab`, puis le troisième lien à `TabNav`. Vérifier par des tests :
  - « Ouverture de l'application » (trois onglets) ;
  - « Ouverture directe du calendrier » ;
  - les tests d'onglets existants passent toujours.
- [x] 2.2 Ajouter à `api.ts` les types `CalendarEvent` et `IndexCalendar`, ainsi que `fetchIndexCalendar`. Créer `useIndexCalendar(market, index, filters, days)`. Vérifier par des tests avec faux timers :
  - « Premier chargement » (interrogation puis arrêt) ;
  - arrêt au démontage ;
  - réponse obsolète ignorée après un changement d'horizon ;
  - `days` et les filtres portés par chaque requête.
- [x] 2.3 Ajouter `dayLabel(date, today)` à `format.ts`. Vérifier par des tests unitaires :
  - « Aujourd'hui » ;
  - « Demain » ;
  - « Jour plus lointain » (« Jeudi · 3 décembre 2026 », « dans 3 jours ») ;
  - un changement de mois et d'année (31/12 → 01/01).
- [x] 2.4 Créer `CorporateCalendar` :
  - le sélecteur d'horizon et le décompte ;
  - un seul tableau, avec un `<tbody>` par jour ;
  - la colonne Société figée et liée à la page de la valeur ;
  - l'étiquette d'événement ;
  - les cellules Cap., Consensus, Potentiel et DIV%, au rendu du Dashboard ;
  - les états vides et la mention de source.

  Tenir `calendarDays` dans `App`, et ajouter les styles à `app.css`. Vérifier par des tests de composant :
  - « Ouverture de l'onglet » et « Changement d'horizon » ;
  - « Publication de résultats » ;
  - « Aucun événement sans filtre » et « Aucun événement avec filtre » ;
  - « Mention affichée » ;
  - « Changement d'indice » (horizon conservé) ;
  - « Aller-retour » via la page d'une valeur.

## 3. Vérification et documentation

- [x] 3.1 Vérifier que `npm test`, `npm run lint`, `npm run build` et `pytest` passent.
- [x] 3.2 Vérifier dans le navigateur, à 1 440 px, sur le S&P 100 (horizons 7 et 90 jours) et le Nikkei 225, avec des captures :
  - l'alignement des colonnes d'un jour à l'autre ;
  - les en-têtes de jour ;
  - la colonne figée au défilement ;
  - les états vides ;
  - le retour depuis une valeur.

  Relever dans le rapport de vérification le nombre d'événements ex-dividende réellement à venir (couverture Yahoo).
- [x] 3.3 Mettre à jour la documentation :
  - DESIGN.md : section « Calendrier corporate » (zones, en-têtes de jour, étiquette d'événement) ;
  - PLAN.md : endpoint du calendrier et feuille de route, avec l'étape 5 faite.

  Vérifier que les règles citées correspondent à la spec `corporate-calendar`.

## Workflow follow-up

- Archiver `add-search-filters`, puis `add-tabs-sectors`, avant ce change : son delta `index-tabs` modifie des exigences que `add-tabs-sectors` crée.
