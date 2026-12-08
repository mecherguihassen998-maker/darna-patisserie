"""Cœur de la passerelle simulée : créer un paiement, décider avec une carte de test,
signer et envoyer la notification au marchand."""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import secrets
import time
from dataclasses import dataclass

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.noyau.http import EchecHttp, poster_json

from .models import Notification, Paiement, StatutNotification, StatutPaiement

journal = logging.getLogger("darna.passerelle")

CARTE_ACCEPTEE = "4242424242424242"
CARTE_REFUSEE = "4000000000000002"


class DemandeInvalide(Exception):
    pass


class CarteInconnue(Exception):
    """Numéro qui n'est pas une carte de test : rien ne change, on le dit au client."""


def _identifiant(prefixe: str) -> str:
    return f"{prefixe}_{secrets.token_hex(10)}"


def creer_paiement(*, cle_idempotence: str, reference: str, montant: int, devise: str, url_retour: str, url_notification: str) -> tuple[Paiement, bool]:
    """Idempotent : la même clé renvoie le même paiement (cliquer deux fois sur « Payer » = une transaction)."""
    if montant <= 0 or devise != "TND":
        raise DemandeInvalide("montant ou devise invalide")
    existant = Paiement.objects.filter(cle_idempotence=cle_idempotence).first()
    if existant:
        if (existant.reference_marchand, existant.montant, existant.devise) != (reference, montant, devise):
            raise DemandeInvalide("clé d'idempotence déjà utilisée pour une autre demande")
        return existant, False
    try:
        with transaction.atomic():
            return Paiement.objects.create(
                identifiant=_identifiant("pay"), cle_idempotence=cle_idempotence, reference_marchand=reference,
                montant=montant, devise=devise, url_retour=url_retour, url_notification=url_notification,
            ), True
    except IntegrityError:  # deux requêtes simultanées avec la même clé
        return Paiement.objects.get(cle_idempotence=cle_idempotence), False


@dataclass(frozen=True)
class Carte:
    numero: str
    expiration: str
    cvc: str

    @property
    def chiffres(self) -> str:
        return "".join(c for c in self.numero if c.isdigit())


def regler(paiement: Paiement, carte: Carte) -> Paiement:
    """Décide avec une carte de test, puis prévient le marchand. Un paiement déjà traité ne bouge plus."""
    chiffres = carte.chiffres
    if chiffres not in (CARTE_ACCEPTEE, CARTE_REFUSEE):
        raise CarteInconnue
    with transaction.atomic():
        paiement = Paiement.objects.select_for_update().get(pk=paiement.pk)
        if paiement.statut != StatutPaiement.EN_ATTENTE:
            return paiement
        paiement.statut = StatutPaiement.ACCEPTE if chiffres == CARTE_ACCEPTEE else StatutPaiement.REFUSE
        paiement.carte_fin = chiffres[-4:]
        paiement.traite_le = timezone.now()
        paiement.save(update_fields=["statut", "carte_fin", "traite_le"])
        notification = _preparer_notification(paiement)
    envoyer(notification)   # après la transaction : le marchand verra un paiement déjà enregistré
    return paiement


def _preparer_notification(paiement: Paiement) -> Notification:
    type_ = "paiement.accepte" if paiement.statut == StatutPaiement.ACCEPTE else "paiement.refuse"
    evenement_id = _identifiant("evt")
    corps = json.dumps({
        "evenement_id": evenement_id, "type": type_, "paiement_id": paiement.identifiant,
        "reference": paiement.reference_marchand, "montant": paiement.montant, "devise": paiement.devise,
        "cree_le": int(time.time()),
    }, separators=(",", ":"))
    return Notification.objects.create(paiement=paiement, evenement_id=evenement_id, type=type_, corps=corps)


def signer(corps: bytes, horodatage: int | None = None) -> str:
    """En-tête « t=<horodatage>,v1=<HMAC-SHA256 hex de "t.corps"> » (le schéma de Stripe)."""
    horodatage = horodatage or int(time.time())
    secret = settings.PASSERELLE["SECRET_WEBHOOK"].encode()
    signature = hmac.new(secret, f"{horodatage}.".encode() + corps, hashlib.sha256).hexdigest()
    return f"t={horodatage},v1={signature}"


def envoyer(notification: Notification) -> bool:
    """POST signé vers le marchand. Délais courts ; un échec reste « à renvoyer »."""
    corps = notification.corps.encode()
    notification.tentatives += 1
    try:
        code = poster_json(notification.paiement.url_notification, corps, {"X-Passerelle-Signature": signer(corps)})
    except EchecHttp as erreur:
        notification.statut, notification.derniere_reponse = StatutNotification.ECHEC, None
        journal.warning("Notification %s non délivrée : %s", notification.evenement_id, erreur)
    else:
        notification.derniere_reponse = code
        notification.statut = StatutNotification.ENVOYEE if 200 <= code < 300 else StatutNotification.ECHEC
        if notification.statut == StatutNotification.ENVOYEE:
            notification.envoyee_le = timezone.now()
    notification.save(update_fields=["statut", "tentatives", "derniere_reponse", "envoyee_le"])
    return notification.statut == StatutNotification.ENVOYEE
