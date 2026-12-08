"""Limitation du nombre d'essais (connexion, mot de passe oublié, et paiement en Phase 7).

Principe : un compteur par clé dans le cache, qui expire tout seul à la fin de
la fenêtre. Les clés sont hachées : ni l'adresse e-mail ni l'IP n'apparaissent
en clair dans le cache.
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass

from django.conf import settings
from django.core.cache import cache
from django.http import HttpRequest

journal = logging.getLogger("darna.securite")


@dataclass(frozen=True)
class Limiteur:
    nom: str
    essais_max: int
    fenetre_secondes: int

    def _cle(self, identifiant: str) -> str:
        empreinte = hashlib.sha256(f"{self.nom}:{identifiant}".encode()).hexdigest()[:32]
        return f"limite:{self.nom}:{empreinte}"

    def est_bloque(self, identifiant: str) -> bool:
        return cache.get(self._cle(identifiant), 0) >= self.essais_max

    def compter_echec(self, identifiant: str) -> None:
        cle = self._cle(identifiant)
        if cache.add(cle, 1, self.fenetre_secondes):
            return
        try:
            essais = cache.incr(cle)
        except ValueError:  # la clé a expiré entre add() et incr()
            cache.add(cle, 1, self.fenetre_secondes)
            return
        if essais == self.essais_max:
            journal.warning("Limite « %s » atteinte pour %s", self.nom, self._cle(identifiant)[-12:])

    def reinitialiser(self, identifiant: str) -> None:
        cache.delete(self._cle(identifiant))

    @property
    def minutes(self) -> int:
        return max(1, self.fenetre_secondes // 60)


QUINZE_MINUTES = 15 * 60

CONNEXION_PAR_COMPTE = Limiteur("connexion-compte", essais_max=5, fenetre_secondes=QUINZE_MINUTES)
CONNEXION_PAR_IP = Limiteur("connexion-ip", essais_max=20, fenetre_secondes=QUINZE_MINUTES)
MOT_DE_PASSE_OUBLIE_PAR_IP = Limiteur("mdp-oublie-ip", essais_max=5, fenetre_secondes=60 * 60)


def adresse_ip(request: HttpRequest) -> str:
    """IP du client. Derrière le proxy de Render, on lit X-Forwarded-For en partant de la droite :
    seules les entrées ajoutées par nos propres proxys sont fiables (le client peut écrire ce qu'il veut à gauche)."""
    proxys = settings.NOMBRE_PROXYS
    transmises = [ip.strip() for ip in request.META.get("HTTP_X_FORWARDED_FOR", "").split(",") if ip.strip()]
    if proxys and len(transmises) >= proxys:
        return transmises[-proxys]
    return request.META.get("REMOTE_ADDR", "")
