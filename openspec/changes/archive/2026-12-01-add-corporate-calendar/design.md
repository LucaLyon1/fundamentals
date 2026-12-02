# Design

> **Consigne : les specs ont toujours la priorité.** En cas d'écart entre ce document (ou DESIGN.md) et les specs (`specs/`), ce sont les specs qui font foi.

## Context

Voir proposal.md pour la motivation. Ce change suppose `add-search-filters` et `add-tabs-sectors` implémentés :
- **Filtres** : leurs dépendances FastAPI sont partagées par les endpoints de liste, et leur état vit dans `App` ;
- **Onglets-routes** : le helper `isIndexTab`, `TabNav` et `lastTabPath`, qui fait revenir à l'onglet quitté depuis la page d'une valeur ;
- **Hooks d'onglet** : `useIndexSectors` sert de modèle à un hook d'onglet interrogé tant que `refreshing` vaut `true`.

Données disponibles dans chaque fiche :
- `nextEarningsDate` est, par spec, la première date de résultats postérieure ou égale au jour du rafraîchissement. Une fiche vieille de 23 h peut donc porter la date d'hier ;
- `exDividendDate` est la dernière date connue, passée ou future.

L'endpoint reçoit l'heure du serveur par `clock` (UTC), déjà injectée dans `create_app` pour les tests.

## Goals / Non-Goals

**Goals :**
- Construire le calendrier depuis le cache, sans aucun appel à Yahoo.
- Une fonction pure, testée avec une date du jour injectée.
- Réutiliser le rendu des cellules du Dashboard : formats, crans et pastille de consensus.

**Non-Goals :**
- Pas de nouvelle donnée récupérée, pas de stockage d'événements : le calendrier est une vue sur les fiches.
- Pas de pagination : au plus 2 × 225 événements, en pratique quelques dizaines sur 30 jours.

## Decisions

### Date du jour : Europe/Paris

La date du jour est `clock()` convertie en Europe/Paris (`zoneinfo`), puis `.date()`.

L'utilisateur est en France. Avec la date UTC, entre minuit et 1 h ou 2 h, heure de Paris, le calendrier commencerait la veille.

**Alternative écartée** : la date de la place de cotation, par marché. Le Nikkei démarrerait un jour plus tôt que le S&P 100, et la logique se compliquerait pour un écart de quelques heures. L'interface est mono-utilisateur et en français.

**Alternative écartée** : passer la date du jour depuis le navigateur. Le serveur ne serait plus la seule source de la logique, et la date serait plus difficile à tester de bout en bout.

### Module `app/calendar.py`

La fonction pure `upcoming_events(stocks, today, days)` produit la liste des `CalendarEventOut(date, type, stock)` :
- pour chaque fiche, un événement `earnings` si `today <= next_earnings_date < today + days`, puis un événement `exDividend` selon la même règle ;
- le tri se fait par `(date, −market_cap, ordre du type)`. Les capitalisations `None` passent en dernier grâce à une clé `(market_cap is None, −(market_cap or 0))`. L'ordre des types est `earnings` puis `exDividend` ;
- `from` vaut `today`, `to` vaut `today + days − 1`.

Le nom du module, `calendar`, masque le module standard du même nom si on l'importe sans préfixe. On l'importe donc toujours sous la forme `app.calendar`. **Alternative** : `corporate_calendar.py`. On le choisit si le moindre conflit apparaît, ce qui ne change rien au design.

### Endpoint

`GET /api/markets/{market}/indices/{index}/calendar` réutilise les dépendances de `add-tabs-sectors` : liste de l'indice et filtres. Seule la liste filtrée passe à `upcoming_events`.

`days: int = 30`, contrôlé contre (7, 30, 90) : une autre valeur donne 422. Un `Literal[7, 30, 90]` ne convient pas, car pydantic refuse alors la chaîne « 7 » reçue dans la query.

Chaque événement embarque la fiche complète (`StockSnapshot`). La réponse reste petite, et le front réutilise ses types et ses formats sans contrat dédié.

### Frontend

- **Route** : `{ name: 'calendar' }`, sur `/calendrier`. `TabNav` gagne son troisième lien.
- **Horizon** : `calendarDays: 7 | 30 | 90` est tenu dans `App`, à côté des filtres et du tri. Il survit donc au changement d'onglet, d'indice et au passage par la page d'une valeur.
- **`useIndexCalendar(market, index, filters, days)`** : même mécanique que `useIndexSectors`.
- **`CorporateCalendar`** :
  - un sélecteur d'horizon à trois boutons (`role="group"`, `aria-pressed`), au rendu des boutons de menu de la barre de filtres (32 px, filet Filet fort ; le bouton choisi en Texte 1 sur fond Survol), avec le décompte à droite ;
  - puis un seul `<table>`, pour que les colonnes s'alignent d'un jour à l'autre. Chaque jour est un `<tbody>` qui commence par une ligne d'en-tête de jour (`<th colspan scope="rowgroup">`).
- **Libellés de jour** : un helper pur `dayLabel(date, today)` dans `format.ts`, testé, qui utilise `Intl.DateTimeFormat('fr-FR', { weekday: 'long' })`, avec la première lettre en majuscule. La date du jour côté front est `from`, renvoyée par l'API. Elle ne vient pas de l'horloge du navigateur : « Aujourd'hui » est ainsi cohérent avec le filtrage du serveur.

### Rendu (DESIGN.md)

- **En-tête de jour** : titre de section (16 px, graisse 650, Texte 1), « dans N jours » en micro Texte 3. Une marge de 24 px le sépare du jour précédent.
- **Cellule Événement** : une étiquette neutre en capitales de 12 px, Texte 2, avec un filet Filet fort (« RÉSULTATS », « EX-DIV »). Pas de couleur : le type d'événement n'est pas une donnée connotée.
- **Lignes** : 56 px. Le tableau ne trie pas : l'ordre chronologique est le sens même de la vue, et les en-têtes de colonne portent des infobulles sans tri.
- **Colonne Société** : figée, comme dans le Dashboard.

## Risks / Trade-offs

- [Yahoo publie souvent des dates de résultats estimées, et ne connaît pas toujours les prochains détachements, si bien que le calendrier peut sous-estimer les ex-dividendes.] → La mention de source le dit, et le proposal exclut toute autre source.
- [Une fiche rafraîchie hier peut avoir un `nextEarningsDate` à hier.] → Le filtre `>= today` l'écarte. L'événement suivant n'apparaîtra qu'au prochain rafraîchissement, au plus 24 h plus tard.
- [L'interrogation périodique de l'onglet s'ajoute à celle de l'en-tête.] → Même analyse que pour les secteurs : réponses SQLite, au plus 225 fiches.

## Migration Plan

Pas de migration : nouvel endpoint, nouvelle route. Aucun changement de cache.
