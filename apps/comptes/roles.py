"""Gardes d'accès par rôle (voir comptes.models.Role).

Sans connexion : redirection vers la page de connexion du site.
Connecté avec le mauvais rôle : 403 « Accès réservé », jamais la page d'un autre rôle.
"""

from __future__ import annotations

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.urls import reverse

from .models import Role

MESSAGE_COMPTE_DE_TRAVAIL = ("Ce compte est un compte de travail ({role}) : il ne passe pas de commande. "
                             "Pour acheter, connectez-vous avec un compte client.")


def _garde(condition):
    def decorateur(vue):
        @login_required
        @wraps(vue)
        def enveloppe(request, *args, **kwargs):
            if not condition(request.user):
                raise PermissionDenied
            return vue(request, *args, **kwargs)
        return enveloppe
    return decorateur


client_requis = _garde(lambda u: u.est_client)
equipe_requise = _garde(lambda u: u.est_equipe)
livreur_requis = _garde(lambda u: u.est_livreur)


def espace_du_role(user) -> str:
    """La page d'accueil de chaque rôle après connexion."""
    return {
        Role.ADMIN: reverse("atelier:tableau"),
        Role.EQUIPE: reverse("atelier:tableau"),
        Role.LIVREUR: reverse("livraison:tournee"),
    }.get(user.role, reverse("comptes:tableau_de_bord"))


def compte_de_travail(user) -> bool:
    """Connecté, mais pas client : équipe, administrateur ou livreur."""
    return user.is_authenticated and not user.est_client
