# sector-overview Specification

## Purpose

Agrège les valeurs d'un indice par secteur : poids, variation du jour, valorisation, dividende, consensus, risque et potentiel. L'utilisateur voit ainsi la structure de l'indice et compare ses secteurs entre eux.

## Requirements

### Requirement: Endpoint des secteurs
L'API SHALL exposer `GET /api/markets/{market}/indices/{index}/sectors`, qui renvoie `{ market, index, refreshing, sectors: [...] }`, avec une entrée par secteur. Il accepte les paramètres de filtre de la liste des valeurs (`q`, `sector`, `consensus`, `positiveUpside`), avec les mêmes règles et les mêmes erreurs 422. Un marché inconnu, ou un indice qui n'appartient pas au marché, donne une erreur 404.

#### Scenario: Indice complet
- **WHEN** un client appelle l'endpoint des secteurs du S&P 100 avec un cache complet
- **THEN** la réponse contient une entrée par secteur présent dans l'indice

#### Scenario: Indice inconnu
- **WHEN** un client appelle l'endpoint avec l'indice `ftse100` sous le marché `us`
- **THEN** l'API répond 404

### Requirement: Valeurs prises en compte
Les agrégats d'un secteur SHALL porter sur les valeurs de ce secteur retenues par les filtres, dont le `dataStatus` vaut `ok` ou `stale`. Les valeurs sans secteur connu ne figurent dans aucune entrée. Un secteur sans aucune valeur retenue n'apparaît pas.

#### Scenario: Filtre de consensus
- **WHEN** un client appelle l'endpoint avec `consensus=buy`
- **THEN** chaque entrée ne porte que sur les valeurs à Buy de son secteur, et les secteurs sans valeur à Buy sont absents

### Requirement: Contenu d'une entrée
Chaque entrée SHALL contenir :
- `name` et `count`, le nombre de valeurs prises en compte ;
- `weight`, le poids du secteur en % de la capitalisation de tout l'indice ;
- `dayChangePct`, la moyenne équipondérée des variations du jour ;
- `summary`, les moyennes de la synthèse (spec `index-summary`), calculées sur ces seules valeurs.

#### Scenario: Moyennes d'un secteur
- **WHEN** le secteur Energy compte trois valeurs aux `pe` de 10, 20 et 40
- **THEN** son `summary.pe` vaut 3 / (1/10 + 1/20 + 1/40) ≈ 17,14, sur 3 valeurs

#### Scenario: Variation du jour moyenne
- **WHEN** les valeurs d'un secteur ont des `dayChangePct` de 1,0, −2,0 et `null`
- **THEN** son `dayChangePct` vaut −0,5, calculé sur 2 valeurs

### Requirement: Poids dans l'indice
`weight` SHALL valoir la somme des `marketCap` des valeurs retenues du secteur, divisée par la somme des `marketCap` de toutes les valeurs de l'indice, filtres ignorés, × 100. Seules comptent, au numérateur comme au dénominateur, les valeurs dont la capitalisation est connue et dont la devise des comptes est celle de l'indice (GBp ramené à GBP). `weight` vaut `null` si le dénominateur est nul.

#### Scenario: Sans filtre
- **WHEN** aucun filtre n'est actif et que toutes les capitalisations sont connues
- **THEN** la somme des `weight` de toutes les entrées vaut 100, à l'arrondi près

#### Scenario: Avec filtre
- **WHEN** un filtre ne retient que la moitié de la capitalisation du secteur Technology
- **THEN** le `weight` de Technology est la part de ces seules valeurs dans la capitalisation de tout l'indice

#### Scenario: Valeur cotée dans une autre devise
- **WHEN** `CPG.L`, cotée en USD, fait partie du FTSE 100
- **THEN** sa capitalisation n'entre ni dans le numérateur ni dans le dénominateur des poids

### Requirement: Onglet Secteurs
L'onglet Secteurs SHALL afficher un tableau d'une ligne par entrée, avec ces colonnes : Secteur, Valeurs, Poids, Var. j, PER, DIV%, Consensus, Vol. 30 j, Potentiel. Les formats, les couleurs et le rendu du consensus sont ceux des colonnes du même nom dans le Dashboard et dans la synthèse. Le poids s'affiche en % à 1 décimale, sans couleur.

#### Scenario: Ligne d'un secteur
- **WHEN** le secteur Technology du S&P 100 compte 12 valeurs pour 34,5 % de la capitalisation, avec un PER moyen de 31,2
- **THEN** sa ligne affiche « Technology », « 12 », « 34,5 % » et « 31,2 » dans la couleur du cran « défavorable »

#### Scenario: Moyenne inconnue
- **WHEN** une moyenne d'un secteur vaut `null`
- **THEN** sa cellule affiche « — » en Texte 3

### Requirement: Tri du tableau des secteurs
Un clic sur l'en-tête d'une colonne SHALL trier les secteurs sur cette colonne, et un second clic inverse le sens. Les valeurs absentes restent en fin de tableau. Le tri par défaut est le poids décroissant. La colonne triée suit le rendu du Dashboard.

#### Scenario: Tri par défaut
- **WHEN** l'onglet Secteurs s'affiche
- **THEN** le secteur de plus fort poids est en première ligne

#### Scenario: Tri par PER
- **WHEN** l'utilisateur clique sur l'en-tête PER
- **THEN** les secteurs sont classés du PER moyen le plus faible au plus élevé

### Requirement: Infobulles du tableau des secteurs
Chaque en-tête de colonne du tableau des secteurs SHALL ouvrir, au survol et au focus, une infobulle sur la méthode de calcul : moyenne équipondérée sur les valeurs du secteur retenues par les filtres, moyenne harmonique pour le PER, poids rapporté à la capitalisation de tout l'indice.

#### Scenario: Infobulle du poids
- **WHEN** l'utilisateur survole l'en-tête Poids
- **THEN** l'infobulle indique que le poids est rapporté à la capitalisation de tout l'indice, filtres ignorés

### Requirement: Ouverture d'un secteur dans le Dashboard
Le nom d'un secteur SHALL être un lien qui ouvre l'onglet Dashboard avec ce seul secteur sélectionné dans le filtre de secteur. Les autres filtres restent inchangés.

#### Scenario: Clic sur un secteur
- **WHEN** le consensus Buy est coché et que l'utilisateur clique sur « Energy » dans l'onglet Secteurs
- **THEN** l'onglet Dashboard s'affiche, filtré sur le secteur Energy et le consensus Buy

### Requirement: Mise à jour des secteurs pendant un chargement
Tant que `refreshing` vaut `true`, le frontend SHALL redemander les secteurs toutes les 2,5 s, avec les filtres en cours. L'interrogation s'arrête quand `refreshing` vaut `false`, ou quand l'utilisateur quitte l'onglet ou change d'indice.

#### Scenario: Premier chargement
- **WHEN** l'onglet Secteurs est affiché pendant le premier chargement d'un indice
- **THEN** les secteurs apparaissent et leurs moyennes se mettent à jour au fil des réponses

### Requirement: Aucun secteur
Quand la réponse ne contient aucun secteur, l'onglet SHALL afficher « Aucune valeur ne correspond à ces filtres » et le bouton « Effacer les filtres » si un filtre est actif, ou « Secteurs en cours de chargement » sinon.

#### Scenario: Filtres trop restrictifs
- **WHEN** la recherche « zzzz » est active dans l'onglet Secteurs
- **THEN** l'onglet affiche « Aucune valeur ne correspond à ces filtres » et le bouton « Effacer les filtres »
