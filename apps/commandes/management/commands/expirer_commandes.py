from django.core.management.base import BaseCommand

from apps.commandes.services import expirer_commandes_echues


class Command(BaseCommand):
    help = "Expire les commandes carte non payées après le délai (15 min) et libère leur stock."

    def handle(self, *args, **options):
        references = expirer_commandes_echues()
        self.stdout.write(self.style.SUCCESS(f"{len(references)} commande(s) expirée(s) {', '.join(references)}"))
