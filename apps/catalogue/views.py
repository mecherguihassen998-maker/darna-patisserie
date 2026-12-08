from django.conf import settings
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404, render

from apps.commandes.panier import quantite_autorisee

from . import donnees_extremes
from .models import Occasion, Produit, TypePatisserie

PRODUITS_PAR_PAGE = 24


def _jeu_de_donnees(request) -> str:
    """Bascule de développement (?donnees=pire|vide|un|mille) : jamais active en production."""
    return request.GET.get("donnees", "") if settings.DEBUG else ""


def liste(request):
    occasions, types = Occasion.objects.all(), TypePatisserie.objects.all()
    occasion = next((o for o in occasions if o.slug == request.GET.get("occasion")), None)
    type_choisi = next((t for t in types if t.slug == request.GET.get("type")), None)

    jeu = _jeu_de_donnees(request)
    if jeu in donnees_extremes.JEUX:
        produits = donnees_extremes.JEUX[jeu]()
    else:
        produits = Produit.objects.en_vente()
        if occasion:
            produits = produits.filter(occasion=occasion)
        if type_choisi:
            produits = produits.filter(types=type_choisi)
        produits = list(produits)

    page = Paginator(produits, PRODUITS_PAR_PAGE).get_page(request.GET.get("page"))
    filtres = request.GET.copy()
    filtres.pop("page", None)
    return render(request, "catalogue/liste.html", {
        "page": page, "filtres_url": f"{filtres.urlencode()}&" if filtres else "", "occasions": occasions, "types": types,
        "occasion": occasion, "type_choisi": type_choisi, "jeu": jeu, "bascule_dev": settings.DEBUG,
    })


def fiche(request, sku):
    jeu = _jeu_de_donnees(request)
    if jeu in donnees_extremes.JEUX:
        produit = next((p for p in donnees_extremes.JEUX[jeu]() if p.sku == sku), None)
        if produit is None:
            raise Http404
    else:
        produit = get_object_or_404(Produit.objects.en_vente(), sku=sku)
    return render(request, "catalogue/fiche.html", {
        "produit": produit, "jeu": jeu, "bascule_dev": settings.DEBUG, "quantite_max": quantite_autorisee(produit),
    })
