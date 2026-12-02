# Proposal

## Why

Le tableau compare les valeurs d'un indice, mais il ne permet pas d'en étudier une. Il n'y a pas de trajectoire de cours, rien sur la croissance, la rentabilité ou la dette, pas d'évolution du consensus, et pas d'actualité. Les pages individuelles figurent sur la feuille de route (« Plus tard »). L'utilisateur demande maintenant d'y accéder en cliquant sur une valeur du tableau.

## What Changes

- **Lien depuis le tableau** : dans la colonne Société, le nom et le ticker deviennent un lien vers la page de la valeur. C'est un vrai lien : on peut aussi l'ouvrir dans un nouvel onglet.
- **Page dédiée avec URL** : `/valeur/{ticker}`, par exemple `/valeur/AAPL`.
  - La page peut s'ouvrir directement par son URL.
  - Le lien « Retour » et le bouton retour du navigateur ramènent au tableau, dans l'état où on l'a laissé : indice, tri et lignes chargées.
  - Pas de navigation de valeur en valeur : on repasse par le tableau.
- **Contenu de la page**, de haut en bas :
  1. **En-tête** : nom, ticker, secteur, dernière clôture et variation du jour.
  2. **Indicateurs** : tous ceux du tableau, avec les mêmes formats et la même échelle de couleur.
  3. **Graphique de cours sur 6 mois** : clôtures journalières, variation sur la période, réticule et infobulle au survol, et une vue en tableau.
  4. **Détail du consensus** : votes des analystes sur les 4 derniers mois, et fourchette des objectifs de cours (bas, moyen, médian, haut) comparée à la clôture.
  5. **Données approfondies** :
     - croissance du chiffre d'affaires et des bénéfices ;
     - marges brute, opérationnelle et nette ;
     - ROE ;
     - dette, trésorerie, dette / fonds propres ;
     - free cash flow ;
     - bêta ;
     - plus haut et plus bas sur 52 semaines.

     Les valeurs connotées sont colorées sur l'échelle à cinq crans, avec de nouveaux seuils.
  6. **Actualités** : les 10 dernières, chacune avec son titre (lien vers l'article), sa source, sa date et un résumé.
- **Backend** :
  - **Nouvel endpoint** `GET /api/stocks/{ticker}`. Il renvoie le marché de la valeur, sa fiche, son historique, ses données approfondies, le détail du consensus et ses actualités.
  - **Historique, données approfondies et détail du consensus** sont enregistrés lors du rafraîchissement du marché. Ces données figurent déjà dans les réponses Yahoo actuelles : aucun appel de plus.
  - **Actualités** : c'est le seul nouvel appel Yahoo. Il est fait en arrière-plan quand une page est ouverte, une fois par valeur et au plus toutes les 6 h, et le frontend interroge l'endpoint jusqu'à leur arrivée.

## Capabilities

### New Capabilities

- `stock-details` : l'endpoint de la page d'une valeur, et les données qu'il sert : fiche, historique de cours, données approfondies et détail du consensus. Il couvre aussi la façon dont ces données sont enregistrées lors du rafraîchissement du marché.
- `stock-news` : la récupération des actualités d'une valeur, à la demande et en arrière-plan, avec leur cache de 6 h et leur format.
- `stock-page` : la page individuelle dans le frontend. Elle couvre l'URL, l'ouverture depuis le tableau, le retour, les sections, le graphique, l'échelle de couleur des données approfondies et les états de chargement.

### Modified Capabilities

- `screener-table` : le nom et le ticker de la colonne Société deviennent un lien vers la page de la valeur.

> **Prérequis** : `screener-table` n'existe encore que dans les changes `add-screener-table` et `add-summary-colors-pagination`, qui ne sont pas archivés. Il faut les archiver dans cet ordre avant celui-ci.

## Hors périmètre

- **Passer d'une valeur à l'autre** depuis la page (précédente / suivante).
- **Profil de la société** : description, site, effectifs, pays. Ces données sont disponibles dans la même réponse Yahoo et pourront s'ajouter facilement plus tard.
- **Autres périodes de graphique** (1 an, 5 ans), chandeliers, volumes, indicateurs techniques. Il n'y a que les 6 mois déjà téléchargés.
- **Comparaison** avec l'indice ou avec d'autres valeurs.
- **États financiers détaillés** : comptes annuels, trimestres, historique des dividendes.
- **Lecture des articles dans l'application** : le lien ouvre l'article chez son éditeur, dans un nouvel onglet.
- **Conversion de devises** : les montants restent dans la devise des comptes.
- **Seuils de couleur par secteur** : la marge brute, très dépendante du secteur, n'est pas colorée.
- **Mobile et réglage daltonisme** : comme pour le tableau.

## Impact

- **Backend** :
  - `app/source_yahoo.py` : nouveaux champs `info`, conservation des dates de clôture et de toutes les périodes de recommandation, et nouvelle fonction de récupération des actualités ;
  - `app/snapshot.py` et `app/models.py` : construction et modèle des données approfondies ;
  - `app/cache.py` : nouvelles tables pour les détails et les actualités ;
  - `app/refresh.py` : enregistrement des détails pendant le rafraîchissement du marché ;
  - nouveau module `app/news.py` (récupération en arrière-plan) ;
  - `app/main.py` : nouvelle route ;
  - nouveaux tests et fixtures (dont une fixture d'actualités).
- **Frontend** :
  - routage minimal sans dépendance (History API) ;
  - nouvelles pages et nouveaux composants : `StockPage`, `PriceChart`, `ConsensusDetail`, `Fundamentals`, `NewsList` ;
  - hook `useStock` ;
  - seuils supplémentaires dans `colorScale.ts`, et textes d'aide ;
  - `columns.tsx` : lien dans la colonne Société.
- **Cache** :
  - les valeurs déjà en cache n'ont ni historique ni données approfondies jusqu'au prochain rafraîchissement de leur marché. La page affiche alors ces sections comme indisponibles ;
  - la taille du cache augmente d'environ 125 clôtures par valeur.
- **Appels Yahoo** : un appel d'actualités par page ouverte, au plus une fois toutes les 6 h par valeur.
- **Documents** : DESIGN.md (écran de la page individuelle) et PLAN.md (API, feuille de route).
