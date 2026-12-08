"""Panier, passage de commande (jusqu'à la validation) et page de confirmation.

Le paiement par carte lui-même (passerelle de test, notification signée)
arrive en Phase 7 : ici, une commande carte est validée et son stock réservé
pendant le délai de paiement.
"""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Max, Min
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.catalogue.models import Produit
from apps.catalogue.stock import StockInsuffisant
from apps.livraison.models import Gouvernorat, ZoneLivraison

from . import panier as paniers
from .etats import ModePaiement, Statut, TransitionRefusee
from .forms import LivraisonForm
from .models import Commande
from .services import ValidationImpossible, regles, valider_commande


def _entier(valeur, defaut: int = 1) -> int:
    try:
        return int(valeur)
    except (TypeError, ValueError):
        return defaut


def voir_panier(request):
    resume = paniers.resumer(paniers.panier_courant(request))
    frais = ZoneLivraison.objects.aggregate(min=Min("frais_ttc_millimes"), max=Max("frais_ttc_millimes"))
    return render(request, "commandes/panier.html", {
        "resume": resume, "timbre": regles()["TIMBRE_FISCAL_MILLIMES"], "frais_min": frais["min"] or 0, "frais_max": frais["max"] or 0,
    })


@require_POST
def ajouter_au_panier(request, sku):
    produit = get_object_or_404(Produit.objects.en_vente(), sku=sku)
    panier = paniers.panier_courant(request, creer=True)
    try:
        ligne = paniers.ajouter(panier, produit, _entier(request.POST.get("quantite")))
    except paniers.AjoutImpossible as refus:
        messages.error(request, str(refus))
        return redirect("catalogue:fiche", sku=sku)
    messages.success(request, f"Ajouté au panier : {produit.nom} (quantité {ligne.quantite}).")
    return redirect("commandes:panier")


@require_POST
def modifier_ligne(request, ligne_id):
    panier = paniers.panier_courant(request)
    if panier:
        quantite = 0 if "retirer" in request.POST else _entier(request.POST.get("quantite"), defaut=0)
        paniers.changer_quantite(panier, ligne_id, quantite)
    return redirect("commandes:panier")


def _frais_par_gouvernorat() -> dict[int, dict]:
    """Pour recalculer les frais en direct dans le navigateur ; le serveur recalcule de toute façon."""
    return {g.pk: {"frais": g.zone.frais_ttc_millimes, "cod": g.zone.cod_autorise, "zone": g.zone.nom}
            for g in Gouvernorat.objects.select_related("zone")}


@login_required
def passer_commande(request):
    panier = paniers.panier_courant(request)
    resume = paniers.resumer(panier)
    if resume.vide:
        messages.info(request, "Votre panier est vide : choisissez d'abord un coffret.")
        return redirect("catalogue:liste")

    initial = {"nom_destinataire": request.user.get_full_name(), "telephone": request.user.telephone_lisible or ""}
    form = LivraisonForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        donnees = form.cleaned_data
        panier.nom_destinataire, panier.telephone = donnees["nom_destinataire"], donnees["telephone"]
        panier.gouvernorat, panier.adresse = donnees["gouvernorat"], donnees["adresse"]
        panier.save(update_fields=["nom_destinataire", "telephone", "gouvernorat", "adresse", "modifie_le"])
        try:
            commande = valider_commande(panier.pk, donnees["mode_paiement"], acteur=f"client:{request.user.pk}")
        except ValidationImpossible as refus:
            form.add_error(None, str(refus))
        except StockInsuffisant as manque:
            form.add_error(None, f"Il ne reste que {manque.disponible} « {manque.produit.nom} ». Ajustez la quantité dans le panier.")
        except TransitionRefusee:
            paniers.oublier_panier(request)
            messages.error(request, "Ce panier a déjà été validé. Retrouvez la commande dans votre compte.")
            return redirect("comptes:tableau_de_bord")
        else:
            paniers.oublier_panier(request)
            return redirect("commandes:confirmation", reference=commande.reference)

    gouvernorat = form.cleaned_data.get("gouvernorat") if form.is_bound and hasattr(form, "cleaned_data") else None
    frais = gouvernorat.zone.frais_ttc_millimes if gouvernorat else None
    timbre = regles()["TIMBRE_FISCAL_MILLIMES"]
    return render(request, "commandes/passer_commande.html", {
        "form": form, "resume": resume, "frais": frais, "timbre": timbre,
        "total": resume.total_produits_millimes + (frais or 0) + timbre,
        "plafond_cod": regles()["COD_MONTANT_MAX_MILLIMES"], "tarifs": _frais_par_gouvernorat(),
    })


@login_required
def confirmation(request, reference):
    commande = get_object_or_404(
        Commande.objects.select_related("gouvernorat").prefetch_related("lignes"),
        reference=reference, client=request.user,
    )
    return render(request, "commandes/confirmation.html", {
        "commande": commande, "carte": commande.mode_paiement == ModePaiement.CARTE,
        "en_attente": commande.statut in (Statut.VALIDEE, Statut.A_CONFIRMER),
        "delai": regles()["CARTE_DELAI_PAIEMENT_MIN"], "url_compte": reverse("comptes:tableau_de_bord"),
    })
