from django.core.management.base import BaseCommand

from apps.commandes.services import expirer_commandes_echues
from apps.paiement.services import rapprocher


class Command(BaseCommand):
    help = ("Rapprochement (à planifier toutes les 5 minutes) : demande à la banque l'état des paiements "
            "restés sans notification, applique les résultats, PUIS expire les commandes encore impayées.")

    def add_arguments(self, parser):
        parser.add_argument("--sans-expiration", action="store_true", help="Ne pas expirer ensuite les commandes échues.")

    def handle(self, *args, **options):
        entrees = rapprocher()
        for e in entrees:
            self.stdout.write(f"{e.reference} : {e.resultat} ({e.motif}) -> {e.statut_commande}")
        self.stdout.write(self.style.SUCCESS(f"{len(entrees)} paiement(s) rapproché(s)."))
        if not options["sans_expiration"]:
            expirees = expirer_commandes_echues()
            self.stdout.write(f"{len(expirees)} commande(s) expirée(s) : {', '.join(expirees) or '—'}")
