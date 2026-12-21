## MODIFIED Requirements

### Requirement: Données de marché du produit
Le niveau initial SHALL être la dernière clôture de l'historique complet, la volatilité la volatilité 252 jours, le dividende le dividende retenu (`product-builder` : saisi, sinon l'estimation par les constituants pour un indice de l'application, sinon le rendement Yahoo, sinon 0), la corrélation celle du panier. Le taux sans risque suit la devise de la première valeur : Trésor américain proche de la maturité en USD, taux de dépôt de la BCE en EUR, sinon 3,0 % avec une note.

#### Scenario: Corrélation inconnue
- **WHEN** une paire du panier compte moins de 60 rendements communs
- **THEN** aucune carte de produit n'est produite et la réponse nomme la paire et le motif

#### Scenario: Dividende saisi d'un indice
- **WHEN** un Phoenix porte sur ^STOXX50E avec un dividende saisi de 5 %
- **THEN** la simulation utilise un dividende de 5 % pour l'indice, et le coupon au pair diffère de celui calculé avec l'estimation par les constituants
