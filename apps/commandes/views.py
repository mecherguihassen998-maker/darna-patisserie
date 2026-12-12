"""Panier, passage de commande et page de confirmation.

Paiement par carte : la commande est validée (stock réservé 15 min), puis le client
part sur la page de la banque (apps.paiement). Si la banque ne répond pas, la commande
est annulée, le panier rendu, et le paiement à la livraison proposé.
"""

from __future__ import annotations

from functools import wraps

from django.contrib import messages
from django.db.models import Max, Min
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.catalogue.models import Produit
from apps.catalogue.templatetags.darna import accord, tnd
from apps.catalogue.stock import StockInsuffisant
from apps.comptes.roles import MESSAGE_COMPTE_DE_TRAVAIL, client_requis, compte_de_travail, espace_du_role
from apps.livraison.models import Gouvernorat, ZoneLivraison
from apps.paiement import client as banque
from apps.paiement import services as paiement

from . import panier as paniers
from .etats import ModePaiement, Statut, TransitionRefusee
from .forms import LivraisonForm
from .frise import frise
from .models import Commande
from .services import ValidationImpossible, changer_statut, expirer_si_echue, regles, valider_commande

MESSAGE_CARTE_INDISPONIBLE = ("Le paiement par carte est momentanément indisponible. Votre panier est gardé : "
                              "vous pouvez payer à la livraison, ou réessayer la carte dans quelques minutes.")


def _entier(valeur, defaut: int = 1) -> int:
    try:
        return int(valeur)
    except (TypeError, ValueError):
        return defaut


def _veut_json(request) -> bool:
    """Le script du site demande du JSON ; sans JavaScript, le formulaire reçoit une redirection classique."""
    return "application/json" in request.headers.get("Accept", "")


def _contexte_panier(resume) -> dict:
    frais = ZoneLivraison.objects.aggregate(min=Min("frais_ttc_millimes"), max=Max("frais_ttc_millimes"))
    return {"resume": resume, "timbre": regles()["TIMBRE_FISCAL_MILLIMES"], "frais_min": frais["min"] or 0, "frais_max": frais["max"] or 0}


def _etat_panier(request, resume, *, ajout_id=None) -> dict:
    """Ce dont le script a besoin pour mettre la page à jour sans la recharger."""
    return {
        "nombre": resume.nombre_articles,
        "articles": accord(resume.nombre_articles, "article", "articles"),
        "total_produits": tnd(resume.total_produits_millimes),
        "vide": resume.vide,
        "tiroir": render_to_string("commandes/_tiroir.html", {**_contexte_panier(resume), "ajout_id": ajout_id}, request=request),
    }


def _refus_compte_de_travail(request, retour):
    """L'équipe, l'administrateur et les livreurs ne remplissent pas de panier : refus clair, renvoi vers leur espace."""
    refus = MESSAGE_COMPTE_DE_TRAVAIL.format(role=request.user.role_libelle.lower())
    if _veut_json(request):
        return JsonResponse({"ok": False, "message": refus}, status=403)
    messages.error(request, refus)
    return redirect(retour)


def panier_client(vue):
    """Le panier n'existe que pour les visiteurs et les clients."""
    @wraps(vue)
    def enveloppe(request, *args, **kwargs):
        if compte_de_travail(request.user):
            return _refus_compte_de_travail(request, espace_du_role(request.user))
        return vue(request, *args, **kwargs)
    return enveloppe


@panier_client
def voir_panier(request):
    resume = paniers.resumer(paniers.panier_courant(request))
    return render(request, "commandes/panier.html", _contexte_panier(resume))


@panier_client
def tiroir(request):
    """Le contenu du tiroir panier (fragment HTML), ouvert depuis l'en-tête."""
    resume = paniers.resumer(paniers.panier_courant(request))
    return render(request, "commandes/_tiroir.html", _contexte_panier(resume))


@require_POST
def ajouter_au_panier(request, sku):
    produit = get_object_or_404(Produit.objects.en_vente(), sku=sku)
    if compte_de_travail(request.user):  # l'équipe, l'administrateur et les livreurs ne commandent pas
        return _refus_compte_de_travail(request, reverse("catalogue:fiche", args=[sku]))
    panier = paniers.panier_courant(request, creer=True)
    try:
        ligne = paniers.ajouter(panier, produit, _entier(request.POST.get("quantite")))
    except paniers.AjoutImpossible as refus:
        if _veut_json(request):
            return JsonResponse({"ok": False, "message": str(refus)}, status=409)
        messages.error(request, str(refus))
        return redirect("catalogue:fiche", sku=sku)
    message = f"Ajouté au panier : {produit.nom} (quantité {ligne.quantite})."
    if _veut_json(request):
        etat = _etat_panier(request, paniers.resumer(panier), ajout_id=ligne.pk)
        return JsonResponse({"ok": True, "message": message, **etat})
    messages.success(request, message)
    return redirect("commandes:panier")


@require_POST
@panier_client
def modifier_ligne(request, ligne_id):
    panier = paniers.panier_courant(request)
    if panier:
        quantite = 0 if "retirer" in request.POST else _entier(request.POST.get("quantite"), defaut=0)
        paniers.changer_quantite(panier, ligne_id, quantite)
    if _veut_json(request):
        resume = paniers.resumer(panier)
        ligne = next((l for l in resume.lignes if l.ligne.pk == ligne_id), None)
        return JsonResponse({
            "ok": True, **_etat_panier(request, resume),
            "ligne": {"quantite": ligne.quantite, "total": tnd(ligne.total_millimes)} if ligne else None,
        })
    return redirect("commandes:panier")


def _message_stock(manque: StockInsuffisant) -> str:
    if manque.disponible <= 0:
        return f"« {manque.produit.nom} » vient d'être épuisé : quelqu'un a pris le dernier. Retirez-le du panier pour continuer."
    return f"Il ne reste que {accord(manque.disponible, 'exemplaire', 'exemplaires')} de « {manque.produit.nom} ». Ajustez la quantité dans le panier."


def _frais_par_gouvernorat() -> dict[int, dict]:
    """Pour recalculer les frais en direct dans le navigateur ; le serveur recalcule de toute façon."""
    return {g.pk: {"frais": g.zone.frais_ttc_millimes, "cod": g.zone.cod_autorise, "zone": g.zone.nom}
            for g in Gouvernorat.objects.select_related("zone")}


@client_requis
def passer_commande(request):
    panier = paniers.panier_courant(request)
    resume = paniers.resumer(panier)
    if resume.vide:
        messages.info(request, "Votre panier est vide : choisissez d'abord un coffret.")
        return redirect("catalogue:liste")

    initial = {"nom_destinataire": panier.nom_destinataire or request.user.get_full_name(),
               "telephone": panier.telephone or request.user.telephone_lisible or "",
               "gouvernorat": panier.gouvernorat_id, "adresse": panier.adresse}
    if request.GET.get("mode") in (ModePaiement.COD, ModePaiement.CARTE):
        initial["mode_paiement"] = request.GET["mode"]
    form = LivraisonForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid() and form.cleaned_data["mode_paiement"] == ModePaiement.CARTE and banque.disjoncteur.est_ouvert():
        form.add_error("mode_paiement", MESSAGE_CARTE_INDISPONIBLE)   # on n'attend même pas la banque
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
            form.add_error(None, _message_stock(manque))
        except TransitionRefusee:
            paniers.oublier_panier(request)
            messages.error(request, "Ce panier a déjà été validé. Retrouvez la commande dans votre compte.")
            return redirect("comptes:tableau_de_bord")
        else:
            paniers.oublier_panier(request)
            if commande.mode_paiement != ModePaiement.CARTE:
                return redirect("commandes:confirmation", reference=commande.reference)
            try:
                return redirect(paiement.ouvrir_tentative(commande).url_paiement)   # K3 : vers la page de la banque
            except banque.PasserelleIndisponible:
                changer_statut(commande.pk, Statut.ANNULEE, acteur="systeme:passerelle", motif="Banque injoignable à l'ouverture du paiement")
                panier = paniers.restaurer(request, commande)
                resume = paniers.resumer(panier)
                donnees = request.POST.copy()
                donnees["mode_paiement"] = ModePaiement.COD.value   # le plan B est déjà coché
                form = LivraisonForm(donnees)
                form.is_valid()
                form.add_error("mode_paiement", MESSAGE_CARTE_INDISPONIBLE)

    gouvernorat = form.cleaned_data.get("gouvernorat") if form.is_bound and hasattr(form, "cleaned_data") else None
    frais = gouvernorat.zone.frais_ttc_millimes if gouvernorat else None
    timbre = regles()["TIMBRE_FISCAL_MILLIMES"]
    return render(request, "commandes/passer_commande.html", {
        "form": form, "resume": resume, "frais": frais, "timbre": timbre,
        "total": resume.total_produits_millimes + (frais or 0) + timbre,
        "plafond_cod": regles()["COD_MONTANT_MAX_MILLIMES"], "tarifs": _frais_par_gouvernorat(),
    })


@client_requis
def confirmation(request, reference):
    commande = get_object_or_404(
        Commande.objects.select_related("gouvernorat").prefetch_related("lignes"),
        reference=reference, client=request.user,
    )
    commande = expirer_si_echue(commande)  # vérification paresseuse : une commande échue s'affiche expirée
    return render(request, "commandes/confirmation.html", {
        "commande": commande, "carte": commande.mode_paiement == ModePaiement.CARTE, "etapes": frise(commande),
        "en_attente": commande.statut in (Statut.VALIDEE, Statut.A_CONFIRMER),
        "delai": regles()["CARTE_DELAI_PAIEMENT_MIN"],
        # Le délai qui reste vraiment : revenir sur la page dix minutes plus tard ne doit pas promettre 15 minutes.
        "minutes_restantes": max(0, int((commande.expire_le - timezone.now()).total_seconds() // 60)) if commande.expire_le else None,
        "url_compte": reverse("comptes:tableau_de_bord"),
    })
