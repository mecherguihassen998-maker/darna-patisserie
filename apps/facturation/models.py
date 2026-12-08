from django.db import models

from apps.commandes.models import Commande
from apps.noyau.argent import Montant


class SuppressionInterdite(Exception):
    pass


class DocumentNonSupprimable(models.Model):
    """Une facture ou un avoir ne se supprime jamais : on corrige par un avoir."""

    class Meta:
        abstract = True

    def delete(self, *args, **kwargs):
        raise SuppressionInterdite("Une pièce comptable ne se supprime pas : émettre un avoir.")


class CompteurDocument(models.Model):
    """Compteur de numérotation, une ligne par (série, année).

    Le numéro est pris par un UPDATE … SET dernier_numero = dernier_numero + 1
    dans la MÊME transaction que la création de la facture : deux factures
    simultanées se mettent en file sur cette ligne (pas de doublon), et si la
    création échoue, la transaction annule aussi l'incrément (pas de trou).
    """

    serie = models.CharField(max_length=4)  # "F" facture, "AV" avoir
    annee = models.PositiveSmallIntegerField()
    dernier_numero = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["serie", "annee"], name="compteur_unique")]

    def __str__(self) -> str:
        return f"{self.serie}-{self.annee} : {self.dernier_numero}"


class Facture(DocumentNonSupprimable):
    numero = models.CharField(max_length=20, unique=True)
    commande = models.OneToOneField(Commande, on_delete=models.PROTECT, related_name="facture")
    emise_le = models.DateTimeField(auto_now_add=True)
    mode_paiement = models.CharField(max_length=10)
    nom_client = models.CharField(max_length=120)
    total_ht = models.PositiveIntegerField()
    total_tva = models.PositiveIntegerField()
    timbre_fiscal = models.PositiveIntegerField()
    total_ttc = models.PositiveIntegerField()
    ventilation = models.JSONField(help_text="Par taux : {taux_pb: {ht, tva, ttc}}")

    class Meta:
        ordering = ["numero"]

    def __str__(self) -> str:
        return f"Facture {self.numero} · {Montant(self.total_ttc)}"


class LigneFacture(models.Model):
    facture = models.ForeignKey(Facture, on_delete=models.PROTECT, related_name="lignes")
    libelle = models.CharField(max_length=120)
    quantite = models.PositiveIntegerField()
    prix_unitaire_ttc = models.PositiveIntegerField()
    taux_tva_pb = models.PositiveIntegerField()
    ht = models.PositiveIntegerField()
    tva = models.PositiveIntegerField()
    ttc = models.PositiveIntegerField()


class Avoir(DocumentNonSupprimable):
    """Facture d'avoir (note de crédit) : annule tout ou partie d'une facture sans la toucher."""

    numero = models.CharField(max_length=20, unique=True)
    facture = models.ForeignKey(Facture, on_delete=models.PROTECT, related_name="avoirs")
    motif = models.CharField(max_length=255)
    emis_le = models.DateTimeField(auto_now_add=True)
    total_ht = models.PositiveIntegerField()
    total_tva = models.PositiveIntegerField()
    timbre_fiscal = models.PositiveIntegerField(default=0)
    total_ttc = models.PositiveIntegerField(help_text="Montant crédité au client (positif)")
    ventilation = models.JSONField()

    class Meta:
        ordering = ["numero"]

    def __str__(self) -> str:
        return f"Avoir {self.numero} sur {self.facture.numero} · {Montant(self.total_ttc)}"
