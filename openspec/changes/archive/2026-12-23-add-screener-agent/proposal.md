# Proposal

## Why

Composer un screen passe aujourd'hui par le constructeur de règles : choisir l'indicateur, l'opérateur, saisir la borne, recommencer pour chaque critère. Le structureur pense en phrases (« des valeurs européennes peu volatiles avec un PEG sous 1,5 », « les indices les moins volatils sur un an »). Il n'existe en outre aucun moyen de filtrer des indices, alors qu'ils sont devenus des sous-jacents (change `add-index-underlyings`). Décision de l'utilisateur, 2026-12-23 : l'agent couvre les actions et les indices.

## What Changes

- Un champ **« Décrire un screen »** en tête de l'onglet Screener, suivi d'un bouton « Screener ». La phrase est traduite par l'IA en critères du catalogue existant.
- **Actions** : les critères, la combinaison (toutes / au moins une) et le tri traduits **remplacent** ceux du constructeur, comme l'ouverture d'un screen enregistré. Le structureur voit donc exactement ce que l'agent a compris, et peut corriger les règles à la main. Le tableau, la carte PEG × Vol et la sélection « Structurer » fonctionnent comme d'habitude.
- **Indices** : si la phrase porte sur des indices, l'agent filtre les 17 grands indices de l'application (S&P 500 à S&P/ASX 200). Il utilise les indicateurs de cours (volatilité 1 an, performances 1 et 3 mois, écarts au plus haut, au plus bas 52 semaines et à la moyenne 200 jours), le dividende estimé quand il est connu, et la région. Le résultat s'affiche dans un tableau « Indices » sous le champ, et les critères des actions restent inchangés.
- Sous le champ : la phrase de compréhension rédigée par l'IA (« Compris : … »), et les parties de la demande qu'aucun indicateur ne couvre (« Non couvert : ESG »).
- Sans clé API, ou si l'IA échoue, le champ le dit et le constructeur reste utilisable.
- Nouvel endpoint `POST /api/screener/agent`.

## Hors périmètre

- Une conversation à plusieurs tours : chaque phrase repart de zéro.
- Des indicateurs absents du catalogue (ESG, actualité, momentum sur mesure) : ils sont signalés comme non couverts, jamais inventés.
- Des indices hors des 17 de la liste, et les indicateurs fondamentaux d'un indice (PER, PEG, potentiel).
- Cocher des indices pour les structurer depuis le tableau « Indices » : on les ajoute par la recherche du sous-onglet Produit.
- Enregistrer la phrase avec un screen : on enregistre les critères, comme aujourd'hui.
- Le Terminal (en pause).

## Capabilities

### New Capabilities

- `screener-agent` : la traduction d'une phrase en critères du Screener (actions) ou en filtre des grands indices, l'affichage de ce qui a été compris et non couvert, l'endpoint et le comportement sans IA.

### Modified Capabilities

Aucune. Le constructeur de règles, le tableau et les screens enregistrés gardent leurs exigences : l'agent ne fait que remplir le constructeur.

## Impact

- **Backend** :
  - nouveau `screener_agent.py` : prompt avec le catalogue des indicateurs et leurs unités, schéma de sortie, conversion en `ScreenerQuery` validée, métriques et filtre des indices ;
  - `main.py` : route ;
  - l'historique complet des indices (`BasketData.ensure_long_history`, cache 24 h).
- **Frontend** :
  - `ScreenerPage.tsx` : champ, compréhension, non couvert, tableau « Indices » ;
  - `App.tsx` : application des critères comme un screen ouvert ;
  - `api.ts` ;
  - `DESIGN.md`.
- **Coût** : un appel Claude (niveau `fast`) par phrase envoyée. Pour des indices, jusqu'à 17 historiques Yahoo au premier appel de la journée, un à la fois.
