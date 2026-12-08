"""Le panier : une Commande au statut PANIER, retrouvée par l'identifiant gardé en session.

On garde l'identifiant dans les *données* de session et non la clé de session :
Django change la clé à la connexion (protection contre la fixation de session),
alors que les données, elles, sont conservées. Le panier survit donc à la connexion.
Les prix affichés ici sont ceux du moment ; ils ne sont figés qu'à la validation.
"""

from __future__ import annotations

from dataclasses import dataclass

from django.db import transaction
from django.http import HttpRequest

from apps.catalogue.models import Produit

from .etats import Statut
from .models import Commande, LigneCommande

CLE_SESSION = "panier_id"
QUANTITE_MAX_PAR_LIGNE = 20


class AjoutImpossible(Exception):
    """Refus affichable tel quel au client."""


def panier_courant(request: HttpRequest, *, creer: bool = False) -> Commande | None:
    panier = None
    panier_id = request.session.get(CLE_SESSION)
    if panier_id:
        panier = Commande.objects.filter(pk=panier_id, statut=Statut.PANIER).first()
        if panier and panier.client_id and panier.client_id != getattr(request.user, "pk", None):
            panier = None  # le panier d'un autre compte (session partagée) : on n'y touche pas
    if panier is None and creer:
        if not request.session.session_key:
            request.session.save()
        panier = Commande.objects.create(cle_session=request.session.session_key)
        request.session[CLE_SESSION] = panier.pk
    if panier and request.user.is_authenticated and panier.client_id is None:
        panier.client = request.user
        panier.save(update_fields=["client", "modifie_le"])
    return panier


def oublier_panier(request: HttpRequest) -> None:
    request.session.pop(CLE_SESSION, None)


def quantite_autorisee(produit: Produit) -> int:
    return min(QUANTITE_MAX_PAR_LIGNE, produit.stock)


@transaction.atomic
def ajouter(panier: Commande, produit: Produit, quantite: int = 1) -> LigneCommande:
    if not produit.actif or produit.stock <= 0:
        raise AjoutImpossible(f"« {produit.nom} » est épuisé pour l'instant.")
    plafond, ajout = quantite_autorisee(produit), max(1, quantite)
    # get_or_create pose un point de sauvegarde : un double clic simultané retombe sur la ligne créée par l'autre requête.
    ligne, creee = LigneCommande.objects.select_for_update().get_or_create(
        commande=panier, produit=produit, defaults={"quantite": min(ajout, plafond)}
    )
    if not creee:
        ligne.quantite = min(ligne.quantite + ajout, plafond)
        ligne.save(update_fields=["quantite"])
    return ligne


def changer_quantite(panier: Commande, ligne_id: int, quantite: int) -> None:
    ligne = panier.lignes.select_related("produit").filter(pk=ligne_id).first()
    if ligne is None:
        return
    if quantite <= 0:
        ligne.delete()
        return
    ligne.quantite = max(1, min(quantite, quantite_autorisee(ligne.produit)))
    ligne.save(update_fields=["quantite"])


@dataclass(frozen=True)
class LigneAffichee:
    ligne: LigneCommande
    produit: Produit
    quantite: int
    total_millimes: int
    quantite_max: int


@dataclass(frozen=True)
class Resume:
    lignes: list[LigneAffichee]
    total_produits_millimes: int

    @property
    def nombre_articles(self) -> int:
        return sum(l.quantite for l in self.lignes)

    @property
    def vide(self) -> bool:
        return not self.lignes


def resumer(panier: Commande | None) -> Resume:
    if panier is None:
        return Resume([], 0)
    lignes = [
        LigneAffichee(l, l.produit, l.quantite, l.produit.prix_ttc_millimes * l.quantite, quantite_autorisee(l.produit))
        for l in panier.lignes.select_related("produit__occasion").order_by("pk")
    ]
    return Resume(lignes, sum(l.total_millimes for l in lignes))


def nombre_articles(request: HttpRequest) -> int:
    panier_id = request.session.get(CLE_SESSION)
    if not panier_id:
        return 0
    return sum(LigneCommande.objects.filter(commande_id=panier_id, commande__statut=Statut.PANIER).values_list("quantite", flat=True))


@transaction.atomic
def restaurer(request: HttpRequest, commande: Commande) -> Commande:
    """Remet dans un nouveau panier les coffrets d'une commande annulée (banque en panne, carte refusée).
    Les prix seront ceux du moment : ils sont refigés à la prochaine validation."""
    if not request.session.session_key:
        request.session.save()
    panier = Commande.objects.create(
        client=commande.client, cle_session=request.session.session_key, gouvernorat=commande.gouvernorat,
        nom_destinataire=commande.nom_destinataire, telephone=commande.telephone, adresse=commande.adresse,
    )
    for ligne in commande.lignes.select_related("produit"):
        if ligne.produit.actif and ligne.produit.stock > 0:
            LigneCommande.objects.create(commande=panier, produit=ligne.produit, quantite=min(ligne.quantite, quantite_autorisee(ligne.produit)))
    request.session[CLE_SESSION] = panier.pk
    return panier
