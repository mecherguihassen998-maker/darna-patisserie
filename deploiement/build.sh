#!/usr/bin/env bash
# Construction sur Render (Build Command : ./deploiement/build.sh). S'arrête à la première erreur.
set -o errexit -o pipefail

pip install -r requirements.txt

# CSS et JS : Vite construit frontend/dist (ignoré par git), que collectstatic ramasse ensuite.
(cd frontend && npm ci && npm run build)

python manage.py collectstatic --noinput
python manage.py migrate --noinput
python manage.py createcachetable
# Premier déploiement seulement : le catalogue de démonstration (jamais de fichier client).
python manage.py importer_catalogue data/demo/catalogue_demo.csv --appliquer --si-vide
python manage.py check --deploy --fail-level ERROR

# Compte d'administration : Render gratuit n'a pas de console. Si DJANGO_SUPERUSER_EMAIL et
# DJANGO_SUPERUSER_PASSWORD sont définis (tableau de bord, jamais dans git), le compte est créé
# au premier déploiement ; ensuite il existe déjà et on passe.
if [ -n "${DJANGO_SUPERUSER_EMAIL:-}" ] && [ -n "${DJANGO_SUPERUSER_PASSWORD:-}" ]; then
  python manage.py createsuperuser --noinput 2>/dev/null || echo "Compte d'administration déjà présent."
fi

# Comptes livreurs de démonstration : créés seulement si LIVREURS_MOT_DE_PASSE est défini
# dans le tableau de bord de Render (jamais dans git). Relancé à chaque déploiement sans effet.
python manage.py creer_livreurs_demo
