# Spec Delta

## MODIFIED Requirements

### Requirement: Rafraîchissement forcé en ligne de commande
Le système SHALL fournir une commande en ligne qui rafraîchit immédiatement un marché donné, ou tous les marchés, ou la couche légère de l'univers (spec `universe-quotes`), quelle que soit la fraîcheur du cache. La commande attend la fin du rafraîchissement, puis affiche :
- le nombre de valeurs réussies ;
- le nombre de valeurs en échec.

#### Scenario: Préchauffage d'un marché
- **WHEN** l'utilisateur lance la commande de rafraîchissement pour le marché `asia`
- **THEN** les 225 valeurs du Nikkei sont récupérées, le cache est mis à jour et la commande affiche le décompte des succès et des échecs

#### Scenario: Rafraîchissement de l'univers
- **WHEN** l'utilisateur lance `python -m app.cli refresh universe`
- **THEN** la couche légère des 542 valeurs est récupérée par appels groupés, et la commande affiche le décompte des succès et des échecs
