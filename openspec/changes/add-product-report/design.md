# Design

> **Consigne : les specs ont toujours la priorité.** En cas d'écart entre ce document (ou `DESIGN.md`) et les specs (`specs/`), ce sont les specs qui font foi.

## Context

- Les chiffres du rapport existent déjà côté serveur : calcul du produit (`add-product-builder`), diagnostic et Monte Carlo par blocs (`add-product-diagnosis`), payoff (`structurer.payoff`).
- Aucune brique de génération de document n'existe dans le projet. Le PDF doit à terme être très soigné : le moyen de rendu doit laisser toute liberté à la future direction artistique.

## Goals / Non-Goals

**Goals :**
- Un PDF juste et complet maintenant, une mise en page qu'on peut refaire plus tard sans toucher au calcul.
- Les mêmes chiffres qu'à l'écran, par construction.

**Non-Goals :**
- La direction artistique.
- La mise en cache des PDF.

## Decisions

### 1. HTML et CSS rendus par Chromium (Playwright)
Le rapport est une page HTML (gabarit Jinja2) imprimée en PDF par Chromium sans interface (`page.pdf(format="A4", print_background=True, display_header_footer=True)`).
- CSS d'impression (`@page`, `break-inside: avoid`, `thead { display: table-header-group }`) : les règles de coupure de page de la spec tiennent en quelques lignes.
- La future direction artistique travaillera en HTML et CSS, le métier de l'équipe, avec les polices du projet (Archivo) embarquées.
- Le texte reste sélectionnable, les graphiques SVG restent vectoriels.

Alternatives écartées :
- **WeasyPrint** : rendu HTML correct, mais ses dépendances GTK/Pango s'installent mal sous Windows, le poste de développement et d'usage.
- **ReportLab** : placement des éléments au point près en Python. Toute future mise en page soignée deviendrait du code de positionnement.
- **Impression par le navigateur de l'utilisateur** (`window.print`) : marges, en-têtes et pieds dépendent du navigateur et de ses réglages. Le résultat n'est pas maîtrisé, ce qui est inacceptable pour un document client.

### 2. Données assemblées côté serveur, pas depuis l'écran
- L'endpoint reçoit le produit (et le nombre de trajectoires du dernier Monte Carlo), pas les chiffres affichés.
- Il repasse par le service de produit, donc par le cache mémoire du calcul et du diagnostic.
- Les chiffres sont identiques à l'écran par construction (même graine, mêmes blocs), et un client ne peut pas injecter de chiffres dans un document envoyé à un tiers.

### 3. Graphiques en SVG produits en Python
- Le profil de remboursement et l'histogramme du Monte Carlo sont générés en SVG par un petit module Python (axes, courbes, repères), sans matplotlib.
- Les graphiques de l'écran sont en React. Les partager imposerait un rendu côté serveur de React : trop lourd pour deux graphiques.
- Le style des SVG est porté par des classes CSS, que la direction artistique pourra reprendre.

### 4. Un Chromium lancé par rapport
- Chaque requête lance Chromium, rend la page et le ferme : 1 à 2 s.
- Playwright est utilisé en API synchrone dans le pool de threads de FastAPI.
- Un navigateur absent (exécutable Playwright introuvable) donne 503 avec la commande d'installation.

Alternative écartée : un navigateur gardé ouvert, plus rapide mais avec un cycle de vie à gérer pour un usage de quelques rapports par jour.

### 5. Installation
- `playwright` et `jinja2` dans `pyproject.toml`.
- `start.ps1` vérifie la présence de Chromium et lance `python -m playwright install chromium` s'il manque.
- README backend : la commande et la taille du téléchargement.

## Risks / Trade-offs

- [Téléchargement de Chromium bloqué par un proxy d'entreprise] → message 503 explicite. Repli possible sur un Chrome ou un Edge installé (`channel="msedge"`), à activer si le cas se présente.
- [Rendu différent entre versions de Chromium] → version de Playwright figée dans `pyproject.toml`. Un test vérifie le nombre de pages et la présence des textes clés avec `pypdf` (dépendance de test).
- [PDF envoyé avec une mise en page provisoire] → la mise en page sobre est lisible et neutre. Le change de direction artistique est le suivant de la feuille de route.

## Open Questions

- Mentions légales et identité de l'émetteur à faire figurer : à recueillir auprès du structureur pour le change de direction artistique.
