# Règles du groupe — Darna Pâtisserie

> Livrable n°5. Règles fixées en Phase 0 (08/12/2026). Elles sont appliquées dans le code et vérifiées par les tests T1 à T18.

## Paiement par carte

| Règle | Valeur | Justification |
|---|---|---|
| Délai de paiement d'une commande carte | **15 minutes** après validation | Règle Darna Market : assez long pour payer, assez court pour ne pas bloquer un stock limité. |
| Au-delà du délai | Commande **Expirée** et stock **libéré** | Commande d'expiration planifiée, plus une vérification paresseuse à la lecture. |
| Paiement tardif (notification reçue après expiration) | **Réactivation si le stock est encore disponible** (re-réservation, puis Payée). **Sinon, remboursement automatique** et la commande reste Expirée. | Équitable pour le client, et chaque cas est démontrable. |

## Paiement à la livraison (COD)

| Règle | Valeur | Justification |
|---|---|---|
| Montant maximum en COD | **300,000 TND** (TTC, livraison comprise) | Couvre 2 ou 3 coffrets et limite l'argent liquide transporté par le livreur. Au-delà, seul le paiement par carte est proposé. |
| Zones COD | **Les 24 gouvernorats**, répartis en 3 zones tarifaires | Les pâtisseries sèches se conservent pendant le transport. |
| Appels de confirmation avant annulation | **3 appels sans réponse**, puis annulation automatique et stock libéré | Pratique courante du e-commerce tunisien. |
| Client absent à la livraison | **2 tentatives**, puis la commande passe à Retournée | Norme des transporteurs, compatible avec la conservation du produit. |

### Zones de livraison (frais à confirmer en Phase 3)

| Zone | Gouvernorats | Frais proposés |
|---|---|---|
| Z1 Grand Tunis | Tunis, Ariana, Ben Arous, Manouba | 7,000 TND |
| Z2 Côte | Nabeul, Bizerte, Sousse, Monastir, Mahdia, Sfax, Zaghouan | 9,000 TND |
| Z3 Intérieur et Sud | Béja, Jendouba, Le Kef, Siliana, Kairouan, Kasserine, Sidi Bouzid, Gafsa, Tozeur, Kébili, Gabès, Médenine, Tataouine | 12,000 TND |

## Stock

- Le panier ne réserve rien.
- Le stock est réservé à la validation de la commande. La réservation est **atomique** et le stock ne descend jamais sous 0.
- Le stock est décrémenté définitivement à la confirmation du paiement par carte (notification du serveur), ou à la livraison encaissée pour une commande COD.
- Il est libéré en cas d'expiration, d'annulation, de refus ou de non-confirmation après 3 appels.
- Lors d'un retour, il n'est remis en stock que si le coffret est **scellé et intact**.

## Facturation

- Les montants sont stockés en **millimes (entiers)** et affichés avec 3 décimales.
- La TVA est calculée par taux, ligne par ligne, puis arrondie, et HT + TVA = TTC. Les taux seront fixés en Phase 3.
- La facture est émise à la confirmation du paiement pour la carte, et à la livraison encaissée pour le COD.
- La numérotation est continue, sans trou ni doublon. Une annulation ou un retour donne lieu à un **avoir** : une facture n'est jamais supprimée.
