"""Tournée du livreur : sur son téléphone, il voit les colis qu'on lui a confiés et note chaque passage."""

from __future__ import annotations

from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.commandes.etats import Statut, TransitionRefusee
from apps.commandes.models import Commande
from apps.noyau.argent import Montant

from . import services
from .forms import PassageForm
from .models import ResultatLivraison, TentativeLivraison


def livreur_requis(vue):
    @login_required
    @wraps(vue)
    def enveloppe(request, *args, **kwargs):
        if not request.user.est_livreur:
            raise PermissionDenied
        return vue(request, *args, **kwargs)
    return enveloppe


def _nom(user) -> str:
    return user.get_full_name() or user.email


@livreur_requis
def tournee(request):
    aujourdhui = timezone.localdate()
    a_livrer = (Commande.objects.filter(livreur=request.user, statut=Statut.EXPEDIEE).select_related("gouvernorat")
                .annotate(absences=Count("tentatives_livraison", filter=Q(tentatives_livraison__resultat=ResultatLivraison.ABSENT)))
                .order_by("gouvernorat__nom", "modifie_le"))
    for c in a_livrer:
        c.a_encaisser = services.montant_a_encaisser(c)
    passages = TentativeLivraison.objects.filter(commande__livreur=request.user, cree_le__date=aujourdhui).select_related("commande")
    return render(request, "livraison/tournee.html", {
        "a_livrer": a_livrer, "passages": passages, "aujourdhui": aujourdhui,
        "a_encaisser_total": sum(c.a_encaisser for c in a_livrer),
        "encaisse_jour": passages.aggregate(s=Sum("montant_encaisse"))["s"] or 0,
    })


@livreur_requis
def course(request, reference):
    commande = get_object_or_404(Commande.objects.select_related("gouvernorat"), reference=reference, livreur=request.user)
    form = PassageForm(initial={"montant_encaisse": Montant(services.montant_a_encaisser(commande)).en_texte(avec_devise=False)})
    if request.method == "POST":
        form = PassageForm(request.POST)
        if form.is_valid():
            d = form.cleaned_data
            try:
                resultat = services.enregistrer_tentative(
                    commande.pk, d["resultat"], livreur=_nom(request.user), note=d["note"], intact=d["intact"],
                    montant_encaisse=d["montant_encaisse"] if d["resultat"] == ResultatLivraison.LIVRE else 0,
                )
            except (services.OperationImpossible, TransitionRefusee):
                messages.error(request, "Ce colis n'est plus à livrer : demandez à l'atelier.")
                return redirect("livraison:tournee")
            messages.success(request, f"{commande.reference} : passage noté. Statut : {resultat.get_statut_display()}.")
            return redirect("livraison:tournee")
    return render(request, "livraison/course.html", {
        "commande": commande, "lignes": commande.lignes.all(), "form": form,
        "a_encaisser": services.montant_a_encaisser(commande),
        "passages": commande.tentatives_livraison.all(), "a_livrer": commande.statut == Statut.EXPEDIEE,
    })
