from functools import lru_cache

from django.contrib.staticfiles import finders
from django.db import models
from django.templatetags.static import static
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


class Occasion(models.Model):
    """Catégorie principale : on achète un coffret *pour* une occasion (visite, Aïd, fiançailles…)."""

    slug = models.SlugField(max_length=40, unique=True)
    nom = models.CharField(max_length=80)
    nom_ar = models.CharField("nom en arabe", max_length=80, blank=True)
    accroche = models.CharField(max_length=160, blank=True)
    ordre = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["ordre", "nom"]
        verbose_name_plural = "occasions"

    def __str__(self) -> str:
        return self.nom


class TypePatisserie(models.Model):
    """Étiquette secondaire pour filtrer (baklawa, makroudh…). Un coffret assorti en porte plusieurs."""

    slug = models.SlugField(max_length=40, unique=True)
    nom = models.CharField(max_length=80)
    nom_ar = models.CharField("nom en arabe", max_length=80, blank=True)

    class Meta:
        ordering = ["nom"]
        verbose_name = "type de pâtisserie"
        verbose_name_plural = "types de pâtisserie"

    def __str__(self) -> str:
        return self.nom


class ProduitQuerySet(models.QuerySet):
    def en_vente(self):
        """Ce que voit le client : produits actifs, y compris en rupture (affichés « épuisé »)."""
        return self.filter(actif=True).select_related("occasion").prefetch_related("types")


SEUIL_STOCK_FAIBLE = 3


@lru_cache(maxsize=512)
def _url_statique_existante(chemin: str) -> str:
    return static(chemin) if finders.find(chemin) else ""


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
    occasion = models.ForeignKey(Occasion, on_delete=models.PROTECT, related_name="produits")
    types = models.ManyToManyField(TypePatisserie, blank=True, related_name="produits", verbose_name="types de pâtisserie")
    accroche = models.CharField(max_length=160, blank=True, help_text="Une phrase sous le nom, sur la carte produit.")
    description = models.TextField(blank=True)
    ingredients = models.TextField("ingrédients", blank=True)
    allergenes = models.CharField("allergènes", max_length=200, blank=True)
    poids_g = models.PositiveIntegerField("poids net (g)")
    nb_pieces = models.PositiveSmallIntegerField("nombre de pièces", null=True, blank=True)
    conservation_jours = models.PositiveSmallIntegerField("conservation (jours)", default=15)
    photo = models.CharField(
        max_length=200, blank=True,
        help_text="Chemin du fichier statique, ex. produits/vis-assortiment-12.webp (versionné avec le site, "
                  "car le disque de l'hébergeur est effacé à chaque déploiement).",
    )
    en_vedette = models.BooleanField("mis en avant", default=False)
    prix_ttc_millimes = models.PositiveIntegerField("prix TTC (millimes)")
    taux_tva = models.ForeignKey(TauxTVA, on_delete=models.PROTECT, related_name="produits")
    stock = models.PositiveIntegerField("disponible à la vente", default=0)
    stock_reserve = models.PositiveIntegerField("réservé", default=0)
    actif = models.BooleanField(default=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    modifie_le = models.DateTimeField(auto_now=True)

    objects = ProduitQuerySet.as_manager()

    class Meta:
        ordering = ["occasion__ordre", "nom"]
        constraints = [
            models.CheckConstraint(condition=Q(stock__gte=0), name="produit_stock_jamais_negatif"),
            models.CheckConstraint(condition=Q(stock_reserve__gte=0), name="produit_reserve_jamais_negative"),
            models.CheckConstraint(condition=Q(prix_ttc_millimes__gt=0), name="produit_prix_positif"),
            models.CheckConstraint(condition=Q(poids_g__gt=0), name="produit_poids_positif"),
        ]

    def __str__(self) -> str:
        return f"{self.nom} [{self.sku}]"

    @property
    def prix(self) -> Montant:
        return Montant(self.prix_ttc_millimes)

    @property
    def en_rupture(self) -> bool:
        return self.stock == 0

    @property
    def stock_faible(self) -> bool:
        """« Plus que 2 » : on prévient sans mentir. Le chiffre affiché est le vrai stock disponible."""
        return 0 < self.stock <= SEUIL_STOCK_FAIBLE

    @property
    def photo_url(self) -> str:
        """URL de la photo si le fichier existe vraiment, sinon '' (la carte affiche alors l'étiquette dessinée)."""
        return _url_statique_existante(self.photo) if self.photo else ""

    @property
    def stock_physique(self) -> int:
        """Ce qui est réellement en atelier : disponible + réservé par des commandes en cours."""
        return self.stock + self.stock_reserve


class ImportCatalogue(models.Model):
    """Journal des imports CSV : qui, quand, quel fichier, simulation ou réel, et le rapport.
    Le contenu du fichier n'est pas conservé."""

    cree_le = models.DateTimeField(auto_now_add=True)
    auteur = models.CharField(max_length=150, blank=True)
    nom_fichier = models.CharField(max_length=200, blank=True)
    simulation = models.BooleanField()
    nb_crees = models.PositiveIntegerField("créés")
    nb_mis_a_jour = models.PositiveIntegerField("mis à jour")
    nb_inchanges = models.PositiveIntegerField("inchangés")
    nb_rejetees = models.PositiveIntegerField("rejetées")
    rapport = models.JSONField()

    class Meta:
        ordering = ["-cree_le"]
        verbose_name = "import de catalogue"
        verbose_name_plural = "imports de catalogue"

    def __str__(self) -> str:
        mode = "Simulation" if self.simulation else "Import"
        return f"{mode} du {self.cree_le:%d/%m/%Y %H:%M} · {self.nom_fichier}"
