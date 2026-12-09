from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.catalogue.models import Produit
from apps.livraison.models import Gouvernorat
from apps.noyau.argent import Montant

from .etats import ModePaiement, Statut


class EtatStock(models.TextChoices):
    """Où en est le stock de CETTE commande. Sert de verrou d'idempotence :
    une libération ou une consommation ne s'applique qu'une seule fois."""

    AUCUN = "aucun", "Rien de réservé"
    RESERVE = "reserve", "Réservé"
    CONSOMME = "consomme", "Sorti du stock"
    LIBERE = "libere", "Libéré"
    REMIS = "remis", "Remis en stock (retour)"


class Commande(models.Model):
    """Agrégat Commande (racine). Les lignes n'existent qu'à travers elle.

    Le statut PANIER représente le panier : rien n'est réservé tant que la
    commande n'est pas validée. À la validation, les totaux sont figés : ils ne
    changent plus, et chaque notification de paiement est comparée à total_ttc.
    """

    reference = models.CharField(max_length=20, unique=True, null=True, blank=True)
    client = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="commandes")
    livreur = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                related_name="tournee", verbose_name="livreur assigné")
    cle_session = models.CharField(max_length=40, blank=True, db_index=True)
    statut = models.CharField(max_length=20, choices=[(s.value, s.libelle) for s in Statut], default=Statut.PANIER, db_index=True)
    mode_paiement = models.CharField(max_length=10, choices=[(m.value, m.libelle) for m in ModePaiement], blank=True)
    etat_stock = models.CharField(max_length=10, choices=EtatStock.choices, default=EtatStock.AUCUN)

    # Livraison
    gouvernorat = models.ForeignKey(Gouvernorat, null=True, blank=True, on_delete=models.PROTECT)
    nom_destinataire = models.CharField(max_length=120, blank=True)
    telephone = models.CharField(max_length=20, blank=True)
    adresse = models.CharField(max_length=255, blank=True)

    # Totaux figés à la validation (millimes)
    total_produits_ttc = models.PositiveIntegerField(default=0)
    frais_livraison_ttc = models.PositiveIntegerField(default=0)
    taux_tva_livraison_pb = models.PositiveIntegerField(default=0)
    timbre_fiscal = models.PositiveIntegerField(default=0)
    total_ttc = models.PositiveIntegerField(default=0)
    devise = models.CharField(max_length=3, default="TND", editable=False)

    valide_le = models.DateTimeField(null=True, blank=True)
    expire_le = models.DateTimeField(null=True, blank=True, db_index=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    modifie_le = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-cree_le"]
        constraints = [
            models.CheckConstraint(
                condition=Q(statut=Statut.PANIER) | Q(total_ttc=models.F("total_produits_ttc") + models.F("frais_livraison_ttc") + models.F("timbre_fiscal")),
                name="commande_total_coherent",
            ),
        ]

    def __str__(self) -> str:
        return self.reference or f"Panier #{self.pk}"

    @property
    def total(self) -> Montant:
        return Montant(self.total_ttc)

    def lignes_stock(self) -> list[tuple[int, int]]:
        return [(l.produit_id, l.quantite) for l in self.lignes.all()]


class LigneCommande(models.Model):
    """Ligne de commande. Le libellé, le prix et le taux sont copiés au moment de la
    validation : changer le prix d'un produit ne modifie jamais une commande passée."""

    commande = models.ForeignKey(Commande, on_delete=models.CASCADE, related_name="lignes")
    produit = models.ForeignKey(Produit, on_delete=models.PROTECT, related_name="+")
    quantite = models.PositiveIntegerField()
    libelle = models.CharField(max_length=120, blank=True)
    sku = models.CharField(max_length=40, blank=True)
    prix_unitaire_ttc = models.PositiveIntegerField(default=0)
    taux_tva_pb = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(quantite__gt=0), name="ligne_quantite_positive"),
            models.UniqueConstraint(fields=["commande", "produit"], name="ligne_unique_par_produit"),
        ]

    @property
    def total_ttc(self) -> int:
        return self.prix_unitaire_ttc * self.quantite


class JournalTransition(models.Model):
    """Trace de CHAQUE tentative de changement de statut, acceptée ou refusée."""

    commande = models.ForeignKey(Commande, on_delete=models.CASCADE, related_name="journal")
    depuis = models.CharField(max_length=20)
    vers = models.CharField(max_length=20)
    accepte = models.BooleanField()
    motif = models.CharField(max_length=255, blank=True)
    acteur = models.CharField(max_length=80, help_text="client, admin:<login>, systeme:expiration, passerelle…")
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["cree_le", "pk"]
        verbose_name = "journal des transitions"
