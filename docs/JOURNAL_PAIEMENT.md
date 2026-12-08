# Journal des paiements — extrait

> Généré le 08/12/2026 à 19:41 par `python manage.py extraire_journal_paiement`.
> Une ligne par notification reçue (ou par rapprochement), acceptée ou rejetée. Le journal ne contient
> jamais de numéro de carte, ni de secret, ni la signature : seulement l'identifiant de l'événement,
> la référence, le montant reçu, le résultat et un code de motif.

| Reçue le | Source | Événement | Référence | Type | Montant reçu | Résultat | Motif | Statut après |
|---|---|---|---|---|---|---|---|---|
| 08/12 19:40:06 | notification | `evt_9ab2486c2df937b59dce` | DAR-RMM3KL | paiement.accepte | 48,500 TND | Acceptée et appliquée | `paiement_accepte` | payee |
| 08/12 19:40:04 | notification | `evt_5ed36069d6ed15bc828e` | DAR-RMM3KL | paiement.refuse | 48,500 TND | Acceptée et appliquée | `paiement_refuse` | validee |

## Codes de motif

| Code | Sens |
|---|---|
| `paiement_accepte` | Signature, référence, paiement, montant et devise vérifiés : commande Payée, stock sorti, facture émise. |
| `paiement_refuse` | La banque a refusé la carte : la commande reste Validée jusqu'à la fin du délai. |
| `deja_traite` | Même événement reçu une deuxième fois (rejeu) : rien ne change. |
| `commande_deja_payee` | La commande était déjà payée (autre notification ou rapprochement). |
| `paiement_tardif_reactive` / `paiement_tardif_rembourse` | Paiement reçu après expiration : réactivée si stock, sinon remboursée. |
| `commande_annulee_a_rembourser` | Paiement reçu pour une commande annulée : remboursement à faire. |
| `signature_absente` / `signature_invalide` / `horodatage_hors_delai` | Rejet ; l'appelant reçoit seulement « Requête refusée. ». |
| `reference_inconnue` / `paiement_inconnu` / `montant_incorrect` / `devise_incorrecte` | Rejet après signature valide. |
