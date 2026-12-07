## MODIFIED Requirements

### Requirement: Registre des spécialistes
Le Terminal SHALL disposer de quatre spécialistes : `market_strategist`, `financial_analyst`, `technical_analyst` et `structurer`. Les trois premiers sont activés quand System One juge leur profil pertinent (seuil 0,55), le Structureur par l'intention `structuring` seulement. Ils travaillent en parallèle ; l'échec de l'un n'interrompt pas les autres. Sans spécialiste activé : Market Strategist pour `macro` et `news`, Technical Analyst pour `technical_analysis`, Financial Analyst sinon.

#### Scenario: Trois angles sur une valeur
- **WHEN** l'utilisateur demande « Que penses-tu d'ASML : contexte semi-conducteurs, valorisation et graphique ? »
- **THEN** les trois spécialistes sont lancés en parallèle et chacun produit sa carte d'opinion

#### Scenario: Aucun spécialiste au-dessus du seuil
- **WHEN** le moteur ne note aucun profil au-dessus de 0,55 pour une demande d'intention `technical_analysis`
- **THEN** seul le Technical Analyst est lancé

#### Scenario: Échec d'un spécialiste
- **WHEN** le Technical Analyst échoue pendant un tour qui lance aussi le Financial Analyst
- **THEN** le flux émet `agent_completed` en échec pour le Technical Analyst, et la carte du Financial Analyst est affichée

#### Scenario: Structureur hors structuration
- **WHEN** l'intention du tour est `basket`
- **THEN** le Structureur n'est pas lancé
