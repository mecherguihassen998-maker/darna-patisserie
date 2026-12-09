"""Atelier : le back-office de l'équipe (appels, préparation, livraison, documents, caisse, journal)."""

from __future__ import annotations

import datetime as dt

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.catalogue.stock import StockInsuffisant
from apps.commandes import services as commandes
from apps.commandes.etats import ModePaiement, Statut, TransitionRefusee
from apps.commandes.models import Commande
from apps.facturation.models import Avoir, Facture
from apps.livraison import services as livraison
from apps.livraison.models import ResultatAppel, ResultatLivraison
from apps.paiement.models import JournalPaiement, Resultat

from .forms import AdresseForm, AppelForm, ExpeditionForm, RemiseForm, TentativeForm


def _agent(request) -> str:
    return request.user.get_full_name() or request.user.email


@staff_member_required
def tableau(request):
    for commande in Commande.objects.filter(statut=Statut.VALIDEE, expire_le__lte=timezone.now()):
        commandes.expirer_si_echue(commande)  # vérification paresseuse
    base = Commande.objects.exclude(statut=Statut.PANIER).select_related("gouvernorat")
    a_confirmer = list(base.filter(statut=Statut.A_CONFIRMER).annotate(
        sans_reponse=Count("appels", filter=Q(appels__resultat=ResultatAppel.INJOIGNABLE))).order_by("valide_le"))
    for c in a_confirmer:
        c.risque = livraison.score_risque(c)
    aujourdhui = timezone.localdate()
    return render(request, "atelier/tableau.html", {
        "a_confirmer": a_confirmer,
        "a_preparer": base.filter(statut=Statut.PAYEE).order_by("valide_le"),
        "en_preparation": base.filter(statut=Statut.EN_PREPARATION).order_by("valide_le"),
        "expediees": base.filter(statut=Statut.EXPEDIEE).annotate(
            absences=Count("tentatives_livraison", filter=Q(tentatives_livraison__resultat=ResultatLivraison.ABSENT))).order_by("valide_le"),
        "en_attente_paiement": base.filter(statut=Statut.VALIDEE).order_by("expire_le"),
        "recentes": base.order_by("-modifie_le")[:12],
        "rejets": JournalPaiement.objects.filter(resultat=Resultat.REJETE, recu_le__date=aujourdhui).count(),
        "aujourdhui": aujourdhui,
    })


ACTIONS = {"appel", "preparer", "expedier", "tentative", "adresse", "modifier", "annuler"}


@staff_member_required
def commande(request, reference):
    objet = get_object_or_404(Commande.objects.select_related("gouvernorat__zone", "client"), reference=reference)
    objet = commandes.expirer_si_echue(objet)
    formulaires = {"appel": AppelForm(), "expedier": ExpeditionForm(), "tentative": TentativeForm(), "adresse": AdresseForm(initial={"adresse": objet.adresse})}
    if request.method == "POST":
        action = request.POST.get("action")
        if action not in ACTIONS:
            raise Http404
        try:
            if _executer(request, objet, action, formulaires):
                return redirect("atelier:commande", reference=reference)
        except (livraison.OperationImpossible, commandes.ValidationImpossible) as refus:
            messages.error(request, str(refus))
        except TransitionRefusee as refus:
            messages.error(request, f"Action refusée : {refus.raison}.")
        except StockInsuffisant as manque:
            messages.error(request, f"Stock insuffisant pour « {manque.produit.nom} ».")
    objet.refresh_from_db()
    return render(request, "atelier/commande.html", {
        "commande": objet, "lignes": objet.lignes.all(), "journal": objet.journal.all(),
        "appels": objet.appels.all(), "passages": objet.tentatives_livraison.all(),
        "paiements": objet.tentatives.all(), "journal_paiement": JournalPaiement.objects.filter(reference=objet.reference)[:20],
        "facture": Facture.objects.filter(commande=objet).first(),
        "avoirs": Avoir.objects.filter(facture__commande=objet),
        "risque": livraison.score_risque(objet) if objet.mode_paiement == ModePaiement.COD else None,
        "a_encaisser": livraison.montant_a_encaisser(objet),
        "cod": objet.mode_paiement == ModePaiement.COD, "S": {s.name: s.value for s in Statut},
        "modifiable": objet.mode_paiement == ModePaiement.COD and objet.statut in (Statut.A_CONFIRMER, Statut.EN_PREPARATION),
        **{f"form_{k}": v for k, v in formulaires.items()},
    })


def _executer(request, objet: Commande, action: str, formulaires: dict) -> bool:
    agent = _agent(request)
    if action == "appel":
        form = formulaires["appel"] = AppelForm(request.POST)
        if not form.is_valid():
            return False
        resultat = livraison.enregistrer_appel(objet.pk, form.cleaned_data["resultat"], agent=agent, note=form.cleaned_data["note"])
        messages.success(request, f"Appel noté. Statut : {resultat.get_statut_display()}.")
    elif action == "preparer":
        livraison.mettre_en_preparation(objet.pk, agent=agent)
        messages.success(request, "En préparation. Imprimez le bon de préparation.")
    elif action == "expedier":
        form = formulaires["expedier"] = ExpeditionForm(request.POST)
        if not form.is_valid():
            return False
        livraison.expedier(objet.pk, agent=agent, livreur=form.cleaned_data["livreur"], compte=form.cleaned_data["compte_livreur"])
        messages.success(request, "Expédiée. Le bon de livraison indique le montant à encaisser.")
    elif action == "tentative":
        form = formulaires["tentative"] = TentativeForm(request.POST)
        if not form.is_valid():
            return False
        d = form.cleaned_data
        non_livres = {int(k.removeprefix("non_livre_")): int(v) for k, v in request.POST.items()
                      if k.startswith("non_livre_") and v.strip().isdigit() and int(v) > 0}
        resultat = livraison.enregistrer_tentative(objet.pk, d["resultat"], livreur=d["livreur"], montant_encaisse=d["montant_encaisse"],
                                                   note=d["note"], non_livres=non_livres, intact=d["intact"])
        messages.success(request, f"Passage noté. Statut : {resultat.get_statut_display()}.")
    elif action == "adresse":
        form = formulaires["adresse"] = AdresseForm(request.POST)
        if not form.is_valid():
            return False
        livraison.corriger_adresse(objet.pk, form.cleaned_data["adresse"], agent=agent)
        messages.success(request, "Adresse corrigée.")
    elif action == "modifier":
        quantites = {int(k.removeprefix("quantite_")): int(v) for k, v in request.POST.items()
                     if k.startswith("quantite_") and v.strip().lstrip("-").isdigit()}
        resultat = livraison.modifier_avant_expedition(objet.pk, quantites, agent=agent)
        messages.success(request, f"Commande modifiée. Nouveau total : {resultat.total}.")
    elif action == "annuler":
        commandes.changer_statut(objet.pk, Statut.ANNULEE, acteur=f"atelier:{agent}", motif=request.POST.get("motif", "")[:200] or "Annulée par l'atelier")
        messages.success(request, "Commande annulée.")
    return True


def _ventilation(json: dict) -> list[dict]:
    return [{"taux": int(t), **v} for t, v in sorted(json.items(), key=lambda kv: int(kv[0]))]


def _document(request, gabarit: str, commande: Commande, **extra):
    return render(request, f"atelier/documents/{gabarit}.html", {"commande": commande, "lignes": commande.lignes.all(), **extra})


@staff_member_required
def bon_preparation(request, reference):
    objet = get_object_or_404(Commande, reference=reference, statut__in=[Statut.EN_PREPARATION, Statut.PAYEE, Statut.A_CONFIRMER])
    return _document(request, "bon_preparation", objet)


@staff_member_required
def bon_livraison(request, reference):
    objet = get_object_or_404(Commande, reference=reference, statut__in=[Statut.EN_PREPARATION, Statut.EXPEDIEE, Statut.LIVREE, Statut.RETOURNEE])
    return _document(request, "bon_livraison", objet, a_encaisser=livraison.montant_a_encaisser(objet))


@staff_member_required
def facture(request, numero):
    piece = get_object_or_404(Facture.objects.select_related("commande"), numero=numero)
    return render(request, "atelier/documents/facture.html", {"facture": piece, "commande": piece.commande, "ventilation": _ventilation(piece.ventilation)})


@login_required
def facture_client(request, reference):
    """Le client voit et imprime SA facture (jamais celle d'un autre)."""
    piece = get_object_or_404(Facture.objects.select_related("commande"), commande__reference=reference, commande__client=request.user)
    return render(request, "atelier/documents/facture.html", {"facture": piece, "commande": piece.commande, "client": True,
                                                              "ventilation": _ventilation(piece.ventilation)})


@staff_member_required
def avoir(request, numero):
    piece = get_object_or_404(Avoir.objects.select_related("facture__commande"), numero=numero)
    return render(request, "atelier/documents/avoir.html", {"avoir": piece, "facture": piece.facture, "commande": piece.facture.commande,
                                                             "ventilation": _ventilation(piece.ventilation)})


@staff_member_required
def caisse(request):
    try:
        jour = dt.date.fromisoformat(request.GET.get("jour", "")) if request.GET.get("jour") else timezone.localdate()
    except ValueError:
        jour = timezone.localdate()
    form = RemiseForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        livraison.enregistrer_remise(jour, d["livreur"], d["montant_remis"], par=_agent(request), note=d["note"])
        messages.success(request, f"Remise de {d['livreur']} enregistrée.")
        return redirect(f"{request.path}?jour={jour.isoformat()}")
    lignes = livraison.rapport_caisse(jour)
    return render(request, "atelier/caisse.html", {
        "jour": jour, "lignes": lignes, "form": form,
        "veille": jour - dt.timedelta(days=1), "lendemain": jour + dt.timedelta(days=1),
        "total_attendu": sum(l.attendu for l in lignes), "total_declare": sum(l.declare for l in lignes),
        "total_remis": sum(l.remis or 0 for l in lignes),
    })


@staff_member_required
def journal_paiement(request):
    return render(request, "atelier/journal_paiement.html", {"entrees": JournalPaiement.objects.all()[:100]})
