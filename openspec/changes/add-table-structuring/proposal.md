# Proposal

## Why

Un screening (« donne-moi 5 valeurs qui ont baissé sans raison ») ou une comparaison affiche un tableau de valeurs. Pour en faire un produit structuré, le structureur doit aujourd'hui retaper une demande qui recopie les tickers. Le Terminal sait déjà structurer un produit sur des valeurs citées (`product-structurer`) : il manque le geste qui part du tableau.

## What Changes

- **Cases à cocher** dans les tableaux de valeurs `DropScreenCard` et `FundamentalsTableCard` : une par ligne (10 au plus), et une case « tout cocher » dans l'en-tête.
- **Menu « Structurer »** dans l'en-tête de ces cartes : Autocall Phoenix, Athena, Reverse convertible à barrière, Note à capital protégé. Un choix envoie au Terminal une demande de structuration sur les valeurs cochées, comme si l'utilisateur l'avait tapée : worst-of dès deux valeurs (équipondéré pour la note), mono-sous-jacent pour une seule. Le tour suit ensuite le chemin `structuring` existant.
- Le menu explique quoi faire tant qu'aucune valeur n'est cochée, et il est inactif pendant un tour en cours.
- Le jeu d'évaluation du routage reçoit ces demandes, avec un tableau de screening sur le canvas.

## Capabilities

### New Capabilities
_Aucune._

### Modified Capabilities
- `ai-terminal` : deux exigences ajoutées, « Sélection des valeurs d'un tableau » et « Structuration depuis un tableau de valeurs » ; aucune exigence existante modifiée.

## Impact

- **Frontend** : `components/terminal/StructureMenu.tsx` et `structuring.ts` (nouveaux), `GenUIRenderer.tsx`, `cards.tsx` (tableau de valeurs), `TerminalPage.tsx`, `styles/app.css`, tests Vitest.
- **Backend** : aucune modification de code ; `evals/routing_structurer.jsonl` gagne des lignes.
- **Documentation** : `DESIGN.md`.
- **Dépend de** `add-product-structurer` (implémenté) pour le traitement de la demande.

## Hors périmètre

- Cases à cocher et menu sur la carte « Panier » (`BasketCard`) : le panier se structure déjà par la conversation.
- Comparatif automatique de plusieurs mécanismes ou de chaque valeur prise seule.
- Réglage des paramètres du produit dans le menu (maturité, barrières, coupon) : ils suivent les valeurs par défaut et s'ajustent ensuite par la conversation.
- Sélection conservée dans les vues sauvegardées ou entre deux tours.
