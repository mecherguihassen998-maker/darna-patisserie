# Choix du niveau de paiement par carte

## Les trois niveaux

| Niveau | Ce que c'est | Ce qu'il faut |
|---|---|---|
| **A · Passerelle simulée** | Une « banque » écrite par nous, séparée de la boutique, qui se comporte comme une vraie : page de paiement hébergée, clé d'API, notification signée, cartes de test. | Rien d'extérieur. |
| **B · Vraie passerelle en mode test** | Le bac à sable d'un prestataire réel (par exemple Konnect ou Paymee en Tunisie, Stripe ailleurs). Mêmes principes, mais l'API et la page sont les siennes. | Un compte marchand de test, ses clés, et souvent une entreprise déclarée. |
| **C · Paiement réel** | Le même prestataire en production : de l'argent bouge vraiment. | Un contrat marchand, un registre de commerce, un matricule fiscal, une conformité PCI-DSS côté prestataire. |

## Notre choix : niveau A

**Pourquoi :**
- **Tout est démontrable à l'oral.** Nous pouvons montrer, sur la même machine, la page de la banque, la notification signée qui arrive, une signature falsifiée refusée, une notification rejouée ignorée, une banque en panne. Chez un vrai prestataire, plusieurs de ces cas ne se déclenchent pas à la demande.
- **Aucune dépendance extérieure le jour de la présentation.** Pas de compte marchand à ouvrir, pas de clé qui expire, pas de bac à sable en maintenance.
- **Les règles de sécurité sont les mêmes qu'au niveau B.** La boutique ne voit jamais la carte (elle est saisie sur la page de la banque), ne marque une commande payée que sur la notification serveur à serveur, vérifie la signature HMAC-SHA256 en temps constant, l'horodatage, la référence, le montant au millime et la devise, et ignore les rejeux. Passer au niveau B ne changerait que le module `apps/paiement/client.py` (la couche qui traduit les réponses de la banque).
- **Le projet est pédagogique** : la boutique n'a ni registre de commerce ni matricule fiscal, ce qu'exigent les niveaux B (souvent) et C (toujours).

**Les limites, dites honnêtement :**
- Personne d'extérieur n'a audité notre « banque » : elle prouve que la boutique applique les bonnes règles, pas qu'un vrai prestataire accepterait notre intégration telle quelle.
- La banque et la boutique tournent sur le même serveur et la même base : une vraie panne réseau entre deux entreprises est imitée (disjoncteur, délais, transport en mémoire dans les tests), pas vécue.
- Aucun 3-D Secure, aucun remboursement automatique côté banque : un paiement arrivé trop tard est noté « à rembourser » dans le journal, le remboursement reste manuel.
- Un bandeau « Site pédagogique : aucun paiement réel » est affiché sur chaque page pour que personne ne s'y trompe.

**Pour passer au niveau B :** réécrire `apps/paiement/client.py` pour l'API du prestataire, remplacer la vérification de signature par la sienne dans `apps/paiement/services.py`, et mettre ses clés de test dans `PASSERELLE_CLE_API` et `PASSERELLE_SECRET_WEBHOOK`. Le reste (états de commande, stock, factures, journal) ne bouge pas.
