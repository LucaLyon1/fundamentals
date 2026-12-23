# Design

## Decisions

### 1. Une vue, gardée dans le navigateur

Une seule vue par navigateur (clé `fundamentals.macro.view.v1` : mode et identifiants de cartes), comme le produit en cours. Pas de serveur : l'application n'a pas de comptes. Plusieurs vues nommées attendront une demande.

### 2. L'IA ne rend que des identifiants

Le prompt porte le catalogue (identifiant, libellé, groupe) construit depuis les définitions de `macro.py` ; la sortie est une liste d'identifiants vérifiée par le backend. Un identifiant inconnu passe en « non couvert ». Une réponse sans carte ne vide pas la vue.

### 3. Remplacer plutôt qu'ajouter

Une phrase décrit une vue entière : ses cartes remplacent la vue. L'ajout et le retrait à la main restent pour l'ajuster.

### 4. Carte d'économie sans ton

Les séries d'économie n'ont pas de seuil de connotation établi dans l'application (contrairement au centile de valorisation ou au stress) : la carte reprend la carte de marché sans ton, plutôt que d'inventer des seuils.
