from django.core.management.base import BaseCommand

from apps.passerelle import services
from apps.passerelle.models import Notification, StatutNotification


class Command(BaseCommand):
    help = "Passerelle simulée : renvoie les notifications que le marchand n'a pas acceptées (5 essais au plus)."

    def handle(self, *args, **options):
        en_echec = Notification.objects.filter(statut__in=[StatutNotification.ECHEC, StatutNotification.A_ENVOYER], tentatives__lt=5)
        for notification in en_echec.select_related("paiement"):
            ok = services.envoyer(notification)
            self.stdout.write(f"{notification.evenement_id} : {'délivrée' if ok else 'échec'}")
