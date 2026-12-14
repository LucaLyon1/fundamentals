# Direction artistique — application d’analyse fondamentale

Nov 27, 2026 · @Luca

## Principe

L’interface est un thème sombre « Graphite » où la couleur ne sert qu’à signifier. Les surfaces et le texte restent en gris neutres légèrement bleutés ; toute couleur vive porte une information sur les données.

Trois familles de couleur coexistent :

- **Marché** — vert / rouge pour ce que le cours a fait.
- **Analystes** — vert / orange / rouge, en pastille, pour ce que pense le consensus.
- **Connotation** — une échelle du vert au rouge pour ce qu'un indicateur dit de la valeur : un PEG bas est vert, un PER de 40 est rouge.

Les trois familles partagent le vert et le rouge, avec le même sens : vert = favorable. Le consensus s’en distingue par sa forme : il est toujours en capitales, dans une pastille, et suivi de son score. On ne confond donc pas « le titre a baissé » avec « les analystes disent de vendre ». Le violet `#8E90FF` ne sert plus qu’au repère de l’objectif moyen.

## Typographie

Une seule famille, **Archivo** (Omnibus-Type, libre sur Google Fonts, licence OFL), pour toute l’interface. Son axe de chasse (62–125 %) resserre les colonnes denses sans changer de police, et elle sort des choix habituels comme Inter ou Space Grotesk.

Règles pour les chiffres :

- Chiffres **tabulaires** (`tnum`) partout où un nombre se compare à celui du dessus ; les proportionnels ne s’alignent pas en colonne.
- Vrai signe moins « − » (U+2212), de la même chasse que le « + ».
- Espace fine insécable comme séparateur de milliers (format fr-FR : 7 842,15).
- Glyphes à bien distinguer : 0 / O, 1 / l / I, 5 / S, 8 / B.

| Rôle | Taille (px) | Graisse | Chasse | Exemple |
| --- | --- | --- | --- | --- |
| Chiffre clé | 28 | 600 | 100 % | 7 842,15 |
| Titre d’écran | 24 | 650 | 100 % | Constituants de l’indice |
| Titre de section | 16 | 650 | 100 %, casse normale | Données approfondies |
| Texte courant, paire libellé / valeur | 14 | 400 / 550 | 100 %, tnum | 142,30 · +1,84 % |
| Cellule de tableau | 13 | 400 / 550 | 100 %, tnum | 142,30 · Services aux collectivités |
| Libellé de groupe | 12 | 600 | capitales, interlettrage +6 % | Croissance |
| En-tête et surtitre de tableau | 11 | 600 | capitales, interlettrage +6 % | VE/EBITDA · MARCHÉ |
| Micro (note, source) | 12 | 400 | interlettrage +4 % | Source |
| Micro de tableau (ticker, devise, date) | 11 | 400 | interlettrage +4 % | HLD |

Les tableaux sont un cran sous le texte courant : à taille réduite, les lignes et les colonnes respirent davantage.

**Dates.** Partout « JJ mmm AA » : le jour sur deux chiffres, le mois en trois lettres minuscules sans accent ni point (jan, fev, mar, avr, mai, jun, jul, aou, sep, oct, nov, dec), l’année sur deux chiffres : « 11 dec 27 », « 03 fev 27 ». Avec l’heure : « 27 nov 26 12:00 ». Les dates d’une colonne ont ainsi toutes la même largeur. Seuls les en-têtes de jour du calendrier gardent la forme longue (« Jeudi · 3 décembre 2026 »).

Interligne du texte courant : 1,45. Police de secours : `system-ui, sans-serif`.

**Hiérarchie.** Trois niveaux, jamais confondus :
- le titre de section, en Texte 1 et en casse normale, nomme un panneau ;
- le libellé de groupe, en capitales de 12 px et en Texte 2, regroupe des paires ou des colonnes ;
- le libellé de paire, en Texte 2, précède sa valeur.

Les capitales sont réservées aux en-têtes de colonnes et aux libellés de groupe.

**Espacements.** 24 px entre les blocs d’un écran et autour du contenu, 16 px à l’intérieur d’un bloc. Les résumés de texte long sont limités à 100 caractères par ligne.

## Couleurs

Tous les textes dépassent 4,5:1 de contraste sur le panneau `#12161A` ; les ratios ci-dessous y sont mesurés.

### Surfaces et texte

| Jeton | Hex | Usage | Contraste |
| --- | --- | --- | --- |
| Fond | `#0B0E11` | Arrière-plan de l’application | — |
| Panneau | `#12161A` | Fond des tableaux et des tuiles | — |
| Survol | `#191E23` | Ligne survolée | — |
| Filet | `#232A31` | Séparateur de lignes | — |
| Filet fort | `#2F373F` | Bordures, soulignement des familles de colonnes | — |
| Texte 1 | `#E8EBEE` | Valeurs, colonne triée | 15,2:1 |
| Texte 2 | `#A3ACB5` | Libellés, en-têtes, variation stable | 7,9:1 |
| Texte 3 | `#7F8993` | Tickers, notes, valeur absente | 5,1:1 |

### Marché · variations de cours

Chaque variation est doublée d’un signe et d’une flèche ▲▼ : la couleur ne porte jamais seule le sens.

| État | Hex | Règle | Contraste |
| --- | --- | --- | --- |
| Hausse | `#4CCB8A` | Variation > +0,1 % | 8,8:1 |
| Baisse | `#F26B5E` | Variation < −0,1 % | 6,1:1 |
| Stable | `#A3ACB5` (Texte 2) | \|variation\| < 0,1 %, sans flèche | 7,9:1 |
| Mouvement fort | couleur de la variation à 14 % d’opacité en fond | \|variation\| ≥ 3 % | — |
| Hausse (daltonisme) | `#5AA2FF` | Réglage utilisateur | 7,0:1 |
| Baisse (daltonisme) | `#F5A04A` | Réglage utilisateur | 8,7:1 |

### Analystes · consensus

Échelle divergente à cinq crans, calculée sur le score moyen Yahoo, de 1 (Strong Buy) à 5 (Strong Sell). Elle est toujours affichée avec son libellé, en anglais comme sur les marchés.

Le libellé est posé dans une **pastille** de la couleur de son cran :
- texte en capitales (STRONG BUY), graisse 650, interlettrage +1 %, à 86 % de la taille du texte qui l’entoure ;
- texte dans la couleur du cran ;
- fond de cette couleur à 16 % d’opacité, sans filet ;
- coins arrondis à 0,42 em (5 px dans le tableau) ;
- marge verticale de 0,38 em, pour un rectangle plus haut que le texte.

Dans une cellule, toutes les pastilles ont la largeur de « STRONG SELL », texte centré, pour que les scores qui suivent s’alignent d’une ligne à l’autre.

Les couleurs sont franches, pour que les crans se distinguent d’un coup d’œil.

| Niveau | Hex | Score Yahoo | Contraste |
| --- | --- | --- | --- |
| Strong Buy | `#2FD27F` vert franc | < 1,5 | 9,2:1 |
| Buy | `#95EAB5` vert clair | 1,5 à < 2,5 | 12,7:1 |
| Hold | `#F5A04A` orange | 2,5 à < 3,5 | 8,7:1 |
| Sell | `#FF6B5B` rouge | 3,5 à < 4,5 | 6,5:1 |
| Strong Sell | `#FF4D4F` rouge vif | ≥ 4,5 | 5,6:1 |

La barre de répartition (72 px × 10 px dans le tableau, extrémités arrondies) empile trois segments, proportionnellement au nombre d’analystes :
- Buy `#2FD27F`, qui regroupe les votes strong buy et buy ;
- Hold `#F5A04A` ;
- Sell `#FF6B5B`, qui regroupe les votes sell et strong sell.

Le potentiel ne suit pas cette échelle, mais l'échelle de connotation ci-dessous.

### Connotation · valeurs bonnes ou mauvaises

Échelle à cinq crans, appliquée au nombre (jamais en fond de cellule) dans les colonnes PER, EPS, PEG, EV/EBITDA, P/CF et Potentiel, ainsi qu'aux tuiles correspondantes de la synthèse. Les volatilités et le DIV% ne sont pas colorés : leur niveau ne dit pas à lui seul si la valeur est bonne ou mauvaise (un rendement élevé peut venir d’un cours en chute). Exception : dans le Diagnostic de Structuration, la volatilité est un facteur de risque du produit, et prend la couleur de sa note (spec `product-diagnosis`). Le cran le plus marqué reprend les couleurs Hausse et Baisse ; les crans intermédiaires en sont des versions éclaircies.

| Cran | Jeton | Hex | Contraste |
| --- | --- | --- | --- |
| Très favorable | `--tone-very-good` | `#4CCB8A` | 8,8:1 |
| Favorable | `--tone-good` | `#A6E4C3` | 12,6:1 |
| Neutre | `--tone-neutral` | `#E8EBEE` (Texte 1) | 15,2:1 |
| Défavorable | `--tone-bad` | `#F6A89F` | 9,5:1 |
| Très défavorable | `--tone-very-bad` | `#F26B5E` | 6,1:1 |

Les seuils sont fixés par la spec `screener-table` (exigences « Seuils… ») et rappelés dans l'infobulle de chaque colonne. Par exemple, un PEG sous 1 est très favorable, un PER de 40 ou plus est très défavorable, et un potentiel entre −5 % et +5 % est neutre. Le nombre reste toujours lisible : la couleur ne porte jamais seule le sens.

## Tableaux

Les tableaux sont denses, alignés et sans ornement : dix règles les définissent.

1. **Alignement.** Texte à gauche, chiffres à droite, chaque en-tête aligné comme sa colonne.
2. **Unités dans l’en-tête.** « Cours € », « EPS $ » : la cellule ne porte que le nombre (et le %). L’unité est la devise de l’indice affiché : USD, EUR, GBp ou JPY. **Exception : la capitalisation** porte son unité et sa devise dans chaque cellule (« 5,17 T$ », « 843 Md$ », « 8,4 Md£ », « 950 M¥ »), sous l’en-tête « Cap. ». L’unité (M, Md, T) est collée au symbole de la devise de la valeur, en Texte 2, après une espace insécable. Les grands nombres restent ainsi courts, et une valeur cotée dans une autre devise que celle de l’indice n’a pas besoin de code à part.
3. **Pas de zébrage.** Un filet de 1 px `#232A31` entre les lignes ; le survol éclaire la ligne entière.
4. **Rythme.** Lignes de 56 px (compacte) ou 64 px (confort), 24 px entre deux colonnes, gouttière de 16 px aux bords.
5. **Familles de colonnes.** Marché, Valorisation, Analystes, Volatilité, Dividende, Agenda : un surtitre souligné les regroupe. L’ordre suit la lecture naturelle d’une valeur : son prix, ce qu’il vaut, ce qu’en pensent les analystes, puis son risque.
6. **Précision fixe par colonne.** Cours, objectif et EPS à 2 décimales ; ratios (PER, PEG) à 1 ; pourcentages (rendement, potentiel, volatilités) à 1. La capitalisation fait exception : 3 chiffres significatifs au plus, sans zéro final (« 5,17 T$ », « 40 T¥ »). Le tri porte sur la valeur exacte.
7. **Couleur qui signifie.** Trois usages seulement : la variation du jour (Marché), le consensus (Analystes) et les valeurs connotées (échelle de connotation). Une valeur sans connotation, comme la capitalisation, un cours ou une date, reste en blanc.
8. **Tri sans accent.** La colonne triée passe en Texte 1 avec une flèche, rien de plus.
9. **Absence explicite.** Tiret « — » en Texte 3, jamais « 0 » ni « N/A ». Exception : une société qui ne verse pas de dividende affiche un rendement de « 0,0 % ». C’est une vraie valeur, pas une absence.
10. **Repère figé.** La colonne Société reste visible au défilement horizontal, ticker en micro sous le nom.

| État | Rendu |
| --- | --- |
| Survol | Fond de ligne `#191E23`, y compris la cellule figée |
| Colonne triée | En-tête en Texte 1 + flèche ↑ ou ↓ |
| Mouvement ≥ 3 % | Pastille teintée à 14 % derrière la variation |
| Valeur absente | « — » en Texte 3 |
| Focus clavier | Contour 2 px `#E8EBEE`, décalé de 2 px |

## Écran de référence

L’écran d’un indice (1 440 px de large, fluide) s’empile en six zones, de haut en bas. Les quatre premières sont communes à tous ses onglets :

1. **Barre supérieure** (64 px) — nom de l’app, sélecteur de marché puis d’indice, date de la dernière clôture et heure du dernier rafraîchissement.
2. **Synthèse** — cinq tuiles sur toutes les valeurs de l’indice : PER, rendement du dividende, Au moins Buy, Vol. 30 j, potentiel. « Au moins Buy » compte les valeurs dont le consensus est Buy ou Strong Buy ; les autres tuiles sont des moyennes. Chaque tuile montre un libellé en style en-tête, son chiffre clé (28 px), coloré selon l’échelle de connotation (sauf DIV%, Au moins Buy et Vol. 30 j, non colorés), et « sur N valeurs » en micro. Elle porte une infobulle sur la méthode de calcul.
3. **Onglets** — « Dashboard », « Screener », « Secteurs », « Calendrier corporate », « Macro » et « News », sous la synthèse. Chaque onglet a son URL (`/`, `/screener`, `/secteurs`, `/calendrier`, `/macro`, `/news`). Les filtres, le marché et l’indice sont conservés d’un onglet à l’autre, de même que le tri et les lignes chargées du Dashboard. Le Screener couvre tous les marchés, Macro le contexte macroéconomique et News l’actualité financière globale : aucun des trois n’a de synthèse ou de barre de filtres (voir plus bas).
4. **Recherche et filtres** — une rangée, 16 px au-dessus du contenu de l’onglet : le champ de recherche (280 px, nom ou ticker), les menus déroulants Secteur, Consensus et Potentiel, puis, poussés à droite, le décompte « N valeurs sur total » en micro et le lien « Effacer les filtres » quand un filtre est actif. Les filtres s’appliquent à l’onglet affiché. Ils sont conservés au changement d’indice et au retour depuis la page d’une valeur. La synthèse ne les suit pas : elle porte toujours sur tout l’indice.
5. **Contenu de l’onglet** — le tableau des valeurs (Dashboard), celui des secteurs ou le calendrier corporate (voir plus bas). Le tableau des valeurs a dix-sept colonnes en sept familles, triables par clic sur l’en-tête. Chaque en-tête porte une infobulle : pourquoi l’indicateur compte, et comment on le calcule. Le tableau affiche 20 lignes, puis 20 de plus à chaque clic sur « Afficher 20 de plus ». Ce bouton est centré dans un pied rattaché au tableau, dans le même cadre, avec le décompte « N sur total » en micro dessous. Ce total est celui des valeurs retenues par les filtres. Si aucune valeur ne passe les filtres, une ligne unique, en Texte 2, l’annonce et propose « Effacer les filtres » ; les en-têtes restent visibles.
6. **Pied de tableau** — définitions des ratios et source des données.

| Famille | Colonnes |
| --- | --- |
| Identité | Société (+ ticker), Secteur |
| Marché | Clôture veille, Var. j, Cap. |
| Valorisation | PER, EPS, PEG, EV/EBITDA, P/CF (1 décimale suivie de « x », ex. « 12,0x » ; P/CF : capitalisation / flux de trésorerie opérationnel, en euros si cotation et comptes diffèrent de devise) |
| Analystes | Consensus (barre + libellé + score de 1 à 5, à 1 décimale + variation du score sur un mois en %, plus petite, en Texte 2 ; en `--tone-good` quand le score baisse, c’est-à-dire quand l’avis s’améliore, en `--tone-bad` quand il monte), Objectif, Potentiel (% seul, en gras) |
| Volatilité | 10 j, 30 j, 50 j |
| Dividende | DIV% (rendement du dividende), EX-DIV (date de détachement) |
| Agenda | Résultats |

**Onglets.** Ce sont des liens de navigation, et non des boutons : l’onglet courant est annoncé comme page courante.
- **Libellé** : 16 px, graisse 600, en Texte 2, 28 px entre deux onglets. Au survol, il passe en Texte 1.
- **Onglet courant** : en Texte 1, souligné d’un trait de 2 px en Texte 1 posé sur le filet.
- **Navigation** : un filet de 1 px Filet fort sur toute la largeur, et 24 px d’écart avant le bloc suivant.
- Aucune couleur vive : la navigation n’est pas une donnée.

**Tableau des secteurs.** Une ligne par secteur de l’indice, avec les règles des tableaux ci-dessus, dans un cadre fermé, sans pied de pagination. Il tient en largeur à 1 440 px.
- **Colonnes** : Secteur, Valeurs, Poids, Var. j, PER, DIV%, Consensus, Vol. 30 j, Potentiel.
- **Calculs** : les moyennes sont celles de la synthèse, calculées sur les valeurs du secteur retenues par les filtres. Le poids rapporte leur capitalisation à celle de tout l’indice, filtres ignorés.
- **Rendu** :
  - formats, couleurs, pastille et score du consensus comme dans le Dashboard ;
  - la barre de répartition est absente, car un secteur n’a pas de votes propres ;
  - le poids n’est pas coloré.
- **Tri** : par défaut, le poids décroissant. Il se fait sur place, les valeurs absentes en fin de tableau.
- **Nom du secteur** : un lien en graisse 550, qui ouvre le Dashboard filtré sur ce seul secteur.
- **Infobulles** : chaque en-tête rappelle la méthode de calcul.

**Calendrier corporate.** Les événements à venir de l’indice, publications de résultats et détachements de dividende, groupés par jour, dans un seul tableau : les colonnes s’alignent d’un jour à l’autre.
- **Barre d’horizon** : trois boutons, « 7 j », « 30 j » et « 90 j », au rendu des boutons de menu de filtre ; 30 jours par défaut. Le décompte « N événements » en micro est à droite. L’horizon est conservé d’un onglet et d’un indice à l’autre.
- **En-tête de jour** : « Aujourd’hui », « Demain » ou le jour de la semaine, puis la date (« Jeudi · 3 décembre 2026 », « 1er » pour le premier du mois), en titre de section (16 px, graisse 650, Texte 1). L’écart « dans N jours » suit en micro, en Texte 3, à partir de deux jours.
  - L’en-tête est posé sur un filet Filet fort, avec 24 px d’air au-dessus de chaque jour sauf le premier.
  - Il reste visible au défilement horizontal, comme la colonne Société.
- **Colonnes** : Société (figée), Secteur, Événement, Cap., Consensus, Potentiel, DIV%. Les rendus sont ceux du Dashboard, et le consensus s’affiche en pastille et score, sans barre.
- **Cellule Événement** : une étiquette neutre, « RÉSULTATS » ou « EX-DIV », en capitales de 12 px, Texte 2, avec un filet Filet fort et sans couleur, car le type d’événement n’est pas une donnée connotée.
- **Tri** : le tableau ne trie pas, l’ordre chronologique est le sens de la vue. Dans un jour, les lignes vont de la plus forte capitalisation à la plus faible. Les en-têtes restent focalisables pour leur infobulle.
- **Source** : la mention « Source : Yahoo Finance. Dates susceptibles d’évoluer. » en micro, sous le tableau, à la place du pied de tableau.

**Screener.** L’onglet cherche dans les 542 valeurs des trois marchés, quel que soit l’indice choisi. Il empile la barre supérieure, les onglets, puis son contenu ; ni synthèse, ni barre de filtres.
- **Barre supérieure** : les sélecteurs de marché et d’indice sont masqués (le choix est conservé pour le retour aux autres onglets). À leur place, « Univers mis à jour le … » et l’indicateur de chargement pendant un rafraîchissement de l’univers.
- **En-tête** : « Tous les marchés · 542 valeurs » en titre de section ; à côté, en micro et en Texte 3, « Données approfondies à jour pour F valeurs sur 542 ».
- **Constructeur de critères** : un panneau (fond Panneau, filet Filet, coins à 4 px, 16 px de marge intérieure), une ligne de 40 px par critère, 8 px entre deux lignes.
  - **Choix de l’indicateur** : un `<select>` natif de 280 px et 32 px de haut, groupé par famille (Périmètre, Marché, Valorisation, Analystes, Risque, Croissance et rentabilité). Il est accessible et sobre ; seule la liste déroulante reste native.
  - **Critère numérique** : deux champs « min » et « max » de 104 px, au rendu du champ de recherche, puis l’unité (%, Md€) en micro, en Texte 3. Sous un champ de capitalisation, la valeur comprise en micro, en Texte 3, au format des cellules (« = 1,2 T€ »).
  - **Critère de liste** (marché, indice, secteur, consensus) : un menu de filtre à cases, qui résume la sélection (« Marché · 2 »).
  - **Retrait** : « × » à droite de la ligne, en Texte 3, Texte 1 au survol.
  - **Erreur de saisie** : en micro et en ambre (`--amber`), sous la ligne ; le critère n’est pas envoyé.
  - **Pied du panneau**, sous un filet : « + Ajouter un critère » (20 au plus), la bascule « Toutes les conditions » / « Au moins une » au rendu de la barre d’horizon, et « Réinitialiser » à droite.
  - Une saisie part 300 ms après la dernière frappe. Le critère ajouté prend le focus.
- **Note des euros** : sous le constructeur, en micro et en Texte 3 : « Montants en euros, convertis au taux du 30/11/2026 : 1 € = 1,10 $ · 0,85 £ · 160 ¥ ».
- **Décompte** : en micro, à droite au-dessus du tableau : « N valeurs retenues sur 542 », suivi de « · M écartées faute de données » quand un critère n’a pu être évalué.
- **Tableau** : Société (figée), Marché, Secteur, Cap. en euros (« 1,21 T€ »), une colonne par indicateur des critères, puis PER, DIV%, Consensus (pastille et score, sans barre) et Potentiel s’ils n’y sont pas déjà. Formats, crans, infobulles et règles d’absence sont ceux du Dashboard. Tri par l’API au clic sur l’en-tête (Marché et Secteur ne trient pas), 20 lignes puis 20 de plus, défilement horizontal si les critères sont nombreux.
- **État conservé** : critères, combinaison, tri et lignes chargées survivent au changement d’onglet et au passage par la page d’une valeur, dont le lien de retour s’intitule alors « ← Screener ».
- **Menu « Screens »** : à droite de l’en-tête de l’onglet, au rendu des boutons de menu de filtre ; son panneau (360 px) s’aligne sur le bord droit du bouton.
  - **Sections** « Prédéfinis » et « Mes screens », en capitales de 12 px, Texte 2. Les six prédéfinis (Value, Rendement, Croissance raisonnable (GARP), Momentum, Qualité, Plébiscitées) montrent leur nom en graisse 550 et leur description d’une ligne en micro, Texte 3. Les screens enregistrés vont du plus récent au plus ancien, avec « ✎ » (renommer) et « × » (supprimer) à droite, en Texte 3 ; « Aucun screen enregistré » sinon.
  - **Pied**, sous un filet : « Mettre à jour « nom » » quand le screen enregistré ouvert a été modifié, puis « Enregistrer le screen actuel », qui déplie un champ de nom (1 à 60 caractères) et un bouton « Enregistrer » dans le panneau. La note « Enregistrés dans ce navigateur » en micro, Texte 3, termine le panneau.
  - **Confirmations** (remplacer un nom pris, supprimer) : sur la ligne concernée, dans le panneau, avec « Confirmer » et « Annuler » ; jamais de boîte de dialogue du navigateur. Erreurs (nom invalide, 50 screens au plus, stockage indisponible) en micro, en ambre.
  - **Screen ouvert** : son nom en titre de section au-dessus du constructeur, suivi de « · modifié » en Texte 3 dès que les critères, la combinaison ou le tri changent ; revenir à l’identique efface la mention. Un critère retiré à l’ouverture (indicateur disparu) est signalé en micro, en ambre, sous le constructeur.

**Macro.** L’onglet est un tableau de bord de trois cartes, quel que soit l’indice choisi, une par horizon : CAPE de Shiller (valorisation, une dizaine d’années), courbe des taux américains (cycle, 6 à 18 mois) et écart high yield US (stress, en temps réel). Il empile la barre supérieure, les onglets, les cartes, puis la mention des sources ; ni synthèse, ni barre de filtres, ni titre de section. Les autres séries macro restent servies par l’API.
- **Barre supérieure** : sélecteurs masqués (le choix est conservé), « Macro mise à jour le … » et « Chargement des données macro… » pendant un rafraîchissement.
- **Grille** : 2 colonnes et 2 rangées, à 16 px d’écart, sur la hauteur de l’écran (`100dvh` moins l’en-tête, 560 px au moins) : le CAPE en pleine largeur, pour son historique depuis 1881, puis la courbe des taux et l’écart high yield à parts égales. Sous 1 100 px, même disposition à hauteur libre (280 px au moins par rangée) ; sous 640 px, une seule colonne.
- **Carte** : fond Panneau, filet Filet, coins à 4 px, 20 px de marge intérieure, 8 px entre ses éléments.
  - **Libellé** : 14 px, graisse 550, Texte 1, focalisable ; il ouvre au survol ou au focus l’infobulle de la série (« Pourquoi c’est important », « Calcul et source ») ; curseur d’aide.
  - **Chiffre** : 34 px, graisse 600, chiffres tabulaires, à la couleur du ton ; à droite, la variation du jour (marché) ou la période en micro (valorisation).
  - **Courbe** : sans axe, elle prend toute la hauteur libre de la carte (48 px au moins), à sa largeur (`preserveAspectRatio="none"`, trait non déformé) : trait de 1,5 px et point final de 3 px à la couleur du ton, aire en dégradé du ton (28 % d’opacité en haut, 0 en bas).
  - **Valorisation** (CAPE) : libellé ; valeur et période ; jauge de centile ; « 98e centile depuis 1881 » en micro, à la couleur du ton ; dessous, la position dans les quartiles (« 4e quartile · décile supérieur ») en micro Texte 2 ; courbe de tout l’historique avec ses seuils : médiane en tirets Texte 3, D1, Q1, Q3 et D9 en pointillés fins Texte 3, zones Texte 3 à 10 % d’opacité de Q1 à Q3 et à 5 % aux extrêmes (D1 à Q1, Q3 à D9). Les libellés des seuils (« Q3 21,6 », « Médiane 16,6 » en Texte 2) sont en micro dans une gouttière de 80 px à droite de la courbe, à hauteur de leur repère, écartés s’ils se touchent. Sans seuils, la médiane seule.
  - **Marché** (écart high yield) : libellé ; niveau et variation du jour ; courbe sur 1 an ; « 1 an » en micro Texte 3 suivi de la variation. La date du niveau n’apparaît (« au 28 nov 26 ») que pour une série périmée.
- **Ton** : chaque carte prend un cran de connotation, qui colore son chiffre, sa courbe, son centile et un liseré de 2 px en haut. Très favorable, favorable, défavorable et très défavorable prennent `--tone-very-good` à `--tone-very-bad` ; le neutre prend le bleu d’identité (`--series-2`), pour que la carte reste vivante sans rien juger. Crans : centile de valorisation (10, 25, 75, 90), écart high yield (250, 350, 500, 700 pb). Les variations, elles, restent signées et sans couleur.
- **Jauge de centile** : piste de 4 px en dégradé de `--tone-very-good` à `--tone-very-bad`, par Filet fort au milieu ; trait de 1 px Texte 3 à 50 ; repère de 3 px Texte 1 au centile, détouré de 2 px de Panneau.
- **Courbe des taux** : la carte « Courbe des taux américains » trace, sur toute sa surface, aujourd’hui (2 px, `--series-2`, un point de 3 px par maturité), il y a 1 mois (1,5 px, `--series-4`) et il y a 1 an (1,5 px, `--series-3`, en tirets) ; légende au-dessus, grille horizontale 1 px Filet, graduations en 11 px Texte 3 tabulaires ; réticule au survol et au clavier (flèches, Début, Fin, Échap), infobulle qui nomme la maturité puis chaque courbe ; « Voir les données » en micro souligné, qui déplie le tableau des valeurs.
- **Formats** : CAPE à 1 décimale ; taux en % à 2 décimales ; écart high yield en pb entiers (348 pb), variations en pb signés (−3 pb) ; période « nov 26 ».
- **États** : une série jamais récupérée affiche, pendant un rafraîchissement, des skeleton à la place de son chiffre, de sa courbe et de sa jauge ; hors rafraîchissement, « — » sans courbe, sans jauge ni ton. La courbe des taux sans données affiche un skeleton pendant un rafraîchissement, « Données indisponibles » sinon.
- **Source** : « Sources : Yahoo Finance, FRED (Réserve fédérale de Saint-Louis) et Robert Shiller (shillerdata.com). Données de clôture, rafraîchies une fois par jour. » en micro, Texte 3, sous les cartes.

**Menus de filtre.** Un bouton ouvre, sous lui, un panneau de choix qui reste ouvert pendant qu’on coche. Échap, un second clic ou un clic en dehors le ferme, et un seul menu est ouvert à la fois.
- **Bouton** : 32 px de haut, comme le champ de recherche, avec des coins à 5 px et un chevron de 10 px en Texte 3, qui pivote à l’ouverture.
  - Au repos, texte en Texte 2, filet 1 px Filet fort et fond transparent.
  - Avec une sélection, texte en Texte 1, fond Survol et filet Texte 2, sans couleur vive.
  - Le bouton résume la sélection : « Secteur », « Secteur : Energy » ou « Secteur · 2 ».
- **Panneau** : fond Panneau, filet Filet fort, coins à 4 px, ombre portée sombre, 4 px sous le bouton, par-dessus le tableau.
  - Lignes de 36 px, case native à gauche, fond Survol au survol.
  - Secteur : le décompte en micro et en Texte 3, aligné à droite. La liste fait au plus 420 px de haut et défile au-delà ; les 11 secteurs Yahoo y tiennent.
  - Consensus : chaque libellé est dans la pastille colorée du tableau.
  - Potentiel : deux choix exclusifs, « Tous » et « Positif », suivis d’une note en micro.
- **Champ de recherche** : la croix native du navigateur est masquée, car elle est bleue. Échap et « Effacer les filtres » la remplacent.

Trois réglages sont exposés : palette (classique vert / rouge ou daltonisme bleu / orange), teinte des mouvements forts (oui / non), densité (compacte 56 px ou confort 64 px). Tri par défaut : capitalisation décroissante. Le PER et l’EPS s’entendent sur les 12 derniers mois publiés (trailing). Le potentiel compare l’objectif de cours moyen à la clôture de la veille.

## Page d’une valeur

On l’ouvre en cliquant sur le nom ou le ticker dans le tableau ; elle a sa propre URL, `/valeur/{ticker}`. La barre supérieure reste en place. La page empile, de haut en bas :

1. **Lien de retour** — « ← » suivi du nom de l’indice, ou de « Screener » quand on vient du Screener, en Texte 2. Il ramène à l’onglet d’où l’on vient, dans l’état où on l’a laissé.
2. **En-tête** — à gauche, le nom en titre d’écran (24 px), le ticker en micro et le secteur. À droite, la clôture en chiffre clé suivie du code de devise, la variation du jour (même rendu que Var. j) et la date de clôture.
3. **Indicateurs** — un panneau qui reprend les colonnes du tableau en paires libellé / valeur, groupées par famille. DIV%, EX-DIV et Résultats y rejoignent Cap. dans la famille Marché, qui sinon n’aurait qu’une ligne : les quatre familles tiennent sur une rangée. Les formats et l’échelle de connotation sont ceux du tableau ; les montants portent leur code de devise (« 120,00 USD », « 91,6 Md USD »).
4. **Graphique et consensus** — deux panneaux côte à côte (2/3, 1/3).
   - **Cours sur 6 mois** : ligne de 2 px avec un lavis à 10 % dessous, en vert Hausse ou rouge Baisse selon la variation sur la période, rappelée dans le titre. La grille est horizontale, en traits pleins de 1 px Filet ; les graduations sont rondes, et les mois sont en Texte 3. Le dernier point porte sa valeur. Un réticule de 1 px Filet fort et une infobulle suivent la souris ou les flèches du clavier. « Voir les données » déplie le tableau des clôtures.
   - **Consensus** : une barre de répartition par mois (−3 mois à mois en cours), avec le décompte des votes en micro dessous. L’objectif moyen et le potentiel sont dans les indicateurs : pas de fourchette des objectifs ici.
5. **Révisions des analystes** — un panneau sur toute la largeur, avec un seul petit tableau sans fond de ligne (chiffres alignés à droite, filets 1 px Filet, en-têtes en 11 px Texte 2) : « Depuis −1 mois », « Depuis −2 mois » et « Depuis −3 mois » (les horizons du consensus), avec pour Buy, Hold et Sell le total actuel suivi de l’écart signé : « 25 (+2) ». Seul l’écart est coloré : un Buy qui monte ou un Sell qui baisse en couleur favorable (`--tone-good`), l’inverse en défavorable (`--tone-bad`) ; Hold et les zéros restent sans couleur.
6. **Données approfondies** — quatre groupes : Bilan, Rentabilité, Croissance, Risque. Chaque libellé, souligné en pointillé, ouvre une infobulle avec la définition et les seuils de couleur. Les montants sont en milliards (« 478,8 Md USD »).
7. **Actualités** — les 5 premières. Le titre est un lien qui ouvre l’article dans un nouvel onglet ; dessous, la source et la date en micro, et le résumé sur deux lignes en Texte 2.

Les seuils de couleur des données approfondies et des révisions sont fixés par la spec `stock-page`. Une variation du BPA attendu de +5 % ou plus est très favorable, de −5 % ou moins très défavorable, et reste neutre entre −1 % et +1 %. Par exemple, une marge opérationnelle de 25 % ou plus est très favorable, et une dette / fonds propres au-delà de 3 est très défavorable. La marge brute, trop dépendante du secteur, n’est pas colorée.

## Structuration

L’onglet Structuration (`/structuration`, dernier onglet) sert au structureur à composer un produit et à en lire le coupon au pair. Il empile la barre supérieure, les onglets, puis son propre contenu. La barre supérieure masque les sélecteurs de marché et d’indice ; le choix est conservé pour le retour aux autres onglets.

1. **Sous-onglets** — sous les onglets, une seconde navigation plus discrète : libellés à la taille des cellules, graisse 600, Texte 2, 24 px entre deux ; le sous-onglet courant passe en Texte 1, souligné d’un filet de 2 px. « Produit » (`/structuration`), « Diagnostic » (`/structuration/diagnostic`) et « Monte Carlo » (`/structuration/monte-carlo`) ; un sous-onglet inconnu ramène à Produit. À droite, le bouton « Nouveau produit » (rendu des menus de filtre) vide la liste et remet le mécanisme par défaut.
2. **Sous-jacents** — un panneau pleine largeur. Le titre porte le décompte en micro (« 3 sur 10 »). Dessous, le champ de recherche (360 px, même rendu que celui de l’indice) : liste de résultats de 480 px sous le champ, au rendu des panneaux de filtre, avec le nom en Texte 1 et « ticker · place » en micro ; flèches, Entrée et Échap au clavier. Un doublon ou la limite de dix valeurs s’annoncent en ambre sous le champ.
   - Le tableau suit les règles des tableaux, lignes de 48 px : Société (nom, puis ticker et place en micro), Devise, Secteur, Niveau initial (dernière clôture), PEG (cran de couleur du tableau des valeurs), « Vol. 1 an (historique) », DIV% (non coloré), Potentiel (coloré) et la croix de retrait.
   - Une valeur hors univers montre une ligne squelette pendant sa récupération, puis ses données, ou « Données indisponibles » en ambre avec « Réessayer ».
   - Sans valeur, une phrase en Texte 2 remplace le tableau : « Ajoutez de 1 à 10 valeurs ».
3. **Mécanisme et résultat** — deux panneaux côte à côte (5/12, 7/12), alignés en haut ; une seule colonne sous 1 100 px.
   - **Mécanisme** : une ligne par paramètre, libellé en Texte 2 dans une colonne de 150 px, puis la commande. Produit (Autocall Phoenix ou Athena) et Panier (Worst-of ou Équipondéré, affiché à partir de deux valeurs) sont des groupes de boutons dont le choix est cerclé en Texte 1. Les nombres sont des champs de 88 px alignés à droite, suivis de leur unité en micro (« mois », « % », « points »), puis du réglage associé : fréquence de la dégressivité (Par constat ou Annuelle), case « Effet mémoire » (Phoenix seulement), observation de la protection (À maturité ou Continue). Une aide en micro Texte 3 sous le champ ; une erreur la remplace, en ambre. « Coupon annuel » vide vaut le coupon au pair (texte d’attente « au pair »).
   - **Sensibilité** : en coin du libellé de la maturité, de la barrière de rappel, de la dégressivité, de la barrière de coupon (Phoenix) et de la barrière de protection, une icône de grille 3 × 3 de 12 px en Texte 3 (bouton de 24 px, rendu des actions d’écran ; 35 % d’opacité quand le produit est incalculable). Elle ouvre une modale de 860 px au plus, au rendu de la modale d’agrandissement du Terminal : « Sensibilité · <paramètre> » en titre, « × » à droite, le menu « Colonnes » (maturité par défaut, la barrière de protection pour des lignes de maturité ; volatilité en décalages « −4 pts » à « +4 pts »), puis la matrice 5 × 5 en carte de chaleur du Terminal : en-têtes en capitales, valeurs de lignes à gauche, coupon au pair en Texte 1 et « perte n % » en micro Texte 3 dessous, teinte de Série 1 jusqu’à 28 % proportionnelle au coupon, case du produit cerclée de Texte 1, tiret sans teinte pour une case impossible ou sans coupon (motif en infobulle). Une légende micro et la mention de simulation suivent. Pendant un calcul, la matrice précédente passe à 50 % d’opacité.
   - **Variantes** : en bas du sous-onglet Produit, au-dessus du bouton Rapport, « Garder comme variante » (bouton filtre ; inactif avec infobulle si le produit est incalculable ou à trois variantes), et à sa droite la confirmation micro Texte 2 « Variante B gardée · Comparer », le lien vers la Comparaison ; elle disparaît dès que le produit change.
   - **Suggestions** : panneau sous les Sous-jacents, au rendu de leur tableau dense. À droite du titre, le menu de tri (« Corrélation la plus faible » par défaut, « Corrélation la plus élevée », « PEG le plus bas », « Potentiel le plus haut ») et deux cases cochées par défaut, « Fondamentaux solides » et « Grandes capitalisations ». Colonnes : société, devise, secteur, corrélation (2 décimales), « Vol. n ans » sur la durée du produit, PEG et potentiel colorés comme dans les Sous-jacents, « Coupon si ajoutée » (bouton filtre, puis « 11,02 % (+1,81 pt) », ou la raison d'un échec en Baisse) et « Ajouter » (bouton filtre). Trois lignes, puis « Voir plus (3 de plus) » en bouton filtre sous le tableau ; une nouvelle liste repart de trois. Pendant un nouveau calcul, l'ancien tableau reste à 50 % d'opacité. Note micro Texte 3 en pied : corrélation calculée comme le Diagnostic (1 an, ou 2 ans hebdomadaires), présélection sur 6 mois, définition des deux filtres.
   - **Résultat** : « Coupon au pair » en micro, le coupon annuel en chiffre clé, aligné à droite, et en micro dessous le coupon par période (« soit 9,21 % par trimestre »). Si un coupon est saisi, sa valeur pour 100 suit. Puis le taux sans risque (source et niveau), l’échéancier en graphique, le même que celui du Diagnostic (probabilités de rappel et de coupon à chaque observation, sur la simulation de référence du Diagnostic) ; « Voir le tableau » déplie la liste des barrières (une ligne par observation : n°, mois, barrière de rappel, barrière de coupon pour le Phoenix ; la dernière ligne, en Texte 1 et graisse 550, rappelle la protection), la date des historiques et l’avertissement en micro Texte 3. Pendant un recalcul, le résultat précédent reste affiché à 50 % d’opacité ; une erreur de saisie le remplace par une phrase en Texte 2.
4. **Rapport** — sous les deux panneaux, le bouton « Rapport » (rendu de « Lancer la simulation »), puis une note micro Texte 3 : « PDF A4 du produit, mise en page provisoire », complétée de « ; avec le Monte Carlo de 20 000 trajectoires » quand la dernière simulation porte sur le produit en cours. Pendant le rendu, « Génération en cours… », inactif ; puis le fichier est téléchargé. Une erreur s’affiche dessous en bandeau d’alerte, avec le message du serveur. Sans produit calculable, le bouton est inactif et la note donne la raison (« Ajoutez au moins un sous-jacent pour générer le rapport. »).

Le produit se recalcule 400 ms après la dernière modification et se garde dans le navigateur : il est là au retour sur l’onglet et après un rechargement.

**Diagnostic.** Le profil du produit, puis trois panneaux pleine largeur dans l’ordre de lecture du structureur. Sous le titre de chaque section, son constat en 16 px Texte 1, phrase tirée des données (« Panier volatil et peu corrélé. », « La moins performante finit sous la protection 7 fois sur 10 ; une valeur prise seule, 3 fois sur 10. »). Les chiffres clés sont en **cartes** de même largeur, quatre par rangée (deux sous 1 000 px), 16 px d’écart : fond Survol, filet, coin de 4 px ; libellé en titre de groupe, valeur en 24 px graisse 600 à chiffres proportionnels, note en micro Texte 3, et en pied une barre de 6 px alignée d’une carte à l’autre. Sans produit calculable (aucun sous-jacent, saisie invalide, données manquantes), un seul panneau donne la raison en Texte 2 et le lien souligné « Aller au sous-onglet Produit ».
1. **Profil du produit** — quatre cartes : le verdict « Prudent », « Équilibré » ou « Agressif » dans sa couleur (Favorable, Neutre ou Très défavorable), son score en micro (« 6 points sur 6 ») et une barre de score en segments ; puis chaque facteur noté : valeur et note (« élevée », « risque élevé » pour la corrélation) dans la couleur de la note, et une barre à trois zones teintées à 30 % aux seuils du profil, le point de la valeur dans la couleur de sa note (corrélation : zone rouge sous 0,3 pour un worst-of, à 0,6 et plus pour un panier équipondéré). Dessous, la règle du profil en micro Texte 3. Les valeurs de ces facteurs gardent leur couleur partout dans le Diagnostic : volatilité et corrélation moyennes du Panier, perte en capital des sections Risque worst-of et Produit ; la volatilité 1 an de chaque sous-jacent prend la couleur des mêmes seuils.
2. **Panier** — le constat, puis quatre cartes : Vol. 1 an moyenne, Corrélation moyenne (« Rendements quotidiens · 1 an »), Dividende moyen, Potentiel moyen (coloré ; « sur 3 valeurs » quand un potentiel manque). Puis « 2 secteurs : Technology, Consumer Cyclical » en Texte 2, et le tableau des sous-jacents : Société, Secteur, Vol. 1 an (colorée), PEG (coloré), DIV%, Potentiel (coloré).
3. **Risque worst-of** (worst-of de deux valeurs ou plus seulement) — le constat, une légende en micro Texte 3 qui définit les deux mesures, puis un seul tableau d’au plus 760 px : Société, « Sous la protection », « La moins performante ». En pied, sous un filet fort, les trois comparaisons dans la colonne « Sous la protection » : risque moyen des valeurs, risque du panier, perte en capital du produit.
4. **Produit** — le constat (« Rappelé avant l’échéance 3 fois sur 10 ; perte en capital 6 fois sur 10. »), puis huit cartes en 4 × 2 : durée de vie espérée (« 1,4 an », « 17 mois »), coupon de référence, rappel anticipé et aller à l’échéance côte à côte sur une barre partagée (rappel en bleu de l’échéancier, échéance en Texte 3), perte en capital (barre de 0 à 100 % dans la couleur de sa note), protection franchie, perte moyenne, part des coupons versés (barre de 0 à 100 %), total remboursé P10 · P50 · P90. Une barre n’apparaît que là où sa longueur a un sens. Dessous, l’échéancier des probabilités en **graphique à barres groupées** sur 0 à 100 % : rappel en bleu `#3d8bfd`, coupon en orange `#d68a2e` (paire validée en daltonisme sur Panneau), barre de l’échéance évidée avec son chiffre ; légende au-dessus ; au survol d’une observation, les autres passent à 35 % et une infobulle donne barrières et probabilités. « Voir le tableau » déplie le tableau (n°, mois, barrières, probabilités). Dessous, la simulation de référence et l’avertissement en micro.

**Monte Carlo.** Un panneau de commande : trois boutons de choix (« 5 000 », « 20 000 » ou « 50 000 trajectoires », rendu des menus de filtre, le choix cerclé de Texte 1) et « Lancer la simulation ». Pendant le calcul, le bouton devient « Simulation en cours… », inactif, suivi des secondes écoulées. Un résultat dont le produit a changé reste affiché à 50 % d’opacité, avec « Produit modifié depuis la simulation » en ambre et « Relancer la simulation ». Le résultat empile :
- un panneau de chiffres : « 20 000 trajectoires » en titre, la durée du calcul en micro, puis cinq paires (coupon au pair, durée de vie espérée, rappel anticipé, perte en capital avec la perte moyenne en note, total remboursé P10 · P50 · P90) ;
- quatre graphiques en deux colonnes (une seule sous 1 100 px), chacun dans un panneau avec son titre en titre de groupe et une note en micro Texte 3 :
  - **Convergence du coupon au pair** : une ligne en bleu de l’échéancier et un point par bloc de 5 000, le dernier libellé ;
  - **Total remboursé** : histogramme par classes de 5 points, en Hausse, les classes sous le nominal en Baisse ; repères en pointillé Texte 3 au nominal, à P10, P50 et P90, libellés en tête sur deux rangées s’ils se touchent ; la note donne la part des trajectoires sous 100 % ;
  - **Durée de vie** : une barre bleue (rappel de l’échéancier) par date d’observation, celle de l’échéance évidée, la durée espérée en repère ;
  - **Trajectoires du panier** : 100 lignes fines à 40 %, chacune arrêtée à sa fin de vie et colorée par son issue : rappelée en Hausse, à l’échéance au-dessus de la protection en ambre, dessous en Baisse, nommées dans la note ; barrière de rappel en Texte 1 (en marches si elle est dégressive), de coupon en tirets Texte 2, de protection en Baisse, libellées à droite. Les extrêmes au-delà de 1 % et 99 % sortent du cadre.

**Sous-onglet Comparaison.** Un panneau « Comparaison » : un tableau sans fond, une colonne de libellés en Texte 2 puis une colonne par produit, A « En cours » puis les variantes. En-tête de colonne : la lettre dans une pastille carrée de 18 px cerclée de Filet fort, le nom en capitales, et pour une variante « Reprendre » (bouton filtre) et « × » (action d’écran) dessous ; une colonne incalculable y ajoute « Indisponible : … » en Baisse. Valeurs alignées à gauche en Texte 2 ; une valeur différente de A passe en Texte 1, graisse 600, avec un filet gauche de 2 px Texte 1. Une ligne de groupe « Simulation de référence » sépare les paramètres des résultats ; un résultat en cours de calcul est à 50 % d’opacité. Dessous, sous un titre de groupe « Profil du produit », une rangée par produit, titrée de sa pastille et de son nom : les quatre cartes du Profil du Diagnostic, alignées d'une rangée à l'autre pour lire chaque facteur en colonne (pour une valeur seule, la carte de corrélation reste, « — » et « non notée : valeur seule » en micro) ; puis, sous « Échéanciers », les échéanciers du Diagnostic en grille d’autant de colonnes, chacun titré de sa pastille, puis une note micro Texte 3. Sans variante : une phrase en Texte 2 dit d’en garder une depuis le sous-onglet Produit.

**PDF du rapport.** Mise en page **provisoire**, en attendant le change de direction artistique : A4 portrait, fond blanc, texte noir et gris foncé, Arial seule, titres en gras, tableaux à filets fins de 0,5 pt (1 pt sous les en-têtes), sans logo. Page de garde seule sur sa page : « FUNDAMENTALS » en capitales espacées 10 pt et « Structured Products » en gris dessous (le nom de l’application en texte, sans logo), « Product Analyzer Report » en 30 pt sur un filet de 1,5 pt, les tickers en 15 pt gras séparés par « • », le titre du produit, la ligne des termes entre deux filets fins (« 3 ans | Trimestrielle | Rappel 100 % | Coupon 70 % | Protection 60 % ») ; en pied de page, la date de génération en gras, « Données au … » et « CONFIDENTIEL ». Quatre parties, chacune sur une nouvelle page sous un titre de 14 pt souligné : « Paramètres et diagnostic » (les alertes du profil en pastilles rouges à filet gauche sous ses cartes, puis six cartes des moyennes du panier dont le PEG et les secteurs ; le risque worst-of ouvre sur quatre cartes : volatilité max, dispersion, stress récent, ratio de danger, puis le score sur 100 dans le ton de son niveau et une ligne par alerte) ; « Détails par actif & corrélation » ; « Simulation et résultats » (après un Monte Carlo, ses chiffres en tête) ; « Avertissement », en paragraphes ouverts par leur titre en gras. Chiffres clés en grille de quatre colonnes, libellé gris au-dessus de la valeur en gras. Les deux graphiques (profil de remboursement, distribution du Monte Carlo) sont en SVG vectoriel, en bleu foncé, et rouge clair pour les pertes, de gris différents à l’impression. La partie « Détails par actif & corrélation » ouvre une page : une fiche par actif en grille de deux colonnes (fond gris très clair, coin arrondi), nom et cours en tête, étiquettes secteur et place, fourchettes 52 et 4 semaines en barre dégradée rouge, ambre, vert avec le point du cours et ses trois chiffres, pastilles « Sous|Sur MM20 » à filet gauche coloré, puis cinq indicateurs en ligne et le dividende ; dessous, la corrélation en carte de chaleur (triangle inférieur, tickers en tête de ligne et de colonne, cases de 16 mm aux teintes claires de la fourchette, chiffre en gras ; rouge pour une corrélation faible d’un worst-of, vert pour un panier équipondéré) et une ligne de lecture avec la moyenne. La partie « Résultats simulés » ouvre aussi une page : le constat du Diagnostic en 11 pt, huit cartes en 4 × 2 au rendu des fiches (libellé en capitales 6,5 pt, valeur en 13 pt gras, note ; barre de 1,6 mm en pied seulement pour le rappel, en bleu foncé contre l’échéance en gris, la perte en capital dans son ton et la part des coupons versés en gris), puis les 100 premières trajectoires de la simulation de référence, vert si rappelées, ambre à l’échéance au-dessus de la protection, rouge dessous, sous les barrières (rappel en trait plein, coupon en tirets, protection en rouge), chaque issue comptée en légende. En page de tête, les caractéristiques en deux colonnes de paires, puis le diagnostic du panier dans les mêmes cartes : le profil avec ses points en barre de score segmentée, chaque facteur avec une barre à trois zones teintées (vert, ambre, rouge clairs de la fourchette des fiches) et le point de sa valeur dans le ton de sa note, puis les quatre moyennes du panier. L’échéancier reprend le graphique du Diagnostic (rappel en bleu foncé #1b4f8f, coupon en orange #d68a2e, échéance évidée avec son chiffre) au-dessus de son tableau. Après le profil de remboursement, la section « Face à des placements simples » : le constat en 11 pt, puis un tableau de trois lignes (le produit en gras, l’investissement direct, le compte à terme ; détail en gris 7,5 pt sous chaque libellé) avec 5e centile, médiane, 95e centile et perte en capital, et une colonne de barre sur une échelle commune bornée en en-tête : bande grise du 5e au 95e centile, point noir à la médiane, trait noir à 0 %, sans couleur de connotation ; deux notes grises dessous. Seuls les graphiques, le diagnostic du panier et ces deux parties portent des couleurs de connotation : vert #1e7a3c, ambre #8a6100, rouge #b3261e, toujours sur un chiffre ou à côté d’un mot. Un tableau ou un graphique n’est jamais coupé entre deux pages, sauf un échéancier de plus de 24 lignes, dont l’en-tête est répété. Pied de chaque page : titre, date de génération, « Page n / N ».

## Terminal

**En pause depuis le 11 décembre 2026** (change `pause-terminal`) : l’application n’a plus d’onglet Terminal, `/terminal` mène au Dashboard, et les boutons qui y menaient (« Analyser dans Terminal », « Analyser la sélection dans Terminal », « Interpréter le régime macro », « Analyze in Terminal ») sont retirés. Le code reste en place ; cette section décrit le Terminal tel qu’il reviendra.

L’onglet Terminal (`/terminal`, dernier onglet) empile la barre supérieure, les onglets, puis son propre contenu. La barre supérieure masque les sélecteurs et affiche l’état des moteurs (« Laya · Claude prêts », ou « Jev · Claude prêts » selon le moteur System One ; sinon « Clé manquante : … » ou « Laya injoignable » en ambre) et le nom de la vue sauvegardée ouverte.

1. **En-tête** — « Terminal » en titre d’écran, le nom de la vue en micro, puis à droite le menu « Vues » (même panneau que le menu Screens), le menu « Bibliothèque » et « Nouveau canvas ».
2. **Fil** — un panneau de 300 à 360 px à gauche, qui reste visible au défilement : les « Échanges précédents » (libellé de groupe), puis le champ de demande en bas (Entrée pour envoyer, Maj + Entrée pour un saut de ligne). Le contexte apporté par une passerelle s’affiche au-dessus du champ, avec une croix pour le retirer. Sous 1 100 px, le fil passe au-dessus de la colonne principale.
3. **Réponse** — en tête de la colonne principale, un panneau porte le dernier échange, par ordre d’importance : la question (« Vous » en micro, texte en Texte 2), la réponse en 16 px Texte 1 (« Réponse en cours… » en micro tant qu’elle n’a pas commencé), puis la télémétrie au pied.
   - **Pendant le tour**, ou s’il a échoué ou été interrompu : quatre étapes numérotées côte à côte, Routage (suivi du nom du moteur, Laya ou Jev), Données, Agents, Sélection UI. Chacune porte son état en toutes lettres (en attente, en cours, terminé, échec, interrompu) et ses détails en micro. L’étape en cours a sa pastille qui pulse ; un échec ou une interruption est en ambre, comme le message d’erreur.
   - **Tour terminé** : la télémétrie se replie en une ligne micro sous un filet (« Laya : Comparaison (NVDA, AMD) · Cache local · Financial Analyst 4,2 s · … · 3 cartes retenues sur 7 »).
4. **Canvas** — sous la réponse, les cartes par groupes titrés (libellé de groupe suivi du nombre de cartes), dans l’ordre de lecture : **Valeurs** (tableaux de valeurs du dernier tour : le screening, puis le tableau des fondamentaux), **Produit** (cartes d’un produit structuré : term sheet, remboursement à maturité, stress, backtest, grille, sensibilités, puis « Le produit en clair » si elle est demandée), **Synthèse IA** (opinions du dernier tour, dont les visuels du DCF), **Données vérifiées** (autres faits du dernier tour, dont les visuels de faits des spécialistes), **Épinglées**, **Tours précédents**. Le tableau des valeurs vient toujours en tête, quelle que soit la priorité que lui donne le moteur. Un groupe vide n’apparaît pas. Dans chaque groupe, une grille de 12 colonnes. La densité choisie par System One est un souhait de largeur (compacte 4 colonnes, standard 6, large 12) : les cartes sont rangées dans l’ordre en lignes de 12, et chaque ligne est complétée en partageant la place restante entre ses cartes. Une carte seule prend toute la largeur. Une opinion IA, un tableau large ou un graphique ne descend jamais sous 6 colonnes. Une carte élargie est rendue à la densité de sa largeur, avec toutes ses colonnes. Les cartes d’une ligne partagent sa hauteur. De 800 à 1 400 px, une carte compacte prend 6 colonnes ; sous 800 px, toutes en prennent 12. Une vue rouverte n’a pas de dernier tour : ses cartes non épinglées comptent comme actuelles.

**Canvas vide** : un panneau « Canvas vide » propose quelques demandes en pastilles, qui lancent le tour d’un clic. Pendant un tour, trois squelettes Graphite occupent le canvas jusqu’à l’arrivée des cartes. Un visuel construit à la volée a sa propre carte de chargement, en tête de « Données vérifiées » : badge « Visuel du <spécialiste> », titre « Construction du visuel… » et un squelette Graphite de la hauteur d’un graphique. Les autres cartes du tour s’affichent sans l’attendre ; le visuel prend sa place à son arrivée, et la carte disparaît s’il n’a pas pu être construit.

**Cartes.** Chaque carte est un panneau : en tête le badge, le titre de section, « Épingler » et la croix de retrait ; au pied, la provenance en micro (« Source : Yahoo Finance (fiche) · au 02 dec 26 10:30 », suivie de « · périmé » en ambre si la donnée a plus de 24 h). Une épinglée a un filet Texte 3 ; renvoyée par le dernier tour, elle reste dans le groupe de ce tour. Une carte élaguée ou retirée s’efface en 300 ms (sans transition si l’utilisateur a réduit les animations).

**Faits / Opinion.** La distinction ne repose jamais sur la couleur seule :
- **Faits vérifiés** — badge plein (fond Filet, capitales Texte 2), filet de carte plein. Tous les chiffres viennent des outils Python et suivent les formats et l’échelle de connotation des tableaux. Le visuel d’un spécialiste qui ne lit que des faits porte « Faits vérifiés · Visuel du Market Strategist ».
- **Simulation indicative** — badge plein comme les faits : les chiffres viennent de Python, mais d’une simulation sur paramètres historiques (cartes d’un produit structuré).
- **Backtest historique** — badge plein : le produit rejoué sur les clôtures réelles du panier ; la carte porte ses propres mises en garde.
- **Opinion IA · Market Strategist / Financial Analyst / Technical Analyst / Structureur** — badge cerclé en tirets, texte Texte 1, et filet de carte en tirets. Les cartes de synthèse ne contiennent que du texte ; un visuel nourri d’hypothèses de l’IA (le DCF) porte aussi ce badge. La position du spécialiste est une pastille au rendu du sentiment des News (▲ Haussier, Neutre, ▼ Baissier). La carte est succincte : un titre, 3 points au plus et 1 à 2 risques (pour le Structureur, un verdict en titre, 2 points au plus et 1 risque, en mots courants) ; seule une rubrique « DCF » peut s’y ajouter, pour des hypothèses refusées. Le Technical Analyst est expérimental : son badge se termine par « · Expérimental ». Une vue sauvegardée avant les spécialistes garde ses cartes Analyst, Economist et Trader Mentor, rendues comme avant.

**Screening des baisses.** La carte « Baisses à fondamentaux intacts » occupe toujours la largeur du canvas. En tête, en micro : « 5 retenues sur 82 candidates », puis les critères en clair, séparés par des points médians. La capitalisation de chaque valeur suit son secteur, au format compact du Screener. Le tableau ne montre que les valeurs retenues, autant que demandé (5 par défaut, 10 au plus) : jamais la liste des candidates. Il suit les formats et la connotation des fondamentaux : la variation sur la période en vert ou rouge, à côté de la médiane de son secteur sur le même marché, sans couleur. Les valeurs retenues par le Financial Analyst ont leur ticker suivi d’une pastille « Panier IA » cerclée en tirets, comme les opinions : la sélection est un avis de l’IA, les chiffres restent des faits. Si l’agent échoue, le tableau montre les premières candidates, sans pastille.

**Panier.** La carte du panier construit (« Panier de 4 valeurs », ou « Panier proposé (5 valeurs) » quand il vient de critères) occupe toute la largeur du canvas. Elle vient dans le groupe Valeurs, après le screening et avant le tableau des fondamentaux. En tête, un bandeau d’indicateurs en paires empilées : volatilité 1 an du panier et moyenne, corrélation moyenne, paires la moins et la plus corrélées (« ASML.AS / SAP.DE · 0,62 »), rendement moyen, prochaine publication, puis le compte des fondamentaux (« 1 solide · 1 fragile »). Dessous, en micro : les critères en clair, puis « Devises multiples : EUR, USD » et « Historique indisponible pour … » s’il y a lieu. Le tableau suit l’ordre du panier, une ligne par valeur. La capitalisation vient en première colonne, au format compact du Screener. Suivent les volatilités 30 jours, 90 jours et 1 an, sans couleur, le verdict des fondamentaux, puis les repères techniques : écart au plus haut historique, drawdowns maximaux sur 1 et 5 ans, position dans le range 52 semaines. Viennent enfin le rendement et la prochaine publication (« 21 jan 27 »). En densité compacte, seules les cinq premières colonnes s’affichent.

**Structurer depuis un tableau.** Dans le Terminal, le screening des baisses et le tableau des fondamentaux portent une colonne étroite de cases à cocher avant la valeur, avec « Tout cocher » en tête. Dix valeurs au plus : au-delà, les autres cases sont inactives. Dans l'en-tête de la carte, à gauche de « ⤢ », le menu « Structurer » prend la taille du bouton « Épingler » et passe en « Structurer (3) » dès qu'une valeur est cochée. Son panneau, aligné à droite, dit en micro Texte 3 ce qui sera structuré (« 3 valeurs cochées · worst-of, équipondéré pour la note », ou « Cochez de 1 à 10 valeurs du tableau »), puis liste les quatre mécanismes en Texte 1, inactifs en Texte 3 sans sélection ou pendant un tour. Un choix envoie la demande (« Structure-moi un Autocall Phoenix worst-of sur NKE, EL et PYPL »), qui s'affiche dans le fil comme une demande tapée, ferme le menu et vide la sélection. La modale agrandie n'a ni cases ni menu.

**Produit structuré.** Un tour de structuration montre la vue d’un structureur : le panier (groupe Valeurs), puis la term sheet, le remboursement à maturité, les scénarios de stress, le backtest, la grille et les sensibilités (badge « Simulation indicative », groupe Produit), puis l’avis du Structureur, d’expert à expert, et celui du Financial Analyst si System One le retient (groupe Synthèse IA). « Le produit en clair » ne s’affiche que si la demande la nomme (« … et explique-le en clair »), ou ensuite (« Explique-moi ce produit en clair ») : elle sert à présenter le produit à un conseiller ou à un client, et se range en dernier dans le groupe Produit.

**Le produit en clair** (à la demande). La carte répond en phrases courtes, Texte 1, 72 caractères par ligne au plus. En tête, une ligne micro Texte 2 : « Autocall Phoenix worst-of · 3 ans · NVDA, AMD, MSFT ». Puis quatre parties, chacune titrée en micro Texte 2 gras :
- **Ce que vous recevez** — le coupon, sa fréquence et sa condition, selon le mécanisme (« Vous recevez 8,2 % par an, versé chaque trimestre tant que la moins performante des 3 valeurs reste au-dessus de 70 % de son niveau de départ. »), l’effet mémoire, le remboursement anticipé et la durée maximale. Le sous-jacent est nommé en clair : « la moins performante des 3 valeurs », « le panier », ou le nom de la valeur seule.
- **Ce que vous pouvez perdre** — un bandeau d’indicateurs en paires, comme la term sheet : risque de perte en capital (« 18 % »), perte moyenne dans ce cas (« −31 % ») et, si le produit peut s’arrêter avant l’échéance, durée de vie probable (« 1,4 an »). Puis la protection en une phrase et l’exemple du mauvais cas : « Si la moins performante des 3 valeurs finit à −50 %, vous récupérez 50 % du nominal. »
- **Le prix du coupon** — le coupon juste, sans marge de la banque, ou l’écart du coupon demandé au coupon juste, avec la valeur du produit à ce coupon.
- **Dans le passé** — « Lancé chaque semaine de 2008 à 2023 (900 lancements), le produit aurait fait perdre du capital 12 fois sur 100… », ou la raison de l’absence de backtest.

Les termes du métier (barrière, remboursement anticipé, worst-of, effet mémoire, coupon juste) sont soulignés d’un pointillé Texte 3 à leur première occurrence, comme le verdict d’un panier : au survol ou au focus, une infobulle les explique en langage courant ; Échap la ferme. La carte n’a pas de bouton : les autres cartes du produit sont déjà affichées. La mention de simulation indicative ferme la carte.

**Term sheet.** Le titre nomme le produit (« Autocall Phoenix worst-of · 3 ans »). En tête, un bandeau d’indicateurs : le coupon au pair (« 14,1 % par an », en 24 px), ou la participation au pair d’une note protégée, puis la valeur au coupon demandé s’il y en a un, les probabilités de rappel anticipé et de perte en capital, la perte moyenne si perte, la durée de vie moyenne, la part des coupons versés et le remboursé P10 · P50 · P90. Dessous, les paramètres en paires sur un filet (Mécanisme, Sous-jacents, Maturité, Observations, barrières, Plancher, Devise et taux), puis en micro « Par défaut : … » pour ceux que la demande ne donnait pas. Un tableau des sous-jacents (niveau initial et sa date, volatilité 1 an, dividende), puis l’échéancier repliable « Échéancier des observations (12) » : une ligne par observation, la dernière « Échéance · 3 ans » avec la probabilité d’y arriver. En densité compacte, seul le bandeau reste. La carte « Remboursement à maturité » trace le remboursement final, dernier coupon compris, de −80 % à +60 % de performance : courbe en Texte 1, nominal en pointillé Filet fort, barrières en repères verticaux libellés en Texte 3, et, pour une barrière américaine, la courbe « Si la barrière a été touchée » en pointillé `--down`. La carte « Scénarios de stress » est un tableau de cinq lignes (central en gras) : valeur du produit, rappel anticipé, perte en capital et durée de vie ; une valeur plus basse ou une perte plus probable qu’au central est en rouge, plus favorable en vert, le rappel sans couleur. Chaque carte se termine, au-dessus de la provenance, par la mention de simulation indicative en micro Texte 3.

**Analyses du produit.** Trois cartes de détail ; affichées ensemble, elles suivent la carte de stress, dans cet ordre. « Backtest historique » (badge du même nom) : en micro Texte 2, « 412 lancements hebdomadaires, du 05 janv. 09 au 28 nov. 22, au coupon de 9,0 % par an » ; un bandeau d’indicateurs (rappel anticipé, perte en capital, perte moyenne si perte, pire cas avec sa date, durée de vie moyenne, rendement annualisé moyen signé) ; le tableau « Indicateur · Simulé · Historique » (rappel anticipé, perte en capital, durée de vie moyenne) ; puis la frise, un nuage de points de 3 px par date de lancement : total remboursé en ordonnée, rappelé en `--up`, échu sans perte en Texte 2, échu avec perte en `--down`, nominal en pointillé Filet fort, années en abscisse. Au survol, une infobulle donne la date, le total et l’issue. Dessous, « Rappel par observation (12) » repliable, et « Voir les données », qui déplie un tableau défilant d’une ligne par lancement. Les quatre mises en garde ferment la carte en micro Texte 3. En densité compacte, seuls la période et le bandeau restent. « Coupon au pair par barrière et maturité » (ou « Participation au pair par plancher et maturité ») : un tableau 5 × 5 en carte de chaleur non jugeante, teinte `--series-1` jusqu’à 28 % selon le coupon dans l’étendue de la grille ; chaque case donne le coupon en Texte 1 tabulaire puis « perte 39 % » en micro Texte 3, et une case sans valeur positive affiche « — » sans teinte. La case du produit affiché est cerclée d’un filet Texte 1 ; l’infobulle native de chaque case la lit en entier (« Protection 60 % · 3 ans : coupon au pair 14,1 % par an, perte en capital 23,4 % »). « Sensibilités du coupon au pair » : un tableau du central (en gras) et des six chocs, coupon au pair et son écart en points sans couleur, valeur du produit et son écart en `--up` si elle monte, en `--down` si elle baisse ; puis, pour un panier, un tableau par sous-jacent trié par écart décroissant, le premier suivi de « fait le prix » en micro Texte 2. La grille et les sensibilités portent la mention de simulation indicative.
- **Verdict** — « Solides » en `--tone-good`, « Mixtes » sans couleur, « Fragiles » en `--tone-bad`, « Inconnus » en Texte 3. Il est souligné d’un pointillé Texte 3. Au survol ou au focus, une infobulle détaille les six tests, chacun suivi de « réussi », « échoué » ou « inconnu » dans le même ton. Échap la ferme.
- **Repères** — sous le ticker, une pastille cerclée de Filet fort : « Proche du plus haut historique », ou « Forte baisse » en `--tone-bad`.
- Une donnée absente s’affiche « — » ; un rendement nul s’affiche « 0 % ».

**Modifier le canvas.** Une demande qui porte sur les cartes affichées les modifie sur place, sans nouvelle carte ni agent. Elle peut retirer ou ajouter des lignes, ajouter ou retirer des colonnes, trier, ou supprimer une carte. La carte garde sa position et son groupe. La réponse dit ce qui a changé, carte par carte (« « Baisses à fondamentaux intacts » : NVDA retiré, colonne « Bêta » ajoutée »), puis ce qui n’a pas pu l’être (« Non appliqué : … »). La télémétrie affiche l’intention « Modification du canvas ». Les colonnes d’un tableau de valeurs sont celles du catalogue du Screener, avec ses en-têtes courts, ses formats et sa connotation ; en densité compacte, seules les cinq premières s’affichent. Un tableau vidé de toutes ses lignes est retiré. Pour un produit structuré affiché, une demande d’explication ajoute « Le produit en clair » (« « Le produit en clair » : ajoutée »), et un ajustement remplace toutes ses cartes affichées, la term sheet (à défaut « Le produit en clair ») portant la liste des changements. Une demande qui mêle modification et nouvelle question applique d’abord la modification, puis lance le tour normal.

**Largeur de marché.** La carte du Market Strategist occupe la largeur du canvas. Un tableau en deux groupes titrés, Marchés puis Secteurs, une ligne chacun : nombre de valeurs, performances médianes sur 1 et 3 mois en vert ou rouge, part des valeurs au-dessus de leur moyenne 200 jours, P/E prévisionnel médian avec la connotation du P/E, volatilité 30 jours médiane sans couleur. La légende en micro rappelle que ce sont des médianes.

**Indicateurs techniques.** La carte du Technical Analyst occupe la largeur du canvas, une ligne par valeur étudiée, dans l’ordre de la demande. La valeur porte son dernier cours en micro ; la tendance est une pastille au rendu du sentiment des News (▲ Haussière, Neutre, ▼ Baissière). Suivent les écarts aux moyennes 50 et 200 jours, le RSI 14 (rouge au-dessus de 70, vert sous 30, sans couleur entre les deux), l’état du MACD en micro (« Au-dessus du signal depuis le … »), les deux supports et les deux résistances les plus proches, et la position dans le range 52 semaines. En densité compacte, le MACD et le range disparaissent. Un indicateur sans assez d’historique s’affiche « — ». La légende en micro rappelle la période et que seules les clôtures quotidiennes sont lues.

**Visuels des spécialistes.** Chaque spécialiste ajoute de lui-même un seul visuel à son analyse, sans que la demande en parle. Le visuel occupe au moins 6 colonnes et suit les règles des graphiques : grille 1 px Filet, graduations en 11 px Texte 3 en chiffres tabulaires, formats français par champ (« 6,1 % », « 29,4 », « 355,0 Md »). Les séries prennent les couleurs d’identité (`--series-1` à `--series-5`) dans l’ordre, avec une légende dès deux séries ; une seule série n’a pas de légende, le titre la nomme. La hausse et la baisse (`--up`, `--down`) n’apparaissent que si le modèle déclare un sens, et pour une seule série. Chaque marque a une infobulle qui nomme sa valeur. Un bouton « ⤢ » (Agrandir), à gauche de l’épinglage, ouvre le graphique dans une modale de 98 % de la largeur de la fenêtre, fond `--panel`, filet Filet fort, voile noir à 60 % : le graphique s’y étire, libellés compris. Échap, « × » ou un clic sur le voile la ferment. Le graphique de cours a le même bouton, comme les tableaux de valeurs (comparaison, screening, panier) : agrandis, ils montrent toutes leurs colonnes, même si la carte est compacte, et la modale défile si le tableau dépasse la hauteur. La modale ne grossit pas les textes : elle donne de la place, sur 98 % de la largeur de la fenêtre avec 16 px de marge sur les côtés, et ses indicateurs sur des colonnes de 180 px au moins. Une valeur d'indicateur trop longue passe à la ligne dans sa cellule.
- **Courbe** — lignes de 2 px ; repères en tirets Texte 3 avec leur libellé à droite, zones (RSI 70 à 100, 0 à 30) en aplat Filet.
- **Barres** — horizontales, une rangée par catégorie, barres de 10 px aux coins arrondis de 2 px, depuis l’axe 0 en Filet fort.
- **Nuage de points** — points de 9 px en `--series-2` cerclés de la couleur du panneau, étiquetés par leur ticker jusqu’à 15 points. Les quadrants sont deux lignes en tirets Filet fort (médianes ou seuils), et leurs quatre libellés en micro Texte 3 dans les coins.
- **Cascade** (pont DCF) — totaux pleins en Texte 2, apports en `--up`, retraits en `--down`, montant au-dessus de chaque barre, libellé sur deux lignes dessous.
- **Carte de chaleur** (sensibilité DCF) — cellules teintées à 28 % de `--up` ou `--down` selon la valeur par action face à la dernière clôture, rappelée en micro ; la case centrale (hypothèses retenues) a un filet Texte 1 ; une cellule sans valeur est vide et affiche « — ».
- **Carte de chaleur** (corrélations du panier) — une matrice symétrique de 10 × 10 au plus, les tickers en lignes et en colonnes. Chaque cellule est teintée de `--series-1` (corrélation positive) ou `--series-2` (négative), jusqu’à 28 % selon |ρ|. Ces couleurs ne jugent pas : une corrélation n’est ni bonne ni mauvaise. La valeur est écrite en chiffres tabulaires Texte 1 (« 0,62 »). La diagonale a un filet Texte 1. Une paire inconnue est vide et affiche « — ». La méthode et la fenêtre sont rappelées en micro sous la matrice (« Rendements quotidiens · 1 an »).
- **Tableau** — le tableau du Terminal, valeurs formatées par champ.

Au-dessus du DCF, ses indicateurs en paires empilées (valeur par action, potentiel, WACC, croissance terminale, marge) ; dessous, les justifications de l’agent en liste micro Texte 2. En micro aussi : « 40 valeurs sur 60 » quand les données sont tronquées, et « Non représentées : NVDA : P/E prévisionnel inconnu ». Sous chaque visuel, « Voir les données » (bouton discret, comme « Épingler ») déplie le tableau de ses valeurs ; il devient « Masquer les données ».

Un visuel construit à la volée porte, en tête, la pastille « Nouveau modèle » (cerclée en tirets, comme « Panier IA ») et le bouton « Garder dans la bibliothèque », qui devient « Dans la bibliothèque », inactif, une fois le modèle gardé. Le menu « Bibliothèque » de l’en-tête suit le panneau du menu Vues : un groupe par spécialiste, chaque modèle avec son titre puis, en micro, son type de visuel, « Gardé » s’il l’est et sa phrase d’usage. « Retirer » n’apparaît que sur les modèles gardés.

**Graphique de cours.** Une seule valeur : la ligne verte ou rouge selon la variation sur la période, comme sur la page d’une valeur. Plusieurs valeurs : les cours passent en base 100, et chaque série prend une couleur d’identité (`--series-1` à `--series-5`). Ces couleurs ne portent pas de jugement ; c’est la seule exception à la règle « la couleur signifie », et une légende nomme toujours chaque ticker avec sa variation.

## Points à vérifier

- [x] Confirmer que l’option `tnum` d’Archivo survit au service Google Fonts ; sinon, héberger la police soi-même. Résultat : la police est auto-hébergée (`@fontsource-variable/archivo`), et `tnum` ainsi que les axes de graisse et de chasse sont présents et vérifiés dans le navigateur.
- [ ] Tester le mode daltonisme : son orange `#F5A04A` est proche de l’ambre du consensus `#E9B35A`. L’échelle de connotation, verte et rouge, devra aussi avoir sa version daltonisme (jetons `--tone-*`).
- [ ] Remplacer les champs à compléter : nom de l’app, date de clôture, fournisseur de données. La date de clôture et le fournisseur (Yahoo Finance) sont faits. **Le nom de l’app reste provisoire** (« Fundamentals », défini dans `frontend/src/config.ts`).
- [x] Remplacer les données d’exemple (sociétés fictives) par le flux réel.
- [x] Vérifier sur les données réelles que chaque indice n’a qu’une devise de cotation, ce qu’impose la règle 2. Sinon, afficher la devise dans la cellule pour les exceptions. Résultat au 27/11/2026 : S&P 100 et Nasdaq 100 tout en USD, Euro Stoxx 50 tout en EUR, Nikkei 225 tout en JPY. **Le FTSE 100 a trois exceptions** : CPG.L et IHG.L en USD, MTLN.L en EUR. Il faudra afficher leur devise dans la cellule.
- [x] Les couleurs Marché (hausse / baisse) n’avaient pas de colonne dans le tableau. Résultat : elles colorent la colonne Var. j (variation du jour), avec la pastille teintée des mouvements de 3 % ou plus.
- [x] Espace fine du séparateur de milliers : Archivo n’a pas de glyphe pour U+202F (espace fine insécable), et le glyphe de secours est quasi invisible. On utilise donc U+2009 (espace fine), présente dans Archivo. Les cellules chiffrées sont en `nowrap`, l’espace reste donc insécable dans les faits.
- [x] En-têtes en capitales : l’unité est rendue hors capitales, pour que « GBp » (pence) ne s’affiche pas « GBP » (livres).
