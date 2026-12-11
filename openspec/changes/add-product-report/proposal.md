# Proposal

## Why

Le structureur envoie à son client un rapport PDF du produit qu'il a composé et diagnostiqué. C'est le livrable qui sort de l'application ; il devra être d'une présentation irréprochable. À l'entretien du 11 décembre 2026, on a convenu de traiter d'abord la génération du PDF et son contenu, puis sa direction artistique dans un change dédié.

## What Changes

- Nouveau sous-onglet **« Rapport »** (`/structuration/rapport`), après Monte Carlo : il liste les sections du rapport du produit en cours et propose « Générer le PDF ».
- Le PDF reprend, dans cet ordre :
  - l'en-tête (titre du produit, date de génération, date des données) ;
  - les caractéristiques du produit ;
  - les sous-jacents ;
  - le diagnostic du panier ;
  - le risque worst-of, s'il y a lieu ;
  - les résultats simulés, durée de vie espérée en tête ;
  - l'échéancier ;
  - le profil de remboursement à l'échéance ;
  - le résumé de la dernière simulation de Monte Carlo, si elle porte sur le produit en cours ;
  - l'avertissement.
- Les chiffres du PDF sont ceux de l'écran : même simulation de référence, même graine.
- Le PDF est généré côté serveur, d'un gabarit HTML rendu par un navigateur sans interface (Chromium, via Playwright). Format A4 portrait, texte sélectionnable, pages numérotées.
- Mise en page **provisoire** : sobre, fond blanc, lisible à l'impression. Elle sera remplacée par le change de direction artistique du rapport.
- Nouvel endpoint `POST /api/products/report`, qui rend le fichier PDF.

## Capabilities

### New Capabilities

- `product-report` : le sous-onglet Rapport, le contenu et l'ordre des sections du PDF, sa cohérence avec l'écran, son format, son nom de fichier et son endpoint.

### Modified Capabilities

Aucune.

## Impact

- **Backend** :
  - nouveau module de rapport : assemblage des données, gabarit HTML, graphiques en SVG, rendu PDF ;
  - `main.py` : endpoint ;
  - tests.
- **Dépendances** :
  - `playwright` et `jinja2` dans `pyproject.toml` ;
  - Chromium installé par `python -m playwright install chromium`, environ 150 Mo, ajouté à `start.ps1` et au README.
- **Frontend** : sous-onglet Rapport, téléchargement du fichier, `api.ts`, tests.
- **Documentation** : `DESIGN.md` (le sous-onglet, pas encore la mise en page du PDF), `PLAN.md`, README backend.

## Hors périmètre

- La direction artistique du PDF : typographie, couleurs, logo, page de garde, mise en page soignée. C'est un change à venir, qui partira d'exemples de rapports que le structureur envoie aujourd'hui.
- Le nom de l'émetteur, le logo de la société, les mentions légales et réglementaires définitives (le texte de l'avertissement actuel est repris en attendant).
- Le choix des sections par l'utilisateur, un commentaire libre, une autre langue que le français.
- L'envoi du PDF par e-mail, son archivage dans l'application.
- L'export Word ou Excel.
