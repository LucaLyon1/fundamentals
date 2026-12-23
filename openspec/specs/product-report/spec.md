# product-report Specification

## Purpose

Produit le rapport PDF d'un produit structuré composé dans l'onglet Structuration, destiné au client du structureur : caractéristiques, sous-jacents, diagnostic et résultats simulés, avec les mêmes chiffres qu'à l'écran.

## Requirements

### Requirement: Bouton Rapport
Le sous-onglet Produit SHALL porter en bas le bouton « Rapport », qui génère le PDF du produit en cours ; l'onglet Structuration n'a pas de sous-onglet Rapport. À côté du bouton, une note dit que le PDF reprend la dernière simulation de Monte Carlo quand elle porte sur le produit en cours. Sans produit calculable, le bouton est inactif et la note donne la raison.

#### Scenario: Sans Monte Carlo
- **WHEN** l'utilisateur ouvre le sous-onglet Produit d'un Phoenix worst-of sans simulation de Monte Carlo
- **THEN** le bouton « Rapport » est actif, et la note ne mentionne pas de Monte Carlo

#### Scenario: Après un Monte Carlo du produit
- **WHEN** l'utilisateur a lancé 20 000 trajectoires sur le produit en cours, puis revient au sous-onglet Produit
- **THEN** la note dit que le PDF reprend le Monte Carlo de 20 000 trajectoires

### Requirement: Génération et téléchargement
Le bouton « Rapport » SHALL demander le rapport au serveur, indiquer « Génération en cours… » et rester inactif jusqu'à la réponse, puis télécharger le fichier. En cas d'échec, le sous-onglet Produit affiche le message du serveur sous le bouton.

#### Scenario: Téléchargement
- **WHEN** l'utilisateur clique sur « Rapport »
- **THEN** le navigateur télécharge un fichier PDF, et le bouton redevient actif

#### Scenario: Navigateur de rendu absent
- **WHEN** le serveur ne trouve pas le navigateur qui rend les PDF
- **THEN** le sous-onglet Produit affiche que la génération du PDF est indisponible et comment l'installer

### Requirement: Sections du rapport
Le PDF SHALL suivre la structure du rapport de référence du structureur, en cinq parties : page de garde ; paramètres et diagnostic ; détails par actif, corrélation et simulation ; backtest historique ; avertissement. Les chiffres propres à l'application (coupon au pair, tableau du risque worst-of, résultats simulés, échéancier, profil de remboursement, distribution du Monte Carlo) complètent la partie où ils se rattachent.

#### Scenario: Ordre d'un Phoenix worst-of
- **WHEN** le rapport d'un Phoenix worst-of de trois valeurs est généré après un Monte Carlo
- **THEN** le PDF donne, dans l'ordre : page de garde ; paramètres, profil de risque, indicateurs clés, risque worst-of ; détails par actif, corrélation, simulation Monte Carlo, résultats simulés, échéancier, profil de remboursement, distribution ; backtest historique ; avertissement

#### Scenario: Panier équipondéré sans Monte Carlo
- **WHEN** le rapport d'une Athena équipondérée est généré sans simulation de Monte Carlo
- **THEN** le PDF ne contient ni le bloc Risque worst-of ni la distribution du Monte Carlo ; le bloc Simulation reprend la simulation de référence

### Requirement: Page de garde
La première page SHALL porter seule, de haut en bas : le nom de l'application « Fundamentals », « Structured Products », le titre « Product Analyzer Report », les tickers séparés par des points, le titre du produit (mécanisme, mode de panier et sous-jacents par leur nom), la ligne des termes, la date de génération, celle des données et « Confidentiel ». Sans logo. La ligne des termes SHALL donner la maturité, puis la fréquence s'il y en a une, puis les niveaux du mécanisme : rappel, coupon et protection ; plancher ; barrière désactivante et rebate ; cap ; barrière du bonus et bonus.

#### Scenario: Garde d'un Phoenix
- **WHEN** le rapport d'un Phoenix worst-of trimestriel de 3 ans, protection 60 %, sur ASML.AS (« ASML Holding N.V. ») et SAP.DE (« SAP SE ») est généré le 11 décembre 2026 sur des clôtures du 10
- **THEN** la garde porte « Fundamentals », « Structured Products », « Product Analyzer Report », « ASML.AS • SAP.DE », « Autocall Phoenix worst-of sur ASML Holding N.V. et SAP SE », « 3 ans | Trimestrielle | Rappel 100 % | Coupon 70 % | Protection 60 % », « 11 décembre 2026 » et « Données au 10 décembre 2026 »

#### Scenario: Garde d'un shark fin
- **WHEN** le rapport d'un shark fin de 3 ans, plancher 100 %, barrière désactivante 130 % et rebate 5 % est généré
- **THEN** la ligne des termes est « 3 ans | Capital protégé à 100 % | Désactivation 130 % | Rebate 5 % »

### Requirement: Paramètres du rapport
La partie Paramètres et diagnostic SHALL commencer par une grille de tous les paramètres du produit, dont la dégressivité et sa fréquence pour un autocall, puis la mesure de référence du mécanisme : le coupon (au pair, ou saisi avec le coupon au pair à côté), la participation au pair, ou le prix juste avec sa décote ou sa prime. Quand un dividende a été saisi ou est inconnu, la grille le dit, sous-jacent par sous-jacent.

#### Scenario: Coupon saisi
- **WHEN** l'utilisateur a saisi un coupon de 8 % par an
- **THEN** la grille donne le coupon de 8 % par an et, à côté, le coupon au pair

#### Scenario: Prix juste d'un discount
- **WHEN** le rapport d'un discount au prix juste de 92,00 % est généré
- **THEN** la grille donne la maturité, le cap, puis le prix juste de 92,00 % et la décote de 8,00 %

#### Scenario: Dividende saisi dans la grille
- **WHEN** le rapport d'un produit sur ^STOXX50E avec un dividende saisi de 5 % est généré
- **THEN** la grille donne « Dividende retenu · ^STOXX50E : 5,00 % (saisi) »

### Requirement: Profil de risque du rapport
Le profil de risque SHALL donner le profil du Diagnostic (« Prudent », « Équilibré » ou « Agressif »), la volatilité 1 an et la corrélation moyennes, puis une alerte par facteur noté élevé et pour un stress récent, avec sa valeur.

#### Scenario: Alertes
- **WHEN** la volatilité moyenne vaut 39,8 %, la corrélation moyenne 0,04, la perte en capital 56,4 % et le stress récent +3,1 points
- **THEN** le profil « Agressif » est suivi de « Volatilité élevée (39,8 %) », « Corrélation faible (0,04) » et « Perte en capital élevée (56,4 %) », sans alerte de stress

#### Scenario: Profil en cartes
- **WHEN** le rapport d'un worst-of est généré
- **THEN** le profil s'affiche en cartes : le verdict avec ses points en barre de score, puis chaque facteur noté avec sa valeur, sa note et une barre à trois zones aux seuils du profil, le point de la valeur dans la couleur de sa note

### Requirement: Indicateurs clés du rapport
Les indicateurs clés SHALL donner les moyennes du panier : volatilité 1 an, corrélation, PEG (sur les valeurs dont il est connu), dividende retenu et potentiel, et le nombre de secteurs. Un indice ne compte pas dans le nombre de secteurs ; l'indicateur dit combien d'indices le panier contient.

#### Scenario: PEG inconnu
- **WHEN** une valeur sur trois n'a pas de PEG
- **THEN** le PEG moyen est celui des deux autres, avec la mention « sur 2 valeurs »

#### Scenario: Panier avec un indice
- **WHEN** le rapport porte sur ^STOXX50E, ASML.AS et SAP.DE (Technology)
- **THEN** l'indicateur des secteurs vaut 1, avec la mention « Technology · 1 indice », et le PEG moyen porte « sur 2 valeurs »

### Requirement: Mesures du risque worst-of
Pour un worst-of de deux valeurs ou plus, le bloc Risque worst-of SHALL donner quatre mesures, définies dans le design (décision 6) : volatilité max (et sa valeur), dispersion, stress récent, ratio de danger. Puis le score de risque sur 100, son niveau sur 5, une phrase par alerte, et le tableau Sous la protection / La moins performante du Diagnostic.

#### Scenario: Mesures d'un Phoenix
- **WHEN** les volatilités 1 an valent 47,0 %, 42,3 % et 30,2 %, la moins performante finit sous la protection dans 69,5 % des trajectoires et une valeur prise seule dans 32,1 %
- **THEN** le bloc donne une volatilité max de 47,0 % (ASML.AS), une dispersion de ± 7,1 points autour de 39,8 % et un ratio de danger de 2,2

#### Scenario: Score d'un produit agressif
- **WHEN** les trois facteurs du profil sont notés élevés
- **THEN** le score vaut 100/100, niveau 5/5 « Très élevé »

### Requirement: Détails par actif
Chaque sous-jacent SHALL avoir sa fiche : nom, ticker, dernier cours, secteur, place, devise ; fourchettes 52 semaines et 4 semaines (plus bas, cours, plus haut) ; moyennes mobiles 20 et 50 séances, marquées quand le cours est dessous ; volatilité 30 jours et 1 an, PEG, note des analystes (1 achat fort à 5 vente), potentiel, dividende retenu avec sa source. La fiche d'un indice dit « Indice » à la place du secteur, et n'affiche ni PEG, ni note des analystes, ni potentiel.

#### Scenario: Cours sous ses moyennes
- **WHEN** le cours d'une valeur est sous ses moyennes mobiles 20 et 50 séances
- **THEN** sa fiche marque les deux moyennes comme dépassées à la baisse, en mots et pas seulement en couleur

#### Scenario: Position dans la fourchette
- **WHEN** le dernier cours est dans le tiers haut de sa fourchette 52 semaines
- **THEN** la barre de la fourchette place le point du cours dans ce tiers, avec le plus bas, le cours et le plus haut écrits en chiffres

#### Scenario: Fiche d'un indice
- **WHEN** le rapport d'un Phoenix sur ^STOXX50E avec un dividende saisi de 5 % est généré
- **THEN** la fiche de ^STOXX50E donne ses fourchettes, ses moyennes mobiles et ses volatilités, « Indice » à la place du secteur, un dividende de 5 % « saisi », et aucune ligne PEG, note des analystes ou potentiel

### Requirement: Corrélation du rapport
La partie Corrélation SHALL donner la corrélation de chaque paire de sous-jacents en carte de chaleur (triangle inférieur, une case teintée par paire, lisible quel que soit le nombre de sous-jacents), notée « faible » (sous 0,3), « modérée » ou « forte » (0,6 et plus), puis la moyenne et sa lecture pour le produit. Pour un worst-of, une corrélation faible se lit comme un risque, jamais comme une diversification.

#### Scenario: Worst-of peu corrélé
- **WHEN** la corrélation moyenne d'un worst-of vaut 0,04
- **THEN** la lecture dit « Corrélation faible : chaque valeur peut décrocher seule, le worst-of en est plus risqué »

#### Scenario: Panier équipondéré peu corrélé
- **WHEN** la corrélation moyenne d'un panier équipondéré vaut 0,04
- **THEN** la lecture dit « Corrélation faible : bonne diversification du panier »

#### Scenario: Carte de chaleur
- **WHEN** le panier compte six sous-jacents
- **THEN** la corrélation tient en une grille de quinze cases sous la diagonale, chaque case portant son chiffre et teintée selon sa note, en rouge pour une corrélation faible d'un worst-of

### Requirement: Simulation du rapport
Le bloc Simulation SHALL donner la durée de vie espérée, la lecture du rappel et le risque de franchir la protection, sur la dernière simulation de Monte Carlo du produit en cours, sinon sur la simulation de référence. La lecture du rappel est « probable » à 70 % de rappel anticipé ou plus, « incertain » de 40 à 70 %, « peu probable » dessous. Suivent les résultats simulés, l'échéancier, le profil de remboursement et, après un Monte Carlo, la distribution du total remboursé. Ce qui est sans objet pour le mécanisme SHALL être omis, comme dans le Diagnostic : la lecture du rappel sans barrière de rappel, le risque de franchissement sans barrière, le graphique de l'échéancier et les trajectoires pour un mécanisme observé à l'échéance seulement.

#### Scenario: Rappel peu probable
- **WHEN** la probabilité de rappel anticipé vaut 30,2 % et celle de franchir la protection 56,4 %
- **THEN** le bloc donne « Rappel peu probable » et un risque de franchissement de 56,4 %

#### Scenario: Durée de vie
- **WHEN** le Diagnostic affiche une durée de vie espérée de 1,4 an, sans Monte Carlo lancé
- **THEN** le bloc Simulation donne une durée de vie espérée de 1,4 an (17 mois), sur 5 000 trajectoires

#### Scenario: Profil de remboursement
- **WHEN** le rapport d'un Phoenix, protection 60 % et barrière de coupon 70 %, est généré
- **THEN** le profil trace le remboursement à l'échéance, dernier coupon compris, de −80 % à +60 % de performance finale, avec les barrières à 60 % et 70 %

#### Scenario: Échéancier en graphique
- **WHEN** le rapport d'un Phoenix trimestriel de 3 ans est généré
- **THEN** l'échéancier montre le graphique du Diagnostic, rappel et coupon côte à côte à chacune des 12 observations, la barre de l'échéance évidée, puis son tableau

#### Scenario: Cartes et trajectoires des résultats simulés
- **WHEN** le rapport d'un Phoenix worst-of est généré
- **THEN** la page Résultats simulés donne le constat du Diagnostic, huit cartes à barre (durée de vie, coupon, rappel et échéance, perte en capital, protection franchie, perte moyenne, part des coupons, P10 · P50 · P90), puis les 100 premières trajectoires de la simulation de référence face aux barrières, colorées par issue (rappelée, à l'échéance au-dessus ou sous la protection), avec le nombre de chaque issue en légende

#### Scenario: Simulation d'un capital protégé
- **WHEN** le rapport d'une note à capital protégé est généré
- **THEN** le bloc Simulation ne donne ni lecture du rappel ni risque de franchissement ; les résultats simulés donnent la participation au lieu du coupon, sans cartes de rappel, de protection ni de coupons, et sans trajectoires

#### Scenario: Profil de remboursement d'un bonus
- **WHEN** le rapport d'un bonus, barrière 70 %, bonus 115 % et cap 130 %, est généré
- **THEN** le profil trace le remboursement barrière jamais touchée et barrière touchée, avec les repères de la barrière, du bonus et du cap

### Requirement: Avertissement du rapport
La dernière partie SHALL être l'avertissement, en paragraphes : nature informative du document, risques des produits structurés (perte en capital, liquidité, crédit de l'émetteur), limites de la simulation (paramètres historiques, hors marge, volatilité implicite, financement et quanto), sources des données, confidentialité, recommandation de consulter un conseiller. Le paragraphe sur la perte en capital SHALL suivre le mécanisme : sous la protection pour un autocall ou une reverse convertible, sous le prix d'achat pour un discount ou un bonus, sous le nominal quand le plancher d'une note ou d'un shark fin est inférieur à 100 %.

#### Scenario: Avertissement complet
- **WHEN** un rapport est généré
- **THEN** sa dernière partie est l'avertissement, et il mentionne le risque de perte en capital et le risque de crédit de l'émetteur

#### Scenario: Capital protégé à 100 %
- **WHEN** le rapport d'une note à plancher 100 % est généré
- **THEN** le paragraphe sur la perte en capital dit que le nominal est remboursé à l'échéance, hors défaut de l'émetteur, et qu'une revente avant l'échéance peut se faire avec une perte

### Requirement: Cohérence du rapport avec l'écran
Le rapport SHALL être calculé sur la simulation de référence (5 000 trajectoires, graine 42) et, pour la section Monte Carlo, sur le même nombre de trajectoires que la dernière simulation du produit en cours. Ses chiffres sont identiques à ceux affichés.

#### Scenario: Même coupon
- **WHEN** le sous-onglet Produit affiche un coupon au pair de 9,12 % par an
- **THEN** le PDF donne un coupon au pair de 9,12 % par an

### Requirement: Format du PDF
Le PDF SHALL être au format A4 portrait, avec un texte sélectionnable, et chaque page SHALL porter en pied de page le titre du produit, la date de génération et « Page n / N ». La page de garde est seule sur sa page, et chaque partie commence sur une nouvelle page. Les tableaux, fiches et graphiques ne sont pas coupés entre deux pages, sauf un échéancier de plus de 24 lignes, dont l'en-tête est répété.

#### Scenario: Échéancier long
- **WHEN** l'échéancier d'un Phoenix mensuel de 8 ans (96 lignes) ne tient pas sur une page
- **THEN** il continue sur la page suivante, en répétant son en-tête de colonnes

### Requirement: Mise en page provisoire
Tant que la direction artistique du rapport n'est pas définie, le PDF SHALL utiliser une mise en page sobre : fond blanc, texte noir ou gris foncé, une seule police sans empattement, tableaux à filets fins, sans logo. Les couleurs de connotation (vert, ambre, rouge) ne servent que dans les graphiques, le diagnostic du panier et les parties Détails par actif & corrélation et Résultats simulés, toujours avec le chiffre ou le mot qu'elles qualifient.

#### Scenario: Impression en noir et blanc
- **WHEN** le PDF est imprimé en niveaux de gris
- **THEN** tous les textes et tableaux restent lisibles

### Requirement: Nom du fichier
Le fichier SHALL s'appeler `<Mécanisme>_<tickers séparés par des tirets>_<date de génération AAAA-MM-JJ>.pdf`, sans espace ni accent. Le mot du mécanisme est `Phoenix`, `Athena`, `ReverseConvertible`, `CapitalProtege`, `SharkFin`, `Discount` ou `Bonus`.

#### Scenario: Nom d'un Phoenix
- **WHEN** le rapport d'un Phoenix sur ASML.AS, SAP.DE et MC.PA est généré le 11 décembre 2026
- **THEN** le fichier s'appelle `Phoenix_ASML.AS-SAP.DE-MC.PA_2026-12-11.pdf`

#### Scenario: Nom d'un shark fin
- **WHEN** le rapport d'un shark fin sur TTE.PA est généré le 17 décembre 2026
- **THEN** le fichier s'appelle `SharkFin_TTE.PA_2026-12-17.pdf`

### Requirement: Endpoint du rapport
`POST /api/products/report` SHALL recevoir le corps de `POST /api/products/price` et, en option, le nombre de trajectoires de la dernière simulation de Monte Carlo et l'horizon du backtest (5, 10 ou 20 ans, ou max ; 10 ans par défaut), et rendre le PDF (`application/pdf`) avec son nom de fichier. Erreurs : 422 pour un produit invalide, 503 si le rendu est indisponible.

#### Scenario: Produit invalide
- **WHEN** la requête porte une maturité de 120 mois
- **THEN** la réponse est une erreur 422, sans PDF

#### Scenario: Horizon refusé
- **WHEN** la requête porte un horizon de backtest de 7 ans
- **THEN** la réponse est une erreur 422 sur le champ horizon

### Requirement: Backtest du rapport
Le rapport SHALL contenir, avant l'avertissement, la partie « Backtest historique » : le backtest roulé sur l'horizon choisi dans le sous-onglet Backtest (10 ans par défaut), avec les chiffres de l'écran, la courbe de valeur avec ses crises et ses fins de roll, la table des crises traversées et les avertissements du backtest, sans le commentaire IA. Un backtest refusé SHALL laisser la partie avec sa raison.

#### Scenario: Backtest sur 20 ans
- **WHEN** le structureur a choisi 20 ans dans le sous-onglet Backtest et génère le rapport
- **THEN** la partie Backtest historique porte sur 20 ans, avec les mêmes chiffres que l'écran

#### Scenario: Historique trop court
- **WHEN** aucun roll n'arrive à son terme sur l'historique commun
- **THEN** la partie dit « Backtest impossible » avec la raison, et le reste du rapport est inchangé
