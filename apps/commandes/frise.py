"""La frise de suivi d'une commande, telle que le client la lit.

Le chemin normal dépend du mode de paiement ; une commande sortie du chemin
(annulée, expirée, retournée, remboursée) s'arrête sur une étape « arrêt ».
Les dates viennent du journal des transitions acceptées.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from .etats import ModePaiement, Statut
from .models import Commande

S = Statut
CHEMINS: dict[ModePaiement, list[tuple[Statut, str]]] = {
    ModePaiement.CARTE: [
        (S.VALIDEE, "Commande validée, coffret réservé"),
        (S.PAYEE, "Paiement reçu de la banque"),
        (S.EN_PREPARATION, "En préparation à l'atelier"),
        (S.EXPEDIEE, "Confiée au livreur"),
        (S.LIVREE, "Livrée"),
    ],
    ModePaiement.COD: [
        (S.A_CONFIRMER, "Commande reçue, appel de confirmation"),
        (S.EN_PREPARATION, "Confirmée, en préparation à l'atelier"),
        (S.EXPEDIEE, "Confiée au livreur"),
        (S.LIVREE, "Livrée et réglée au livreur"),
    ],
}
ARRETS = {
    S.ANNULEE: "Commande annulée",
    S.EXPIREE: "Délai de paiement dépassé, réservation libérée",
    S.RETOURNEE: "Colis retourné à l'atelier",
    S.REMBOURSEE: "Paiement remboursé",
}


@dataclass(frozen=True, slots=True)
class Etape:
    libelle: str
    etat: str  # "fait", "en_cours", "a_venir" ou "arret"
    date: datetime | None = None


def frise(commande: Commande) -> list[Etape]:
    chemin = CHEMINS[ModePaiement(commande.mode_paiement)]
    dates: dict[str, datetime] = {}
    for vers, quand in commande.journal.filter(accepte=True).values_list("vers", "cree_le"):
        dates.setdefault(vers, quand)  # la première fois qu'on a atteint ce statut

    statut = Statut(commande.statut)
    ordre = [s for s, _ in chemin]
    if statut in ordre:
        rang = ordre.index(statut)
        fin = statut is S.LIVREE
        return [
            Etape(libelle, "fait" if i < rang or (fin and i == rang) else "en_cours" if i == rang else "a_venir", dates.get(s))
            for i, (s, libelle) in enumerate(chemin)
        ]

    # Hors du chemin : on garde les étapes réellement franchies, puis l'arrêt.
    franchies = [Etape(libelle, "fait", dates[s]) for s, libelle in chemin if s in dates]
    return franchies + [Etape(ARRETS.get(statut, statut.libelle), "arret", dates.get(statut))]
