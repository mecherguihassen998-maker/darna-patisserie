# Hébergement (J10 · mise en ligne)

**Site en ligne :** https://darna-patisserie.onrender.com · back-office : `/atelier/` · administration : `/gestion/`
**Niveau :** H1 (Render gratuit + PostgreSQL Neon). Le pourquoi : `CHOIX_HEBERGEMENT.md`. Les variables : `VARIABLES_ENV.md`.

## Étapes de mise en ligne (E1 → E13)

Les intitulés officiels de la fiche n'étant pas joints au projet, les treize étapes ci-dessous suivent ses exigences (base persistante, variables d'environnement, `collectstatic`, HTTPS, URL publique de notification).

| # | Étape | Comment | Fait |
|---|---|---|---|
| E1 | Code sur un dépôt **privé** | GitHub `darna-patisserie`, branche `main` | ✅ |
| E2 | Aucun secret ni fichier client dans git | `.env`, `db.sqlite3`, `data/clients/` ignorés ; historique scanné (Phase 8) | ✅ |
| E3 | Base **persistante** hors du serveur | Neon, PostgreSQL, région Francfort, base `darna` | ✅ |
| E4 | Dépendances de production | `requirements.txt` : `gunicorn`, `psycopg`, `whitenoise`, `django-environ` | ✅ |
| E5 | Réglages lus dans l'environnement | `darna/settings.py` : `DEBUG` faux par défaut, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `DATABASE_URL` | ✅ |
| E6 | Fichiers statiques | Vite construit `frontend/dist`, `collectstatic` les ramasse, WhiteNoise les sert compressés (Brotli) avec un cache d'un an | ✅ |
| E7 | Script de construction | `deploiement/build.sh` : installation, Vite, `collectstatic`, `migrate`, `createcachetable`, catalogue de démonstration **au premier déploiement seulement**, `check --deploy` | ✅ |
| E8 | Description du service | `render.yaml` (Blueprint) : un service web, `gunicorn --workers 1 --threads 4` | ✅ |
| E9 | Secrets | `SECRET_KEY` et les deux secrets de la banque **générés par Render** ; `DATABASE_URL` et le mot de passe d'administration **saisis à la main** dans le tableau de bord | ✅ |
| E10 | Premier déploiement | Construction réussie, site servi par gunicorn derrière le proxy de Render | ✅ |
| E11 | HTTPS | Certificat automatique, `http://` redirigé en 301, HSTS 30 jours, cookies `Secure` | ✅ |
| E12 | URL publique de notification | `https://darna-patisserie.onrender.com/paiement/notification/` (la banque y envoie ses messages signés) | ✅ |
| E13 | Compte d'administration | Créé au premier déploiement depuis `DJANGO_SUPERUSER_EMAIL` / `DJANGO_SUPERUSER_PASSWORD` (Render gratuit n'a pas de console) | ✅ |

## Tests en ligne (H1 → H10)

Joués le 08/12/2026 contre le site en ligne : **10 sur 10 réussis**.

| # | Test | Résultat attendu | Résultat | Preuve |
|---|---|---|---|---|
| H1 | Le site répond en HTTPS | Accueil 200, cadenas | **OK** | `captures/phase9-en-ligne-accueil.png` |
| H2 | `http://` redirige vers `https://` | 301 vers `https://…` | **OK** (301) | en-têtes relevés |
| H3 | DEBUG coupé | Page inexistante = 404 simple, sans trace technique | **OK** | `captures/phase9-en-ligne-404.png` |
| H4 | En-têtes de sécurité | HSTS, `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy` | **OK** | en-têtes relevés |
| H5 | CSS, JS, photos et polices servis | 200, compressés, cache long | **OK** (Brotli, `max-age` 10 ans, `immutable`) | `captures/phase9-en-ligne-fiche.png` |
| H6 | La base est persistante | Les données sont dans Neon, pas sur le disque du serveur | **OK** : console Neon, table `catalogue_produit` = 24 lignes ; les commandes DAR-PE95RY et DAR-PL8MFE passées en ligne sont dans `commandes_commande` | `captures/phase9-en-ligne-boutique.png` |
| H7 | Back-office protégé | `/atelier/` et `/compte/` renvoient vers la connexion ; API de la banque sans clé = 401 | **OK** | `captures/phase9-en-ligne-atelier-connexion.png` |
| H8 | URL de notification publique et défendue | Une notification non signée reçoit seulement « Requête refusée. » (400) | **OK** | réponse relevée |
| H9 | Paiement carte en ligne | 4000 0000 0000 0002 refusée, puis 4242 4242 4242 4242 acceptée : commande « Payée », facture émise | **OK** : refus affiché « La banque a refusé la carte », rien débité, coffret réservé encore 14 min, trois choix (autre carte, à la livraison, annuler) ; puis « Merci, c'est payé. » et lien vers la facture | **DAR-PE95RY**, 40,000 TND (32 + 7 de livraison + 1 de timbre) |
| H10 | Paiement à la livraison en ligne | Commande COD « À confirmer », visible dans `/atelier/`, appel noté, bon de livraison imprimable | **OK** : « À confirmer » → « En préparation » après l'appel « Confirmé » ; bon de livraison « À encaisser en espèces : 26,500 TND » | **DAR-PL8MFE**, 26,500 TND |

**Pour rejouer H9 et H10** (5 minutes) : créer un compte client sur le site ; commander un coffret, payer par carte avec la carte refusée puis avec la carte acceptée (date future quelconque, cryptogramme quelconque) ; commander un second coffret en paiement à la livraison ; se connecter à `/atelier/` avec le compte d'administration, ouvrir la commande COD, noter l'appel « confirmé », imprimer le bon de livraison. 

## Sauvegarde et restauration sur une copie

**Principe :** une sauvegarde ne compte que si on a réussi à la **restaurer ailleurs** et vérifié que rien ne manque. La vérification se fait avec `python manage.py empreinte_donnees`, qui imprime le nombre de lignes de chaque table métier, le total des commandes et la liste des numéros de facture : la base d'origine et sa copie doivent donner **exactement** la même sortie.

### 1. Répétition en local (faite le 08/12/2026)

```
python manage.py dumpdata --natural-foreign --natural-primary -e contenttypes -e auth.permission -e sessions -e admin.logentry -o sauvegarde.json
DATABASE_URL=sqlite:///copie.sqlite3 python manage.py migrate
DATABASE_URL=sqlite:///copie.sqlite3 python manage.py loaddata sauvegarde.json      → 196 objets installés
python manage.py empreinte_donnees > origine.txt
DATABASE_URL=sqlite:///copie.sqlite3 python manage.py empreinte_donnees > copie.txt
diff origine.txt copie.txt                                                          → aucune différence
```

Extrait de l'empreinte (identique des deux côtés) : 15 commandes, 31 lignes, 4 factures `F-2026-000001` à `F-2026-000004`, 6 entrées au journal des paiements, total des commandes 1 379,000 TND.

### 2. La base en ligne (Neon)

Neon garde l'historique des écritures. **Restaurer sur une copie** = créer une **branche** de la base à un instant passé : c'est une copie complète, la production n'est pas touchée.

1. Console Neon → projet `darna-patisserie` → **Branches → Create branch** → « Past point in time », quelques minutes avant maintenant → nom `restauration-AAAAMMJJ`.
2. Copier la chaîne de connexion de la branche (Connect → branche `restauration-…`, base `darna`).
3. Sur un ordinateur de l'équipe, sans jamais écrire les chaînes dans un fichier suivi par git :
   ```
   DATABASE_URL=<chaîne de main>            python manage.py empreinte_donnees > origine.txt
   DATABASE_URL=<chaîne de la restauration> python manage.py empreinte_donnees > copie.txt
   diff origine.txt copie.txt
   ```
   Si des commandes ont été passées entre l'instant choisi et maintenant, la différence porte uniquement sur elles : c'est la preuve que la copie date bien de l'instant demandé.
4. Supprimer la branche de restauration une fois la preuve notée.

**Résultat en ligne (08/12/2026) :** branche **`restauration-oral`**, copie de `main` à **21:00** (heure de Paris). La commande carte DAR-PE95RY a été créée à 21:05 et payée à 21:10 : elle est **absente** de la copie, de même que DAR-PL8MFE ; la commande DAR-JFWEUZ, plus ancienne, y est. La copie contient donc exactement l'état de la base à 21:00 : la restauration à un instant passé fonctionne, sans toucher à la production. La branche est gardée pour la montrer à l'oral.

## Plan B pour le jour de l'oral

| Risque | Ce qu'on fait |
|---|---|
| Le site dort (offre gratuite) : 50 s d'attente | Ouvrir https://darna-patisserie.onrender.com **2 minutes avant** de passer, puis `/atelier/` une fois connecté. |
| Render ou Neon en panne, pas de réseau dans la salle | **Version locale** sur l'ordinateur : `.venv\Scripts\activate`, `python manage.py runserver`, http://127.0.0.1:8000. La banque simulée tourne sur la même machine : le paiement carte complet fonctionne sans Internet. Comptes de démonstration et commandes déjà en place dans `db.sqlite3`. |
| Démonstration du paiement carte en direct | Le remplissage automatique du navigateur peut proposer d'autres numéros dans les champs de carte : taper le numéro à la main et vérifier avant de cliquer sur « Payer ». |
| L'ordinateur lui-même pose problème | **Vidéo** `docs/plan-b/paiement-carte-local.webm` (30 s) : accueil, fiche d'un coffret, commande, page de la banque, carte 4242…, « Merci, c'est payé ». Et les **captures** : `docs/captures/t00…t18` (chaque test de paiement), `phase7-*`, `phase8-*`, `phase9-en-ligne-*`. |
| Une question sur un cas qu'on ne peut pas rejouer en direct (banque en panne, rejeu, course au dernier coffret) | Les tests automatiques : `python manage.py test` (168 tests, ~40 s) et `docs/TESTS_PAIEMENT.md`, qui relie chaque cas à son test et à sa capture. |

**Check-list la veille :** le site en ligne répond ; `runserver` démarre en local ; la vidéo se lit hors connexion ; le mot de passe d'administration est connu de deux personnes du groupe.
