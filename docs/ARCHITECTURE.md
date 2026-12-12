# ARCHITECTURE — Darna Pâtisserie

Ce document décrit comment le code est découpé et pourquoi. Chaque règle du cahier des charges est reliée au fichier qui la porte et au test qui la prouve.

## 1. Pile technique

| Élément | Choix | Raison |
|---|---|---|
| Framework | Django 5.2 LTS | Administration, authentification, CSRF et migrations fournis ; support jusqu'en 2028 |
| Interactions | JavaScript sans framework (`fetch`) + Motion, construit par Vite | Pages rendues côté serveur ; quelques fragments HTML chargés à la demande (tiroir du panier). HTMX, prévu en Phase 0, n'a finalement pas été nécessaire : une centaine de lignes de JavaScript suffisaient. |
| Front | Vite 7 via `django-vite` | CSS et JS versionnés, compilés dans `frontend/dist/` |
| Fichiers statiques | WhiteNoise | Servis par Django en production, sans serveur séparé |
| Base de données | SQLite en local, PostgreSQL (Neon) en production | Même code ; seul `DATABASE_URL` change |
| Configuration | `django-environ` | Tous les secrets dans l'environnement ; `.env` jamais versionné |

## 2. Contextes métier (bounded contexts)

Chaque application Django est un contexte avec son propre vocabulaire. Les dépendances vont dans **un seul sens** :

```mermaid
flowchart LR
    noyau["noyau<br/>(Montant, TVA)"]
    catalogue["catalogue<br/>(Produit, stock)"]
    livraison["livraison<br/>(zones, gouvernorats)"]
    commandes["commandes<br/>(machine à états)"]
    facturation["facturation<br/>(factures, avoirs)"]
    catalogue --> noyau
    livraison --> catalogue
    commandes --> catalogue
    commandes --> livraison
    commandes --> noyau
    comptes["comptes<br/>(Utilisateur)"]
    commandes --> comptes
    facturation --> commandes
    facturation --> noyau
```

| Contexte | Responsabilité | Ne sait rien de |
|---|---|---|
| `noyau` | Argent en millimes, calcul de TVA. Python pur, aucun import Django. | Tout le reste |
| `comptes` | Utilisateur (connexion par e-mail), inscription, mot de passe oublié, limitation des essais | Le catalogue, les commandes |
| `catalogue` | Produits, occasions, types, taux de TVA, opérations de stock atomiques, import CSV | Commandes, factures |
| `livraison` | Zones tarifaires (7 / 9 / 12 TND), 24 gouvernorats, COD autorisé ou non | Commandes |
| `commandes` | Panier, validation, machine à états, journal des transitions | Le détail des factures (il appelle un service) |
| `facturation` | Numérotation continue, factures, avoirs | Le paiement |

Le paiement (Phase 7) sera un sixième contexte, `paiements`, qui dépendra de `commandes` et jamais l'inverse.

## 3. Couches (architecture propre, version pragmatique)

| Couche | Où | Contenu | Testable sans base ? |
|---|---|---|---|
| Domaine pur | `apps/noyau/argent.py`, `apps/noyau/tva.py`, `apps/commandes/etats.py` | Règles qui existeraient sans logiciel : arrondi de la TVA, transitions permises | **Oui** (`SimpleTestCase`) |
| Cas d'usage | `apps/*/services.py`, `apps/catalogue/stock.py` | `valider_commande`, `changer_statut`, `emettre_facture`, `reserver`… : une opération métier = une fonction, une transaction | Non, base de test |
| Adaptateurs | `models.py`, `admin.py`, vues, commandes `manage.py` | Persistance, HTTP, back-office | — |

Règle suivie : **une vue ou l'admin ne modifie jamais un statut directement**. Elle appelle `changer_statut`, qui passe par la table de transitions. Dans l'admin, `statut` et les totaux sont en lecture seule.

## 4. Les règles du cahier des charges dans le code

### 4.1 Montants en millimes

`Montant` (`apps/noyau/argent.py`) contient un entier de millimes. Il refuse les `float` et plus de 3 décimales. 1 TND = 1 000 millimes, donc aucun arrondi binaire n'est possible. Affichage : `1 250,500 TND`.

### 4.2 TVA ligne par ligne, HT + TVA = TTC

Les prix sont saisis TTC (c'est le prix affiché au client). Pour chaque ligne :

- HT = TTC / (1 + taux), arrondi au millime le plus proche (moitié vers le haut, en entiers) ;
- TVA = TTC − HT.

La TVA est donc **déduite par différence** : HT + TVA = TTC est vrai par construction, ligne par ligne et par taux. Les taux sont en points de base : 700 (pâtisseries, 7 %) et 1900 (livraison, 19 %). Le timbre fiscal (1,000 TND) est hors base de TVA. Le test `TVATests` vérifie l'égalité sur des milliers de montants (0 à 30 000 millimes, 4 taux) et compare au calcul `Decimal` de référence.

### 4.3 Total figé à la validation

`valider_commande` copie dans chaque ligne le libellé, le SKU, le prix et le taux du moment, puis enregistre `total_produits_ttc`, `frais_livraison_ttc`, `timbre_fiscal` et `total_ttc`. Changer un prix au catalogue ne modifie plus la commande. Une contrainte `CHECK` en base (`commande_total_coherent`) impose total = produits + livraison + timbre dès que la commande n'est plus un panier. À l'émission, la facture recalcule la ventilation et refuse toute différence (`IncoherenceMontant`).

### 4.4 Machine à états explicite

`apps/commandes/etats.py` contient **une seule table** `TRANSITIONS` : (statut de départ, statut d'arrivée) → modes de paiement permis, effet sur le stock, effet sur la facture. Quelques effets dépendent du mode (`EFFETS_PAR_MODE`). Par exemple, la livraison d'une commande COD émet la facture, parce que c'est là que l'argent est encaissé. La fonction pure `decider()` refuse tout ce qui n'est pas dans la table et toute sortie d'un statut final. Chaque refus est écrit dans `JournalTransition` dans une transaction séparée, pour qu'il reste enregistré même si l'opération est annulée. Diagramme : [`diagrammes/etats-commande.md`](diagrammes/etats-commande.md).

### 4.5 Réservation atomique du stock, jamais sous 0

`apps/catalogue/stock.py` ne lit jamais le stock pour décider. Il fait une seule requête conditionnelle :

```sql
UPDATE produit SET stock = stock - q, stock_reserve = stock_reserve + q
WHERE id = ? AND actif AND stock >= q;
```

Si aucune ligne n'est modifiée, le stock manquait : `StockInsuffisant` est levée et la transaction entière est annulée. Les autres lignes déjà réservées sont donc rendues. Deux acheteurs du dernier coffret ne peuvent pas gagner tous les deux, parce que la base exécute ces `UPDATE` l'un après l'autre sur la même ligne. Défenses supplémentaires :

- contraintes `CHECK (stock >= 0)` et `CHECK (stock_reserve >= 0)` en base ;
- produits traités par identifiant croissant, ce qui évite les interblocages ;
- `Commande.etat_stock` (aucun / réservé / consommé / libéré / remis) : un effet déjà appliqué ne l'est pas une seconde fois.

Tests : `test_dernier_article_un_seul_gagnant` (séquentiel) et `ConcurrenceDernierArticleTests`, avec deux fils lancés en même temps par une barrière. Ce second test s'exécute sur PostgreSQL : `DATABASE_URL=postgres://… python manage.py test`.

### 4.6 Numérotation continue des factures

`prochain_numero()` exécute `UPDATE compteur SET dernier_numero = dernier_numero + 1` **dans la même transaction** que la création de la facture. Le verrou de ligne pris par l'`UPDATE` empêche deux factures de recevoir le même numéro. Si la facture échoue, l'incrément est annulé avec elle : le numéro n'est pas perdu. Il n'y a donc **ni trou ni doublon**, contrairement à une séquence ou à un auto-incrément, qui consomment un numéro même en cas d'échec. Il y a une série par type et par année : `F-2026-000001` pour les factures et `AV-2026-000001` pour les avoirs. `Facture`, `LigneFacture` et `Avoir` refusent `delete()`, l'admin ne permet ni ajout, ni modification, ni suppression, et les clés étrangères sont en `PROTECT`. Une erreur se corrige par un avoir.

### 4.7 Expiration et paiement tardif

Une commande carte expire 15 minutes après validation. Deux mécanismes :

- `python manage.py expirer_commandes`, à lancer par une tâche planifiée ;
- `expirer_si_echue()` à chaque lecture, au cas où la tâche planifiée tarde.

Un paiement arrivé après expiration suit la règle du groupe : réactiver la commande si le stock existe encore, sinon passer en *Remboursée*.

### 4.8 Comptes clients (Phase 4)

- **Compte obligatoire pour valider une commande** (décision du groupe) : `valider_commande` refuse une commande sans client. Le panier, lui, peut être rempli sans être connecté.
- **Connexion par e-mail.** Le modèle `Utilisateur` remplace le nom d'utilisateur par l'adresse e-mail, unique sans tenir compte de la casse (contrainte en base sur `LOWER(email)`).
- **Téléphone normalisé** en `+216XXXXXXXX`, pour que le livreur et l'équipe COD appellent toujours le bon numéro et pour repérer les commandes répétées.
- **Limitation des essais** (`apps/comptes/limitation.py`) : 5 échecs par compte et 20 par adresse IP sur 15 minutes, et 5 demandes de mot de passe oublié par heure et par IP. Les compteurs sont dans le cache, avec des clés hachées : ni l'e-mail ni l'IP n'y apparaissent en clair.
- **Pas de fuite d'information :** le même message s'affiche que l'adresse existe ou non, à la connexion comme au mot de passe oublié. Le lien de réinitialisation vaut 2 heures et ne sert qu'une fois.
- **Déconnexion uniquement en POST**, protégée par le jeton CSRF. Après connexion, on ne redirige que vers notre propre site.

### 4.9 Import CSV du catalogue

Voir [`IMPORT_CSV.md`](IMPORT_CSV.md). La simulation exécute le vrai code dans une transaction annulée. Le stock importé est le stock *compté* : il est écrit par un `UPDATE … WHERE stock_reserve <= compté`, donc sans écraser une réservation faite au même moment.

### 4.10 Panier, commande et pages publiques (Phase 5)

- **Panier** (`apps/commandes/panier.py`) : une `Commande` au statut `PANIER`. Son identifiant est rangé dans les *données* de session, qui survivent à la rotation de la clé à la connexion. Les prix y sont ceux du moment ; ils ne sont figés qu'à la validation.
- **Passage de commande** (`apps/commandes/views.py`) : la vue ne fait que traduire le formulaire et appeler `valider_commande`. Les règles métier (plafond COD, zones, stock) restent dans le service, et leurs refus remontent tels quels dans le formulaire.
- **Pages** (`apps/pages`) : accueil, livraison (lue dans les zones en base), pages légales, contact. `MessageContact` ne garde ni l'IP ni le navigateur ; le formulaire est limité par `Limiteur("contact", 5, 1 h)`.
- **Photos** : fichiers statiques WebP dans `static/`, produits par `manage.py preparer_photos` (voir [`PHOTOS.md`](PHOTOS.md)). Le tag `{% photo %}` écrit le `srcset` des variantes présentes, ou une étiquette manuscrite si la photo manque.

### 4.11 Mouvement (Phase 6)

- **Amélioration progressive.** Chaque geste animé a un repli sans JavaScript : l'ajout au panier et la modification d'une ligne restent des POST classiques. Le script envoie le même formulaire avec `Accept: application/json` (jeton CSRF compris) et reçoit le compte d'articles, les totaux et le fragment HTML du tiroir (`commandes/_tiroir.html`), rendu par le serveur.
- **Bibliothèque.** Motion (`motion`, `animate()` et `motionValue`). Les ressorts servent pour tout ce qu'on touche, avec un amortissement critique par défaut et un léger rebond seulement après un geste lancé.
- **Tiroir.** Un `<dialog>` modal fournit le piège à focus et la touche Échap. Une seule valeur (le décalage en px) pilote la feuille et le voile. Au lâcher, on projette la position avec la vitesse du geste (formule d'Apple), et au-delà du bord ouvert le geste rencontre une résistance élastique.
- **Frise de suivi** (`apps/commandes/frise.py`). Elle est calculée depuis le statut et le journal des transitions acceptées. Le chemin dépend du mode de paiement, et une commande annulée, expirée ou retournée s'arrête sur une étape « arrêt ».
- **Coût.** Seuls `transform` et `opacity` s'animent. La hauteur des étapes de commande est la seule exception, comme pour un accordéon. Le module JavaScript passe à 35 Ko compressé avec Motion.

### 4.12 Paiement par carte, paiement à la livraison et atelier (Phase 7)

Trois nouveaux contextes :

| App | Rôle | Ce qu'elle ne fait jamais |
|---|---|---|
| `apps/passerelle` | La **banque simulée** : API marchand (`/passerelle/api/paiements/`, clé `Bearer`, en-tête `Idempotency-Key`), page de paiement hébergée (`/passerelle/payer/<id>/`), notifications signées. Son admin permet de rejouer une notification et de **simuler une panne** (API en 503). | Garder un numéro de carte : seulement les 4 derniers chiffres. |
| `apps/paiement` | Côté boutique : la **couche anti-corruption** `client.py` (seul endroit qui parle HTTP à la banque), le **disjoncteur**, les tentatives, le webhook `/paiement/notification/`, le **journal des paiements**, le rapprochement. | Passer une commande « Payée » sur la page de retour du navigateur. |
| `apps/atelier` | Back-office de l'équipe (`/atelier/`, réservé à l'équipe et à l'administrateur) : appels, préparation, livraison, documents imprimables, caisse du jour, journal. | Modifier une facture. |

Le COD (appels, passages du livreur, remises de caisse) vit dans `apps/livraison` (modèles + `services.py`).

**Parcours carte (K1 → K9).**

```
K1 Valider (stock réservé 15 min) ─► K2 client.creer_session(clé = <réf>-<n°>)  (2 s / 5 s, disjoncteur)
  ─► K3 redirection vers la page de la banque ─► K4 carte saisie chez la banque
  ─► K5 notification POST signée « t=…,v1=HMAC-SHA256(t.corps) »
  ─► K6 vérifs : signature (temps constant) → horodatage ±5 min → déjà traité ? → référence → paiement de CETTE commande → montant = total figé → devise TND
  ─► K7 Validée → Payée : stock consommé, facture émise une fois
  K8 page de retour : lit seulement (« Vérification en cours », rechargée toutes les 3 s)
  K9 rapprocher_paiements (interroge la banque) puis expiration ; paiement tardif : réactivée si stock, sinon remboursée
```

**Pas de transaction ouverte pendant un appel HTTP** : en local, banque et boutique partagent la même base SQLite ; un verrou tenu pendant l'appel bloquerait la banque qui veut écrire.

**Tests sans réseau** : `TEST_RUNNER = apps.noyau.essais.Lanceur` remplace le transport HTTP par un client Django en mémoire. Les vraies vues de la banque et le vrai webhook sont appelés, avec la vraie signature ; on peut simuler une panne ou une notification perdue.

**Documents.** Bon de préparation (sans prix), bon de livraison (montant à encaisser en gros), facture, avoir : des pages HTML A4 avec leur propre feuille `static/atelier/document.css`. Le PDF se fait par « Imprimer → Enregistrer au format PDF » du navigateur : pas de bibliothèque PDF à installer sur le serveur.

## 5. Production et résilience (Release It!)

| Point | Choix |
|---|---|
| Contrôle de santé | `/sante/` exécute `SELECT 1` sur la base. Il renvoie `{"statut": "ok"}` (200) ou `"degrade"` (503), ce que Render utilise pour retirer une instance malade. |
| Délais réseau | `apps/noyau/http.py` : connexion 2 s, lecture 5 s, réponse lue jusqu'à 64 Ko, bibliothèque standard. Une passerelle lente ne bloque jamais un processus du serveur plus de 7 s. |
| Disjoncteur | `apps/paiement/disjoncteur.py`, état dans le cache partagé : 5 échecs en 60 s → ouvert 30 s (la commande carte affiche tout de suite « momentanément indisponible » et coche le COD) → demi-ouvert, un seul essai → refermé ou rouvert. |
| Idempotence | Une clé par tentative (`DAR-XXXXXX-1`) envoyée à la banque : deux clics = une transaction. Une notification rejouée (même `evenement_id`) est notée « ignorée » et ne change rien. |
| Rapprochement | `manage.py rapprocher_paiements` (toutes les 5 min) : interroge la banque pour les tentatives sans notification, applique le résultat, puis expire les commandes encore impayées. |
| Journal des paiements | Une ligne par notification acceptée ou rejetée, motif en code court. Un rejet répond seulement « Requête refusée. » ; 30 rejets en 10 min par IP → 429. |
| Journaux | Logger `darna` : transitions, refus, factures. Pas de numéro de carte, pas de secret. |
| Secrets | Lus uniquement dans l'environnement. `DEBUG` vaut `False` par défaut. `SECURE_SSL=True` active HSTS et les cookies sécurisés. |

## 6. Données (DDIA)

- **Pourquoi PostgreSQL en production :** les verrous de ligne réels, les contraintes `CHECK` appliquées et l'isolation *read committed* suffisent pour nos opérations, car chacune est un `UPDATE` conditionnel sur une seule ligne. Nous n'avons donc pas besoin du niveau *serializable*.
- **Pourquoi SQLite en local :** zéro installation. SQLite verrouille toute la base en écriture, ce qui rend les tests de concurrence trop optimistes. C'est pour cela que le test T17 en parallèle tourne sur PostgreSQL.
- **Source de vérité :** la commande figée et ses lignes. La facture est une copie *figée* de ces données au moment de l'émission. Elle ne se recalcule jamais à partir du catalogue.

## 7. Arborescence

```
darna/                 réglages, urls, /sante/
apps/noyau/            Montant, TVA (domaine pur)
apps/catalogue/        Produit, TauxTVA, stock.py
apps/livraison/        ZoneLivraison, Gouvernorat (+ données des 24 gouvernorats)
apps/commandes/        etats.py, services.py, models.py, expirer_commandes
apps/facturation/      CompteurDocument, Facture, Avoir, services.py
frontend/              Vite : src/styles/tokens.css, base.css
templates/             gabarits Django
docs/                  livrables
```
