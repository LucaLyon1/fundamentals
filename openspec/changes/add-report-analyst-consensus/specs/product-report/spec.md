## ADDED Requirements

### Requirement: Consensus des analystes du rapport
La fiche de chaque action SHALL porter un bloc « Consensus des analystes » : l'avis en mots dans son ton (Achat fort à Vente forte), la note sur 5 et le nombre d'analystes ; la répartition des votes Achat / Conserver / Vente en parts proportionnelles, nombres écrits ; l'objectif de cours moyen dans la devise de la valeur et le potentiel, signé et dans son ton. La note sous les fiches SHALL donner la source et la date du consensus.

#### Scenario: Action couverte
- **WHEN** ASML est suivie par 32 analystes (24 achat, 6 conserver, 2 vente), avec une note moyenne de 1,8, un objectif moyen de 820,00 EUR et un dernier cours de 700,00 EUR
- **THEN** son bloc affiche « Achat · 1,8 / 5 · 32 analystes » dans le ton favorable, une barre de répartition 24 / 6 / 2, l'objectif « 820,00 EUR » et le potentiel « +17,1 % » dans le ton favorable

#### Scenario: Source du consensus
- **WHEN** le rapport est généré avec des données au 17 dec 26
- **THEN** la note sous les fiches dit que le consensus vient de Yahoo Finance, à la date des données du rapport

### Requirement: Consensus incomplet du rapport
Une action sans note, ni votes, ni objectif SHALL afficher « Pas de couverture d'analystes » à la place du bloc de consensus. Une donnée manquante parmi d'autres SHALL s'afficher « — ».

#### Scenario: Sans couverture
- **WHEN** une action n'a ni note, ni votes, ni objectif
- **THEN** sa fiche affiche « Pas de couverture d'analystes » à la place du bloc

#### Scenario: Objectif manquant
- **WHEN** une action a une note et des votes mais pas d'objectif de cours
- **THEN** son bloc affiche l'avis et la répartition, et « — » pour l'objectif et le potentiel

## MODIFIED Requirements

### Requirement: Sections du rapport
Le PDF SHALL suivre la structure du rapport de référence du structureur, en six parties : page de garde ; détails par actif et corrélation ; paramètres et diagnostic ; simulation ; backtest historique ; avertissement. Les chiffres propres à l'application (coupon au pair, tableau du risque worst-of, résultats simulés, échéancier, profil de remboursement, distribution du Monte Carlo) complètent la partie où ils se rattachent.

#### Scenario: Ordre d'un Phoenix worst-of
- **WHEN** le rapport d'un Phoenix worst-of de trois valeurs est généré après un Monte Carlo
- **THEN** le PDF donne, dans l'ordre : page de garde ; détails par actif, corrélation ; paramètres, profil de risque, indicateurs clés, risque worst-of ; simulation Monte Carlo, résultats simulés, échéancier, profil de remboursement, distribution ; backtest historique ; avertissement

#### Scenario: Panier équipondéré sans Monte Carlo
- **WHEN** le rapport d'une Athena équipondérée est généré sans simulation de Monte Carlo
- **THEN** le PDF ne contient ni le bloc Risque worst-of ni la distribution du Monte Carlo ; le bloc Simulation reprend la simulation de référence

### Requirement: Détails par actif
Chaque sous-jacent SHALL avoir sa fiche : nom, ticker, dernier cours, secteur, place, devise ; fourchettes 52 semaines et 4 semaines (plus bas, cours, plus haut) ; moyennes mobiles 20 et 50 séances, marquées quand le cours est dessous ; volatilité 30 jours et 1 an, PEG, dividende retenu avec sa source ; puis le bloc « Consensus des analystes du rapport ». La fiche d'un indice dit « Indice » à la place du secteur, et n'affiche ni PEG ni bloc de consensus.

#### Scenario: Cours sous ses moyennes
- **WHEN** le cours d'une valeur est sous ses moyennes mobiles 20 et 50 séances
- **THEN** sa fiche marque les deux moyennes comme dépassées à la baisse, en mots et pas seulement en couleur

#### Scenario: Position dans la fourchette
- **WHEN** le dernier cours est dans le tiers haut de sa fourchette 52 semaines
- **THEN** la barre de la fourchette place le point du cours dans ce tiers, avec le plus bas, le cours et le plus haut écrits en chiffres

#### Scenario: Fiche d'un indice
- **WHEN** le rapport d'un Phoenix sur ^STOXX50E avec un dividende saisi de 5 % est généré
- **THEN** la fiche de ^STOXX50E donne ses fourchettes, ses moyennes mobiles et ses volatilités, « Indice » à la place du secteur, un dividende de 5 % « saisi », et ni ligne PEG ni bloc de consensus

#### Scenario: Plus de note en ligne
- **WHEN** la fiche d'une action est rendue
- **THEN** ses indicateurs en ligne sont Vol. 30 j, Vol. 1 an et PEG, et la note des analystes et le potentiel ne figurent que dans le bloc de consensus
