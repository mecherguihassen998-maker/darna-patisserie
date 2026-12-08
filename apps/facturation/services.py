"""Émission des factures et des avoirs.

Garanties :
- une seule facture par commande (contrainte OneToOne en base + vérification) ;
- numérotation continue, sans trou ni doublon, par série et par année ;
- le total de la facture est recalculé ligne par ligne et doit égaler le total
  figé de la commande, au millime près, sinon rien n'est émis ;
- jamais de suppression : une correction se fait par un avoir.
"""

from __future__ import annotations

import logging

from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from apps.commandes.models import Commande
from apps.noyau.tva import LigneTaxable, Ventilation, ventiler

from .models import Avoir, CompteurDocument, Facture, LigneFacture

logger = logging.getLogger("darna.facturation")


class IncoherenceMontant(Exception):
    pass


def prochain_numero(serie: str, annee: int | None = None) -> str:
    """Réserve le numéro suivant de la série. À appeler DANS la transaction qui crée le document."""
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError("La numérotation doit se faire dans la transaction qui crée la pièce.")
    annee = annee or timezone.localdate().year
    try:
        with transaction.atomic():  # point de sauvegarde : création concurrente de la ligne du compteur
            CompteurDocument.objects.get_or_create(serie=serie, annee=annee)
    except IntegrityError:
        pass  # une autre transaction vient de créer la ligne : on continue avec elle
    # L'UPDATE pose un verrou d'écriture sur la ligne jusqu'à la fin de la transaction.
    CompteurDocument.objects.filter(serie=serie, annee=annee).update(dernier_numero=F("dernier_numero") + 1)
    numero = CompteurDocument.objects.get(serie=serie, annee=annee).dernier_numero
    return f"{serie}-{annee}-{numero:06d}"


def lignes_taxables(commande: Commande) -> list[LigneTaxable]:
    lignes = [
        LigneTaxable(l.libelle, l.quantite, l.prix_unitaire_ttc, l.taux_tva_pb)
        for l in commande.lignes.all().order_by("pk")
    ]
    if commande.frais_livraison_ttc:
        zone = commande.gouvernorat.zone.nom if commande.gouvernorat else ""
        lignes.append(LigneTaxable(f"Livraison — {zone}", 1, commande.frais_livraison_ttc, commande.taux_tva_livraison_pb))
    return lignes


def _ventilation_json(v: Ventilation) -> dict:
    return {str(t.taux_pb): {"ht": t.ht, "tva": t.tva, "ttc": t.ttc} for t in v.par_taux}


def emettre_facture(commande: Commande) -> Facture:
    """Émet la facture de la commande (idempotent : renvoie l'existante si déjà émise)."""
    existante = Facture.objects.filter(commande=commande).first()
    if existante:
        return existante
    with transaction.atomic():
        lignes = lignes_taxables(commande)
        ventilation = ventiler(lignes, timbre_millimes=commande.timbre_fiscal)
        if ventilation.total_ttc != commande.total_ttc:
            raise IncoherenceMontant(
                f"Commande {commande.reference} : total recalculé {ventilation.total_ttc} ≠ total figé {commande.total_ttc}"
            )
        facture = Facture.objects.create(
            numero=prochain_numero("F"),
            commande=commande,
            mode_paiement=commande.mode_paiement,
            nom_client=commande.nom_destinataire or (commande.client.get_full_name() if commande.client else ""),
            total_ht=ventilation.total_ht,
            total_tva=ventilation.total_tva,
            timbre_fiscal=ventilation.timbre,
            total_ttc=ventilation.total_ttc,
            ventilation=_ventilation_json(ventilation),
        )
        LigneFacture.objects.bulk_create(
            LigneFacture(
                facture=facture, libelle=l.libelle, quantite=l.quantite, prix_unitaire_ttc=l.prix_unitaire_ttc,
                taux_tva_pb=l.taux_pb, ht=l.ht, tva=l.tva, ttc=l.ttc,
            )
            for l in lignes
        )
    logger.info("Facture %s émise pour %s (%s millimes)", facture.numero, commande.reference, facture.total_ttc)
    return facture


def emettre_avoir(facture: Facture, motif: str) -> Avoir:
    """Avoir total : crédite l'intégralité de la facture (y compris le timbre). La facture reste intacte."""
    with transaction.atomic():
        avoir = Avoir.objects.create(
            numero=prochain_numero("AV"),
            facture=facture,
            motif=motif,
            total_ht=facture.total_ht,
            total_tva=facture.total_tva,
            timbre_fiscal=facture.timbre_fiscal,
            total_ttc=facture.total_ttc,
            ventilation=facture.ventilation,
        )
    logger.info("Avoir %s émis sur %s : %s", avoir.numero, facture.numero, motif)
    return avoir


def emettre_avoir_partiel(facture: Facture, lignes: list[LigneTaxable], motif: str) -> Avoir:
    """Avoir partiel (livraison partielle) : crédite seulement les lignes données, TVA recalculée
    ligne par ligne comme sur la facture. Le timbre fiscal n'est pas crédité : la facture existe toujours."""
    ventilation = ventiler(lignes, timbre_millimes=0)
    if ventilation.total_ttc <= 0 or ventilation.total_ttc > facture.total_ttc - facture.timbre_fiscal:
        raise IncoherenceMontant(f"Avoir partiel de {ventilation.total_ttc} impossible sur {facture.numero}")
    with transaction.atomic():
        avoir = Avoir.objects.create(
            numero=prochain_numero("AV"), facture=facture, motif=motif[:255],
            total_ht=ventilation.total_ht, total_tva=ventilation.total_tva, timbre_fiscal=0,
            total_ttc=ventilation.total_ttc, ventilation=_ventilation_json(ventilation),
        )
    logger.info("Avoir partiel %s émis sur %s : %s", avoir.numero, facture.numero, motif)
    return avoir
