# Tasks

## 1. Installation du rendu

- [ ] 1.1 Ajouter `playwright` et `jinja2` (et `pypdf` en dépendance de test) à `pyproject.toml` ; `start.ps1` installe Chromium s'il manque. Vérifier : `python -m playwright install chromium` puis un script qui rend « Bonjour » en PDF
- [ ] 1.2 README backend : installation de Chromium et taille. Vérifier en suivant la procédure sur une copie propre du venv

## 2. Contenu du rapport

- [ ] 2.1 Assemblage des données du rapport depuis le service de produit : calcul, diagnostic, payoff, Monte Carlo si un nombre de trajectoires est fourni. Vérifier par un test : coupon au pair et durée de vie identiques à `/price` et `/diagnosis`
- [ ] 2.2 Graphiques SVG en Python : profil de remboursement (−80 % à +60 %, barrières) et histogramme du Monte Carlo. Vérifier par des tests sur le SVG produit (nombre de points, repères présents)
- [ ] 2.3 Gabarit HTML : sections dans l'ordre, sections conditionnelles (risque worst-of, Monte Carlo), en-tête, mise en page provisoire, règles de coupure, en-tête répété de l'échéancier, pied de page « Page n / N ». Vérifier par un test qui rend le HTML d'une Athena équipondérée sans Monte Carlo et ne trouve ni la section Risque worst-of ni la section Monte Carlo

## 3. Endpoint

- [ ] 3.1 `POST /api/products/report` : PDF, nom de fichier (`Content-Disposition`), 422 et 503. Vérifier par `test_api_report.py` : PDF lisible par `pypdf`, titre et coupon présents dans le texte, nom `Phoenix_ASML.AS-SAP.DE-MC.PA_2026-12-11.pdf` à date fixée, 503 quand l'exécutable est introuvable
- [ ] 3.2 Échéancier mensuel de 8 ans : vérifier que le PDF tient sur plusieurs pages et répète l'en-tête de colonnes (test sur le texte des pages)

## 4. Sous-onglet Rapport

- [ ] 4.1 Route `/structuration/rapport`, liste des sections selon le produit et le Monte Carlo en cours, bouton, état de génération, téléchargement, messages d'erreur. Vérifier par des tests de composant avec un client API simulé
- [ ] 4.2 `DESIGN.md` (sous-onglet Rapport, mention de la mise en page provisoire du PDF) et `PLAN.md`. Vérifier à la relecture

## 5. Essai réel

- [ ] 5.1 Avec `.\start.ps1` : générer le PDF d'un Phoenix worst-of trimestriel et d'une Athena mensuelle de 8 ans après un Monte Carlo à 20 000. Vérifier que les chiffres sont ceux de l'écran, que l'impression en niveaux de gris reste lisible, et noter le temps de génération

## Workflow follow-up

- Archiver `add-product-diagnosis` avant ce change.
- Recueillir auprès du structureur un ou deux rapports qu'il envoie aujourd'hui (anonymisés) pour le change de direction artistique.
