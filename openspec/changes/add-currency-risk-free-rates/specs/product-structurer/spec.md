## ADDED Requirements

### Requirement: Taux sans risque par devise
Le taux sans risque d'un produit SHALL être celui de la devise de sa première valeur, le pence prenant le taux de la livre : Trésor américain proche de la maturité en USD, taux de dépôt de la BCE en EUR, taux interbancaire à 3 mois de l'OCDE en JPY, KRW, CHF, CAD, AUD, CNY, SEK, NOK et DKK, taux au jour le jour de l'OCDE en GBP et INR. Le libellé d'un taux mensuel de l'OCDE dit son pays et son mois. Sans taux suivi ou récupéré, le taux est de 3,0 % avec une note.

#### Scenario: Produit en wons
- **WHEN** un Phoenix porte sur ^KS11 et que le taux interbancaire à 3 mois de la Corée vaut 3,37 % en novembre 2026
- **THEN** le taux sans risque est de 3,37 %, avec le libellé « Taux interbancaire 3 mois de la Corée, nov. 2026 », et sans note de repli

#### Scenario: Cours en pence
- **WHEN** un produit porte d'abord sur une valeur du FTSE 100 cotée en GBp
- **THEN** le taux sans risque est le taux au jour le jour du Royaume-Uni

#### Scenario: Devise sans taux suivi
- **WHEN** un produit porte d'abord sur une valeur cotée en HKD
- **THEN** le taux sans risque est de 3,0 %, avec la note « Taux sans risque de repli à 3 % : pas de taux suivi pour la devise HKD »

#### Scenario: Taux pas encore récupéré
- **WHEN** un produit est en JPY et que le taux japonais n'a jamais été récupéré
- **THEN** le taux sans risque est de 3,0 %, avec une note qui dit que le taux interbancaire 3 mois du Japon est indisponible

## MODIFIED Requirements

### Requirement: Données de marché du produit
Le niveau initial SHALL être la dernière clôture de l'historique complet, la volatilité la volatilité 252 jours, le dividende le dividende retenu (`product-builder` : saisi, sinon l'estimation par les constituants pour un indice de l'application, sinon le rendement Yahoo, sinon 0), la corrélation celle du panier. Le taux sans risque est celui de la devise de la première valeur (« Taux sans risque par devise »).

#### Scenario: Corrélation inconnue
- **WHEN** une paire du panier compte moins de 60 rendements communs
- **THEN** aucune carte de produit n'est produite et la réponse nomme la paire et le motif

#### Scenario: Dividende saisi d'un indice
- **WHEN** un Phoenix porte sur ^STOXX50E avec un dividende saisi de 5 %
- **THEN** la simulation utilise un dividende de 5 % pour l'indice, et le coupon au pair diffère de celui calculé avec l'estimation par les constituants
