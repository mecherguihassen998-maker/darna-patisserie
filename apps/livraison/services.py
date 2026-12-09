"""Paiement à la livraison (COD), de l'appel de confirmation à la caisse du soir.

C1 validation (zone + plafond) : apps.commandes.services.valider_commande
C2 appels de confirmation      : enregistrer_appel
C3 bon de préparation          : mettre_en_preparation (carte) / l'appel « confirmé » (COD)
C4 bon de livraison, expédiée  : expedier
C5 tentatives de livraison     : enregistrer_tentative
C6 livrée + encaissée, facture : enregistrer_tentative(resultat=livre)
C7 caisse du jour              : rapport_caisse, enregistrer_remise
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field

from django.db import transaction
from django.utils import timezone

from apps.catalogue import stock
from apps.commandes import services as commandes
from apps.commandes.etats import ModePaiement, Statut
from apps.commandes.models import Commande
from apps.facturation import services as facturation
from apps.noyau.argent import Montant
from apps.noyau.tva import LigneTaxable

from .models import AppelConfirmation, RemiseCaisse, ResultatAppel, ResultatLivraison, TentativeLivraison


class OperationImpossible(Exception):
    """Refus métier affichable tel quel dans l'atelier."""


# --- C2 : appels de confirmation -------------------------------------------------------------

def enregistrer_appel(commande_id: int, resultat: str, *, agent: str, note: str = "") -> Commande:
    commande = Commande.objects.get(pk=commande_id)
    if commande.statut != Statut.A_CONFIRMER:
        raise OperationImpossible("Cette commande n'attend plus d'appel de confirmation.")
    resultat = ResultatAppel(resultat)
    AppelConfirmation.objects.create(commande=commande, resultat=resultat, note=note[:255], agent=agent)
    acteur = f"atelier:{agent}"
    if resultat is ResultatAppel.CONFIRME:
        return commandes.changer_statut(commande.pk, Statut.EN_PREPARATION, acteur=acteur, motif="Confirmée au téléphone")
    if resultat is ResultatAppel.ANNULE:
        return commandes.changer_statut(commande.pk, Statut.ANNULEE, acteur=acteur, motif="Annulée par le client au téléphone")
    sans_reponse = commande.appels.filter(resultat=ResultatAppel.INJOIGNABLE).count()
    if sans_reponse >= commandes.regles()["COD_APPELS_MAX"]:
        return commandes.changer_statut(commande.pk, Statut.ANNULEE, acteur="systeme:appels",
                                        motif=f"{sans_reponse} appels sans réponse : annulation automatique")
    return commande


# --- C3 / C4 ----------------------------------------------------------------------------------

def mettre_en_preparation(commande_id: int, *, agent: str) -> Commande:
    """Commande carte payée -> En préparation (une commande COD y passe par l'appel « confirmé »)."""
    return commandes.changer_statut(commande_id, Statut.EN_PREPARATION, acteur=f"atelier:{agent}", motif="Bon de préparation imprimé")


@transaction.atomic
def expedier(commande_id: int, *, agent: str, livreur: str = "", compte=None) -> Commande:
    """compte : l'utilisateur livreur à qui la course est confiée (il la voit dans sa tournée)."""
    motif = f"Remise au livreur {livreur}".strip() if livreur else "Remise au transporteur"
    commande = commandes.changer_statut(commande_id, Statut.EXPEDIEE, acteur=f"atelier:{agent}", motif=motif)
    Commande.objects.filter(pk=commande.pk).update(livreur=compte)
    commande.livreur = compte
    return commande


def montant_a_encaisser(commande: Commande) -> int:
    """Ce que le livreur doit rapporter : le total en COD, rien si c'est déjà payé par carte."""
    return commande.total_ttc if commande.mode_paiement == ModePaiement.COD else 0


# --- C5 / C6 : tentatives de livraison --------------------------------------------------------

@transaction.atomic
def enregistrer_tentative(commande_id: int, resultat: str, *, livreur: str, montant_encaisse: int = 0, note: str = "",
                          non_livres: dict[int, int] | None = None, intact: bool = True) -> Commande:
    """non_livres : {id de ligne: quantité non livrée} pour une livraison partielle."""
    commande = Commande.objects.select_for_update().get(pk=commande_id)
    if commande.statut != Statut.EXPEDIEE:
        raise OperationImpossible("Le colis n'est pas chez le livreur.")
    resultat = ResultatLivraison(resultat)
    acteur = f"livreur:{livreur}"
    attendu = montant_a_encaisser(commande)

    if resultat is ResultatLivraison.PARTIEL:
        lignes_credit = _lignes_non_livrees(commande, non_livres or {})
        attendu -= sum(l.ttc for l in lignes_credit) if commande.mode_paiement == ModePaiement.COD else 0
    encaisse = montant_encaisse if resultat in (ResultatLivraison.LIVRE, ResultatLivraison.PARTIEL) else 0
    TentativeLivraison.objects.create(
        commande=commande, resultat=resultat, livreur=livreur, note=note[:255],
        montant_attendu=attendu if resultat in (ResultatLivraison.LIVRE, ResultatLivraison.PARTIEL) else 0,
        montant_encaisse=encaisse,
    )

    if resultat is ResultatLivraison.LIVRE:
        return commandes.changer_statut(commande.pk, Statut.LIVREE, acteur=acteur, motif=_motif_encaissement(attendu, encaisse))
    if resultat is ResultatLivraison.PARTIEL:
        commande = commandes.changer_statut(commande.pk, Statut.LIVREE, acteur=acteur, motif=_motif_encaissement(attendu, encaisse))
        detail = ", ".join(f"{l.quantite} × {l.libelle}" for l in lignes_credit)
        facturation.emettre_avoir_partiel(commande.facture, lignes_credit, f"Livraison partielle : non livré {detail}")
        if intact:  # les coffrets non livrés reviennent scellés : ils retournent en vente
            stock.remettre_en_stock(_lignes_stock(commande, non_livres))
        return commande
    if resultat is ResultatLivraison.REFUS:
        return commandes.changer_statut(commande.pk, Statut.RETOURNEE, acteur=acteur, motif=f"Refus du colis. {note}".strip(), intact=intact)
    if resultat is ResultatLivraison.ABSENT:
        absences = commande.tentatives_livraison.filter(resultat=ResultatLivraison.ABSENT).count()
        if absences >= commandes.regles()["LIVRAISON_TENTATIVES_MAX"]:
            return commandes.changer_statut(commande.pk, Statut.RETOURNEE, acteur="systeme:livraison",
                                            motif=f"Client absent {absences} fois : retour à l'atelier", intact=intact)
    return commande  # absent (1re fois) ou adresse erronée : le colis reste chez le livreur


def _motif_encaissement(attendu: int, encaisse: int) -> str:
    if attendu == 0:
        return "Livrée (déjà payée par carte)"
    if encaisse == attendu:
        return f"Livrée, {Montant(encaisse)} encaissés"
    return f"Livrée, {Montant(encaisse)} encaissés pour {Montant(attendu)} attendus : écart de caisse noté, facture inchangée"


def _lignes_non_livrees(commande: Commande, non_livres: dict[int, int]) -> list[LigneTaxable]:
    lignes = {l.pk: l for l in commande.lignes.all()}
    resultat = []
    for ligne_id, quantite in non_livres.items():
        ligne = lignes.get(int(ligne_id))
        if ligne is None or not 0 < int(quantite) <= ligne.quantite:
            raise OperationImpossible("Quantité non livrée invalide.")
        resultat.append(LigneTaxable(ligne.libelle, int(quantite), ligne.prix_unitaire_ttc, ligne.taux_tva_pb))
    if not resultat:
        raise OperationImpossible("Indiquez les coffrets non livrés.")
    if sum(l.quantite for l in resultat) >= sum(l.quantite for l in lignes.values()):
        raise OperationImpossible("Rien n'a été livré : enregistrez plutôt un refus.")
    return resultat


def _lignes_stock(commande: Commande, non_livres: dict[int, int]) -> list[tuple[int, int]]:
    produits = dict(commande.lignes.values_list("pk", "produit_id"))
    return [(produits[int(i)], int(q)) for i, q in non_livres.items()]


def corriger_adresse(commande_id: int, adresse: str, *, agent: str) -> Commande:
    """Adresse erronée : on corrige et le livreur repasse. La commande garde son statut."""
    commande = Commande.objects.get(pk=commande_id)
    if commande.statut not in (Statut.A_CONFIRMER, Statut.EN_PREPARATION, Statut.EXPEDIEE, Statut.PAYEE):
        raise OperationImpossible("L'adresse ne se modifie plus à ce stade.")
    ancienne, commande.adresse = commande.adresse, adresse.strip()[:255]
    commande.save(update_fields=["adresse", "modifie_le"])
    commandes._journal(commande.pk, commande.statut, commande.statut, accepte=True, acteur=f"atelier:{agent}",
                       motif=f"Adresse corrigée (avant : {ancienne[:120]})")
    return commande


# --- Changement avant expédition --------------------------------------------------------------

@transaction.atomic
def modifier_avant_expedition(commande_id: int, quantites: dict[int, int], *, agent: str) -> Commande:
    """Le client change sa commande COD avant l'expédition : on libère l'ancienne réservation, on
    recalcule le total, on revérifie les règles COD, on re-réserve. Tout ou rien (une transaction)."""
    commande = Commande.objects.select_for_update().get(pk=commande_id)
    if commande.mode_paiement != ModePaiement.COD or commande.statut not in (Statut.A_CONFIRMER, Statut.EN_PREPARATION):
        raise OperationImpossible("Seule une commande payée à la livraison, pas encore expédiée, peut être modifiée.")
    if all(q <= 0 for q in quantites.values()):
        raise OperationImpossible("Une commande ne peut pas être vide : annulez-la plutôt.")
    ancien_total = commande.total_ttc
    stock.liberer(commande.lignes_stock())

    for ligne in commande.lignes.select_related("produit__taux_tva"):
        nouvelle = quantites.get(ligne.pk, ligne.quantite)
        if nouvelle <= 0:
            ligne.delete()
        elif nouvelle != ligne.quantite:
            ligne.quantite = nouvelle  # le prix figé à la validation est conservé pour les lignes existantes
            ligne.save(update_fields=["quantite"])

    commande.total_produits_ttc = sum(l.total_ttc for l in commande.lignes.all())
    commande.total_ttc = commande.total_produits_ttc + commande.frais_livraison_ttc + commande.timbre_fiscal
    plafond = commandes.regles()["COD_MONTANT_MAX_MILLIMES"]
    if commande.total_ttc > plafond:
        raise OperationImpossible(f"Nouveau total {Montant(commande.total_ttc)} : au-delà du plafond COD de {Montant(plafond)}.")
    if not commande.gouvernorat.zone.cod_autorise:
        raise OperationImpossible("Cette zone n'accepte plus le paiement à la livraison.")
    try:
        stock.reserver(commande.lignes_stock())
    except stock.StockInsuffisant as manque:
        raise OperationImpossible(f"Stock insuffisant pour « {manque.produit.nom} » : {manque.disponible} disponible(s).") from manque
    commande.save(update_fields=["total_produits_ttc", "total_ttc", "modifie_le"])
    commandes._journal(commande.pk, commande.statut, commande.statut, accepte=True, acteur=f"atelier:{agent}",
                       motif=f"Modifiée avant expédition : {Montant(ancien_total)} → {Montant(commande.total_ttc)}")
    return commande


# --- C7 : caisse du jour ----------------------------------------------------------------------

@dataclass
class LigneCaisse:
    livreur: str
    livraisons: int = 0
    attendu: int = 0
    declare: int = 0
    remis: int | None = None
    commandes: list[str] = field(default_factory=list)

    @property
    def ecart(self) -> int | None:
        return None if self.remis is None else self.remis - self.attendu


def rapport_caisse(jour: dt.date) -> list[LigneCaisse]:
    """Par livreur : attendu (factures COD livrées ce jour), déclaré à la livraison, remis le soir.
    Un écart est affiché et gardé ; il ne modifie jamais une facture."""
    debut = timezone.make_aware(dt.datetime.combine(jour, dt.time.min))
    fin = debut + dt.timedelta(days=1)
    lignes: dict[str, LigneCaisse] = {}
    tentatives = TentativeLivraison.objects.filter(
        cree_le__gte=debut, cree_le__lt=fin, resultat__in=[ResultatLivraison.LIVRE, ResultatLivraison.PARTIEL],
        montant_attendu__gt=0,
    ).select_related("commande")
    for t in tentatives:
        ligne = lignes.setdefault(t.livreur, LigneCaisse(t.livreur))
        ligne.livraisons += 1
        ligne.attendu += t.montant_attendu
        ligne.declare += t.montant_encaisse
        ligne.commandes.append(t.commande.reference)
    for remise in RemiseCaisse.objects.filter(jour=jour):
        lignes.setdefault(remise.livreur, LigneCaisse(remise.livreur)).remis = remise.montant_remis
    return sorted(lignes.values(), key=lambda l: l.livreur)


def enregistrer_remise(jour: dt.date, livreur: str, montant_remis: int, *, par: str, note: str = "") -> RemiseCaisse:
    remise, _ = RemiseCaisse.objects.update_or_create(
        jour=jour, livreur=livreur.strip(), defaults={"montant_remis": montant_remis, "note": note[:255], "enregistre_par": par},
    )
    return remise


# --- Bonus : score de risque transparent -------------------------------------------------------

@dataclass(frozen=True)
class Risque:
    score: int
    raisons: tuple[str, ...]

    @property
    def niveau(self) -> str:
        return "élevé" if self.score >= 60 else "moyen" if self.score >= 30 else "faible"


def score_risque(commande: Commande) -> Risque:
    """Règles lisibles, chacune avec ses points. Le score AIDE l'agent ; il ne décide jamais seul."""
    raisons: list[tuple[int, str]] = []
    passees = Commande.objects.filter(client_id=commande.client_id, mode_paiement=ModePaiement.COD).exclude(pk=commande.pk)
    echecs = passees.filter(statut__in=[Statut.ANNULEE, Statut.RETOURNEE]).count()
    if echecs >= 2:
        raisons.append((30, f"{echecs} commandes COD annulées ou retournées par ce client"))
    if commande.telephone:
        recentes = Commande.objects.filter(
            telephone=commande.telephone, statut=Statut.A_CONFIRMER,
            valide_le__gte=(commande.valide_le or timezone.now()) - dt.timedelta(hours=24),
        ).exclude(pk=commande.pk).count()
        if recentes:
            raisons.append((25, f"{recentes + 1} commandes à confirmer sur ce numéro en 24 h (commande répétée ?)"))
    if commande.total_ttc >= 0.8 * commandes.regles()["COD_MONTANT_MAX_MILLIMES"]:
        raisons.append((15, "montant proche du plafond COD"))
    if commande.client and commande.valide_le and commande.valide_le - commande.client.date_joined < dt.timedelta(hours=1):
        raisons.append((15, "compte créé moins d'une heure avant la commande"))
    if len(commande.adresse.strip()) < 15:
        raisons.append((10, "adresse très courte"))
    if passees.filter(statut=Statut.LIVREE).exists():
        raisons.append((-20, "client déjà livré et encaissé"))
    score = max(0, min(100, sum(p for p, _ in raisons)))
    return Risque(score, tuple(f"{'+' if p > 0 else ''}{p} : {r}" for p, r in raisons))
