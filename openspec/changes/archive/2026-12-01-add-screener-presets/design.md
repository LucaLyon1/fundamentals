# Design

> **Consigne : les specs ont toujours la priorité.** En cas d'écart entre ce document (ou DESIGN.md) et les specs (`specs/`), ce sont les specs qui font foi.

## Context

Voir proposal.md pour la motivation. Ce change suppose `add-stock-screener` implémenté :
- **État du Screener** : `App` tient `{ match, criteria: CriterionDraft[], sort, order }`.
- **`toCriteria`** : il transforme les brouillons en critères valides.
- **`screenerCatalog.ts`** : il recense les indicateurs et les champs de liste.
- **`FilterMenu`** : il fournit le motif « disclosure » des menus déroulants.

## Goals / Non-Goals

**Goals :**
- Les screens prédéfinis sont de simples données, testées contre le catalogue : pas de logique dédiée.
- Le stockage dans le navigateur est versionné et validé à la lecture : une donnée corrompue ne casse jamais l'écran.
- Un screen ouvert remplit l'état existant du Screener, sans nouveau chemin de requête.

**Non-Goals :**
- Pas de backend : tout reste dans le navigateur.
- Pas de bibliothèque de stockage ni de schéma externe : une validation manuelle suffit pour ce format.

## Decisions

### Format enregistré

Une clé `localStorage`, `fundamentals.screens`, contient :

`{ version: 1, screens: [{ id, name, match, criteria, sort, order, savedAt }] }`

- **`criteria`** : on enregistre les critères **valides**, issus de `toCriteria`, et non les brouillons. Ils sont dans l'unité de l'API, donc indépendants de l'affichage. À l'ouverture, `fromCriteria(criteria)` reconstruit les brouillons, dans l'unité affichée (Md€, %).
- **`id`** : `crypto.randomUUID()`. Renommer ne change pas l'identité, ce qui permet de reconnaître le screen ouvert.
- **Lecture** (`loadScreens()`), en trois temps :
  - parse protégé par `try`, et version attendue ; sinon, liste vide ;
  - chaque screen est validé : forme, `match`, et critères dont le champ existe dans le catalogue ;
  - les critères inconnus sont comptés pour l'avertissement.
- **Écriture** (`saveScreens()`) : elle réécrit toute la liste. Si le stockage est indisponible (navigation privée, quota), elle échoue sans casser l'écran et affiche « Enregistrement impossible dans ce navigateur ».

**Alternative écartée** : IndexedDB. Elle est inutilement complexe pour 50 petits objets.

### Screens prédéfinis

`PRESETS` est une constante dans `screens.ts`, au même format que les screens enregistrés, avec un `id` fixe (`preset:value`…) et une `description`.

Un test vérifie que chaque critère prédéfini :
- porte sur un identifiant du catalogue ;
- passe la validation de `toCriteria` après un aller-retour par `fromCriteria` ;
- correspond exactement au tableau de la spec.

### Screen ouvert et mention « modifié »

`App` tient `currentScreen: { id, name, criteriaKey } | null`. `criteriaKey` est la clé stable des critères valides, de la combinaison et du tri au moment de l'ouverture ou de l'enregistrement. « · modifié » s'affiche quand la clé courante en diffère.

Comparer des clés plutôt que de suivre les modifications évite les faux « modifié ». Revenir à la valeur d'origine efface la mention.

### `ScreensMenu`

Il est construit sur `FilterMenu` : bouton « Screens », panneau, Échap, clic en dehors. Le panneau contient :
- **« Prédéfinis »** : six boutons, nom et description en micro ;
- **« Mes screens »** : pour chaque screen, un bouton d'ouverture et deux boutons « Renommer » et « Supprimer », sous forme d'icônes texte avec leur `aria-label` ;
- **en pied** :
  - « Enregistrer le screen actuel », qui déplie un champ de nom et un bouton « Enregistrer » dans le panneau, sans boîte de dialogue ;
  - « Mettre à jour « nom » », quand le screen ouvert est enregistré et modifié.

**Confirmations** (remplacement, suppression) : elles s'affichent dans le panneau, sur la ligne concernée, avec « Confirmer » et « Annuler ». Pas de `window.confirm` : il bloque, se teste mal et jure avec la direction artistique.

### Rendu (DESIGN.md)

- **Bouton « Screens »** : au rendu des boutons de menu de filtre.
- **Nom du screen ouvert** : en titre de section, à côté de l'en-tête de l'onglet, et « · modifié » en Texte 3.
- **Avertissement de critères ignorés** : en micro, en ambre, sous le constructeur.

## Risks / Trade-offs

- [`localStorage` est propre au navigateur et à l'origine : les screens ne suivent pas l'utilisateur.] → C'est assumé et hors périmètre (pas de comptes). Le menu le précise dans une note en micro, « Enregistrés dans ce navigateur ».
- [Les seuils des screens prédéfinis sont des choix éditoriaux.] → Ils sont figés dans la spec, et donc revus et modifiables par un change.
- [Le catalogue peut évoluer et rendre caducs des critères enregistrés.] → Ces critères sont retirés à l'ouverture, avec un avertissement, sans perdre les autres.

## Migration Plan

Pas de migration : la clé est créée au premier enregistrement. La version 1 du format permettra une conversion ultérieure si le format change.
