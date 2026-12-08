"""Couche anti-corruption vers la passerelle : le reste de la boutique ne voit ni HTTP, ni JSON,
ni le vocabulaire de la banque. Toute panne devient une seule exception : PasserelleIndisponible."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass

from django.conf import settings
from django.urls import reverse

from apps.noyau import http

from .disjoncteur import PASSERELLE as disjoncteur

journal = logging.getLogger("darna.paiement")


class PasserelleIndisponible(Exception):
    """La banque ne répond pas (délai, 5xx, disjoncteur ouvert) : proposer le paiement à la livraison."""


@dataclass(frozen=True)
class SessionPaiement:
    identifiant: str
    url_paiement: str


@dataclass(frozen=True)
class EtatDistant:
    """Ce que la passerelle dit d'un paiement, traduit : en_attente, acceptee ou refusee."""

    identifiant: str
    statut: str
    reference: str
    montant: int
    devise: str


STATUTS = {"en_attente": "en_attente", "accepte": "acceptee", "refuse": "refusee"}


def _url(chemin: str) -> str:
    return settings.PASSERELLE["URL"].rstrip("/") + chemin


def url_boutique(nom: str, *args) -> str:
    return settings.PASSERELLE["URL_BOUTIQUE"].rstrip("/") + reverse(nom, args=args)


def _appeler(methode: str, chemin: str, corps: dict | None = None, cle_idempotence: str = "") -> dict:
    if not disjoncteur.autorise():
        raise PasserelleIndisponible("disjoncteur ouvert")
    entetes = {"Authorization": f"Bearer {settings.PASSERELLE['CLE_API']}"}
    if cle_idempotence:
        entetes["Idempotency-Key"] = cle_idempotence
    donnees = json.dumps(corps).encode() if corps is not None else None
    try:
        code, contenu = http.requete(methode, _url(chemin), donnees, entetes)
    except http.EchecHttp as erreur:
        disjoncteur.echec()
        journal.warning("Passerelle injoignable : %s", erreur)
        raise PasserelleIndisponible(str(erreur)) from erreur
    if code >= 500:
        disjoncteur.echec()
        journal.warning("Passerelle en erreur : HTTP %s", code)
        raise PasserelleIndisponible(f"HTTP {code}")
    disjoncteur.succes()
    if code >= 400:  # notre faute (clé API, demande) : ce n'est pas une panne de la banque
        journal.error("Passerelle : demande refusée, HTTP %s", code)
        raise PasserelleIndisponible(f"HTTP {code}")
    try:
        return http.lire_json((code, contenu))
    except http.EchecHttp as erreur:
        raise PasserelleIndisponible("réponse illisible") from erreur


def creer_session(*, reference: str, montant: int, devise: str, cle_idempotence: str) -> SessionPaiement:
    reponse = _appeler("POST", "/api/paiements/", {
        "reference": reference, "montant": montant, "devise": devise,
        "url_retour": url_boutique("paiement:retour", reference),
        "url_notification": url_boutique("paiement:notification"),
    }, cle_idempotence=cle_idempotence)
    try:
        return SessionPaiement(identifiant=str(reponse["paiement_id"]), url_paiement=str(reponse["url_paiement"]))
    except KeyError as erreur:
        raise PasserelleIndisponible("réponse incomplète") from erreur


def etat_paiement(identifiant: str) -> EtatDistant:
    reponse = _appeler("GET", f"/api/paiements/{identifiant}/")
    try:
        return EtatDistant(identifiant=identifiant, statut=STATUTS[reponse["statut"]], reference=str(reponse["reference"]),
                           montant=int(reponse["montant"]), devise=str(reponse["devise"]))
    except (KeyError, ValueError, TypeError) as erreur:
        raise PasserelleIndisponible("réponse incomplète") from erreur
