"""Numéros de téléphone tunisiens : 8 chiffres, indicatif +216.

Le livreur et l'équipe de confirmation COD appellent ce numéro : on le range
toujours sous la même forme (+216XXXXXXXX) pour éviter les doublons et
repérer les commandes répétées.
"""

import re

from django.core.exceptions import ValidationError

INDICATIF = "+216"
_SEPARATEURS = re.compile(r"[\s.\-/()]")
_NATIONAL = re.compile(r"^[2-9]\d{7}$")


def normaliser_telephone(saisie: str) -> str:
    """'22 123 456', '+216 22.123.456' ou '0021622123456' -> '+21622123456'."""
    chiffres = _SEPARATEURS.sub("", saisie or "")
    for prefixe in ("+216", "00216"):
        if chiffres.startswith(prefixe):
            chiffres = chiffres[len(prefixe):]
            break
    if not _NATIONAL.match(chiffres):
        raise ValidationError(
            "Entrez un numéro tunisien à 8 chiffres, par exemple 22 123 456.", code="telephone_invalide"
        )
    return INDICATIF + chiffres


def afficher_telephone(normalise: str) -> str:
    """'+21622123456' -> '+216 22 123 456' (lisible au téléphone)."""
    national = normalise.removeprefix(INDICATIF)
    return f"{INDICATIF} {national[:2]} {national[2:5]} {national[5:]}"
