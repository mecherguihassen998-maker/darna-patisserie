# Darna Pâtisserie · حلويات دارنا

**Coffrets de pâtisseries tunisiennes sèches à offrir, livrés dans les 24 gouvernorats, payés par carte ou à la livraison.**

Projet du cours **« Gestion d'un e-commerce »**, M1 Cybernétique. Boutique complète en Django : catalogue et stock, panier, commande, paiement par carte via une banque simulée, paiement à la livraison avec back-office, factures et avoirs, tests, sécurité et mise en ligne.

> ⚠️ **Site pédagogique.** Aucun paiement réel, aucune livraison réelle. La « banque » est une passerelle simulée écrite pour le projet (niveau A, voir [`docs/CHOIX_NIVEAU.md`](docs/CHOIX_NIVEAU.md)). Un bandeau le rappelle sur chaque page.

| | |
|---|---|
| **Site en ligne** | https://darna-patisserie.onrender.com |
| **Back-office de l'atelier** | https://darna-patisserie.onrender.com/atelier/ |
| **Administration Django** | https://darna-patisserie.onrender.com/gestion/ |
| **Cartes de test** | `4242 4242 4242 4242` acceptée · `4000 0000 0000 0002` refusée · date future au format `MM/AA` (ex. `08/29`) · cryptogramme quelconque |
| **Hébergement** | Render (gratuit) + PostgreSQL chez Neon (Francfort) |
| **Tests** | 168 tests automatiques, tous verts |

> Le site gratuit s'endort après 15 minutes sans visite : la première page peut mettre **~50 secondes** à s'afficher.

---

## Sommaire

1. [Le projet en bref](#1-le-projet-en-bref)
2. [Fonctionnalités](#2-fonctionnalités)
3. [Technologies](#3-technologies)
4. [Architecture](#4-architecture)
5. [Installation en local](#5-installation-en-local)
6. [Variables d'environnement](#6-variables-denvironnement)
7. [Commandes utiles](#7-commandes-utiles)
8. [Le parcours de commande](#8-le-parcours-de-commande)
9. [Paiement par carte](#9-paiement-par-carte)
10. [Paiement à la livraison (COD)](#10-paiement-à-la-livraison-cod)
11. [Stock, factures et règles métier](#11-stock-factures-et-règles-métier)
12. [Sécurité](#12-sécurité)
13. [Tests](#13-tests)
14. [Mise en ligne](#14-mise-en-ligne)
15. [Documentation du projet](#15-documentation-du-projet)
16. [Limites connues](#16-limites-connues)

---

## 1. Le projet en bref

**Pour qui ?** Des Tunisiens de 25 à 40 ans, en ville (Grand Tunis, Sousse, Sfax), qui achètent sur leur téléphone **pour une occasion** : une visite à la belle-famille, l'Aïd, des fiançailles, une naissance, un cadeau de travail.

**La promesse :** « Ne venez plus jamais les mains vides » (« ما تجيش بيدك فارغة »). On ne se compare pas à la pâtisserie vendue au kilo, mais au cadeau qu'on aurait apporté sinon (chocolats importés, fleurs, boîte de supermarché).

**Le produit :** baklawa, makroudh, kaak warka, ghraiba, samsa, bjawia… en coffrets datés à la main. Les pâtisseries **sèches** se conservent environ 15 jours, ce qui rend possible la livraison dans tout le pays.

**L'identité visuelle « Le Cahier de Mima » :** papier quadrillé d'écolier, stylo bleu, marge rouge, écriture manuscrite (Kalam), texte en Literata et sous-titres arabes en Aref Ruqaa. Voir [`docs/DESIGN_SYSTEM.md`](docs/DESIGN_SYSTEM.md).

Détails : [`docs/VISION.md`](docs/VISION.md), [`docs/POSITIONING.md`](docs/POSITIONING.md), [`PRODUCT.md`](PRODUCT.md).

---

## 2. Fonctionnalités

### Côté client
- **Catalogue** de 24 coffrets, filtrés par occasion et par type, avec fiche détaillée (poids, nombre de pièces, ingrédients, allergènes, conservation, nom arabe).
- **Panier** en tiroir latéral, quantités modifiables, sans rechargement de page.
- **Compte client** : inscription et connexion par e-mail, mot de passe oublié, changement de mot de passe, suivi des commandes, déconnexion.
- **Commande en étapes** : livraison (gouvernorat, adresse, téléphone), mode de paiement, récapitulatif avec frais de livraison par zone et timbre fiscal.
- **Paiement par carte** sur la page de la banque, ou **paiement à la livraison** jusqu'à 300 TND.
- **Suivi de commande** avec une frise d'étapes (validée → payée → en préparation → chez le livreur → livrée).
- **Facture** consultable et imprimable (PDF par le navigateur).
- Pages **livraison**, **contact** (avec limite d'envoi), **CGV**, **mentions légales**, **confidentialité**.

### Côté atelier (back-office `/atelier/`, réservé au personnel)
- **Tableau de bord** du jour : commandes à appeler, à préparer, en préparation, chez le livreur, en attente de paiement ; alerte sur les notifications de paiement rejetées.
- **Fiche commande** : appels de confirmation datés, mise en préparation, expédition, passages du livreur (livré, partiel, absent, refus, adresse erronée), correction d'adresse, modification avant expédition, annulation.
- **Score de risque** transparent pour le paiement à la livraison (chaque point a sa raison ; il aide l'agent, il ne décide pas).
- **Documents imprimables** : bon de préparation, bon de livraison avec le montant à encaisser, facture, avoir.
- **Caisse du jour** : montants attendus et remis par livreur, avec les écarts.
- **Journal des paiements** en lecture seule.

### Côté livreur (`/livreur/`, comptes du groupe « Livreurs »)
- À l'expédition, l'atelier **confie le colis à un compte livreur** (ou écrit le nom d'un transporteur externe).
- Sur son téléphone, le livreur voit **seulement ses colis** : adresse, bouton pour appeler le client, montant à encaisser.
- Il note lui-même le passage : **Livré** (avec les espèces reçues), **Client absent** ou **Colis refusé**. Les mêmes règles s'appliquent que depuis l'atelier : facture à la livraison, retour après 2 absences, écart d'encaissement noté sans toucher la facture.
- Un livreur n'a accès ni à l'atelier ni aux colis d'un autre (404). Après connexion, il arrive directement sur sa tournée.
- Comptes de démonstration : `python manage.py creer_livreurs_demo` crée Karim et Sami, avec le mot de passe lu dans la variable `LIVREURS_MOT_DE_PASSE` (jamais dans le code).

### Un compte, un rôle
Chaque compte a **un seul rôle**, déduit de ses droits, et ne voit que son espace. Après connexion, chacun arrive chez lui ; le menu ne montre que ses liens.

| Rôle | Comment on l'obtient | Son espace | Ce qu'il ne peut pas faire |
| --- | --- | --- | --- |
| **Client** | S'inscrire sur `/compte/inscription/` | Boutique, panier, commande, paiement, ses commandes et ses factures | Entrer dans l'atelier, la tournée ou `/gestion/` (403) ; voir la commande d'un autre (404) |
| **Équipe de l'atelier** | Case « statut équipe » cochée par l'administrateur | `/atelier/` | Commander, payer, remplir un panier ; ouvrir `/gestion/` ; la tournée d'un livreur |
| **Administrateur** | `createsuperuser` | `/atelier/` et `/gestion/` | Commander, payer ; la tournée d'un livreur |
| **Livreur** | Groupe « Livreurs » (jamais du personnel) | `/livreur/`, seulement ses colis | L'atelier, `/gestion/`, commander, payer, les colis d'un autre livreur (404) |

Un compte de travail (équipe, administrateur, livreur) ne passe jamais de commande : le panier est masqué et le serveur refuse l'ajout. L'administration refuse d'enregistrer un livreur qui serait aussi du personnel. Les gardes sont dans `apps/comptes/roles.py`, testées compte par compte dans `apps/comptes/tests_roles.py`.

### Administration Django (`/gestion/`, administrateur seulement)
- Gestion du catalogue, **import CSV** avec simulation préalable, clients, zones et gouvernorats, consultation (sans modification possible) des factures et du journal des paiements.

---

## 3. Technologies

| Domaine | Choix |
|---|---|
| Langage, framework | **Python 3.12**, **Django 5.2** |
| Base de données | **PostgreSQL** (Neon) en ligne · SQLite en local |
| Front | Gabarits Django, CSS écrit à la main, **JavaScript sans framework** + **Motion** pour les animations, construit par **Vite 7** |
| Polices | Kalam, Literata, Aref Ruqaa, **hébergées par le site** (`@fontsource`), avec des polices de repli aux mêmes mesures (pas de saut au chargement) |
| Serveur | **gunicorn** derrière le proxy HTTPS de Render |
| Fichiers statiques | **WhiteNoise** (compression Brotli, cache long) + `django-vite` |
| Configuration | **django-environ** : tout réglage sensible vient de l'environnement |
| Appels HTTP vers la banque | `http.client` de la bibliothèque standard, avec délais maximum |

Pourquoi Django plutôt qu'un CMS e-commerce : le sujet demande de **montrer** les règles (stock réservé, états de commande, signature des notifications, factures). Avec Django, chaque règle est du code lisible et testé. Voir [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

---

## 4. Architecture

Le projet est découpé **par métier**. Chaque application a ses modèles, ses règles (`services.py`) et ses tests.

```
darna/                 réglages (settings.py), URLs racine, WSGI
apps/
  noyau/               argent en millimes, calcul de TVA, client HTTP, limites de débit, outils de test
  catalogue/           coffrets, occasions, types, taux de TVA, stock (disponible / réservé), import CSV
  comptes/             utilisateur (connexion par e-mail), inscription, mots de passe, limites de connexion
  commandes/           panier, commande, machine à états, réservation et libération du stock, expiration
  paiement/            côté boutique : client de la banque, disjoncteur, notifications signées, rapprochement, journal
  passerelle/          la BANQUE SIMULÉE : API à clé, page de paiement, notifications signées, mode panne
  livraison/           zones et gouvernorats, appels, passages du livreur, caisse, score de risque
  facturation/         factures et avoirs, numérotation continue, documents non supprimables
  atelier/             back-office du personnel et documents imprimables
  pages/               accueil, livraison, contact, pages légales
templates/             gabarits HTML (un dossier par application)
frontend/              CSS et JavaScript sources (Vite) → frontend/dist (construit, non versionné)
static/                photos des coffrets (WebP), styles de la banque et des documents
deploiement/build.sh   script de construction sur Render
render.yaml            description du service Render (Blueprint)
docs/                  tous les livrables du cours (voir section 15)
```

**Deux principes structurants :**
- **La banque est une application séparée.** La boutique ne lui parle que par HTTP, avec une clé, comme à une vraie banque. Elle n'importe jamais son code. Le module `apps/paiement/client.py` traduit ses réponses (couche anti-corruption) : passer à une vraie passerelle ne changerait que ce module.
- **Les états de commande sont une table de transitions** (`apps/commandes/etats.py`). Une transition non prévue est refusée et notée dans le journal de la commande. Diagramme : [`docs/diagrammes/etats-commande.md`](docs/diagrammes/etats-commande.md).

Statuts : `panier` · `validee` (carte, en attente de paiement) · `a_confirmer` (COD) · `payee` · `en_preparation` · `expediee` · `livree` · `annulee` · `expiree` · `retournee` · `remboursee`.

---

## 5. Installation en local

### Prérequis
- **Python 3.12**
- **Node.js 20 ou plus** (pour construire le CSS et le JavaScript)
- Git

### Étapes (Windows / PowerShell)

```powershell
git clone https://github.com/mecherguihassen998-maker/darna-patisserie.git
cd darna-patisserie

# 1. Environnement Python
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt

# 2. Réglages : copier le modèle puis le remplir
copy .env.example .env
```

Dans `.env`, au minimum :
- `SECRET_KEY` : une longue chaîne aléatoire ;
- `DEBUG=True` ;
- `PASSERELLE_CLE_API` et `PASSERELLE_SECRET_WEBHOOK` : deux secrets à générer avec

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

```powershell
# 3. CSS et JavaScript
cd frontend
npm ci
npm run build
cd ..

# 4. Base de données et catalogue de démonstration
python manage.py migrate
python manage.py importer_catalogue data/demo/catalogue_demo.csv --appliquer
python manage.py createsuperuser

# 5. Lancer le site
python manage.py runserver
```

Ouvrir http://127.0.0.1:8000. La banque simulée tourne sur le même serveur (`/passerelle/`) : **le paiement par carte fonctionne en local, sans Internet**.

Sous macOS / Linux : `source .venv/bin/activate` et `cp .env.example .env`.

---

## 6. Variables d'environnement

Les secrets ne sont **jamais** dans le code ni dans git : `.env` en local (ignoré par git), tableau de bord Render en ligne. Modèle commenté : [`.env.example`](.env.example). Liste complète, sans valeurs : [`docs/VARIABLES_ENV.md`](docs/VARIABLES_ENV.md).

| Variable | Rôle |
|---|---|
| `SECRET_KEY` | Clé Django (sessions, CSRF) — **secret** |
| `DEBUG` | `False` par défaut ; `True` seulement en local |
| `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` | Domaines acceptés |
| `SECURE_SSL` | Active HTTPS obligatoire, cookies `Secure`, HSTS (production) |
| `DATABASE_URL` | PostgreSQL ; vide = SQLite local — **secret** |
| `CACHE_URL` | Cache des limites de débit et du disjoncteur |
| `PASSERELLE_CLE_API`, `PASSERELLE_SECRET_WEBHOOK` | Clé d'API et secret de signature partagés avec la banque — **secrets** |
| `PASSERELLE_URL`, `URL_BOUTIQUE` | Adresses de la banque et de la boutique |
| `CARTE_DELAI_PAIEMENT_MIN`, `COD_MONTANT_MAX_MILLIMES`, `COD_APPELS_MAX`, `LIVRAISON_TENTATIVES_MAX`, `TIMBRE_FISCAL_MILLIMES` | Règles du groupe |

---

## 7. Commandes utiles

| Commande | Rôle |
|---|---|
| `python manage.py runserver` | Lancer le site en local |
| `python manage.py test` | Lancer les 168 tests |
| `python manage.py importer_catalogue <fichier.csv>` | **Simuler** un import de catalogue (rien n'est écrit) |
| `python manage.py importer_catalogue <fichier.csv> --appliquer` | Importer pour de bon (`--si-vide` : seulement si le catalogue est vide) |
| `python manage.py rapprocher_paiements` | Demander à la banque l'état des paiements restés en attente, appliquer sa réponse, puis expirer les commandes vraiment impayées |
| `python manage.py expirer_commandes` | Expirer les commandes carte non payées dans le délai (stock libéré) |
| `python manage.py extraire_journal_paiement` | Régénérer l'extrait [`docs/JOURNAL_PAIEMENT.md`](docs/JOURNAL_PAIEMENT.md) (sans secret ni carte) |
| `python manage.py passerelle_renvoyer` | Banque : renvoyer les notifications non remises |
| `python manage.py empreinte_donnees` | Empreinte de la base (lignes par table, total des commandes, numéros de facture) pour prouver une restauration |
| `python manage.py charger_pire_cas --email <client>` | Données « pire cas » pour éprouver l'affichage (DEBUG uniquement) |
| `python manage.py preparer_photos` | Convertir les photos sources en WebP optimisés (voir [`docs/PHOTOS.md`](docs/PHOTOS.md)) |
| `cd frontend && npm run dev` | Serveur Vite en développement (avec `DJANGO_VITE_DEV_MODE=True`) |

---

## 8. Le parcours de commande

1. Le client remplit son **panier** (aucun stock n'est bloqué à ce stade).
2. Il **valide** sa commande : les prix et libellés sont **copiés** dans la commande (un changement de prix ultérieur ne la modifie pas), les totaux sont figés, et le **stock est réservé**.
   - Carte → statut **Validée**, 15 minutes pour payer.
   - À la livraison → statut **À confirmer**, l'atelier appellera.
3. Le paiement ou l'encaissement **consomme** la réservation ; une annulation ou une expiration la **libère**.
4. La **facture** est émise une seule fois : au paiement confirmé (carte) ou à l'encaissement (COD).

Chaque changement de statut est écrit dans le **journal de la commande** (date, ancien et nouveau statut, auteur, motif), même quand il est refusé.

---

## 9. Paiement par carte

**Règle d'or : la boutique ne voit jamais la carte, et une commande n'est marquée « Payée » que par la notification de la banque, jamais par le retour du navigateur.**

```
Client ──(1) valide──▶ Boutique ──(2) crée une session, clé d'idempotence──▶ Banque
Client ◀──(3) redirigé vers la page de la banque, y tape sa carte──────────── Banque
Boutique ◀──(4) notification SIGNÉE, serveur à serveur ─────────────────────── Banque
Client ──(5) revient : la page de retour affiche et attend, elle ne décide rien──▶ Boutique
```

- **Signature** : HMAC-SHA256 du message et de l'heure d'envoi (en-tête `X-Passerelle-Signature: t=…,v1=…`), avec un secret partagé. La boutique la recalcule et la compare **en temps constant**, refuse un message de plus de 5 minutes, puis vérifie la **référence**, que le paiement appartient à la commande, le **montant au millime** et la **devise**.
- **Réponse minimale** : en cas d'anomalie, le motif est écrit dans le journal, mais l'appelant ne reçoit que « Requête refusée. ».
- **Idempotence** : une clé par tentative (`DAR-XXXXXX-1`) ; deux clics = une session. Une notification rejouée est reconnue et ignorée : **une seule facture**.
- **Panne de la banque** : délais maximum (2 s connexion, 5 s réponse) et **disjoncteur** (5 échecs en 60 s → pause de 30 s, puis un essai). Le client voit « momentanément indisponible », garde son panier, et le paiement à la livraison est présélectionné.
- **Notification perdue** : `rapprocher_paiements` interroge la banque et rattrape le retard.
- **Carte refusée** : la commande reste payable jusqu'à la fin du délai (réessayer, passer en COD ou annuler).
- **Paiement après expiration** : la commande est réactivée s'il reste du stock, sinon le paiement est noté « à rembourser ».

Tests T1 à T11 et captures : [`docs/TESTS_PAIEMENT.md`](docs/TESTS_PAIEMENT.md). Extrait du journal : [`docs/JOURNAL_PAIEMENT.md`](docs/JOURNAL_PAIEMENT.md).

---

## 10. Paiement à la livraison (COD)

1. Commande **À confirmer** (jusqu'à **300 TND**), stock réservé.
2. L'atelier **appelle** le client : confirmé → **En préparation** ; **3 appels sans réponse** → annulée, stock rendu.
3. **Expédiée** avec un **bon de livraison** qui indique le montant à encaisser.
4. Le livreur note son passage, depuis son téléphone (`/livreur/`) ou par l'atelier :
   - **livré et encaissé** → **Livrée**, stock sorti, **facture émise** ;
   - **partiel** → facture complète + **avoir partiel** pour ce qui n'est pas livré ;
   - **absent** → nouveau passage (2 au maximum), puis retour ;
   - **refus** ou **adresse erronée** → retour, ou adresse corrigée et nouveau passage.
5. Le soir, la **caisse du jour** compare l'attendu et ce que chaque livreur a remis. Un écart est noté ; il ne modifie jamais la facture.

Règles du groupe : [`docs/REGLES_GROUPE.md`](docs/REGLES_GROUPE.md).

---

## 11. Stock, factures et règles métier

**Stock en deux colonnes : disponible et réservé.** La réservation est **une seule requête SQL conditionnelle** :

```python
Produit.objects.filter(pk=..., stock__gte=quantite).update(
    stock=F("stock") - quantite, stock_reserve=F("stock_reserve") + quantite
)
```

Si deux clients veulent le dernier coffret, la base exécute les deux mises à jour l'une après l'autre : la première réussit, la seconde ne modifie aucune ligne et le client reçoit « Ce coffret vient d'être épuisé ». Pas de lecture puis écriture, donc pas de survente (test T17, joué avec deux navigateurs).

**Argent en millimes entiers** (1 TND = 1000 millimes) : aucune erreur d'arrondi de nombres à virgule.

**Factures :**
- prix TTC ; pour chaque ligne, HT calculé depuis le TTC (arrondi au millime) et **TVA = TTC − HT**, donc **HT + TVA = TTC exactement** ;
- TVA **7 %** sur les pâtisseries, **19 %** sur la livraison, ventilation par taux sur la facture, **timbre fiscal** de 1 TND ;
- la boutique recalcule le total avant d'émettre et **refuse** s'il diffère du total de la commande ;
- **numérotation continue sans trou** (`F-2026-000001`…), compteur verrouillé dans la même transaction ;
- une facture **ne se modifie ni ne se supprime jamais** ; une correction se fait par **avoir** (série `AV`).

Exemple réel : facture `F-2026-000003` — HT 222,050 + TVA 16,450 + timbre 1,000 = **239,500 TND**.

---

## 12. Sécurité

| Mesure | Où |
|---|---|
| **CSRF** sur tous les formulaires (seule exception : l'URL de notification de la banque, protégée par signature) | Django + test `CSRFTests` |
| **Limites de débit** : connexion (5 essais / 15 min par compte, 20 par IP), mot de passe oublié, contact, paiement (10 / 15 min), notifications (30 / 10 min par IP), saisie de carte sur la banque | `apps/comptes/limitation.py` |
| **DEBUG coupé** par défaut ; une erreur en production affiche une page simple | `darna/settings.py` |
| **HTTPS** obligatoire en ligne, redirection, **HSTS**, cookies `Secure` et `HttpOnly`, `X-Frame-Options: DENY`, `nosniff` | `SECURE_SSL=True` |
| **Secrets** uniquement dans l'environnement ; historique git vérifié sans secret | `.gitignore`, `.env.example` |
| **Aucune donnée de carte** stockée ni journalisée côté boutique (test dédié) | `apps/paiement/tests.py` |
| **Aucun CSV client** dans git | `.gitignore` (`data/clients/`) |
| **Back-offices** réservés au personnel ; un client ne peut ni voir, ni payer, ni annuler la commande d'un autre (404) | `apps/noyau/tests_securite.py` |
| **Un compte, un rôle** : client, équipe, administrateur, livreur ; chacun refusé (403) hors de son espace, les comptes de travail ne commandent pas | `apps/comptes/tests_roles.py` |
| **Mot de passe oublié** : même réponse que l'adresse existe ou non | `apps/comptes/views.py` |
| **Déconnexion** en POST avec jeton CSRF | `templates/comptes/tableau_de_bord.html` |

Rapport des scénarios S1 à S15 et tableau de sécurité : [`docs/SCENARIOS_ORAL.md`](docs/SCENARIOS_ORAL.md).

---

## 13. Tests

```powershell
python manage.py test
```

**168 tests, tous verts** (1 ignoré quand aucune base PostgreSQL de test n'est configurée : la course au dernier coffret sur PostgreSQL, à activer avec `TEST_POSTGRES_URL`). Le réseau est remplacé par un transport en mémoire pendant les tests (`apps/noyau/essais.py`), ce qui permet de simuler une banque en panne ou des notifications perdues.

Ce qui est couvert : machine à états, réservation et libération du stock, calculs de TVA et d'arrondi, numérotation des factures, signature et rejeu des notifications, idempotence, disjoncteur, rapprochement, parcours COD complet, caisse, import CSV, comptes et limites, contrôle d'accès, CSRF, réglages de production.

| Document | Contenu |
|---|---|
| [`docs/TESTS_PAIEMENT.md`](docs/TESTS_PAIEMENT.md) | Tests **T1 à T18** du paiement, chacun relié à ses tests automatiques et à sa capture numérotée (`docs/captures/t00…t18`) |
| [`docs/SCENARIOS_ORAL.md`](docs/SCENARIOS_ORAL.md) | Scénarios **S1 à S15** notés OK / Partiel / KO / Non testé |
| [`docs/HEBERGEMENT.md`](docs/HEBERGEMENT.md) | Tests en ligne **H1 à H10**, tous réussis |

---

## 14. Mise en ligne

**Niveau H1** : Render (service web gratuit, HTTPS automatique) + **Neon** (PostgreSQL gratuit). La base est **hors du serveur**, car le disque d'un service Render gratuit est effacé à chaque déploiement.

- Le service est décrit dans [`render.yaml`](render.yaml) ; chaque envoi sur la branche `main` redéploie.
- [`deploiement/build.sh`](deploiement/build.sh) : dépendances, construction Vite, `collectstatic`, `migrate`, cache en base, catalogue de démonstration **au premier déploiement seulement**, compte d'administration, `check --deploy`.
- Démarrage : `gunicorn darna.wsgi:application --workers 1 --threads 4`.
- Secrets : `SECRET_KEY` et les secrets de la banque générés par Render ; `DATABASE_URL` et le mot de passe d'administration saisis dans le tableau de bord.
- **Sauvegarde restaurée et vérifiée** : en local (sauvegarde → base neuve → empreintes identiques) et en ligne (branche Neon `restauration-oral`, copie de la base à un instant passé).
- **Plan B** pour l'oral : version locale sans Internet, vidéo [`docs/plan-b/`](docs/plan-b/), captures.

Étapes E1 à E13, tests H1 à H10, sauvegarde et plan B : [`docs/HEBERGEMENT.md`](docs/HEBERGEMENT.md). Choix de l'hébergeur : [`docs/CHOIX_HEBERGEMENT.md`](docs/CHOIX_HEBERGEMENT.md).

---

## 15. Documentation du projet

| Livrable du cours | Fichier |
|---|---|
| Suivi par jalon J1 → J10, avec « Comment l'expliquer au prof » | [`docs/PROGRESS.md`](docs/PROGRESS.md) |
| Diagramme des états de commande (carte et COD) | [`docs/diagrammes/etats-commande.md`](docs/diagrammes/etats-commande.md) |
| Tableau des tests T1 → T18 avec captures | [`docs/TESTS_PAIEMENT.md`](docs/TESTS_PAIEMENT.md) |
| Extrait du journal des paiements (sans secret) | [`docs/JOURNAL_PAIEMENT.md`](docs/JOURNAL_PAIEMENT.md) |
| Choix du niveau de paiement (A/B/C) | [`docs/CHOIX_NIVEAU.md`](docs/CHOIX_NIVEAU.md) |
| Règles du groupe | [`docs/REGLES_GROUPE.md`](docs/REGLES_GROUPE.md) |
| Choix d'hébergement | [`docs/CHOIX_HEBERGEMENT.md`](docs/CHOIX_HEBERGEMENT.md) |
| Tests en ligne H1 → H10, sauvegarde restaurée, plan B | [`docs/HEBERGEMENT.md`](docs/HEBERGEMENT.md) |
| Variables d'environnement (sans valeurs) | [`docs/VARIABLES_ENV.md`](docs/VARIABLES_ENV.md) |
| Scénarios de l'oral S1 → S15 | [`docs/SCENARIOS_ORAL.md`](docs/SCENARIOS_ORAL.md) |
| Préparation de l'oral (réponses et « pourquoi ce choix ») | [`docs/ORAL.md`](docs/ORAL.md) |
| Vision, positionnement, architecture | [`docs/VISION.md`](docs/VISION.md), [`docs/POSITIONING.md`](docs/POSITIONING.md), [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) |
| Système de design, photos, import CSV | [`docs/DESIGN_SYSTEM.md`](docs/DESIGN_SYSTEM.md), [`docs/PHOTOS.md`](docs/PHOTOS.md), [`docs/IMPORT_CSV.md`](docs/IMPORT_CSV.md) |

---

## 16. Limites connues

- **Paiement de niveau A** : la banque est simulée par nous ; pas de 3-D Secure, remboursement manuel.
- **Offre gratuite** : mise en veille après 15 minutes (≈ 50 s au réveil), un seul processus.
- **Pas de tâche planifiée** (payante sur Render) : l'expiration des commandes se fait à la lecture des pages ; le rapprochement des paiements se lance à la main.
- **E-mails** affichés dans les journaux (pas de serveur SMTP configuré).
- **Photographies** des coffrets générées par intelligence artificielle pour le projet (mention en pied de page).
- **Entreprise fictive** : pas de registre de commerce ni de matricule fiscal ; les factures sont des exemples pédagogiques.

---

*Projet réalisé dans le cadre du cours « Gestion d'un e-commerce » — M1 Cybernétique.*
