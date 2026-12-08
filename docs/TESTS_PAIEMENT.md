# Tests de paiement T1 à T18 — Darna Pâtisserie

> Livrable n°2. Phase 8, le 08/12/2026. Chaque test est **automatisé** (`python manage.py test`, 168 tests, tous verts) et, quand c'est visible à l'écran, **rejoué à la main** sur le serveur local avec une capture numérotée dans `docs/captures/`.
>
> **À noter :** la liste T1 à T18 ci-dessous a été construite à partir du cahier des charges (carte, COD, stock, facture). Si la fiche du cours numérote les tests autrement, seule la colonne « N° » change : les preuves restent les mêmes.

Les tests automatisés appellent les **vraies** vues de la banque simulée et le **vrai** webhook de la boutique, avec la vraie signature : seul le réseau est remplacé par un client en mémoire (`apps/noyau/essais.py`). Aucun test ne touche Internet.

| N° | Scénario | Attendu | Observé | Test automatisé | Capture |
|---|---|---|---|---|---|
| T1 | Carte 4242 4242 4242 4242 | Payée sur notification serveur ; stock sorti ; une facture | ✅ OK : Payée, stock 3 → réservé 0, facture F-2026-000001 | `paiement.tests.CarteAccepteeTests.test_4242_payee_stock_sorti_facture_unique` | `t00-page-de-la-banque.png`, `t01-carte-acceptee.png` |
| T2 | Carte 4000 0000 0000 0002 | Refus clair ; rien débité ; commande toujours Validée, stock réservé ; on peut réessayer | ✅ OK : « La banque a refusé la carte. », boutons Réessayer / Livraison / Annuler | `CarteRefuseeTests.test_4000_refusee_la_commande_reste_validee`, `test_apres_un_refus_une_autre_carte_ouvre_une_nouvelle_tentative` | `t02-carte-refusee.png` |
| T3 | Double clic sur « Payer » | Une seule session, une seule transaction | ✅ OK : même URL de paiement, 1 tentative, 1 paiement banque | `IdempotenceEtRejeuTests.test_double_clic_sur_payer_une_seule_transaction`, `test_la_banque_renvoie_la_meme_session_pour_la_meme_cle` | `t03-une-transaction-par-tentative.png` |
| T4 | Notification rejouée | Ignorée, rien ne change, toujours 1 facture | ✅ OK : ligne « Ignorée (déjà traitée) » dans le journal | `test_rejouer_la_notification_ne_change_rien` | `t04-t05-t06-journal.png` |
| T5 | Signature fausse | 400 « Requête refusée. » sans détail ; journalisé `signature_invalide` | ✅ OK (envoyé avec `curl`) | `WebhookTests.test_signature_invalide_refusee_sans_explication`, `test_horodatage_trop_ancien_refuse` | `t04-t05-t06-journal.png` |
| T6 | Signature valide mais montant, devise, référence ou paiement faux | Rejet, commande inchangée | ✅ OK : `montant_incorrect`, `devise_incorrecte`, `reference_inconnue`, `paiement_inconnu` | `test_montant_devise_reference_paiement_verifies` | `t04-t05-t06-journal.png` |
| T7 | Page de retour sans notification | La page attend (« Vérification en cours ») et ne paie pas ; le rapprochement paie | ✅ OK | `RetourEtRapprochementTests.test_la_page_de_retour_n_ecrit_rien_et_le_rapprochement_paie` | — (test seulement) |
| T8 | Pas de paiement en 15 min | Expirée, stock libéré (commande planifiée **et** vérification à la lecture) | ✅ OK après correction : la page de commande n'appliquait pas la vérification à la lecture (corrigé en Phase 8, test ajouté) | `commandes.tests.CycleCarteTests.test_expiration_libere_le_stock`, `test_verification_paresseuse_a_la_lecture`, `paiement.tests…test_la_confirmation_affiche_une_commande_echue_comme_expiree` | `t08-expiree.png` |
| T9 | Paiement tardif, stock encore là | Réactivée → Payée | ✅ OK | `CycleCarteTests.test_paiement_tardif_reactive_si_stock_disponible`, rapprochement de T7 | — |
| T10 | Paiement tardif, stock parti | Remboursée | ✅ OK | `test_paiement_tardif_stock_parti_rembourse`, `test_paiement_tardif_rembourse_si_stock_epuise` | — |
| T11 | Banque en panne | Message clair, panier gardé, COD coché ; disjoncteur après 5 échecs | ✅ OK (panne simulée par l'interrupteur de l'admin de la banque) | `PanneEtDisjoncteurTests` (4 tests) | `t11-banque-en-panne.png` |
| T12 | COD au-delà de 300 TND | Refus avec le montant et l'alternative carte ; rien réservé | ✅ OK : « limité à 300,000 TND. Votre commande fait 328,000 TND » | `ValidationTests.test_cod_au_dessus_du_plafond_est_refuse_sans_rien_reserver`, `test_plafond_cod_affiche_l_erreur_sans_rien_valider` | `t12-plafond-cod.png` |
| T13 | COD : 3 appels sans réponse | Annulée automatiquement, stock libéré | ✅ OK | `livraison.tests.AppelsTests.test_trois_appels_sans_reponse_annulent_et_liberent` | `t13-trois-appels.png` |
| T14 | COD livré et encaissé | Livrée, stock sorti, facture émise à l'encaissement | ✅ OK | `LivraisonTests.test_livree_encaissee_facture_emise_stock_sorti`, `AtelierTests.test_parcours_complet_depuis_l_atelier` | `t14-cod-livree-encaissee.png` |
| T15 | Client absent 2 fois ; refus du colis | Retournée, réservation libérée, pas de facture | ✅ OK | `test_absent_deux_fois_retournee_reservation_liberee`, `test_refus_du_colis` | `t15-absent-deux-fois.png` |
| T16 | Caisse du soir avec un écart | Écart affiché ; facture inchangée | ✅ OK : −2,000 TND affiché, facture à 32,000 TND | `CaisseTests.test_rapport_par_livreur_avec_ecart`, `test_ecart_de_caisse_ne_change_pas_la_facture` | `t16-caisse-ecart.png` |
| T17 | Deux acheteurs, dernier coffret | Un seul gagnant ; l'autre a un message clair ; stock jamais négatif | ✅ OK avec **deux navigateurs** (Playwright, deux contextes) sur SQLite. ⚠️ Version parallèle sur PostgreSQL : **Non testé** en local (pas de base PostgreSQL ici) ; à lancer en Phase 9 avec `DATABASE_URL` | `commandes.tests.ValidationTests.test_dernier_article_un_seul_gagnant`, `ConcurrenceDernierArticleTests` (PostgreSQL) | `t17-navigateur-a-gagne.png`, `t17-navigateur-b-refuse.png` |
| T18 | Facture et données sensibles | Numéros continus, HT + TVA + timbre = TTC, avoir sur retour, jamais de numéro de carte stocké | ✅ OK | `facturation.tests` (7 tests), `WebhookTests.test_aucun_numero_de_carte_stocke_nulle_part` | `t18-facture.png` |

## Ce qui a été corrigé pendant ces tests

1. **T8** : la page de confirmation et la liste « Mon compte » ne lançaient pas la vérification d'expiration à la lecture : une commande échue s'affichait « Validée ». Corrigé, test ajouté.
2. **T17** : le message du perdant disait « Il ne reste que 0 … ». Il dit maintenant que le coffret vient d'être épuisé et quoi faire.
3. **Atelier** : les formulaires d'action ne s'affichaient pas (le gabarit appelait la classe `Statut` au lieu de lire ses valeurs). Corrigé, test ajouté.

## Rejouer les tests

```powershell
.venv\Scripts\python manage.py test
```

Pour T17 en parallèle réel : `DATABASE_URL=postgres://…` puis `python manage.py test apps.commandes.tests.ConcurrenceDernierArticleTests`.
