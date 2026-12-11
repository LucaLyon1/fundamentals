## ADDED Requirements

### Requirement: Terminal en pause
Le Terminal SHALL être inaccessible depuis l'interface : pas d'onglet, pas de route `/terminal`, aucun bouton ni lien qui y mène, et aucun appel de l'interface à `/api/terminal/*`. Le backend du Terminal SHALL rester servi et couvert par ses tests, sans être appelé.

#### Scenario: Navigation sans Terminal
- **WHEN** l'utilisateur parcourt tous les onglets et la page d'une valeur
- **THEN** aucun onglet, bouton ni lien ne mène au Terminal, et le navigateur n'envoie aucune requête à `/api/terminal/*`

#### Scenario: Backend en sommeil
- **WHEN** un client appelle `GET /api/terminal/status`
- **THEN** le serveur répond comme avant la pause

## REMOVED Requirements

### Requirement: Passerelles inter-onglets vers Terminal
**Reason**: Le Terminal est mis en pause après l'entretien avec le structureur ; ses passerelles mèneraient à un onglet absent.
**Migration**: Aucune pour l'utilisateur. Le passage du Dashboard, du Screener et de la page d'une valeur vers la structuration est repris par le change `link-fundamentals-to-structuring`, vers l'onglet Structuration.
