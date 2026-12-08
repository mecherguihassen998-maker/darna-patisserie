# Préparation de l'oral

Chaque réponse a deux niveaux : **l'essentiel** (30 secondes, à dire tel quel) et **si on creuse** (les détails à sortir seulement si le prof relance). Les preuves (tests, captures, fichiers) sont citées pour pouvoir les montrer.

---

## 1. Où est la base, et que contient-elle ?

**L'essentiel.** En ligne, la base est une base **PostgreSQL chez Neon**, à Francfort, séparée du serveur Render. Le serveur ne la connaît que par sa chaîne de connexion, rangée dans la variable secrète `DATABASE_URL`. En local, c'est un fichier SQLite. Elle contient le catalogue et son stock, les clients, les commandes avec leurs lignes et leur historique, les factures et avoirs, les tentatives de paiement et le journal des paiements, les appels et passages du livreur.

**Si on creuse.**
- Pourquoi pas sur le serveur : le disque d'un service Render gratuit est effacé à chaque déploiement. Une base SQLite y perdrait les commandes.
- Les tables par domaine :
  - `catalogue` : coffrets (prix TTC en millimes, taux de TVA, **stock disponible** et **stock réservé**), occasions, types, historique des imports CSV ;
  - `comptes` : clients (connexion par e-mail) ;
  - `commandes` : commande (statut, mode de paiement, adresse, totaux figés), lignes (libellé et prix **copiés** au moment de la commande), journal de chaque changement de statut ;
  - `facturation` : factures, lignes de facture, avoirs, compteur de numéros ;
  - `paiement` : tentatives de paiement, journal des notifications reçues ;
  - `livraison` : zones, 24 gouvernorats et frais, appels de confirmation, passages du livreur, remises de caisse ;
  - `passerelle` : la banque simulée (ses paiements, ses notifications).
- Ce qu'elle ne contient **jamais** : un numéro de carte. La carte est saisie sur la page de la banque ; un test vérifie qu'aucun champ de la boutique ne peut en contenir.
- L'argent est stocké en **entiers de millimes** (1 TND = 1000 millimes), jamais en nombres à virgule : pas d'erreur d'arrondi.
- Preuve : `python manage.py empreinte_donnees` imprime le contenu table par table.

---

## 2. Deux clients commandent le dernier coffret en même temps : que se passe-t-il ?

**L'essentiel.** Un seul gagne. La réservation du stock est **une seule instruction SQL conditionnelle** : « retire 1 du stock **seulement si** le stock est encore d'au moins 1 ». La base exécute ces instructions l'une après l'autre sur la même ligne. La première trouve 1, passe le stock à 0 et réserve. La seconde trouve 0, ne modifie rien ; la boutique voit « 0 ligne modifiée » et répond au second client : « Ce coffret vient d'être épuisé : quelqu'un a pris le dernier. » Sa commande n'est pas créée, son panier reste intact.

**Si on creuse.**
- Le code : `Produit.objects.filter(pk=…, stock__gte=quantité).update(stock=F("stock") - quantité, stock_reserve=F("stock_reserve") + quantité)`. On ne lit pas le stock pour le réécrire ensuite (lire puis écrire laisse une fenêtre où les deux lisent 1).
- Tout se passe dans une transaction : si un coffret sur trois manque, les deux autres réservations sont annulées aussi.
- Le stock est en deux colonnes : **disponible** (ce qu'on peut encore vendre) et **réservé** (pris par des commandes pas encore payées ou livrées). Paiement confirmé ou livraison encaissée : le réservé sort. Annulation ou expiration : il revient en disponible.
- Une commande carte non payée en 15 minutes expire et libère son stock.
- Preuve : T17 joué avec deux navigateurs en même temps (`captures/t17-navigateur-a-gagne.png`, `t17-navigateur-b-refuse.png`) et un test automatique.

---

## 3. Comment prouver que le total d'une facture est juste ?

**L'essentiel.** Par construction et par vérification. Les prix sont TTC, en millimes entiers. Pour chaque ligne, on calcule le **HT à partir du TTC** avec un arrondi au millime, et la **TVA = TTC − HT** : donc HT + TVA = TTC **exactement**, ligne par ligne. Le total, c'est la somme des lignes, plus le timbre fiscal de 1 TND. Avant d'émettre la facture, la boutique recalcule tout et **refuse** de l'émettre si le résultat diffère du total figé dans la commande.

**Si on creuse.**
- Exemple réel (facture `F-2026-000003`) : total HT 222,050 + TVA 16,450 + timbre 1,000 = **239,500 TND**, le montant encaissé.
- Deux taux : 7 % sur les pâtisseries, 19 % sur la livraison. La facture montre une **ventilation par taux** (base HT, TVA, TTC), que le comptable peut refaire.
- Le calcul se fait en entiers (pas de `float`) ; un test compare notre arrondi avec le calcul en `Decimal` de Python sur près de 8 000 prix, aux deux taux.
- Numéros **continus, sans trou** (`F-2026-000001`, `000002`…), tirés d'un compteur verrouillé dans la même transaction que la facture : si l'émission échoue, le numéro n'est pas consommé.
- Une facture ne se modifie et ne se supprime **jamais** (même l'admin ne peut pas) : une correction se fait par **avoir** (série `AV`), total ou partiel.
- Tests : `test_ht_plus_tva_plus_timbre_egale_ttc`, `test_total_incoherent_refuse`, `test_un_echec_ne_laisse_pas_de_trou`.

---

## 4. Comment marche le paiement à la livraison (COD) ?

**L'essentiel.** Le client choisit « payer à la livraison » (jusqu'à 300 TND). Sa commande passe « À confirmer » et le stock est réservé. L'atelier **appelle** le client : confirmé, la commande part en préparation ; 3 appels sans réponse, elle est annulée et le stock revient. Le livreur part avec un **bon de livraison** qui indique le montant à encaisser. Livré et encaissé : la commande est « Livrée », le stock sort définitivement et **la facture est émise à ce moment-là**. Le soir, la **caisse du jour** compare l'attendu et ce que le livreur a remis.

**Si on creuse.**
- Pourquoi ces règles : le COD est le mode le plus courant en Tunisie, mais le plus risqué (client injoignable, absent, refus). Les règles du groupe sont dans `REGLES_GROUPE.md` et réglables par variables d'environnement.
- Cas prévus pour le livreur : livré, **partiel** (facture complète + avoir partiel), absent (2 passages maximum, puis retour), refus, adresse erronée (corrigée puis nouveau passage).
- Un écart de caisse est **noté**, mais ne modifie jamais la facture : la facture dit ce qui est dû, pas ce qui est rentré.
- Un **score de risque** transparent aide l'atelier (commandes annulées ou retournées par le passé, plusieurs commandes sur le même numéro en 24 h, compte créé juste avant…) : il aide l'agent, il ne décide jamais seul.
- Preuves : T12 à T16 (`captures/t12…t16`).

---

## 5. Comment marche le paiement par carte ?

**L'essentiel.** La boutique ne voit jamais la carte. Le client valide sa commande (stock réservé 15 minutes), la boutique demande à la banque une **session de paiement** et l'y envoie. Il tape sa carte **sur la page de la banque**. La banque prévient ensuite la boutique par une **notification serveur à serveur, signée**. Seule cette notification peut marquer la commande « Payée » ; la page où le client revient ne fait qu'afficher et attendre.

**Si on creuse.**
- Signature : HMAC-SHA256 du message et de l'heure d'envoi, avec un secret partagé. La boutique recalcule et compare **en temps constant**, refuse un message de plus de 5 minutes, puis vérifie la référence, que le paiement appartient à cette commande, le **montant au millime** et la devise.
- En cas d'anomalie : le motif est écrit dans le journal, mais l'appelant reçoit seulement « Requête refusée. » (on n'aide pas un attaquant).
- **Idempotence** : chaque tentative a une clé (`DAR-XXXXXX-1`) ; deux clics = une seule session. Une notification reçue deux fois = traitée une fois (identifiant d'événement), donc une seule facture.
- **Panne de la banque** : délais maximum (2 s connexion, 5 s réponse), puis un **disjoncteur** (5 échecs en 60 s, pause de 30 s). Le client voit « momentanément indisponible », garde son panier, et le paiement à la livraison est déjà coché.
- **Notification perdue** : la commande `rapprocher_paiements` demande à la banque où en sont les paiements en attente et rattrape le retard, avant d'expirer les commandes vraiment impayées.
- **Carte refusée** : la commande reste « À payer » jusqu'à la fin des 15 minutes ; on peut réessayer, passer en COD ou annuler.
- Niveau **A** (banque simulée par nous) : voir `CHOIX_NIVEAU.md`. Cartes de test : 4242 4242 4242 4242 acceptée, 4000 0000 0000 0002 refusée.
- Preuves : T1 à T11, `JOURNAL_PAIEMENT.md`.

---

## 6. Comment marche l'hébergement ?

**L'essentiel.** Niveau **H1** : le site est sur **Render** (gratuit, HTTPS automatique), la base sur **Neon** (PostgreSQL). Le code est sur GitHub ; à chaque envoi, Render lit `render.yaml`, construit le site (Python, CSS/JS avec Vite, fichiers statiques, migrations) et le lance avec gunicorn. Les secrets sont dans le tableau de bord Render, jamais dans le code.

**Si on creuse.**
- Sécurité vérifiée **en ligne** : `http://` redirigé, HSTS, DEBUG coupé (une erreur ne montre pas le code), back-office protégé, notification non signée refusée (H1 à H8).
- Sauvegarde **restaurée** sur une copie et comparée avec `empreinte_donnees` ; en ligne, Neon crée une copie de la base à un instant passé.
- Limites assumées : le site s'endort après 15 minutes sans visite (50 s au réveil) ; un seul processus ; pas de tâche planifiée gratuite, donc l'expiration se fait à la lecture.
- Plan B : la version locale marche sans Internet (banque comprise), plus une vidéo et les captures.
- Détails : `CHOIX_HEBERGEMENT.md`, `HEBERGEMENT.md`, `VARIABLES_ENV.md`.

---

## 7. « Pourquoi ce choix ? » — un jalon, une réponse

| Jalon | Le choix | Pourquoi |
|---|---|---|
| **J1 · Cadrage** | Coffrets cadeaux de pâtisseries tunisiennes sèches, pour qui va offrir (belle-famille, Aïd, fiançailles). Promesse : « Ne venez plus jamais les mains vides ». | On ne se bat pas sur le prix au kilo : on remplace le cadeau qu'on aurait apporté sinon (chocolats, fleurs). Les pâtisseries **sèches** se conservent 15 jours et voyagent dans les 24 gouvernorats. |
| **J2 · Outil** | Django (+ JavaScript léger construit par Vite) plutôt qu'un CMS e-commerce. | Le sujet demande de **montrer** les règles (stock réservé, états de commande, signature, factures). Avec Django, chaque règle est du code qu'on peut lire et tester ; dans un CMS, elle serait cachée dans une extension. |
| **J3 · Installation** | Un projet découpé par métier (catalogue, commandes, paiement, livraison, facturation, atelier), secrets dans `.env`. | Chaque partie a ses règles et ses tests ; on retrouve vite qui fait quoi. Les secrets hors du code dès le premier jour. |
| **J4 · Paramétrage** | TVA 7 % / 19 %, timbre 1 TND, 3 zones et 24 gouvernorats, règles du groupe en variables. | Ce sont les règles fiscales et logistiques tunisiennes ; les mettre en données (pas en dur) permet de les changer sans toucher au code. |
| **J5 · Catalogue** | 24 coffrets, SKU unique, prix TTC en millimes, stock disponible + réservé. | Le client tunisien raisonne en TTC ; les millimes évitent les erreurs d'arrondi ; deux colonnes de stock rendent la réservation visible et sûre. |
| **J6 · Clients et import** | Import CSV avec **simulation d'abord**, rapport ligne par ligne ; connexion par e-mail ; aucun CSV client dans git. | On voit les erreurs avant d'écrire en base ; les données personnelles ne quittent pas l'ordinateur de l'équipe. |
| **J7 · Pages et design** | Le monde « Le Cahier de Mima » (cahier d'écolier, stylo bleu, marge rouge), mobile d'abord, animations courtes. | Le cadeau est fait main : le site le dit sans un mot. Les clients achètent sur téléphone, souvent en 4G : pages légères, polices hébergées chez nous, rien ne saute au chargement. |
| **J8 · Commande et paiement** | Carte niveau A (banque simulée) **et** paiement à la livraison. | La carte montre toutes les règles de sécurité ; le COD est la réalité tunisienne. Seule la notification de la banque marque « Payée ». |
| **J9 · Tests et sécurité** | 168 tests automatiques, T1–T18 et S1–S15 documentés, tests d'attaque (CSRF, accès, rejeu). | On teste comme un attaquant, pas comme l'auteur ; chaque cas a une preuve qu'on peut rejouer. |
| **J10 · Mise en ligne** | Render + Neon (H1). | HTTPS gratuit, déploiement décrit dans le dépôt, et une base qui survit aux redéploiements. |

---

## 8. Questions pièges probables

- **« Et si le client ferme l'onglet juste après avoir payé ? »** Rien de grave : la commande devient « Payée » grâce à la notification de la banque, pas grâce à la page de retour.
- **« Et si quelqu'un envoie une fausse notification ? »** Sans le secret, il ne peut pas produire la bonne signature : refusée, notée dans le journal, et il ne reçoit que « Requête refusée. ».
- **« Et si le paiement arrive après l'expiration ? »** La commande est réactivée s'il reste du stock ; sinon le paiement est noté « à rembourser ».
- **« Pourquoi ne pas supprimer une facture fausse ? »** C'est interdit par la loi et par notre code : on émet un avoir.
- **« Où sont les mots de passe ? »** Hachés par Django (jamais en clair) ; les secrets de l'application sont dans les variables d'environnement.
- **« Vous aviez prévu HTMX : où est-il ? »** Nous ne l'avons pas utilisé. Les pages sont rendues par Django ; le seul besoin dynamique (le tiroir du panier, les quantités) tient en quelques lignes de JavaScript avec `fetch`. Ajouter une bibliothèque pour si peu n'apportait rien.
- **« Que se passe-t-il si on clique deux fois sur Payer ? »** Même clé d'idempotence : la banque renvoie la même session, une seule transaction.
