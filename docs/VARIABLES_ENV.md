# Variables d'environnement

Toutes les valeurs sensibles vivent **hors du code** : dans `.env` en local (ignoré par git) et dans le tableau de bord Render en ligne. Ce document donne les **noms**, jamais les valeurs. Modèle à copier : `.env.example`.

Légende de la colonne « Render » : **générée** = Render tire une valeur aléatoire à la création (`generateValue` dans `render.yaml`) ; **saisie** = tapée à la main dans le tableau de bord (`sync: false`) ; **fixée** = écrite dans `render.yaml`, car elle n'a rien de secret.

## Sécurité et site

| Variable | Rôle | Secret ? | Local | Render |
|---|---|---|---|---|
| `SECRET_KEY` | Signe les sessions, les jetons CSRF et les liens de réinitialisation | **Oui** | longue chaîne aléatoire | générée |
| `DEBUG` | Pages d'erreur détaillées ; **False par défaut** | Non | `True` | fixée : `False` |
| `ALLOWED_HOSTS` | Noms de domaine acceptés par Django | Non | `localhost,127.0.0.1` | saisie : `darna-patisserie.onrender.com` |
| `CSRF_TRUSTED_ORIGINS` | Origines HTTPS acceptées pour les formulaires | Non | vide | saisie : `https://darna-patisserie.onrender.com` |
| `SECURE_SSL` | Active la redirection HTTPS, les cookies `Secure` et HSTS | Non | `False` | fixée : `True` |
| `NOMBRE_PROXYS` | Proxys de confiance devant Django, pour lire la vraie IP (limites de débit) | Non | `0` | fixée : `1` |
| `LOG_LEVEL` | Niveau des journaux | Non | `INFO` | (défaut `INFO`) |
| `DJANGO_VITE_DEV_MODE` | Sert le CSS/JS depuis le serveur Vite en développement | Non | `False` | (défaut `False`) |

## Base de données et cache

| Variable | Rôle | Secret ? | Local | Render |
|---|---|---|---|---|
| `DATABASE_URL` | Chaîne de connexion PostgreSQL (Neon) ; vide = SQLite local | **Oui** (contient le mot de passe) | vide | saisie |
| `DB_CONN_MAX_AGE` | Durée de vie des connexions (s) | Non | (défaut 60) | (défaut 60) |
| `TEST_POSTGRES_URL` | Base PostgreSQL de test pour la course T17 (branche Neon « test ») | **Oui** | optionnelle | — |
| `CACHE_URL` | Cache des limites de débit et du disjoncteur | Non | `locmemcache://` | fixée : `dbcache://darna_cache` |

## Paiement par carte (passerelle simulée)

| Variable | Rôle | Secret ? | Local | Render |
|---|---|---|---|---|
| `PASSERELLE_CLE_API` | Clé que la boutique présente à la banque (`Authorization: Bearer`) | **Oui** | générée avec `secrets.token_urlsafe(32)` | générée |
| `PASSERELLE_SECRET_WEBHOOK` | Secret partagé pour signer et vérifier les notifications (HMAC-SHA256) | **Oui** | idem | générée |
| `PASSERELLE_URL` | Adresse de l'API de la banque | Non | `http://127.0.0.1:8000/passerelle` | saisie : `https://darna-patisserie.onrender.com/passerelle` |
| `URL_BOUTIQUE` | Adresse publique de la boutique (URL de notification et de retour) | Non | `http://127.0.0.1:8000` | saisie : `https://darna-patisserie.onrender.com` |
| `PASSERELLE_DELAI_CONNEXION` | Délai maximum de connexion à la banque (s) | Non | `2` | (défaut 2) |
| `PASSERELLE_DELAI_LECTURE` | Délai maximum de réponse de la banque (s) | Non | `5` | (défaut 5) |

## Règles du groupe (voir `REGLES_GROUPE.md`)

| Variable | Rôle | Valeur |
|---|---|---|
| `CARTE_DELAI_PAIEMENT_MIN` | Réservation du stock pendant le paiement carte (min) | 15 |
| `COD_MONTANT_MAX_MILLIMES` | Plafond du paiement à la livraison | 300000 (300 TND) |
| `COD_APPELS_MAX` | Appels sans réponse avant annulation | 3 |
| `LIVRAISON_TENTATIVES_MAX` | Passages du livreur avant retour | 2 |
| `TIMBRE_FISCAL_MILLIMES` | Timbre fiscal par facture | 1000 (1 TND) |

## E-mails et comptes

| Variable | Rôle | Secret ? | Local | Render |
|---|---|---|---|---|
| `EMAIL_URL` | Serveur d'envoi ; `consolemail://` affiche les e-mails dans les journaux | **Oui** si SMTP réel | `consolemail://` | (défaut console) |
| `DEFAULT_FROM_EMAIL` | Expéditeur des e-mails | Non | `Darna Pâtisserie <bonjour@darna.example>` | (défaut) |
| `DJANGO_SUPERUSER_EMAIL` | Identifiant du compte d'administration créé au premier déploiement | Non | — | saisie |
| `DJANGO_SUPERUSER_PASSWORD` | Son mot de passe | **Oui** | — | saisie |
| `LIVREURS_MOT_DE_PASSE` | Mot de passe des comptes livreurs de démonstration (Karim, Sami) ; absent = aucun compte créé | **Oui** | `.env` | saisie |

## Construction (Render)

| Variable | Rôle | Valeur |
|---|---|---|
| `PYTHON_VERSION` | Version de Python sur Render | 3.12.8 |
| `NODE_VERSION` | Version de Node pour construire le CSS/JS avec Vite | 22 |

**Règle de groupe :** aucun secret dans git, dans une capture d'écran, dans un message ou dans le journal des paiements. Un secret exposé se change aussitôt dans le tableau de bord (Render redéploie tout seul).
