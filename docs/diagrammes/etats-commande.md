# Diagramme d'états de la commande (livrable 1)

Source de vérité : la table `TRANSITIONS` dans `apps/commandes/etats.py`. Le test `MachineAEtatsTests` vérifie que **toute** paire absente de cette table est refusée, et chaque refus est enregistré dans `JournalTransition`.

## Paiement par carte (passerelle simulée, niveau A)

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Panier
    Panier --> Validee : valider (réserve le stock, fige le total, délai 15 min)
    Validee --> Payee : webhook « payé » signé (consomme le stock, émet la facture)
    Validee --> Expiree : délai dépassé (libère le stock)
    Validee --> Annulee : client ou admin (libère le stock)
    Expiree --> Payee : paiement tardif, stock encore disponible (réserve puis consomme, facture)
    Expiree --> Remboursee : paiement tardif, stock épuisé
    Payee --> EnPreparation
    Payee --> Annulee : avoir, remise en stock si intact
    EnPreparation --> Expediee
    EnPreparation --> Annulee : avoir, remise en stock si intact
    Expediee --> Livree
    Expediee --> Retournee : avoir, remise en stock si intact
    Livree --> Retournee : avoir, remise en stock si intact
    Annulee --> [*]
    Retournee --> [*]
    Remboursee --> [*]
```

## Paiement à la livraison (COD, plafond 300 TND)

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Panier
    Panier --> AConfirmer : valider (réserve le stock, fige le total, ≤ 300 TND)
    AConfirmer --> EnPreparation : appel de confirmation réussi
    AConfirmer --> Annulee : 3 appels sans réponse ou refus (libère le stock)
    EnPreparation --> Expediee : bon de livraison imprimé
    EnPreparation --> Annulee : libère le stock
    Expediee --> Livree : montant encaissé (consomme le stock, émet la facture)
    Expediee --> Retournee : 2 tentatives échouées (libère le stock, pas de facture)
    Livree --> Retournee : avoir, remise en stock si intact
    Annulee --> [*]
    Retournee --> [*]
```

## Lecture

| Statut | Stock | Facture |
|---|---|---|
| Panier | rien n'est réservé | — |
| Validée / À confirmer | réservé (`stock_reserve`) | — |
| Payée (carte) / Livrée (COD) | consommé | émise, numéro continu `F-AAAA-NNNNNN` |
| Annulée / Retournée après facture | remis si le colis est intact | avoir `AV-AAAA-NNNNNN`, jamais de suppression |
| Expirée / Annulée avant paiement | libéré | — |
