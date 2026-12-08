from django.db import models


class MessageContact(models.Model):
    """Message laissé par le formulaire de contact, lu dans le back-office.
    On ne garde ni l'adresse IP ni le navigateur : seulement ce que la personne a écrit."""

    class Sujet(models.TextChoices):
        COMMANDE = "commande", "Une commande en cours"
        EVENEMENT = "evenement", "Un mariage, des fiançailles, une grosse quantité"
        LIVRAISON = "livraison", "La livraison"
        AUTRE = "autre", "Autre chose"

    nom = models.CharField(max_length=120)
    email = models.EmailField()
    sujet = models.CharField(max_length=20, choices=Sujet.choices, default=Sujet.AUTRE)
    reference_commande = models.CharField("référence de commande", max_length=20, blank=True)
    message = models.TextField(max_length=2000)
    traite = models.BooleanField("traité", default=False)
    recu_le = models.DateTimeField("reçu le", auto_now_add=True)

    class Meta:
        ordering = ["traite", "-recu_le"]
        verbose_name = "message de contact"
        verbose_name_plural = "messages de contact"

    def __str__(self) -> str:
        return f"{self.nom} — {self.get_sujet_display()}"
