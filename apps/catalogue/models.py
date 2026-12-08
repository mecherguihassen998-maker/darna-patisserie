from django.db import models
from django.db.models import Q

from apps.noyau.argent import Montant


class TauxTVA(models.Model):
    """Taux de TVA en points de base (7 % = 700). Ce sont des données : on les modifie sans toucher au code."""

    code = models.SlugField(max_length=30, unique=True)
    libelle = models.CharField(max_length=80)
    taux_pb = models.PositiveIntegerField(help_text="Points de base : 700 = 7 %, 1900 = 19 %")

    class Meta:
        verbose_name = "taux de TVA"
        verbose_name_plural = "taux de TVA"

    def __str__(self) -> str:
        return f"{self.libelle} ({self.taux_pb / 100:g} %)"


class Produit(models.Model):
    """Agrégat Produit. Le stock est découpé en deux compteurs :

    - ``stock``          : quantité disponible à la vente (ce que voit le client) ;
    - ``stock_reserve``  : quantité réservée par des commandes validées non encore payées / livrées.

    Le stock physique en atelier = stock + stock_reserve. Les deux ne peuvent
    jamais être négatifs : la base le garantit par des contraintes CHECK, en plus
    des UPDATE conditionnels du service de stock (apps/catalogue/stock.py).
    """

    sku = models.SlugField("référence (SKU)", max_length=40, unique=True)
    nom = models.CharField(max_length=120)
    nom_ar = models.CharField("nom en arabe", max_length=120, blank=True)
    prix_ttc_millimes = models.PositiveIntegerField("prix TTC (millimes)")
    taux_tva = models.ForeignKey(TauxTVA, on_delete=models.PROTECT, related_name="produits")
    stock = models.PositiveIntegerField("disponible à la vente", default=0)
    stock_reserve = models.PositiveIntegerField("réservé", default=0)
    actif = models.BooleanField(default=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    modifie_le = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["nom"]
        constraints = [
            models.CheckConstraint(condition=Q(stock__gte=0), name="produit_stock_jamais_negatif"),
            models.CheckConstraint(condition=Q(stock_reserve__gte=0), name="produit_reserve_jamais_negative"),
            models.CheckConstraint(condition=Q(prix_ttc_millimes__gt=0), name="produit_prix_positif"),
        ]

    def __str__(self) -> str:
        return f"{self.nom} [{self.sku}]"

    @property
    def prix(self) -> Montant:
        return Montant(self.prix_ttc_millimes)

    @property
    def en_rupture(self) -> bool:
        return self.stock == 0
