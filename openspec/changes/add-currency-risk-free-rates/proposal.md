# Proposal

## Why

Le taux sans risque d'un produit suit la devise de son premier sous-jacent, mais seuls deux taux sont suivis : le Trésor américain (USD) et le taux de dépôt de la BCE (EUR). Toute autre devise prend un taux de repli de 3 %, avec une note. Le structureur l'a vu sur un produit sur le KOSPI (« Taux sans risque de repli à 3 % : pas de taux suivi pour la devise KRW »). Le repli fausse aussi les produits sur le FTSE 100 et le Nikkei 225, deux indices de l'application : 3 % est loin du taux japonais (1,85 % en novembre 2026), et le coupon au pair d'un produit en JPY en est surestimé.

## What Changes

- Le taux sans risque est suivi pour dix devises de plus, depuis les séries mensuelles de l'OCDE publiées par FRED, la source des taux déjà suivis :
  - taux interbancaire à 3 mois pour JPY, KRW, CHF, CAD, AUD, CNY, SEK, NOK et DKK ;
  - taux au jour le jour pour GBP (la série à 3 mois s'arrête en janvier 2026, avec la fin du LIBOR) et INR (pas de série à 3 mois).
- Les cours en pence (`GBp`) prennent le taux de la livre.
- Le libellé du taux dit la série et son mois (« Taux interbancaire 3 mois du Japon, nov. 2026 ») : ces séries ont un mois de retard.
- Les séries sont récupérées avec les données macro (une fois par jour, une requête FRED à la fois), mais ne s'affichent pas dans l'onglet Macro.
- Les autres devises (HKD, TWD, etc., absentes de FRED) gardent le taux de repli de 3 %, avec sa note.

## Hors périmètre

- Une courbe de taux par maturité hors USD : un seul taux court par devise, comme pour l'euro.
- Un taux sans risque saisi par l'utilisateur.
- La réparation du téléchargement FRED : le 21 décembre 2026, le CSV de FRED refuse les connexions depuis le poste de travail (dernière récupération réussie le 15 décembre). Les nouveaux taux arrivent au premier rafraîchissement réussi ; d'ici là, le repli reste affiché.

## Capabilities

### New Capabilities

Aucune.

### Modified Capabilities

- `product-structurer` : « Données de marché du produit » (taux sans risque par devise), sur la version de `add-index-underlyings`, à archiver avant ce change.

## Impact

- Backend : `macro.py` (catalogue des taux), `refresh.py` (récupération avec les séries FRED), `basket_data.py` (`risk_free_rate`).
- Frontend : aucun changement ; le libellé et la note du taux sont déjà affichés dans le Résultat et le rapport.
- Données : onze séries FRED de plus par rafraîchissement macro (environ 11 s, une requête par seconde).
