from django.db import models
from django.db.models import Q

from apps.catalogue.models import TauxTVA
from apps.noyau.argent import Montant


class ZoneLivraison(models.Model):
    """Zone tarifaire (Z1 Grand Tunis, Z2 Côte, Z3 Intérieur et Sud). Données éditables dans l'admin."""

    code = models.CharField(max_length=4, unique=True)
    nom = models.CharField(max_length=60)
    frais_ttc_millimes = models.PositiveIntegerField("frais de livraison TTC (millimes)")
    taux_tva = models.ForeignKey(TauxTVA, on_delete=models.PROTECT, related_name="zones")
    cod_autorise = models.BooleanField("paiement à la livraison autorisé", default=True)

    class Meta:
        ordering = ["code"]
        verbose_name = "zone de livraison"
        constraints = [models.CheckConstraint(condition=Q(frais_ttc_millimes__gte=0), name="zone_frais_positifs")]

    def __str__(self) -> str:
        return f"{self.code} · {self.nom} ({Montant(self.frais_ttc_millimes)})"

    @property
    def frais(self) -> Montant:
        return Montant(self.frais_ttc_millimes)


class Gouvernorat(models.Model):
    nom = models.CharField(max_length=40, unique=True)
    nom_ar = models.CharField(max_length=40, blank=True)
    zone = models.ForeignKey(ZoneLivraison, on_delete=models.PROTECT, related_name="gouvernorats")

    class Meta:
        ordering = ["nom"]

    def __str__(self) -> str:
        return self.nom
