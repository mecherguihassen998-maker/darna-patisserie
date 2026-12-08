"""Calcul de la TVA, ligne par ligne puis par taux, en millimes entiers.

Règle (fiche paiement) : la TVA est calculée **par taux, ligne par ligne**, puis
arrondie, et HT + TVA = TTC doit toujours tenir.

Méthode retenue : les prix affichés au client sont TTC (c'est ce qu'il paie).
Pour chaque ligne :
    TTC_ligne = prix unitaire TTC × quantité            (exact, entier)
    HT_ligne  = TTC_ligne / (1 + taux), arrondi au millime le plus proche
    TVA_ligne = TTC_ligne − HT_ligne                    (par construction)
Donc HT + TVA = TTC est vrai sur chaque ligne, puis sur chaque taux et sur le
total, puisque ce ne sont que des sommes d'entiers. Aucun arrondi n'est fait
sur les totaux : il n'y a donc jamais d'écart d'un millime à expliquer.

Les taux sont en points de base (1 % = 100 pb) : 7 % = 700, 19 % = 1 900.
"""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass

BASE_TAUX = 10_000  # 100 % en points de base


def ht_depuis_ttc(ttc_millimes: int, taux_pb: int) -> int:
    """HT arrondi au millime le plus proche (demi-millime arrondi vers le haut, en valeur absolue)."""
    if taux_pb < 0:
        raise ValueError("Un taux de TVA ne peut pas être négatif.")
    signe = -1 if ttc_millimes < 0 else 1
    ttc = abs(ttc_millimes)
    diviseur = BASE_TAUX + taux_pb
    # arrondi entier « demi vers le haut » : floor((2·ttc·BASE + diviseur) / (2·diviseur))
    ht = (2 * ttc * BASE_TAUX + diviseur) // (2 * diviseur)
    return signe * ht


@dataclass(frozen=True, slots=True)
class LigneTaxable:
    libelle: str
    quantite: int
    prix_unitaire_ttc: int  # millimes
    taux_pb: int

    @property
    def ttc(self) -> int:
        return self.prix_unitaire_ttc * self.quantite

    @property
    def ht(self) -> int:
        return ht_depuis_ttc(self.ttc, self.taux_pb)

    @property
    def tva(self) -> int:
        return self.ttc - self.ht


@dataclass(frozen=True, slots=True)
class TotalTaux:
    taux_pb: int
    ht: int
    tva: int
    ttc: int


@dataclass(frozen=True, slots=True)
class Ventilation:
    """Résultat complet : par taux, puis totaux. Le timbre fiscal est hors TVA."""

    par_taux: tuple[TotalTaux, ...]
    total_ht: int
    total_tva: int
    timbre: int
    total_ttc: int  # = total_ht + total_tva + timbre

    def verifier(self) -> None:
        for t in self.par_taux:
            assert t.ht + t.tva == t.ttc, f"Incohérence sur le taux {t.taux_pb}"
        assert self.total_ht + self.total_tva + self.timbre == self.total_ttc, "HT + TVA + timbre ≠ TTC"


def ventiler(lignes: list[LigneTaxable], timbre_millimes: int = 0) -> Ventilation:
    cumul: OrderedDict[int, list[int]] = OrderedDict()
    for ligne in sorted(lignes, key=lambda l: l.taux_pb):
        ht, tva, ttc = cumul.setdefault(ligne.taux_pb, [0, 0, 0])
        cumul[ligne.taux_pb] = [ht + ligne.ht, tva + ligne.tva, ttc + ligne.ttc]
    par_taux = tuple(TotalTaux(taux, ht, tva, ttc) for taux, (ht, tva, ttc) in cumul.items())
    total_ht = sum(t.ht for t in par_taux)
    total_tva = sum(t.tva for t in par_taux)
    ventilation = Ventilation(
        par_taux=par_taux,
        total_ht=total_ht,
        total_tva=total_tva,
        timbre=timbre_millimes,
        total_ttc=total_ht + total_tva + timbre_millimes,
    )
    ventilation.verifier()
    return ventilation
