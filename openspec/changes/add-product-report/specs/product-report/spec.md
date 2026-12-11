## Purpose

Produit le rapport PDF d'un produit structuré composé dans l'onglet Structuration, destiné au client du structureur : caractéristiques, sous-jacents, diagnostic et résultats simulés, avec les mêmes chiffres qu'à l'écran.

## ADDED Requirements

### Requirement: Sous-onglet Rapport
L'onglet Structuration SHALL proposer, après « Monte Carlo », le sous-onglet « Rapport » à l'URL `/structuration/rapport`. Il liste les sections que contiendra le PDF du produit en cours et porte le bouton « Générer le PDF ». Sans produit calculable, le bouton est inactif et le sous-onglet donne la raison.

#### Scenario: Liste des sections
- **WHEN** l'utilisateur ouvre le Rapport d'un Phoenix worst-of sans simulation de Monte Carlo
- **THEN** le sous-onglet liste les sections du rapport, sans la section Monte Carlo, et le bouton « Générer le PDF » est actif

### Requirement: Génération et téléchargement
Le bouton « Générer le PDF » SHALL demander le rapport au serveur, indiquer « Génération en cours… » et rester inactif jusqu'à la réponse, puis télécharger le fichier. En cas d'échec, le sous-onglet affiche le message du serveur.

#### Scenario: Téléchargement
- **WHEN** l'utilisateur clique sur « Générer le PDF »
- **THEN** le navigateur télécharge un fichier PDF, et le bouton redevient actif

#### Scenario: Navigateur de rendu absent
- **WHEN** le serveur ne trouve pas le navigateur qui rend les PDF
- **THEN** le sous-onglet affiche que la génération du PDF est indisponible et comment l'installer

### Requirement: Sections du rapport
Le PDF SHALL contenir, dans cet ordre : en-tête, caractéristiques du produit, sous-jacents, diagnostic du panier, risque worst-of (worst-of seulement), résultats simulés, échéancier, profil de remboursement à l'échéance, Monte Carlo (si une simulation porte sur le produit en cours), avertissement.

#### Scenario: Panier équipondéré sans Monte Carlo
- **WHEN** le rapport d'une Athena équipondérée est généré sans simulation de Monte Carlo
- **THEN** le PDF ne contient ni la section Risque worst-of ni la section Monte Carlo, et les autres sections sont dans l'ordre

### Requirement: En-tête du rapport
L'en-tête SHALL donner le titre du produit (mécanisme, mode de panier et sous-jacents par leur nom), la date de génération et la date des données de marché utilisées.

#### Scenario: Titre d'un Phoenix
- **WHEN** le rapport d'un Phoenix worst-of sur ASML.AS (« ASML Holding N.V. ») et SAP.DE (« SAP SE ») est généré le 11 décembre 2026 sur des clôtures du 10
- **THEN** l'en-tête titre « Autocall Phoenix worst-of sur ASML Holding N.V. et SAP SE », avec « Généré le 11 déc. 2026 » et « Données au 10 déc. 2026 »

### Requirement: Caractéristiques et sous-jacents du rapport
Les caractéristiques SHALL lister tous les paramètres du produit, dont la dégressivité et sa fréquence, et le coupon de référence (au pair ou saisi). La section des sous-jacents SHALL reprendre, par valeur, nom, ticker, place, devise, secteur, niveau initial, PEG, volatilité 1 an, dividende et potentiel.

#### Scenario: Coupon saisi
- **WHEN** l'utilisateur a saisi un coupon de 8 % par an
- **THEN** les caractéristiques donnent le coupon de 8 % par an et, à côté, le coupon au pair

### Requirement: Résultats du rapport
Les sections diagnostic, risque worst-of, résultats simulés et échéancier SHALL reprendre les chiffres du sous-onglet Diagnostic, durée de vie espérée en tête des résultats. Le profil de remboursement trace le remboursement à l'échéance, dernier coupon compris, selon la performance finale du panier, de −80 % à +60 %, avec les barrières.

#### Scenario: Durée de vie
- **WHEN** le Diagnostic affiche une durée de vie espérée de 1,4 an
- **THEN** la section des résultats du PDF commence par « Durée de vie espérée : 1,4 an (17 mois) »

### Requirement: Cohérence du rapport avec l'écran
Le rapport SHALL être calculé sur la simulation de référence (5 000 trajectoires, graine 42) et, pour la section Monte Carlo, sur le même nombre de trajectoires que la dernière simulation du produit en cours. Ses chiffres sont identiques à ceux affichés.

#### Scenario: Même coupon
- **WHEN** le sous-onglet Produit affiche un coupon au pair de 9,12 % par an
- **THEN** le PDF donne un coupon au pair de 9,12 % par an

### Requirement: Format du PDF
Le PDF SHALL être au format A4 portrait, avec un texte sélectionnable, et chaque page SHALL porter en pied de page le titre du produit, la date de génération et « Page n / N ». Les tableaux et graphiques ne sont pas coupés entre deux pages, sauf l'échéancier, dont l'en-tête est répété.

#### Scenario: Échéancier long
- **WHEN** l'échéancier d'un Phoenix mensuel de 8 ans (96 lignes) ne tient pas sur une page
- **THEN** il continue sur la page suivante, en répétant son en-tête de colonnes

### Requirement: Mise en page provisoire
Tant que la direction artistique du rapport n'est pas définie, le PDF SHALL utiliser une mise en page sobre : fond blanc, texte noir ou gris foncé, une seule police sans empattement, tableaux à filets fins, sans logo. Les couleurs de connotation ne servent que dans les graphiques.

#### Scenario: Impression en noir et blanc
- **WHEN** le PDF est imprimé en niveaux de gris
- **THEN** tous les textes et tableaux restent lisibles

### Requirement: Nom du fichier
Le fichier SHALL s'appeler `<Mécanisme>_<tickers séparés par des tirets>_<date de génération AAAA-MM-JJ>.pdf`, sans espace ni accent.

#### Scenario: Nom d'un Phoenix
- **WHEN** le rapport d'un Phoenix sur ASML.AS, SAP.DE et MC.PA est généré le 11 décembre 2026
- **THEN** le fichier s'appelle `Phoenix_ASML.AS-SAP.DE-MC.PA_2026-12-11.pdf`

### Requirement: Endpoint du rapport
`POST /api/products/report` SHALL recevoir le corps de `POST /api/products/price` et, en option, le nombre de trajectoires de la dernière simulation de Monte Carlo, et rendre le PDF (`application/pdf`) avec son nom de fichier. Erreurs : 422 pour un produit invalide, 503 si le rendu est indisponible.

#### Scenario: Produit invalide
- **WHEN** la requête porte une maturité de 120 mois
- **THEN** la réponse est une erreur 422, sans PDF
