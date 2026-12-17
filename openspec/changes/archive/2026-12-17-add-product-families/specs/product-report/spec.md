# Spec Delta

## MODIFIED Requirements

### Requirement: Page de garde
La première page SHALL porter seule, de haut en bas : le nom de l'application « Fundamentals », « Structured Products », le titre « Product Analyzer Report », les tickers séparés par des points, le titre du produit (mécanisme, mode de panier et sous-jacents par leur nom), la ligne des termes, la date de génération, celle des données et « Confidentiel ». Sans logo. La ligne des termes SHALL donner la maturité, puis la fréquence s'il y en a une, puis les niveaux du mécanisme : rappel, coupon et protection ; plancher ; barrière désactivante et rebate ; cap ; barrière du bonus et bonus.

#### Scenario: Garde d'un Phoenix
- **WHEN** le rapport d'un Phoenix worst-of trimestriel de 3 ans, protection 60 %, sur ASML.AS (« ASML Holding N.V. ») et SAP.DE (« SAP SE ») est généré le 11 décembre 2026 sur des clôtures du 10
- **THEN** la garde porte « Fundamentals », « Structured Products », « Product Analyzer Report », « ASML.AS • SAP.DE », « Autocall Phoenix worst-of sur ASML Holding N.V. et SAP SE », « 3 ans | Trimestrielle | Rappel 100 % | Coupon 70 % | Protection 60 % », « 11 décembre 2026 » et « Données au 10 décembre 2026 »

#### Scenario: Garde d'un shark fin
- **WHEN** le rapport d'un shark fin de 3 ans, plancher 100 %, barrière désactivante 130 % et rebate 5 % est généré
- **THEN** la ligne des termes est « 3 ans | Capital protégé à 100 % | Désactivation 130 % | Rebate 5 % »

### Requirement: Paramètres du rapport
La partie Paramètres et diagnostic SHALL commencer par une grille de tous les paramètres du produit, dont la dégressivité et sa fréquence pour un autocall, puis la mesure de référence du mécanisme : le coupon (au pair, ou saisi avec le coupon au pair à côté), la participation au pair, ou le prix juste avec sa décote ou sa prime.

#### Scenario: Coupon saisi
- **WHEN** l'utilisateur a saisi un coupon de 8 % par an
- **THEN** la grille donne le coupon de 8 % par an et, à côté, le coupon au pair

#### Scenario: Prix juste d'un discount
- **WHEN** le rapport d'un discount au prix juste de 92,00 % est généré
- **THEN** la grille donne la maturité, le cap, puis le prix juste de 92,00 % et la décote de 8,00 %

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

### Requirement: Nom du fichier
Le fichier SHALL s'appeler `<Mécanisme>_<tickers séparés par des tirets>_<date de génération AAAA-MM-JJ>.pdf`, sans espace ni accent. Le mot du mécanisme est `Phoenix`, `Athena`, `ReverseConvertible`, `CapitalProtege`, `SharkFin`, `Discount` ou `Bonus`.

#### Scenario: Nom d'un Phoenix
- **WHEN** le rapport d'un Phoenix sur ASML.AS, SAP.DE et MC.PA est généré le 11 décembre 2026
- **THEN** le fichier s'appelle `Phoenix_ASML.AS-SAP.DE-MC.PA_2026-12-11.pdf`

#### Scenario: Nom d'un shark fin
- **WHEN** le rapport d'un shark fin sur TTE.PA est généré le 17 décembre 2026
- **THEN** le fichier s'appelle `SharkFin_TTE.PA_2026-12-17.pdf`
