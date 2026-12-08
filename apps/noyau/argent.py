"""Montants en dinars tunisiens (TND), stockés en millimes entiers.

1 TND = 1 000 millimes. Aucun float n'est jamais utilisé pour de l'argent :
un float ne sait pas représenter 0,1 exactement, et les erreurs d'arrondi
casseraient l'égalité HT + TVA = TTC sur les factures.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

MILLIMES_PAR_DINAR = 1_000
DEVISE = "TND"


class MontantInvalide(ValueError):
    """Valeur qui ne peut pas être un montant en millimes."""


@dataclass(frozen=True, order=True, slots=True)
class Montant:
    """Objet-valeur immuable : un montant en millimes (entier, éventuellement négatif pour un avoir)."""

    millimes: int

    def __post_init__(self) -> None:
        if isinstance(self.millimes, bool) or not isinstance(self.millimes, int):
            raise MontantInvalide(f"Un montant doit être un entier de millimes, reçu {self.millimes!r}")

    # --- Construction ---------------------------------------------------------
    @classmethod
    def zero(cls) -> Montant:
        return cls(0)

    @classmethod
    def depuis_dinars(cls, valeur: str | int | Decimal) -> Montant:
        """'12,500', '12.5', 12 ou Decimal('12.500') -> 12 500 millimes. Refuse plus de 3 décimales."""
        if isinstance(valeur, float):
            raise MontantInvalide("Les floats sont interdits pour l'argent : passez une chaîne ou un Decimal.")
        texte = str(valeur).strip().replace(" ", "").replace(" ", "").replace(",", ".")
        try:
            dinars = Decimal(texte)
        except InvalidOperation as exc:
            raise MontantInvalide(f"Montant illisible : {valeur!r}") from exc
        if not dinars.is_finite():
            raise MontantInvalide(f"Montant illisible : {valeur!r}")
        millimes = dinars * MILLIMES_PAR_DINAR
        if millimes != millimes.to_integral_value():
            raise MontantInvalide(f"Plus de 3 décimales (millimes) : {valeur!r}")
        return cls(int(millimes))

    # --- Arithmétique ---------------------------------------------------------
    def __add__(self, autre: Montant) -> Montant:
        return Montant(self.millimes + autre.millimes)

    def __sub__(self, autre: Montant) -> Montant:
        return Montant(self.millimes - autre.millimes)

    def __mul__(self, quantite: int) -> Montant:
        if isinstance(quantite, bool) or not isinstance(quantite, int):
            raise MontantInvalide("On ne multiplie un montant que par une quantité entière.")
        return Montant(self.millimes * quantite)

    __rmul__ = __mul__

    def __neg__(self) -> Montant:
        return Montant(-self.millimes)

    # --- Affichage ------------------------------------------------------------
    def en_texte(self, avec_devise: bool = True) -> str:
        """Format tunisien : '1 250,500 TND' (3 décimales, virgule, espace fine pour les milliers)."""
        signe = "-" if self.millimes < 0 else ""
        dinars, millimes = divmod(abs(self.millimes), MILLIMES_PAR_DINAR)
        entier = f"{dinars:,}".replace(",", " ")
        texte = f"{signe}{entier},{millimes:03d}"
        return f"{texte} {DEVISE}" if avec_devise else texte

    def __str__(self) -> str:
        return self.en_texte()


def somme(montants) -> Montant:
    total = Montant.zero()
    for montant in montants:
        total = total + montant
    return total
