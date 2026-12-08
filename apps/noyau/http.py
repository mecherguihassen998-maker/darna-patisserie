"""Appels HTTP sortants avec des délais bornés (Release It! : chaque point d'intégration peut pendre).

- délai de connexion : 2 s ; délai de lecture : 5 s (réglables dans settings.PASSERELLE) ;
- bibliothèque standard uniquement (http.client) ;
- `transport` permet aux tests de brancher un client Django en mémoire à la place du réseau.
"""

from __future__ import annotations

import http.client
import json
import socket
from collections.abc import Callable
from urllib.parse import urlsplit

from django.conf import settings


class EchecHttp(Exception):
    """Délai dépassé, connexion refusée, réponse illisible : l'appelant décide quoi faire."""


Reponse = tuple[int, bytes]
transport: Callable[[str, str, bytes | None, dict], Reponse] | None = None


def _delais() -> tuple[float, float]:
    reglages = getattr(settings, "PASSERELLE", {})
    return reglages.get("DELAI_CONNEXION", 2.0), reglages.get("DELAI_LECTURE", 5.0)


def requete(methode: str, url: str, corps: bytes | None = None, entetes: dict | None = None) -> Reponse:
    entetes = {"Content-Type": "application/json", "Accept": "application/json", **(entetes or {})}
    if transport is not None:
        return transport(methode, url, corps, entetes)
    morceaux = urlsplit(url)
    classe = http.client.HTTPSConnection if morceaux.scheme == "https" else http.client.HTTPConnection
    connexion_max, lecture_max = _delais()
    chemin = morceaux.path or "/"
    if morceaux.query:
        chemin += "?" + morceaux.query
    connexion = classe(morceaux.hostname, morceaux.port, timeout=connexion_max)
    try:
        connexion.connect()
        connexion.sock.settimeout(lecture_max)
        connexion.request(methode, chemin, body=corps, headers=entetes)
        reponse = connexion.getresponse()
        return reponse.status, reponse.read(64 * 1024)
    except (OSError, socket.timeout, http.client.HTTPException) as erreur:
        raise EchecHttp(f"{methode} {morceaux.hostname} : {erreur.__class__.__name__}") from erreur
    finally:
        connexion.close()


def poster_json(url: str, corps: bytes, entetes: dict | None = None) -> int:
    return requete("POST", url, corps, entetes)[0]


def lire_json(reponse: Reponse) -> dict:
    try:
        return json.loads(reponse[1] or b"{}")
    except ValueError as erreur:
        raise EchecHttp("réponse JSON illisible") from erreur
