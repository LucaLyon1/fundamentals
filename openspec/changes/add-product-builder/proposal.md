# Proposal

## Why

Au premier entretien (11 décembre 2026), le structureur a décrit son besoin : créer un produit, en choisir les mécanismes, le diagnostiquer et en tirer un rapport PDF pour son client. Aujourd'hui, le moteur de pricing (`product-structurer`) n'est accessible que par le chat du Terminal, désormais en pause. Ce change lui donne un onglet à formulaire. C'est le premier des trois changes de cet onglet, suivi de `add-product-diagnosis` et de `add-product-report`.

## What Changes

- Nouvel onglet global **« Structuration »** (`/structuration`), après News, avec une navigation par sous-onglets. Ce change crée le premier, **« Produit »**. Diagnostic, Monte Carlo et Rapport viendront avec les changes suivants.
- **Sous-jacents** : un champ de saisie avec recherche de ticker auprès de Yahoo Finance, de 1 à 10 valeurs. Une valeur hors des cinq indices de l'application est acceptée : sa fiche et son historique sont récupérés à la demande.
- Chaque sous-jacent montre son nom, sa place, sa devise, son secteur, son niveau initial, son PEG, sa volatilité 1 an, son dividende et son potentiel d'après les analystes.
- **Mécanismes** :
  - Autocall Phoenix ou Athena ;
  - panier worst-of ou équipondéré, la valeur seule s'il n'y a qu'un sous-jacent ;
  - maturité ;
  - fréquence d'observation, qui est la fréquence de paiement du coupon du Phoenix ; l'Athena paie le sien in fine, cumulé, au rappel ou à l'échéance ;
  - barrière de rappel ;
  - dégressivité (step-down) et sa fréquence : à chaque observation (« par constat ») ou annuelle ;
  - barrière de coupon et effet mémoire (Phoenix) ;
  - barrière de protection et son observation ;
  - coupon (facultatif ; vide : coupon au pair).
- **Calcul** à chaque modification : coupon annuel au pair et par période, valeur du produit au coupon saisi, taux sans risque retenu, échéancier des barrières.
- Le produit en cours est conservé au changement d'onglet et au rechargement de la page.
- **Moteur de pricing** : nouvelle fréquence de dégressivité « annuelle », où la barrière de rappel baisse une fois par an et non à chaque observation.
- Deux nouveaux endpoints : `GET /api/search` (recherche de ticker) et `POST /api/products/price` (calcul d'un produit).

## Capabilities

### New Capabilities

- `product-builder` : l'onglet Structuration, ses sous-onglets, le formulaire du produit, les données des sous-jacents (y compris hors univers), le calcul et sa conservation.
- `ticker-search` : la recherche de valeurs auprès de Yahoo Finance, par l'API et dans un champ de saisie réutilisable.

### Modified Capabilities

- `product-structurer` :
  - « Paramètres du produit » : la fréquence de la dégressivité ;
  - « Paiements des mécanismes » : la règle de baisse de la barrière de rappel selon cette fréquence.
- `index-tabs` : un septième onglet, « Structuration », et ses URL (exigences « Onglets de l'écran d'un indice », « URL des onglets », « Ordre des zones », « État conservé entre les onglets »).
- `index-navigation` : sélecteurs de marché et d'indice masqués sur l'onglet Structuration (« Choix du marché puis de l'indice »).

## Impact

- **Backend** :
  - `structurer.py` : fréquence de dégressivité ;
  - nouveau module de service du produit, qui assemble les données des sous-jacents (cache de l'univers, ou récupération à la demande), les données de marché et le pricing ;
  - `source_yahoo.py` : recherche de ticker ;
  - `main.py` : deux endpoints ;
  - `models.py` et tests.
- **Frontend** :
  - `router.ts` (onglet et sous-onglets) ;
  - nouveaux composants de l'onglet ;
  - `api.ts` ;
  - un hook d'état du produit, conservé dans `localStorage` ;
  - `app.css` et tests.
- **Données** : appels Yahoo supplémentaires, un par recherche et, pour une valeur hors univers, deux à son ajout (fiche, historique complet). Ils sont mis en cache 24 h.
- **Documentation** : `DESIGN.md` (onglet Structuration), `PLAN.md`.

## Hors périmètre

- Les sous-onglets Diagnostic et Monte Carlo (`add-product-diagnosis`) et Rapport (`add-product-report`).
- Les mécanismes autres que Phoenix et Athena (reverse convertible, note à capital protégé, best-of) dans l'onglet, même si le moteur les connaît.
- Les sous-jacents autres que des actions : indices, ETF, paniers pondérés librement.
- Un coupon payé à une fréquence différente de celle des observations, et une période sans rappel (non-call).
- L'enregistrement de plusieurs produits, leur liste ou leur partage.
- Le lien depuis le Dashboard, le Screener et la page d'une valeur (`link-fundamentals-to-structuring`).
- La volatilité implicite : le pricing garde la volatilité historique 1 an (voir design).
