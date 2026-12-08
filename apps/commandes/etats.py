"""Machine à états d'une commande : UNE table explicite, sans Django.

Toute transition absente de TRANSITIONS est refusée (et journalisée par le
service). Chaque transition déclare aussi son effet sur le stock et sur la
facturation : on lit d'un coup d'œil ce qui se passe à chaque étape.
Diagramme : docs/diagrammes/etats-commande.md (généré depuis cette table).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Statut(StrEnum):
    PANIER = "panier"
    VALIDEE = "validee"            # carte : stock réservé, paiement attendu (15 min)
    A_CONFIRMER = "a_confirmer"    # COD : stock réservé, appels de confirmation
    PAYEE = "payee"
    EXPIREE = "expiree"
    EN_PREPARATION = "en_preparation"
    EXPEDIEE = "expediee"
    LIVREE = "livree"
    ANNULEE = "annulee"
    RETOURNEE = "retournee"
    REMBOURSEE = "remboursee"

    @property
    def libelle(self) -> str:
        return LIBELLES[self]


LIBELLES = {
    Statut.PANIER: "Panier",
    Statut.VALIDEE: "Validée",
    Statut.A_CONFIRMER: "À confirmer",
    Statut.PAYEE: "Payée",
    Statut.EXPIREE: "Expirée",
    Statut.EN_PREPARATION: "En préparation",
    Statut.EXPEDIEE: "Expédiée",
    Statut.LIVREE: "Livrée",
    Statut.ANNULEE: "Annulée",
    Statut.RETOURNEE: "Retournée",
    Statut.REMBOURSEE: "Remboursée",
}


class ModePaiement(StrEnum):
    CARTE = "carte"
    COD = "cod"  # paiement à la livraison

    @property
    def libelle(self) -> str:
        return "Carte bancaire" if self is ModePaiement.CARTE else "Paiement à la livraison"


class EffetStock(StrEnum):
    AUCUN = "aucun"
    RESERVER = "reserver"                       # décrément du disponible, ajout au réservé
    CONSOMMER = "consommer"                     # la réservation devient une sortie définitive
    LIBERER = "liberer"                         # la réservation retourne au disponible
    RESERVER_PUIS_CONSOMMER = "reserver_puis_consommer"  # paiement tardif accepté
    REMETTRE_SI_INTACT = "remettre_si_intact"   # retour d'un article déjà sorti du stock


class EffetFacture(StrEnum):
    AUCUN = "aucun"
    EMETTRE = "emettre"   # facture (carte : à la confirmation ; COD : à l'encaissement)
    AVOIR = "avoir"       # annulation / retour / remboursement d'une commande facturée


CARTE = frozenset({ModePaiement.CARTE})
COD = frozenset({ModePaiement.COD})
TOUS = CARTE | COD


@dataclass(frozen=True, slots=True)
class Regle:
    modes: frozenset[ModePaiement]
    evenement: str
    stock: EffetStock = EffetStock.AUCUN
    facture: EffetFacture = EffetFacture.AUCUN


S = Statut
TRANSITIONS: dict[tuple[Statut, Statut], Regle] = {
    # Validation du panier : le stock est réservé, le total est figé
    (S.PANIER, S.VALIDEE): Regle(CARTE, "Validation, paiement par carte", EffetStock.RESERVER),
    (S.PANIER, S.A_CONFIRMER): Regle(COD, "Validation, paiement à la livraison", EffetStock.RESERVER),
    # COD
    (S.A_CONFIRMER, S.EN_PREPARATION): Regle(COD, "Appel de confirmation : confirmé"),
    (S.A_CONFIRMER, S.ANNULEE): Regle(COD, "Annulée (client, ou appels sans réponse)", EffetStock.LIBERER),
    # Carte
    (S.VALIDEE, S.PAYEE): Regle(CARTE, "Notification serveur de paiement acceptée", EffetStock.CONSOMMER, EffetFacture.EMETTRE),
    (S.VALIDEE, S.EXPIREE): Regle(CARTE, "Délai de paiement dépassé", EffetStock.LIBERER),
    (S.VALIDEE, S.ANNULEE): Regle(CARTE, "Annulée avant paiement (ou paiement refusé)", EffetStock.LIBERER),
    (S.PAYEE, S.EN_PREPARATION): Regle(CARTE, "Mise en préparation"),
    (S.PAYEE, S.ANNULEE): Regle(CARTE, "Annulée avec remboursement", EffetStock.REMETTRE_SI_INTACT, EffetFacture.AVOIR),
    (S.EXPIREE, S.PAYEE): Regle(CARTE, "Paiement tardif accepté (stock encore disponible)", EffetStock.RESERVER_PUIS_CONSOMMER, EffetFacture.EMETTRE),
    (S.EXPIREE, S.REMBOURSEE): Regle(CARTE, "Paiement tardif remboursé (stock épuisé)"),
    # Préparation et livraison (les deux modes)
    (S.EN_PREPARATION, S.EXPEDIEE): Regle(TOUS, "Remise au transporteur"),
    (S.EN_PREPARATION, S.ANNULEE): Regle(TOUS, "Annulée avant expédition", EffetStock.LIBERER),
    (S.EXPEDIEE, S.LIVREE): Regle(TOUS, "Livrée (COD : argent encaissé)"),
    (S.EXPEDIEE, S.RETOURNEE): Regle(TOUS, "Retournée (refus, ou client absent après les tentatives)"),
    (S.LIVREE, S.RETOURNEE): Regle(TOUS, "Retour après livraison", EffetStock.REMETTRE_SI_INTACT, EffetFacture.AVOIR),
}

FINAUX = frozenset({S.ANNULEE, S.RETOURNEE, S.REMBOURSEE})

# Les effets qui dépendent du mode de paiement sont fixés ici plutôt que cachés dans le code :
# - En préparation -> Annulée : pour une commande carte, l'argent est déjà pris -> avoir + remboursement,
#   et le stock déjà consommé revient (intact par définition, rien n'est parti).
# - Expédiée -> Livrée : en COD c'est l'encaissement, donc la sortie de stock et la facture.
# - Expédiée -> Retournée : en COD le colis n'a jamais été payé ni facturé -> la réservation est libérée ;
#   en carte, le stock est déjà sorti -> remise si intact + avoir.
EFFETS_PAR_MODE: dict[tuple[Statut, Statut, ModePaiement], tuple[EffetStock, EffetFacture]] = {
    (S.EN_PREPARATION, S.ANNULEE, ModePaiement.CARTE): (EffetStock.REMETTRE_SI_INTACT, EffetFacture.AVOIR),
    (S.EXPEDIEE, S.LIVREE, ModePaiement.COD): (EffetStock.CONSOMMER, EffetFacture.EMETTRE),
    (S.EXPEDIEE, S.RETOURNEE, ModePaiement.COD): (EffetStock.LIBERER, EffetFacture.AUCUN),
    (S.EXPEDIEE, S.RETOURNEE, ModePaiement.CARTE): (EffetStock.REMETTRE_SI_INTACT, EffetFacture.AVOIR),
}


class TransitionRefusee(Exception):
    def __init__(self, depuis: Statut, vers: Statut, raison: str):
        self.depuis, self.vers, self.raison = depuis, vers, raison
        super().__init__(f"{LIBELLES[depuis]} → {LIBELLES[vers]} refusée : {raison}")


@dataclass(frozen=True, slots=True)
class Decision:
    regle: Regle
    stock: EffetStock
    facture: EffetFacture


def decider(depuis: Statut, vers: Statut, mode: ModePaiement) -> Decision:
    """Renvoie la décision (règle + effets) ou lève TransitionRefusee. Fonction pure."""
    depuis, vers, mode = Statut(depuis), Statut(vers), ModePaiement(mode)
    if depuis in FINAUX:
        raise TransitionRefusee(depuis, vers, "statut final")
    regle = TRANSITIONS.get((depuis, vers))
    if regle is None:
        raise TransitionRefusee(depuis, vers, "transition non autorisée")
    if mode not in regle.modes:
        raise TransitionRefusee(depuis, vers, f"interdite en {mode.libelle.lower()}")
    stock, facture = EFFETS_PAR_MODE.get((depuis, vers, mode), (regle.stock, regle.facture))
    return Decision(regle, stock, facture)


def transitions_possibles(depuis: Statut, mode: ModePaiement) -> list[Statut]:
    return [v for (d, v), r in TRANSITIONS.items() if d == depuis and mode in r.modes and d not in FINAUX]
