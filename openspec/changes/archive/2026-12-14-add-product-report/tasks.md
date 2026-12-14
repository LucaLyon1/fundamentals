# Tasks

## 1. Installation du rendu

- [x] 1.1 Ajouter `playwright` et `jinja2` (et `pypdf` en dépendance de test) à `pyproject.toml` ; `start.ps1` installe Chromium s'il manque. Vérifier : `python -m playwright install chromium` puis un script qui rend « Bonjour » en PDF
- [x] 1.2 README backend : installation de Chromium et taille. Vérifier en suivant la procédure sur une copie propre du venv

## 2. Contenu du rapport

- [x] 2.1 Assemblage des données du rapport depuis le service de produit : calcul, diagnostic, payoff, Monte Carlo si un nombre de trajectoires est fourni. Vérifier par un test : coupon au pair et durée de vie identiques à `/price` et `/diagnosis`
- [x] 2.2 Graphiques SVG en Python : profil de remboursement (−80 % à +60 %, barrières) et histogramme du Monte Carlo. Vérifier par des tests sur le SVG produit (nombre de points, repères présents)
- [x] 2.3 Gabarit HTML : sections dans l'ordre, sections conditionnelles (risque worst-of, Monte Carlo), en-tête, mise en page provisoire, règles de coupure, en-tête répété de l'échéancier, pied de page « Page n / N ». Vérifier par un test qui rend le HTML d'une Athena équipondérée sans Monte Carlo et ne trouve ni la section Risque worst-of ni la section Monte Carlo

## 3. Endpoint

- [x] 3.1 `POST /api/products/report` : PDF, nom de fichier (`Content-Disposition`), 422 et 503. Vérifier par `test_api_report.py` : PDF lisible par `pypdf`, titre et coupon présents dans le texte, nom `Phoenix_ASML.AS-SAP.DE-MC.PA_2026-12-11.pdf` à date fixée, 503 quand l'exécutable est introuvable
- [x] 3.2 Échéancier mensuel de 8 ans : vérifier que le PDF tient sur plusieurs pages et répète l'en-tête de colonnes (test sur le texte des pages)

## 4. Bouton Rapport

- [x] 4.1 Bouton « Rapport » en bas du sous-onglet Produit (pas de sous-onglet), note selon le Monte Carlo en cours, état de génération, téléchargement, messages d'erreur. Vérifier par des tests de composant avec un client API simulé
- [x] 4.2 `DESIGN.md` (bouton Rapport, mention de la mise en page provisoire du PDF) et `PLAN.md`. Vérifier à la relecture

## 5. Essai réel

- [x] 5.1 Avec `.\start.ps1` : générer le PDF d'un Phoenix worst-of trimestriel et d'une Athena mensuelle de 8 ans après un Monte Carlo à 20 000. Vérifier que les chiffres sont ceux de l'écran, que l'impression en niveaux de gris reste lisible, et noter le temps de génération

## 6. Structure du rapport de référence

- [x] 6.1 Valider avec l'utilisateur les définitions du design (décision 6) : volatilité max, dispersion, stress récent, ratio de danger, score et niveau, lecture du rappel et de la corrélation. Validé le 2026-12-14, dispersion redéfinie (écart-type autour de la moyenne)
- [x] 6.2a Partie « Détails par actif & corrélation », faite en avance à la demande : fiches (fourchettes 52 et 4 semaines en barres, moyennes mobiles 20 et 50, volatilité 30 jours et 1 an, PEG, analystes, potentiel, dividende) et corrélation par paire avec sa lecture selon le panier, en couleurs toujours doublées d'un mot ou d'un chiffre. Vérifié par `test_product_report.py` et une capture du PDF
- [x] 6.2b Partie « Résultats simulés » en cartes à barre (lecture du rappel, ton de la perte aux seuils du profil) et graphique des trajectoires de la simulation de référence colorées par issue. Vérifié par `test_product_report.py` et une capture du PDF
- [x] 6.2c Diagnostic du panier en cartes (profil avec barre de score, facteurs à trois zones, moyennes du panier), échéancier en graphique au-dessus de son tableau, caractéristiques sur deux colonnes pour garder le risque worst-of en page 1 ; barres des résultats simulés seulement pour rappel et échéance, perte en capital et coupons versés. Vérifié par `test_product_report.py` et une capture du PDF
- [x] 6.2d Corrélation en carte de chaleur (triangle inférieur, cases teintées selon la note et le mode du panier) au lieu des cartes par paire. Vérifié par `test_product_report.py` et une capture à six sous-jacents
- [x] 6.2 Backend : mesures du worst-of, score et alertes, PEG moyen. Vérifier par des tests unitaires sur les exemples du spec
- [x] 6.3 Gabarit : page de garde (« Fundamentals », « Structured Products », « Product Analyzer Report », tickers, titre, termes, dates ; demandée le 2026-12-14), quatre parties sur pages séparées, blocs dans l'ordre du spec. Vérifier par les tests du HTML (ordre, sections conditionnelles) et du PDF (garde seule en page 1, avertissement en dernier)
- [x] 6.4 `DESIGN.md` (PDF du rapport), README backend. Vérifier à la relecture et par une capture du PDF

## Workflow follow-up

- Archiver `add-product-diagnosis` avant ce change.
- Recueillir auprès du structureur un ou deux rapports qu'il envoie aujourd'hui (anonymisés) pour le change de direction artistique.
