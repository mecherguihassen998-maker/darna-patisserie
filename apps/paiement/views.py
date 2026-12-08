"""Pages du paiement par carte côté boutique, et le point de réception des notifications (webhook)."""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from apps.commandes import panier as paniers
from apps.commandes import services as commandes
from apps.commandes.etats import ModePaiement, Statut, TransitionRefusee
from apps.commandes.models import Commande
from apps.comptes.limitation import Limiteur, adresse_ip

from . import client, services
from .models import StatutTentative

PAIEMENT_PAR_COMPTE = Limiteur("paiement-compte", essais_max=10, fenetre_secondes=15 * 60)
NOTIFICATION_PAR_IP = Limiteur("notification-ip", essais_max=30, fenetre_secondes=10 * 60)

MESSAGE_PANNE = ("Le service de paiement par carte ne répond pas pour le moment. Votre commande est gardée : "
                 "réessayez dans quelques minutes, ou choisissez le paiement à la livraison.")


def _commande_carte(request, reference) -> Commande:
    commande = get_object_or_404(Commande, reference=reference, client=request.user, mode_paiement=ModePaiement.CARTE)
    return commandes.expirer_si_echue(commande)


@login_required
@require_POST
def payer(request, reference):
    """K2-K3 : ouvrir la session chez la banque et y envoyer le client. Deux clics = la même session."""
    commande = _commande_carte(request, reference)
    if PAIEMENT_PAR_COMPTE.est_bloque(str(request.user.pk)):
        messages.error(request, f"Trop d'essais de paiement. Réessayez dans {PAIEMENT_PAR_COMPTE.minutes} minutes.")
        return redirect("paiement:retour", reference=reference)
    PAIEMENT_PAR_COMPTE.compter_echec(str(request.user.pk))  # chaque ouverture compte, réussie ou non
    try:
        tentative = services.ouvrir_tentative(commande)
    except services.PaiementImpossible as refus:
        messages.error(request, str(refus))
        return redirect("commandes:confirmation", reference=reference)
    except client.PasserelleIndisponible:
        messages.error(request, MESSAGE_PANNE)
        return redirect("paiement:retour", reference=reference)
    return redirect(tentative.url_paiement)


@login_required
def retour(request, reference):
    """K8 : la page où la banque renvoie le navigateur. Elle n'écrit RIEN : elle lit l'état et attend la notification."""
    commande = _commande_carte(request, reference)
    if commande.statut != Statut.VALIDEE:
        if commande.statut == Statut.PAYEE:
            messages.success(request, "Paiement reçu. Merci : l'atelier prépare votre coffret.")
        return redirect("commandes:confirmation", reference=reference)
    derniere = commande.tentatives.order_by("-numero").first()
    etat = "a_payer"
    if derniere and derniere.statut == StatutTentative.REFUSEE:
        etat = "refusee"
    elif derniere and derniere.statut == StatutTentative.EN_ATTENTE and derniere.identifiant_passerelle:
        # La notification n'est peut-être pas encore arrivée : on demande à la banque où on en est,
        # uniquement pour savoir quoi AFFICHER. L'état de la commande ne change pas ici.
        try:
            distant = client.etat_paiement(derniere.identifiant_passerelle).statut
        except client.PasserelleIndisponible:
            distant = "inconnu"
        etat = {"en_attente": "non_payee", "refusee": "refusee"}.get(distant, "verification")
    return render(request, "paiement/retour.html", {
        "commande": commande, "etat": etat, "cod_possible": _cod_possible(commande),
        "minutes_restantes": max(0, int((commande.expire_le - timezone.now()).total_seconds() // 60)) if commande.expire_le else None,
    })


def _cod_possible(commande: Commande) -> bool:
    return bool(commande.gouvernorat and commande.gouvernorat.zone.cod_autorise
                and commande.total_ttc <= commandes.regles()["COD_MONTANT_MAX_MILLIMES"])


@login_required
@require_POST
def annuler(request, reference):
    commande = _commande_carte(request, reference)
    try:
        commandes.changer_statut(commande.pk, Statut.ANNULEE, acteur=f"client:{request.user.pk}", motif="Annulée par le client avant paiement")
    except TransitionRefusee:
        messages.error(request, "Cette commande ne peut plus être annulée ici.")
    else:
        messages.info(request, "Commande annulée. Rien n'a été débité.")
    return redirect("commandes:confirmation", reference=reference)


@login_required
@require_POST
def passer_en_livraison(request, reference):
    """Carte refusée ou banque en panne : on annule la commande carte (stock libéré) et on remet
    les mêmes coffrets dans le panier, avec le paiement à la livraison présélectionné."""
    commande = _commande_carte(request, reference)
    try:
        commandes.changer_statut(commande.pk, Statut.ANNULEE, acteur=f"client:{request.user.pk}", motif="Passage au paiement à la livraison")
    except TransitionRefusee:
        messages.error(request, "Cette commande ne peut plus être modifiée.")
        return redirect("commandes:confirmation", reference=reference)
    paniers.restaurer(request, commande)
    messages.info(request, "Vos coffrets sont de retour dans le panier. Vérifiez l'adresse et validez avec le paiement à la livraison.")
    return redirect(reverse("commandes:passer_commande") + "?mode=cod")


@csrf_exempt  # appel serveur à serveur : authentifié par la signature HMAC, pas par un cookie
def notification(request):
    """K5-K7 : la notification signée de la banque. Une erreur n'est JAMAIS expliquée à l'appelant."""
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    ip = adresse_ip(request)
    if NOTIFICATION_PAR_IP.est_bloque(ip):
        return HttpResponse("Requête refusée.", status=429, content_type="text/plain; charset=utf-8")
    code, entree = services.traiter_notification(request.body, request.headers.get("X-Passerelle-Signature", ""))
    if code != 200:
        NOTIFICATION_PAR_IP.compter_echec(ip)
        return HttpResponse("Requête refusée.", status=code, content_type="text/plain; charset=utf-8")
    return HttpResponse("ok", content_type="text/plain; charset=utf-8")
