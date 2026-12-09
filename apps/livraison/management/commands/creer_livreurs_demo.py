"""Crée les comptes livreurs de démonstration (groupe « Livreurs »).

Le mot de passe n'est jamais écrit dans le code : il vient de --mot-de-passe ou de la variable
d'environnement LIVREURS_MOT_DE_PASSE. Sans l'un ni l'autre, la commande ne fait rien.
Relancer la commande ne change pas un mot de passe existant (sauf avec --reinitialiser).
"""

import os

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.comptes.models import GROUPE_LIVREURS

LIVREURS = [
    {"email": "livreur.karim@darna.example", "first_name": "Karim", "last_name": "Ben Salah", "telephone": "+21620111222"},
    {"email": "livreur.sami@darna.example", "first_name": "Sami", "last_name": "Trabelsi", "telephone": "+21620333444"},
]


class Command(BaseCommand):
    help = "Crée les comptes livreurs de démonstration (mot de passe : --mot-de-passe ou LIVREURS_MOT_DE_PASSE)."

    def add_arguments(self, parser):
        parser.add_argument("--mot-de-passe", default="")
        parser.add_argument("--reinitialiser", action="store_true", help="Remet le mot de passe des comptes existants.")

    @transaction.atomic
    def handle(self, *args, mot_de_passe, reinitialiser, **options):
        mot_de_passe = mot_de_passe or os.environ.get("LIVREURS_MOT_DE_PASSE", "")
        if not mot_de_passe:
            self.stdout.write("LIVREURS_MOT_DE_PASSE absent : aucun compte livreur créé.")
            return
        if len(mot_de_passe) < 10:
            raise CommandError("Mot de passe trop court (10 caractères au moins).")
        groupe, _ = Group.objects.get_or_create(name=GROUPE_LIVREURS)
        Utilisateur = get_user_model()
        for donnees in LIVREURS:
            compte = Utilisateur.objects.filter(email__iexact=donnees["email"]).first()
            if compte is None:
                compte = Utilisateur.objects.create_user(password=mot_de_passe, **donnees)
                etat = "créé"
            else:
                if reinitialiser:
                    compte.set_password(mot_de_passe)
                    compte.save(update_fields=["password"])
                etat = "mot de passe remis" if reinitialiser else "déjà là"
            if compte.is_staff:
                raise CommandError(f"{compte.email} est un compte du personnel : il ne peut pas être livreur.")
            compte.groups.add(groupe)
            self.stdout.write(f"{compte.email} : {etat}, groupe {GROUPE_LIVREURS}.")
