"""Empreinte d'une base : nombre de lignes par table métier, total des commandes, numéros de facture.

Sert à prouver une restauration : on la lance sur la base d'origine puis sur la copie restaurée
(même code, autre DATABASE_URL) ; les deux sorties doivent être identiques (voir docs/HEBERGEMENT.md).

    python manage.py empreinte_donnees > origine.txt
    DATABASE_URL=… python manage.py empreinte_donnees > copie.txt
    diff origine.txt copie.txt
"""

from django.apps import apps
from django.core.management.base import BaseCommand
from django.db.models import Sum

APPLICATIONS = ("catalogue", "commandes", "comptes", "facturation", "livraison", "paiement", "passerelle")


class Command(BaseCommand):
    help = "Affiche l'empreinte des données métier, pour comparer une base et sa copie restaurée."

    def handle(self, *args, **options):
        from apps.commandes.models import Commande
        from apps.facturation.models import Facture

        for modele in apps.get_models():
            if modele._meta.app_label in APPLICATIONS:
                self.stdout.write(f"{modele._meta.label}={modele.objects.count()}")
        self.stdout.write(f"total_commandes_millimes={Commande.objects.aggregate(s=Sum('total_ttc'))['s'] or 0}")
        self.stdout.write("factures=" + ",".join(Facture.objects.order_by("numero").values_list("numero", flat=True)))
