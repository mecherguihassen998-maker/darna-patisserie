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

## Règles ajoutées en Phase 7 (paiement et livraison)

| Cas | Règle retenue | Pourquoi |
|---|---|---|
| Carte refusée | La commande **reste Validée** jusqu'à la fin des 15 minutes. Le client peut essayer une autre carte (nouvelle tentative, nouvelle clé d'idempotence), passer au paiement à la livraison, ou annuler. À la fin du délai, elle expire et le stock est libéré. | Un refus est souvent une faute de frappe ou un plafond : on ne fait pas tout recommencer au client. |
| Banque injoignable au moment de payer | La commande carte est annulée (stock libéré), les coffrets **reviennent dans le panier** et le paiement à la livraison est **déjà coché**, avec un message clair. | Le client ne perd ni son panier ni son adresse. |
| Disjoncteur | 5 échecs en 60 s : on n'appelle plus la banque pendant 30 s, puis un seul essai. | On répond tout de suite au client au lieu de le faire attendre 7 s. |
| Commande annulée, puis payée dans un autre onglet | Le paiement est noté `commande_annulee_a_rembourser` dans le journal : l'équipe rembourse. La commande reste annulée. | L'argent pris doit être rendu ; le stock est déjà reparti. |
| Adresse erronée | Le colis reste « Expédiée » ; l'atelier corrige l'adresse (tracée dans l'historique) et le livreur repasse. Ce passage ne compte pas dans les 2 absences. | Ce n'est pas la faute du client absent. |
| Refus du colis | Retournée tout de suite ; la réservation COD est libérée (rien n'a été facturé). | — |
| Livraison partielle | Commande Livrée, facture complète, puis **avoir partiel** pour les coffrets non livrés (TVA recalculée ligne par ligne). Les coffrets revenus scellés retournent en vente. Le livreur encaisse seulement le montant livré. | Une facture ne se modifie jamais : on corrige par avoir. |
| Changement avant expédition (COD) | Possible jusqu'à « En préparation » : réservation libérée, total recalculé, plafond COD revérifié, nouvelle réservation, tout en une transaction. Les prix figés restent ceux de la validation. | Tout ou rien : jamais de stock à moitié réservé. |
| Écart de caisse | Noté sur le passage du livreur et dans la caisse du jour ; **la facture ne change jamais**. | La facture dit ce qui est dû, la caisse dit ce qui est rentré. |
| Commandes suspectes ou répétées | **Score de risque transparent** (bonus) : +30 si 2 commandes COD annulées ou retournées, +25 si une autre commande à confirmer sur le même numéro en 24 h, +15 près du plafond, +15 compte créé moins d'1 h avant, +10 adresse très courte, −20 client déjà livré. Faible < 30 ≤ moyen < 60 ≤ élevé. | Le score aide l'agent au téléphone ; il n'annule jamais une commande tout seul. |
