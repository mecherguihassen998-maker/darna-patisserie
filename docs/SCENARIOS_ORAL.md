# Scénarios S1 à S15 et passe de sécurité — Darna Pâtisserie

> Phase 8, le 08/12/2026, sur le serveur local (niveau H0). Statuts : **OK**, **Partiel**, **KO**, **Non testé**. On écrit ce qu'on a vu, pas ce qu'on espère.
>
> La numérotation S1 à S15 reprend, dans l'ordre, le périmètre fonctionnel du cahier des charges. Si la fiche d'entretien numérote autrement, seul le numéro change.

| N° | Scénario | Statut | Preuve | Remarque |
|---|---|---|---|---|
| S1 | Catalogue et fiche produit, utilisables sans aide | OK | `catalogue.tests.BoutiqueTests`, captures `phase5-*` | Filtres par occasion et par type, pagination par 24. |
| S2 | Panier : ajouter, changer la quantité, retirer | OK | `commandes.tests_parcours.PanierTests`, `tests_mouvement` | Marche aussi sans JavaScript. |
| S3 | Commande et page de confirmation | OK | `PasserCommandeTests`, `t01`, `t14` | 3 étapes sur une page, frise de suivi. |
| S4 | Compte : inscription, connexion, déconnexion, mot de passe oublié | OK | `comptes.tests` (17 tests) | Déconnexion en POST seulement ; même message que le compte existe ou non. |
| S5 | Panier, cas limites : quantité > stock, 0 ou négatif, panier vide, produit épuisé | OK | `test_quantite_plafonnee_au_stock`, `test_produit_epuise_refuse`, `test_panier_vide_refuse`, T17 | Une quantité ≤ 0 retire la ligne ; jamais de stock négatif. |
| S6 | Zones et frais de livraison, total recalculé | OK | `test_validation_cod_reserve_le_stock…` (98 TND = 2 × 45 + 7 + 1) | Le total est recalculé au serveur, le navigateur ne fait qu'afficher. |
| S7 | Paiement par carte (passerelle de test) | OK | T1 à T11 (`docs/TESTS_PAIEMENT.md`) | Signature HMAC, idempotence, rejeu, panne, rapprochement. |
| S8 | Paiement à la livraison, du premier appel à la caisse | OK | T12 à T16 | Avec livraison partielle, adresse erronée, changement avant expédition, score de risque. |
| S9 | Back-office : produits, prix, commandes, clients, appels, caisse ; refusé sans connexion | OK | admin `/gestion/`, atelier `/atelier/`, `noyau.tests_securite.AccesTests` | Un client connecté n'entre pas non plus. |
| S10 | Import CSV : clé SKU unique, simulation, rapport des lignes refusées, mise à jour | OK | `catalogue.tests.ImportCatalogueTests` (12 tests), `docs/IMPORT_CSV.md` | — |
| S11 | Pages légales et contact | OK | `/conditions-generales-de-vente/`, `/mentions-legales/`, `/confidentialite/`, `/contact/` | Le contact est limité en nombre d'envois. |
| S12 | Parfait sur mobile | Partiel | Mesure automatique à 390 px sur 23 pages (clients et atelier) : 3 débordements trouvés et corrigés | Vérifié dans un navigateur émulé, **pas encore sur un vrai téléphone** : à faire en Phase 9 sur le site en ligne. |
| S13 | Bandeau « Site pédagogique — aucun paiement réel » visible | OK | en haut de chaque page ; bandeau jaune sur la page de la banque | — |
| S14 | Factures et avoirs | OK | `facturation.tests`, `t18-facture.png`, avoir partiel en T14 | PDF par « Imprimer → Enregistrer au format PDF ». |
| S15 | Sécurité (voir ci-dessous) | Partiel | `noyau.tests_securite` | HTTPS : **Non testé** tant que le site n'est pas en ligne (Phase 9). |

## Passe de sécurité

| Point | Statut | Comment on l'a vérifié |
|---|---|---|
| Back-office refusé sans connexion | OK | `/gestion/…` et `/atelier/…` redirigent vers la connexion (test sur 6 adresses) ; un client connecté est refusé aussi. |
| Pages client et commandes d'un autre | OK | Payer, annuler ou voir la facture de la commande d'un autre : 404 (test). |
| Aucun secret dans Git | OK | Historique complet scanné (6 commits) : aucun fichier `.env`, base, CSV client ou clé ; aucune des valeurs du `.env` local n'apparaît dans l'historique. `.env`, `db.sqlite3` et `data/clients/` sont ignorés (test). |
| Secrets dans l'environnement | OK | `SECRET_KEY`, `PASSERELLE_CLE_API`, `PASSERELLE_SECRET_WEBHOOK` sans valeur par défaut : le site refuse de démarrer sans eux. `.env.example` les liste vides. |
| CSRF sur chaque formulaire | OK | Avec un client qui applique le CSRF : ajout au panier, commande, payer, annuler, déconnexion et page de la banque répondent 403 sans jeton. Seuls l'API de la banque (clé) et le webhook (signature HMAC) en sont exemptés, car ce sont des appels de serveur à serveur sans cookie. |
| Limitation des essais | OK | Connexion (5 par compte, 20 par IP / 15 min), mot de passe oublié (5 / h), paiement (10 ouvertures / 15 min par compte), page de la banque (10 cartes inconnues / 10 min par IP), webhook (30 rejets / 10 min par IP → 429). |
| DEBUG coupé en production | OK | `DEBUG` vaut `False` si la variable manque ; une 404 sans DEBUG ne montre ni trace ni configuration (test). |
| `manage.py check --deploy` | OK, 1 avertissement voulu | Avec `DEBUG=False` et `SECURE_SSL=True` : seul `SECURE_HSTS_PRELOAD` est signalé. On ne l'active pas : l'inscription au préchargement des navigateurs est presque impossible à annuler, ce qui n'a pas de sens pour un domaine de projet de cours. |
| Numéro de carte | OK | Jamais vu par la boutique ; la banque garde 4 chiffres ; aucun nombre de 12 à 19 chiffres dans les notifications, le journal et les tentatives (test). |
| HTTPS | Non testé | Activé par `SECURE_SSL=True` (redirection, HSTS, cookies sécurisés) : à vérifier en ligne en Phase 9. |
