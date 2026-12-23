# Tasks

## 1. Données du bloc

- [x] 1.1 Dans `backend/app/product_report.py`, étendre `asset_details` avec un `consensus` par action : avis et ton (`analyst`), note, nombre d'analystes, répartition regroupée en Achat / Conserver / Vente avec les parts en %, objectif moyen (`target_price`), potentiel et son ton (`upside_tone`) ; `None` sans aucune donnée, et pas de clé pour un indice ; tests dans `test_product_report.py` : scénarios « Action couverte » (24 / 6 / 2, +17,1 %), « Sans couverture », « Objectif manquant »

## 2. Gabarit

- [x] 2.1 Dans `templates/product_report.html`, ajouter le bloc sous les indicateurs de la fiche : ligne d'avis, barre de répartition (trois parts en vert, gris et rouge de la fourchette des fiches, nombre de votes écrit, nulle part masquée), puis objectif et potentiel en paires ; retirer « Analystes » et « Potentiel » des indicateurs en ligne ; compléter la note des fiches (source et date) ; test : scénarios « Plus de note en ligne » et « Source du consensus », et la fiche d'un indice sans bloc
- [x] 2.2 Vérifier qu'une fiche avec le bloc tient dans la grille de deux colonnes sans couper la page des fiches pour dix sous-jacents (règle « jamais coupé » du rapport) ; test de rendu existant vert

## 2bis. Ordre des parties (demande du 2026-12-23)

- [x] 2.3 Déplacer « Détails par actif & corrélation » juste après la page de garde, les paramètres ouvrant leur page ; test de l'ordre des sections

## 3. Documentation et vérification

- [x] 3.1 Mettre à jour DESIGN.md (« PDF du rapport », fiches par actif) et la ligne du change dans PLAN.md
- [x] 3.2 Générer le rapport d'un Phoenix worst-of réel de trois actions, plus un panier avec une valeur peu suivie, et le relire ; lancer pytest et `openspec validate add-report-analyst-consensus --strict`
- [ ] 3.3 Faire relire la page des fiches au structureur
