# Choix d'hébergement

## Les niveaux

| Niveau | Ce que c'est |
|---|---|
| **H0 · Local** | Le site tourne sur notre ordinateur (`runserver`, SQLite). Minimum exigé. |
| **H1 · En ligne, gratuit** | Une adresse publique en HTTPS, une base persistante. **Notre cible.** |
| H2 · En ligne, payant | Serveur toujours allumé, sauvegardes automatiques, nom de domaine à nous. |

## Notre choix : H1 sur Render, base PostgreSQL chez Neon

**Adresse :** https://darna-patisserie.onrender.com

| Besoin | Réponse |
|---|---|
| Adresse publique en HTTPS (la banque doit pouvoir joindre l'URL de notification) | Render fournit `*.onrender.com` avec un certificat HTTPS automatique. |
| Base **persistante** (pas de SQLite sur un disque qui s'efface) | Le disque d'un service Render gratuit est effacé à chaque déploiement : la base est donc **ailleurs**, chez **Neon** (PostgreSQL gratuit, région Francfort). |
| Déploiement simple et reproductible | Un fichier `render.yaml` (Blueprint) décrit tout le service ; `deploiement/build.sh` construit le site. Chaque push sur `main` redéploie. |
| Secrets hors du code | Variables saisies ou générées dans le tableau de bord Render (voir `VARIABLES_ENV.md`). |
| Restauration possible | Neon garde l'historique et sait créer une **copie de la base à un instant passé** (branche). |

**Pourquoi pas les autres :**
- **PythonAnywhere (gratuit)** : les comptes gratuits n'ont qu'un accès sortant filtré (liste blanche de sites) et pas de PostgreSQL ; la base aurait été SQLite ou MySQL, et l'appel de la boutique vers la banque devenait incertain.
- **Base PostgreSQL de Render (gratuite)** : supprimée au bout de 30 jours ; Neon n'a pas cette limite.
- **H0 seul** : une banque ne peut pas envoyer de notification à `127.0.0.1` ; on perdait la démonstration du paiement en ligne.

**Les limites :**
- **Mise en veille** : sans visite pendant 15 minutes, le service s'endort ; la visite suivante attend environ 50 secondes. Le jour de l'oral, on ouvre le site 2 minutes avant (voir le plan B dans `HEBERGEMENT.md`).
- **Un seul processus** (`--workers 1 --threads 4`) : suffisant pour une démonstration, pas pour une vraie charge.
- **Tâches planifiées** : les tâches cron de Render sont payantes. L'expiration des commandes est donc faite **au moment où on les lit** (page de commande, compte, atelier) ; le rapprochement des paiements se lance à la main (`rapprocher_paiements`).
- **E-mails** : affichés dans les journaux de Render (pas de serveur SMTP configuré).
