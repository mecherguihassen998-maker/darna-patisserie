"""Paiement par carte, côté boutique : ouvrir une tentative (K2), recevoir la notification signée (K5-K7),
rapprocher les paiements dont la notification s'est perdue (K9).

Règle d'or : une commande ne passe « Payée » QUE par ce module, sur une notification serveur vérifiée
(ou le rapprochement, qui interroge la banque de serveur à serveur). Jamais par la page de retour du navigateur.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import time
from dataclasses import dataclass, field

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.catalogue.stock import StockInsuffisant
from apps.commandes import services as commandes
from apps.commandes.etats import ModePaiement, Statut, TransitionRefusee
from apps.commandes.models import Commande

from . import client
from .models import JournalPaiement, Resultat, Source, StatutTentative, TentativePaiement

journal = logging.getLogger("darna.paiement")

TYPES = {"paiement.accepte": StatutTentative.ACCEPTEE, "paiement.refuse": StatutTentative.REFUSEE}


class PaiementImpossible(Exception):
    """Refus affichable au client (commande plus payable)."""


# --- K2 : ouvrir (ou retrouver) la session de paiement ------------------------------------------

def tentative_en_cours(commande: Commande) -> TentativePaiement | None:
    return commande.tentatives.filter(statut=StatutTentative.EN_ATTENTE).order_by("-numero").first()


def ouvrir_tentative(commande: Commande) -> TentativePaiement:
    """Idempotent : tant qu'une tentative est en attente, on renvoie la même (même clé, même session).

    Aucune transaction n'est ouverte pendant l'appel HTTP : la passerelle (même base en local)
    doit pouvoir écrire pendant qu'on l'attend.
    """
    commande = commandes.expirer_si_echue(commande)
    if commande.statut != Statut.VALIDEE or commande.mode_paiement != ModePaiement.CARTE:
        raise PaiementImpossible("Cette commande ne peut plus être payée par carte.")
    tentative = tentative_en_cours(commande)
    if tentative is None:
        numero = (commande.tentatives.order_by("-numero").values_list("numero", flat=True).first() or 0) + 1
        try:
            tentative = TentativePaiement.objects.create(commande=commande, numero=numero, cle_idempotence=f"{commande.reference}-{numero}")
        except IntegrityError:  # double clic simultané : l'autre requête l'a créée
            tentative = tentative_en_cours(commande)
    if not tentative.url_paiement:
        session = client.creer_session(reference=commande.reference, montant=commande.total_ttc,
                                       devise=commande.devise, cle_idempotence=tentative.cle_idempotence)
        tentative.identifiant_passerelle, tentative.url_paiement = session.identifiant, session.url_paiement
        tentative.save(update_fields=["identifiant_passerelle", "url_paiement", "modifie_le"])
    return tentative


# --- K5 : vérifier la signature -----------------------------------------------------------------

def verifier_signature(corps: bytes, entete: str, maintenant: float | None = None) -> str | None:
    """None si la signature est bonne ; sinon un code (gardé dans le journal, jamais renvoyé)."""
    try:
        morceaux = dict(p.split("=", 1) for p in entete.split(","))
        horodatage, recue = int(morceaux["t"]), morceaux["v1"]
    except (ValueError, KeyError):
        return "signature_absente"
    secret = settings.PASSERELLE["SECRET_WEBHOOK"].encode()
    attendue = hmac.new(secret, f"{horodatage}.".encode() + corps, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(attendue.encode(), recue.encode()):  # temps constant
        return "signature_invalide"
    if abs((maintenant or time.time()) - horodatage) > settings.PASSERELLE["TOLERANCE_HORODATAGE"]:
        return "horodatage_hors_delai"
    return None


# --- K6-K7 : appliquer un résultat de paiement ---------------------------------------------------

@dataclass
class Evenement:
    source: str
    evenement_id: str
    type: str
    identifiant_passerelle: str
    reference: str
    montant: int | None
    devise: str
    trace: dict = field(default_factory=dict)


def _noter(ev: Evenement, resultat: str, motif: str, statut_commande: str = "") -> JournalPaiement:
    entree = JournalPaiement.objects.create(
        source=ev.source, evenement_id=ev.evenement_id[:60], reference=ev.reference[:40],
        identifiant_passerelle=ev.identifiant_passerelle[:40], type=ev.type[:30], montant=ev.montant,
        devise=ev.devise[:3], resultat=resultat, motif=motif, statut_commande=statut_commande,
    )
    niveau = logging.INFO if resultat != Resultat.REJETE else logging.WARNING
    journal.log(niveau, "Paiement %s %s : %s (%s)", ev.reference or "?", resultat, motif, ev.source)
    return entree


def appliquer(ev: Evenement) -> JournalPaiement:
    """Vérifications dans l'ordre : déjà traité ? référence ? paiement de CETTE commande ? montant ? devise ?"""
    if ev.evenement_id and JournalPaiement.objects.filter(evenement_id=ev.evenement_id, resultat=Resultat.ACCEPTE).exists():
        return _noter(ev, Resultat.IGNORE, "deja_traite")
    if ev.type not in TYPES:
        return _noter(ev, Resultat.REJETE, "type_inconnu")
    commande = Commande.objects.filter(reference=ev.reference).first()
    if commande is None:
        return _noter(ev, Resultat.REJETE, "reference_inconnue")
    tentative = commande.tentatives.filter(identifiant_passerelle=ev.identifiant_passerelle).first() if ev.identifiant_passerelle else None
    if tentative is None:
        return _noter(ev, Resultat.REJETE, "paiement_inconnu", commande.statut)
    if ev.montant != commande.total_ttc:
        return _noter(ev, Resultat.REJETE, "montant_incorrect", commande.statut)
    if ev.devise != commande.devise:
        return _noter(ev, Resultat.REJETE, "devise_incorrecte", commande.statut)

    nouveau = TYPES[ev.type]
    if tentative.statut != StatutTentative.EN_ATTENTE and tentative.statut != nouveau:
        return _noter(ev, Resultat.REJETE, "contradiction_avec_tentative", commande.statut)
    if tentative.statut != nouveau:
        tentative.statut = nouveau
        tentative.save(update_fields=["statut", "modifie_le"])

    if nouveau == StatutTentative.REFUSEE:
        # Règle du groupe : un refus ne change pas la commande. Elle reste Validée jusqu'à la fin
        # du délai : le client peut réessayer avec une autre carte, payer à la livraison ou annuler.
        return _noter(ev, Resultat.ACCEPTE, "paiement_refuse", commande.statut)

    acteur = f"passerelle:{ev.source}"
    commande = commandes.expirer_si_echue(commande)  # vérification paresseuse avant de décider
    try:
        if commande.statut == Statut.VALIDEE:
            commande = commandes.changer_statut(commande.pk, Statut.PAYEE, acteur=acteur, motif=f"Paiement {ev.identifiant_passerelle} accepté")
            return _noter(ev, Resultat.ACCEPTE, "paiement_accepte", commande.statut)
        if commande.statut == Statut.EXPIREE:
            commande = commandes.traiter_paiement_tardif(commande.pk, acteur=acteur)
            motif = "paiement_tardif_reactive" if commande.statut == Statut.PAYEE else "paiement_tardif_rembourse"
            return _noter(ev, Resultat.ACCEPTE, motif, commande.statut)
    except TransitionRefusee:
        commande.refresh_from_db()  # une autre notification est passée juste avant
    except StockInsuffisant:
        commande.refresh_from_db()
    if commande.statut == Statut.PAYEE or commande.statut in (Statut.EN_PREPARATION, Statut.EXPEDIEE, Statut.LIVREE):
        return _noter(ev, Resultat.IGNORE, "commande_deja_payee", commande.statut)
    # Annulée par le client puis payée dans un autre onglet : l'argent est pris, il faut le rendre.
    return _noter(ev, Resultat.ACCEPTE, "commande_annulee_a_rembourser", commande.statut)


def traiter_notification(corps: bytes, entete_signature: str) -> tuple[int, JournalPaiement]:
    """Point d'entrée du webhook. Renvoie le code HTTP à répondre et l'entrée du journal."""
    probleme = verifier_signature(corps, entete_signature)
    if probleme:
        return 400, _noter(Evenement(Source.NOTIFICATION, "", "", "", "", None, ""), Resultat.REJETE, probleme)
    try:
        donnees = json.loads(corps)
        ev = Evenement(
            source=Source.NOTIFICATION, evenement_id=str(donnees["evenement_id"]), type=str(donnees["type"]),
            identifiant_passerelle=str(donnees["paiement_id"]), reference=str(donnees["reference"]),
            montant=int(donnees["montant"]), devise=str(donnees["devise"]),
        )
    except (ValueError, KeyError, TypeError):
        return 400, _noter(Evenement(Source.NOTIFICATION, "", "", "", "", None, ""), Resultat.REJETE, "corps_illisible")
    with transaction.atomic():
        entree = appliquer(ev)
    return (400 if entree.resultat == Resultat.REJETE else 200), entree


# --- K9 : rapprochement -----------------------------------------------------------------------

def rapprocher(maintenant=None) -> list[JournalPaiement]:
    """Demande à la banque l'état des tentatives restées « en attente » dont la commande est échue
    (ou expirée depuis moins de 24 h), et applique ce qu'elle répond. À lancer AVANT l'expiration."""
    maintenant = maintenant or timezone.now()
    a_verifier = TentativePaiement.objects.filter(
        statut=StatutTentative.EN_ATTENTE, identifiant_passerelle__gt="",
        commande__statut__in=[Statut.VALIDEE, Statut.EXPIREE],
        commande__expire_le__gte=maintenant - timezone.timedelta(hours=24),
    ).select_related("commande")
    entrees = []
    for tentative in a_verifier:
        try:
            distant = client.etat_paiement(tentative.identifiant_passerelle)
        except client.PasserelleIndisponible:
            journal.warning("Rapprochement interrompu : passerelle indisponible")
            break
        if distant.statut == StatutTentative.EN_ATTENTE:
            continue
        ev = Evenement(
            source=Source.RAPPROCHEMENT, evenement_id=f"rappro-{distant.identifiant}",
            type="paiement.accepte" if distant.statut == StatutTentative.ACCEPTEE else "paiement.refuse",
            identifiant_passerelle=distant.identifiant, reference=distant.reference,
            montant=distant.montant, devise=distant.devise,
        )
        with transaction.atomic():
            entrees.append(appliquer(ev))
    return entrees
