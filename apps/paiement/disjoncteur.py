"""Disjoncteur (Release It!) devant la passerelle.

- fermé : les appels passent ; chaque échec est compté sur une fenêtre de 60 s ;
- 5 échecs dans la fenêtre : ouvert pendant 30 s, on n'appelle plus la passerelle
  (le client voit tout de suite « paiement par carte indisponible », sans attendre 7 s) ;
- après 30 s : demi-ouvert, UN appel d'essai passe ; réussite = fermé, échec = rouvert.

L'état vit dans le cache partagé (base en production), donc il est commun à tous les processus.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from django.core.cache import cache

journal = logging.getLogger("darna.paiement")


@dataclass(frozen=True)
class Disjoncteur:
    nom: str
    seuil: int = 5
    fenetre: int = 60
    pause: int = 30

    @property
    def _echecs(self) -> str:
        return f"disjoncteur:{self.nom}:echecs"

    @property
    def _ouvert_le(self) -> str:
        return f"disjoncteur:{self.nom}:ouvert_le"

    @property
    def _essai(self) -> str:
        return f"disjoncteur:{self.nom}:essai"

    def etat(self) -> str:
        ouvert_le = cache.get(self._ouvert_le)
        if ouvert_le is None:
            return "ferme"
        return "ouvert" if time.time() - ouvert_le < self.pause else "demi-ouvert"

    def autorise(self) -> bool:
        etat = self.etat()
        if etat == "ferme":
            return True
        if etat == "demi-ouvert":
            return cache.add(self._essai, 1, self.pause)  # un seul appel d'essai à la fois
        return False

    def est_ouvert(self) -> bool:
        return self.etat() == "ouvert"

    def succes(self) -> None:
        if cache.get(self._ouvert_le) is not None:
            journal.info("Disjoncteur %s refermé", self.nom)
        cache.delete_many([self._echecs, self._ouvert_le, self._essai])

    def echec(self) -> None:
        if cache.get(self._ouvert_le) is not None:  # l'essai en demi-ouvert a échoué
            self._ouvrir()
            return
        if cache.add(self._echecs, 1, self.fenetre):
            echecs = 1
        else:
            try:
                echecs = cache.incr(self._echecs)
            except ValueError:
                cache.add(self._echecs, 1, self.fenetre)
                echecs = 1
        if echecs >= self.seuil:
            self._ouvrir()

    def _ouvrir(self) -> None:
        cache.set(self._ouvert_le, time.time(), None)
        cache.delete_many([self._echecs, self._essai])
        journal.warning("Disjoncteur %s ouvert pour %s s", self.nom, self.pause)


PASSERELLE = Disjoncteur("passerelle")
