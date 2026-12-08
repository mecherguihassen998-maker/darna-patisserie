"""Cas d'utilisation des commandes : valider, changer de statut, expirer.

Chaque fonction publique est une transaction complète. Les règles (quelles
transitions, quels effets) viennent de etats.py ; ici on les applique.
Toute transition refusée est journalisée et remontée à l'appelant.
"""

from __future__ import annotations

import logging
import secrets
from datetime import datetime, timedelta
from functools import wraps

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.catalogue import stock
from apps.facturation import services as facturation
from apps.noyau.argent import Montant

from .etats import EffetFacture, EffetStock, ModePaiement, Statut, TransitionRefusee, decider
from .models import Commande, EtatStock, JournalTransition

logger = logging.getLogger("darna.commandes")
ALPHABET_REFERENCE = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # sans 0/O, 1/I : lisible au téléphone


class ValidationImpossible(Exception):
    """Refus métier avec un message en français, affichable tel quel au client."""


def regles() -> dict:
    return settings.DARNA


def _journal(commande_id: int, depuis: str, vers: str, *, accepte: bool, acteur: str, motif: str = "") -> None:
    JournalTransition.objects.create(
        commande_id=commande_id, depuis=depuis, vers=vers, accepte=accepte, acteur=acteur, motif=motif[:255]
    )


def _journaliser_les_refus(fonction):
    """Une transition refusée annule sa transaction, puis on écrit le refus dans le journal (hors transaction)."""

    @wraps(fonction)
    def enveloppe(commande_id: int, *args, acteur: str, **kwargs):
        try:
            return fonction(commande_id, *args, acteur=acteur, **kwargs)
        except TransitionRefusee as refus:
            _journal(commande_id, refus.depuis, refus.vers, accepte=False, acteur=acteur, motif=refus.raison)
            logger.warning("Transition refusée sur la commande %s : %s (par %s)", commande_id, refus, acteur)
            raise

    return enveloppe


def nouvelle_reference() -> str:
    while True:
        reference = "DAR-" + "".join(secrets.choice(ALPHABET_REFERENCE) for _ in range(6))
        if not Commande.objects.filter(reference=reference).exists():
            return reference


# --- Validation (Panier -> Validée | À confirmer) ------------------------------------------

@_journaliser_les_refus
@transaction.atomic
def valider_commande(commande_id: int, mode: ModePaiement | str, *, acteur: str, maintenant: datetime | None = None) -> Commande:
    maintenant = maintenant or timezone.now()
    mode = ModePaiement(mode)
    commande = Commande.objects.select_for_update().get(pk=commande_id)
    cible = Statut.VALIDEE if mode is ModePaiement.CARTE else Statut.A_CONFIRMER
    decider(commande.statut, cible, mode)  # lève TransitionRefusee si la commande n'est plus un panier

    if commande.client_id is None:
        raise ValidationImpossible("Connectez-vous ou créez votre compte pour valider la commande.")
    lignes = list(commande.lignes.select_related("produit__taux_tva").order_by("pk"))
    if not lignes:
        raise ValidationImpossible("Votre panier est vide.")
    if commande.gouvernorat is None:
        raise ValidationImpossible("Choisissez le gouvernorat de livraison.")

    # 1. Figer les lignes : libellé, prix et taux du moment.
    for ligne in lignes:
        p = ligne.produit
        ligne.libelle, ligne.sku = p.nom, p.sku
        ligne.prix_unitaire_ttc, ligne.taux_tva_pb = p.prix_ttc_millimes, p.taux_tva.taux_pb
        ligne.save(update_fields=["libelle", "sku", "prix_unitaire_ttc", "taux_tva_pb"])

    # 2. Figer les totaux.
    zone = commande.gouvernorat.zone
    commande.total_produits_ttc = sum(l.total_ttc for l in lignes)
    commande.frais_livraison_ttc = zone.frais_ttc_millimes
    commande.taux_tva_livraison_pb = zone.taux_tva.taux_pb
    commande.timbre_fiscal = regles()["TIMBRE_FISCAL_MILLIMES"]
    commande.total_ttc = commande.total_produits_ttc + commande.frais_livraison_ttc + commande.timbre_fiscal

    # 3. Règles du paiement à la livraison.
    if mode is ModePaiement.COD:
        if not zone.cod_autorise:
            raise ValidationImpossible(f"Le paiement à la livraison n'est pas proposé en zone {zone.nom}. Vous pouvez payer par carte.")
        plafond = regles()["COD_MONTANT_MAX_MILLIMES"]
        if commande.total_ttc > plafond:
            raise ValidationImpossible(
                f"Le paiement à la livraison est limité à {Montant(plafond)}. "
                f"Votre commande fait {Montant(commande.total_ttc)} : vous pouvez payer par carte."
            )

    # 4. Réserver le stock (atomique ; lève StockInsuffisant et annule tout).
    stock.reserver(commande.lignes_stock())

    commande.reference = nouvelle_reference()
    commande.statut, commande.mode_paiement, commande.etat_stock = cible, mode, EtatStock.RESERVE
    commande.valide_le = maintenant
    commande.expire_le = maintenant + timedelta(minutes=regles()["CARTE_DELAI_PAIEMENT_MIN"]) if mode is ModePaiement.CARTE else None
    commande.save()
    _journal(commande.pk, Statut.PANIER, cible, accepte=True, acteur=acteur, motif=f"Total figé : {commande.total}")
    return commande


# --- Toutes les autres transitions ----------------------------------------------------------

def _appliquer_stock(commande: Commande, effet: EffetStock, intact: bool) -> str:
    lignes = commande.lignes_stock()
    etat = commande.etat_stock
    if effet is EffetStock.CONSOMMER:
        if etat != EtatStock.RESERVE:
            raise stock.IncoherenceStock(f"{commande} : rien de réservé à consommer (état {etat})")
        stock.consommer(lignes)
        return EtatStock.CONSOMME
    if effet is EffetStock.RESERVER_PUIS_CONSOMMER:
        stock.reserver(lignes)  # lève StockInsuffisant si le stock est parti entre-temps
        stock.consommer(lignes)
        return EtatStock.CONSOMME
    if effet is EffetStock.LIBERER:
        if etat == EtatStock.RESERVE:
            stock.liberer(lignes)
            return EtatStock.LIBERE
        return etat  # déjà libéré : rien à refaire (idempotent)
    if effet is EffetStock.REMETTRE_SI_INTACT:
        if etat == EtatStock.CONSOMME and intact:
            stock.remettre_en_stock(lignes)
            return EtatStock.REMIS
        return etat  # article abîmé : il ne revient pas en vente
    return etat


@_journaliser_les_refus
@transaction.atomic
def changer_statut(commande_id: int, vers: Statut | str, *, acteur: str, motif: str = "", intact: bool = True) -> Commande:
    vers = Statut(vers)
    if vers in (Statut.VALIDEE, Statut.A_CONFIRMER):
        raise ValueError("La validation passe par valider_commande().")
    commande = Commande.objects.select_for_update().get(pk=commande_id)
    depuis = Statut(commande.statut)
    decision = decider(depuis, vers, commande.mode_paiement)

    commande.etat_stock = _appliquer_stock(commande, decision.stock, intact)
    commande.statut = vers
    commande.save(update_fields=["statut", "etat_stock", "modifie_le"])

    if decision.facture is EffetFacture.EMETTRE:
        facturation.emettre_facture(commande)
    elif decision.facture is EffetFacture.AVOIR and hasattr(commande, "facture"):
        facturation.emettre_avoir(commande.facture, motif or decision.regle.evenement)

    note = motif or decision.regle.evenement
    if decision.stock is EffetStock.REMETTRE_SI_INTACT and not intact:
        note += " (article non intact : pas de remise en stock)"
    _journal(commande.pk, depuis, vers, accepte=True, acteur=acteur, motif=note)
    return commande


# --- Expiration et paiement tardif ---------------------------------------------------------

def expirer_si_echue(commande: Commande, maintenant: datetime | None = None) -> Commande:
    """Vérification « paresseuse » à la lecture : une commande carte échue est expirée au moment où on la regarde."""
    maintenant = maintenant or timezone.now()
    if commande.statut == Statut.VALIDEE and commande.expire_le and commande.expire_le <= maintenant:
        try:
            return changer_statut(commande.pk, Statut.EXPIREE, acteur="systeme:lecture", motif="Délai de paiement dépassé")
        except TransitionRefusee:
            commande.refresh_from_db()  # payée entre-temps : on garde le nouvel état
    return commande


def expirer_commandes_echues(maintenant: datetime | None = None) -> list[str]:
    """Utilisé par la commande `manage.py expirer_commandes` (à lancer chaque minute)."""
    maintenant = maintenant or timezone.now()
    expirees = []
    echues = Commande.objects.filter(statut=Statut.VALIDEE, expire_le__lte=maintenant).values_list("pk", flat=True)
    for pk in list(echues):
        try:
            commande = changer_statut(pk, Statut.EXPIREE, acteur="systeme:expiration", motif="Délai de paiement dépassé")
            expirees.append(commande.reference)
        except TransitionRefusee:
            continue  # payée pendant ce temps : c'est normal
    return expirees


def traiter_paiement_tardif(commande_id: int, *, acteur: str) -> Commande:
    """Règle du groupe : réactiver si le stock est encore là, sinon rembourser."""
    try:
        return changer_statut(commande_id, Statut.PAYEE, acteur=acteur, motif="Paiement tardif accepté : stock disponible")
    except stock.StockInsuffisant:
        return changer_statut(commande_id, Statut.REMBOURSEE, acteur=acteur, motif="Paiement tardif : stock épuisé, remboursement")
