"""Vues techniques : contrôle de santé (utilisé par Render et par le test H en ligne), échec CSRF."""

from django.db import connection
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache


@never_cache
def sante(request):
    """Contrôle de santé « profond » : vérifie que la base répond, pas seulement que le processus vit."""
    try:
        with connection.cursor() as curseur:
            curseur.execute("SELECT 1")
        return JsonResponse({"statut": "ok", "base": connection.vendor})
    except Exception:  # noqa: BLE001 — on ne divulgue pas le détail de l'erreur
        return JsonResponse({"statut": "degrade", "base": "injoignable"}, status=503)



def echec_csrf(request, reason=""):
    """Jeton CSRF absent ou expiré : la page 403 du site plutôt que celle de Django (la raison n'est pas affichée)."""
    return render(request, "403.html", {"csrf_echec": True}, status=403)
