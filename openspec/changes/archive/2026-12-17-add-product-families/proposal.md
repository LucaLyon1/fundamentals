# Proposal

## Why

Le sous-onglet Produit ne propose que deux autocalls (Phoenix et Athena), alors que le structureur vend aussi des produits de rendement sans rappel, des produits à capital protégé et des produits de participation. Le moteur sait déjà calculer la reverse convertible à barrière et la note à capital protégé, mais seulement derrière le Terminal, en pause. On range les mécanismes en trois familles, celles des cartes européenne (EUSIPA) et suisse (SSPA) des produits structurés, et on complète chaque famille par le produit le plus courant qui y manque.

## What Changes

- Le choix du mécanisme du formulaire se fait en deux temps : la **famille** (Rendement, Protection, Participation), puis le **produit** de la famille.
  - Rendement : Autocall Phoenix, Athena, Reverse convertible à barrière, Discount.
  - Protection : Capital protégé, Shark fin.
  - Participation : Bonus.
- La **reverse convertible à barrière** et la **note à capital protégé**, déjà calculées par le moteur, entrent dans le formulaire.
- Trois nouveaux mécanismes :
  - **Discount** : on achète la valeur sous son cours et on reçoit à l'échéance sa performance plafonnée au cap.
  - **Bonus** : à l'échéance, au moins le niveau bonus si la barrière n'a jamais été touchée, sinon la performance ; plafonné au cap.
  - **Shark fin** : capital protégé au plancher, participation à la hausse jusqu'à une barrière désactivante ; au-delà, un coupon fixe (rebate) remplace la participation.
- Chaque mécanisme a une **mesure au pair**, le nombre que le structureur cherche :
  - le coupon annuel pour Phoenix, Athena et reverse convertible ;
  - la participation pour le capital protégé et le shark fin ;
  - le **prix juste** en % du niveau initial pour le discount et le bonus, affiché avec sa décote (ou sa prime).
- Les sous-onglets et le rapport qui supposent un coupon suivent la mesure du mécanisme :
  - la matrice de sensibilité et la convergence du Monte Carlo ;
  - la ligne « au pair » de la Comparaison ;
  - « Coupon si ajoutée » des suggestions ;
  - les paramètres, la garde, la simulation, le nom de fichier et la comparaison à des placements simples du rapport.
- Les cinq nouveaux mécanismes n'ont qu'une observation, l'échéance (la reverse convertible garde sa fréquence de coupon). Leur échéancier n'a donc qu'une ligne, et leur durée de vie espérée est la maturité.

## Hors périmètre

- Les produits à levier (warrants, turbos, certificats à knock-out ou à levier constant) : ce sont des produits de bourse, détenus quelques jours, sans rapport client.
- Le range accrual : il est surtout adossé aux taux en France, que l'application ne couvre pas, et le moteur n'a pas de pas journalier.
- Un constructeur de payoff générique, qui combinerait librement coupon, rappel, protection et participation.
- Twin-win, outperformance, airbag et autres variantes de participation ou de protection.
- Les sous-jacents de taux et les indices à décrément.
- Le Terminal (en pause) : il garde ses quatre mécanismes, et les nouveaux ne sont pas reconnus dans une demande en langage naturel ni dans la carte « Le produit en clair ».
- Le pricer inverse, retiré à la demande du structureur.
- Le cap facultatif : discount et bonus ont toujours un cap.

## Capabilities

### New Capabilities

- `product-mechanisms` : familles des mécanismes, paiements du discount, du bonus et du shark fin, mesure au pair de chaque mécanisme.

### Modified Capabilities

- `product-builder` :
  - mécanisme choisi par famille puis par produit, avec les paramètres propres à chaque mécanisme et leurs bornes ;
  - résultat exprimé dans la mesure du mécanisme ;
  - échéancier réduit à l'échéance pour les mécanismes sans observation intermédiaire.
- `product-sensitivity` : icônes selon les paramètres du mécanisme ; les cases donnent la mesure au pair.
- `product-diagnosis` : indicateurs et échéancier des mécanismes sans rappel ni coupon.
- `product-monte-carlo` : convergence de la mesure au pair ; indicateurs selon le mécanisme.
- `product-comparison` : ligne « Au pair » dans la mesure de chaque colonne.
- `product-report` : garde, paramètres, simulation et nom du fichier pour chaque mécanisme.
- `report-benchmark` : produit pris à sa mesure au pair, prix juste compris.
- `underlying-suggestions` : « Coupon si ajoutée » devient la mesure du mécanisme si la valeur est ajoutée.

## Impact

- Backend :
  - `structurer.py` : nouveaux archétypes et champs, paiements, sous-pas d'une barrière observée en continu sans fréquence, maximum courant pour le shark fin, statistiques par mesure ;
  - `product_service.py` : mécanismes du formulaire, validation, configuration ;
  - `product_analytics.py` : mesure `discount`, paramètres de lignes de la grille ;
  - `product_report.py`, `main.py` (validation de la sensibilité).
- Frontend :
  - `api.ts`, `product.ts`, `StructuringPage.tsx` (famille, produit, champs, résultat) ;
  - `ProductDiagnosis.tsx`, `MonteCarloPanel.tsx`, `ProductComparison.tsx`, `ProductSuggestions.tsx`, la matrice de sensibilité.
- API : `POST /api/products/price` et les endpoints du produit acceptent les nouveaux archétypes et champs ; la configuration du produit rend les valeurs par défaut des sept mécanismes. Aucun changement incompatible : un produit conservé dans le navigateur reste valide.
- Aucune nouvelle dépendance.
