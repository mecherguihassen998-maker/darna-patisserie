from django.db import models

from apps.noyau.argent import Montant


class StatutPaiement(models.TextChoices):
    EN_ATTENTE = "en_attente", "En attente de la carte"
    ACCEPTE = "accepte", "Accepté"
    REFUSE = "refuse", "Refusé"


class Paiement(models.Model):
    """Une demande de paiement reçue d'un marchand.

    Le numéro de carte n'est JAMAIS enregistré, ni ici ni dans les journaux :
    on ne garde que ses 4 derniers chiffres, comme sur un ticket de caisse.
    """

    identifiant = models.CharField(max_length=40, unique=True)
    cle_idempotence = models.CharField(max_length=80, unique=True)
    reference_marchand = models.CharField(max_length=40, db_index=True)
    montant = models.PositiveIntegerField(help_text="En millimes")
    devise = models.CharField(max_length=3)
    url_retour = models.URLField(max_length=300)
    url_notification = models.URLField(max_length=300)
    statut = models.CharField(max_length=12, choices=StatutPaiement.choices, default=StatutPaiement.EN_ATTENTE)
    carte_fin = models.CharField("4 derniers chiffres", max_length=4, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    traite_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-cree_le"]
        verbose_name = "paiement (passerelle)"

    def __str__(self) -> str:
        return f"{self.identifiant} · {self.reference_marchand} · {self.get_statut_display()}"

    @property
    def montant_affiche(self) -> str:
        return str(Montant(self.montant))


class StatutNotification(models.TextChoices):
    A_ENVOYER = "a_envoyer", "À envoyer"
    ENVOYEE = "envoyee", "Envoyée (2xx)"
    ECHEC = "echec", "Échec, à renvoyer"


class Notification(models.Model):
    """Notification signée envoyée au serveur du marchand (le « webhook »)."""

    paiement = models.ForeignKey(Paiement, on_delete=models.CASCADE, related_name="notifications")
    evenement_id = models.CharField(max_length=40, unique=True)
    type = models.CharField(max_length=30)
    corps = models.TextField()
    statut = models.CharField(max_length=12, choices=StatutNotification.choices, default=StatutNotification.A_ENVOYER)
    tentatives = models.PositiveSmallIntegerField(default=0)
    derniere_reponse = models.PositiveSmallIntegerField(null=True, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    envoyee_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-cree_le"]

    def __str__(self) -> str:
        return f"{self.evenement_id} ({self.type})"


class EtatPasserelle(models.Model):
    """Interrupteur de démonstration : simuler une panne de la banque (API en 503)."""

    en_panne = models.BooleanField(default=False)

    class Meta:
        verbose_name = "état de la passerelle"

    def __str__(self) -> str:
        return "En panne (démonstration)" if self.en_panne else "En service"

    @classmethod
    def courant(cls) -> "EtatPasserelle":
        return cls.objects.get_or_create(pk=1)[0]
