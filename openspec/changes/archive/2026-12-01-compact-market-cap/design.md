# Design

> **Consigne : les specs ont toujours la priorité.** En cas d'écart entre ce document (ou DESIGN.md) et les specs (`specs/`), ce sont les specs qui font foi.

## Context

Voir proposal.md pour la motivation.

État actuel :
- **Colonne `marketCap`** (`columns.tsx`) :
  - rendu : `amount(formatBillions(s.marketCap), accountsCurrency(s.currency), ctx.accounts)`, soit le nombre en milliards à 1 décimale, suivi du code de devise en micro s'il diffère de celui de l'indice ;
  - en-tête : `unit: (c) => \`Md${headerSymbol(c.accounts)}\``.
- **Format** : `format.ts` fournit `formatNumber` (fr-FR, espace fine U+2009 pour les milliers, vrai signe moins), `formatPercent` (espace insécable U+00A0 avant le « % »), `accountsCurrency` (GBp → GBP) et `headerSymbol` ($, €, £, ¥).
- **Réutilisations** :
  - le Calendrier corporate réutilise le rendu de la colonne `marketCap` (`fromDashboard('marketCap')`) et son en-tête ;
  - la page d'une valeur ne le réutilise pas, et garde sa propre fonction `capitalization()`.

## Goals / Non-Goals

**Goals :**
- Une seule fonction de format, pure et testée, utilisée par toutes les cellules Cap.
- Aucune modification du tri ni de l'API.

**Non-Goals :**
- La page d'une valeur et les autres montants (hors périmètre du proposal).

## Decisions

### `formatCap(value, currency)` dans `format.ts`

1. **Échelle** : T si |v| ≥ 10¹², Md si |v| ≥ 10⁹, sinon M.
2. **Arrondi à 3 chiffres significatifs** : `decimals = max(0, 2 − floor(log10(|n|)))`, où `n` est la valeur dans l'échelle. Si l'arrondi atteint 1 000, on passe à l'échelle supérieure et on recalcule : 999,6 Md devient « 1 T ».
3. **Formatage** : `Intl.NumberFormat('fr-FR', { maximumFractionDigits: decimals, minimumFractionDigits: 0 })`. Le minimum à 0 retire les zéros finaux : « 8,4 » et non « 8,40 ». On garde les mêmes substitutions que `formatNumber` : espace fine pour les milliers, U+2212 pour le signe moins.
4. **Unité** : `{ number, unit }`, où `unit` vaut par exemple « T$ ». L'unité est collée au symbole, et une espace insécable (U+00A0) la sépare du nombre, comme pour le « % ».
5. **Symbole** : il est tiré de `accountsCurrency(currency)` par une table `$ € £ ¥`. Une autre devise s'écrit avec son code ISO, précédé d'une espace (« Md CHF »). Une devise inconnue donne l'unité seule.

**Pourquoi 3 chiffres significatifs plutôt qu'une précision fixe** : avec une décimale fixe, on aurait « 843,0 Md » ou « 5 167,4 Md », soit plus de chiffres, l'inverse de la demande. Trois chiffres significatifs suffisent à comparer des tailles, et c'est l'usage des terminaux et des sites financiers.

**Alternative écartée** : `Intl.NumberFormat` en `notation: 'compact'`. En fr-FR, il produit « 5,2 Bn » et « 843 Md », des unités incohérentes entre elles, et il ne gère pas le symbole de devise collé à l'unité.

### Rendu de la cellule

`render` renvoie `<>{number}<span className="cap-unit">{NBSP}{unit}</span></>`. `.cap-unit` est en Texte 2, de la même taille que le nombre : le nombre reste l'information principale, et l'unité se lit sans attirer l'œil. On ne colore rien : la capitalisation n'est pas connotée.

L'alignement à droite reste. Les unités, de largeur voisine (« T$ », « Md$ », « M$ »), forment une colonne de fin régulière.

### En-tête et infobulle

- **En-tête** : la colonne `marketCap` perd sa propriété `unit`, et devient « Cap. ».
- **`currencySuffix` et `amount`** restent pour Clôture, Objectif et EPS.
- **Infobulle `HELP.marketCap`** : « Capitalisation fournie par Yahoo, dans la devise de la valeur, sans conversion. M = millions, Md = milliards, T = milliers de milliards. 3 chiffres significatifs. »

### Alignement du change `add-stock-screener`

Ce change n'est pas implémenté. Ses artefacts sont mis à jour dans ce même travail :
- en-tête « Cap. » et cellules « 1,21 T€ » ;
- exigence « Euros indiqués » : le symbole € figure dans chaque cellule, et la note des taux reste ;
- la lecture de la saisie s'affiche au format compact (« = 1,2 T€ »).

Le Screener appellera `formatCap(marketCapEur, 'EUR')`.

## Risks / Trade-offs

- [Avec 3 chiffres significatifs, deux capitalisations proches peuvent s'afficher pareil (« 843 Md$ » pour 842,6 et 843,4).] → Le tri reste exact, puisqu'il porte sur la valeur numérique. La page de la valeur donne la valeur à 1 décimale.
- [Les virgules ne s'alignent plus d'une ligne à l'autre (« 5,17 » au-dessus de « 843 »).] → C'est le prix de la concision demandée. L'unité, à droite, sert de repère.
- [Le Dashboard et la page d'une valeur affichent la capitalisation différemment (« 100 Md$ » et « 100,0 Md USD »).] → C'est assumé et noté hors périmètre. Un alignement de la page pourra venir plus tard.

## Migration Plan

Changement d'affichage seulement, sans migration.
