"""API marchand (création, consultation) et page de paiement hébergée de la passerelle simulée."""

from __future__ import annotations

import hmac
import json

from django import forms
from django.conf import settings
from django.http import HttpResponseNotAllowed, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt

from apps.comptes.limitation import Limiteur, adresse_ip

from . import services
from .models import EtatPasserelle, Paiement, StatutPaiement

CARTE_PAR_IP = Limiteur("passerelle-carte", essais_max=10, fenetre_secondes=10 * 60)


def _marchand_authentifie(request) -> bool:
    attendu = f"Bearer {settings.PASSERELLE['CLE_API']}"
    recu = request.headers.get("Authorization", "")
    return hmac.compare_digest(recu.encode(), attendu.encode())


def _api(fonction):
    """Garde commune de l'API : panne simulée, authentification du marchand."""
    def garde(request, *args, **kwargs):
        if EtatPasserelle.courant().en_panne:
            return JsonResponse({"erreur": "service_indisponible"}, status=503)
        if not _marchand_authentifie(request):
            return JsonResponse({"erreur": "non_autorise"}, status=401)
        return fonction(request, *args, **kwargs)
    return csrf_exempt(garde)   # API serveur à serveur, authentifiée par clé : pas de cookie, donc pas de CSRF


def _representation(request, paiement: Paiement) -> dict:
    return {
        "paiement_id": paiement.identifiant, "statut": paiement.statut, "reference": paiement.reference_marchand,
        "montant": paiement.montant, "devise": paiement.devise,
        "url_paiement": request.build_absolute_uri(reverse("passerelle:payer", args=[paiement.identifiant])),
    }


@_api
def api_paiements(request):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    cle = request.headers.get("Idempotency-Key", "")[:80]
    if not cle:
        return JsonResponse({"erreur": "cle_idempotence_manquante"}, status=400)
    try:
        donnees = json.loads(request.body)
        paiement, cree = services.creer_paiement(
            cle_idempotence=cle,
            reference=str(donnees["reference"]), montant=int(donnees["montant"]), devise=str(donnees["devise"]),
            url_retour=str(donnees["url_retour"]), url_notification=str(donnees["url_notification"]),
        )
    except (ValueError, KeyError, TypeError, services.DemandeInvalide):
        return JsonResponse({"erreur": "demande_invalide"}, status=400)
    return JsonResponse(_representation(request, paiement), status=201 if cree else 200)


@_api
def api_paiement(request, identifiant):
    paiement = get_object_or_404(Paiement, identifiant=identifiant)
    return JsonResponse(_representation(request, paiement))


class CarteForm(forms.Form):
    numero = forms.CharField(label="Numéro de carte", max_length=23, widget=forms.TextInput(attrs={
        "autocomplete": "cc-number", "inputmode": "numeric", "placeholder": "4242 4242 4242 4242"}))
    expiration = forms.RegexField(label="Expiration (MM/AA)", regex=r"^(0[1-9]|1[0-2])\s*/\s*\d{2}$", max_length=7,
                                  error_messages={"invalid": "Écrivez la date comme sur la carte : 08/29."},
                                  widget=forms.TextInput(attrs={"autocomplete": "cc-exp", "inputmode": "numeric", "placeholder": "08/29"}))
    cvc = forms.RegexField(label="Cryptogramme", regex=r"^\d{3}$", max_length=3,
                           error_messages={"invalid": "Les 3 chiffres au dos de la carte."},
                           widget=forms.TextInput(attrs={"autocomplete": "cc-csc", "inputmode": "numeric", "placeholder": "123"}))


def payer(request, identifiant):
    """Page hébergée : la carte est saisie ICI, chez la « banque ». La boutique ne la voit jamais."""
    paiement = get_object_or_404(Paiement, identifiant=identifiant)
    if paiement.statut != StatutPaiement.EN_ATTENTE:
        return redirect(paiement.url_retour)
    form = CarteForm(request.POST or None)
    erreur = None
    if request.method == "POST":
        ip = adresse_ip(request)
        if CARTE_PAR_IP.est_bloque(ip):
            erreur = f"Trop d'essais. Réessayez dans {CARTE_PAR_IP.minutes} minutes."
        elif form.is_valid():
            carte = services.Carte(**form.cleaned_data)
            try:
                services.regler(paiement, carte)
            except services.CarteInconnue:
                CARTE_PAR_IP.compter_echec(ip)
                erreur = "Ce numéro n'est pas une carte de test. Utilisez 4242 4242 4242 4242 (acceptée) ou 4000 0000 0000 0002 (refusée)."
            else:
                return redirect(paiement.url_retour)
    return render(request, "passerelle/payer.html", {"paiement": paiement, "form": form, "erreur": erreur})


def annuler(request, identifiant):
    """« Retour à la boutique » sans payer : le paiement reste en attente, rien n'est notifié."""
    paiement = get_object_or_404(Paiement, identifiant=identifiant)
    return redirect(paiement.url_retour)
