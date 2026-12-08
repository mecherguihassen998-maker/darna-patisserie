"""Paiement par carte, côté boutique. Aucun numéro de carte ni aucun secret n'est stocké ici."""

from django.db import models


class StatutTentative(models.TextChoices):
    EN_ATTENTE = "en_attente", "En attente (client sur la page de la banque)"
    ACCEPTEE = "acceptee", "Acceptée"
    REFUSEE = "refusee", "Refusée"


class TentativePaiement(models.Model):
    """Une session de paiement ouverte chez la passerelle pour une commande.

    La clé d'idempotence « <référence>-<numéro> » est envoyée à la passerelle : cliquer deux fois
    sur « Payer » renvoie la MÊME session, donc une seule transaction. Après un refus, le client
    peut réessayer : c'est une nouvelle tentative (numéro + 1), donc une nouvelle clé.
    """

    commande = models.ForeignKey("commandes.Commande", on_delete=models.PROTECT, related_name="tentatives")
    numero = models.PositiveSmallIntegerField()
    cle_idempotence = models.CharField(max_length=60, unique=True)
    identifiant_passerelle = models.CharField(max_length=40, blank=True, db_index=True)
    url_paiement = models.URLField(max_length=300, blank=True)
    statut = models.CharField(max_length=12, choices=StatutTentative.choices, default=StatutTentative.EN_ATTENTE)
    cree_le = models.DateTimeField(auto_now_add=True)
    modifie_le = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["commande", "-numero"]
        constraints = [models.UniqueConstraint(fields=["commande", "numero"], name="tentative_numero_unique")]
        verbose_name = "tentative de paiement"

    def __str__(self) -> str:
        return f"{self.commande} · tentative {self.numero} · {self.get_statut_display()}"


class Source(models.TextChoices):
    NOTIFICATION = "notification", "Notification serveur (webhook)"
    RAPPROCHEMENT = "rapprochement", "Rapprochement (commande planifiée)"


class Resultat(models.TextChoices):
    ACCEPTE = "accepte", "Acceptée et appliquée"
    REJETE = "rejete", "Rejetée"
    IGNORE = "ignore", "Ignorée (déjà traitée)"


class JournalPaiement(models.Model):
    """Journal des paiements : UNE ligne par notification reçue, acceptée ou rejetée.

    Jamais de numéro de carte, jamais de secret, jamais la signature. Le motif est un code court
    (signature_invalide, montant_incorrect…) : il n'est jamais renvoyé à l'appelant.
    """

    recu_le = models.DateTimeField(auto_now_add=True, db_index=True)
    source = models.CharField(max_length=14, choices=Source.choices)
    evenement_id = models.CharField(max_length=60, blank=True, db_index=True)
    reference = models.CharField(max_length=40, blank=True, db_index=True)
    identifiant_passerelle = models.CharField(max_length=40, blank=True)
    type = models.CharField(max_length=30, blank=True)
    montant = models.IntegerField(null=True, blank=True, help_text="En millimes, tel que reçu")
    devise = models.CharField(max_length=3, blank=True)
    resultat = models.CharField(max_length=8, choices=Resultat.choices)
    motif = models.CharField(max_length=60)
    statut_commande = models.CharField(max_length=20, blank=True, help_text="Statut de la commande après traitement")

    class Meta:
        ordering = ["-recu_le", "-pk"]
        verbose_name = "entrée du journal des paiements"
        verbose_name_plural = "journal des paiements"

    @property
    def statut_commande_libelle(self) -> str:
        from apps.commandes.etats import LIBELLES, Statut
        try:
            return LIBELLES[Statut(self.statut_commande)]
        except ValueError:
            return self.statut_commande

    def __str__(self) -> str:
        return f"{self.recu_le:%d/%m %H:%M} · {self.reference or '?'} · {self.resultat} · {self.motif}"
