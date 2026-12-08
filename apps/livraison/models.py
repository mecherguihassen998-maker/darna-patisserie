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


# --- Paiement à la livraison : appels, tentatives, caisse --------------------------------------
# Les commandes sont désignées par chaîne ("commandes.Commande") : l'app commandes dépend déjà de
# celle-ci pour les gouvernorats, et une dépendance circulaire à l'import serait une erreur.

class ResultatAppel(models.TextChoices):
    CONFIRME = "confirme", "Confirmé"
    INJOIGNABLE = "injoignable", "Injoignable"
    ANNULE = "annule", "Annulé par le client"


class AppelConfirmation(models.Model):
    """Journal daté des appels de confirmation (C2). 3 « injoignable » = annulation automatique."""

    commande = models.ForeignKey("commandes.Commande", on_delete=models.CASCADE, related_name="appels")
    resultat = models.CharField(max_length=12, choices=ResultatAppel.choices)
    note = models.CharField(max_length=255, blank=True)
    agent = models.CharField(max_length=80)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["cree_le", "pk"]
        verbose_name = "appel de confirmation"

    def __str__(self) -> str:
        return f"{self.commande} · {self.get_resultat_display()} · {self.cree_le:%d/%m %H:%M}"


class ResultatLivraison(models.TextChoices):
    LIVRE = "livre", "Livré et encaissé"
    PARTIEL = "partiel", "Livraison partielle"
    ABSENT = "absent", "Client absent"
    REFUS = "refus", "Refus du colis"
    ADRESSE = "adresse", "Adresse erronée"


class TentativeLivraison(models.Model):
    """Chaque passage du livreur (C5). Le montant encaissé est celui que déclare le livreur :
    un écart avec le montant attendu est noté, il ne modifie JAMAIS la facture."""

    commande = models.ForeignKey("commandes.Commande", on_delete=models.CASCADE, related_name="tentatives_livraison")
    resultat = models.CharField(max_length=10, choices=ResultatLivraison.choices)
    montant_attendu = models.PositiveIntegerField(default=0, help_text="Millimes à encaisser (0 si payé par carte)")
    montant_encaisse = models.PositiveIntegerField(default=0, help_text="Millimes déclarés par le livreur")
    note = models.CharField(max_length=255, blank=True)
    livreur = models.CharField(max_length=80)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["cree_le", "pk"]
        verbose_name = "tentative de livraison"

    def __str__(self) -> str:
        return f"{self.commande} · {self.get_resultat_display()} · {self.cree_le:%d/%m %H:%M}"

    @property
    def ecart(self) -> int:
        return self.montant_encaisse - self.montant_attendu


class RemiseCaisse(models.Model):
    """Argent liquide remis par un livreur en fin de journée (C7). Rapproché avec les encaissements déclarés."""

    jour = models.DateField()
    livreur = models.CharField(max_length=80)
    montant_remis = models.PositiveIntegerField(help_text="En millimes")
    note = models.CharField(max_length=255, blank=True)
    enregistre_par = models.CharField(max_length=80)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-jour", "livreur"]
        constraints = [models.UniqueConstraint(fields=["jour", "livreur"], name="remise_unique_par_jour")]
        verbose_name = "remise de caisse"
        verbose_name_plural = "remises de caisse"

    def __str__(self) -> str:
        return f"{self.jour:%d/%m/%Y} · {self.livreur} · {Montant(self.montant_remis)}"
