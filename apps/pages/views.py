"""Pages publiques : accueil, livraison, pages légales et contact."""

from django.contrib import messages
from django.shortcuts import redirect, render

from apps.catalogue.models import Occasion, Produit
from apps.comptes.limitation import Limiteur, adresse_ip
from apps.livraison.models import ZoneLivraison

from .forms import ContactForm

CONTACT_PAR_IP = Limiteur("contact", essais_max=5, fenetre_secondes=3600)
COFFRETS_EN_VEDETTE = 4


def accueil(request):
    vedettes = list(Produit.objects.en_vente().filter(en_vedette=True, stock__gt=0)[:COFFRETS_EN_VEDETTE])
    return render(request, "pages/accueil.html", {"occasions": Occasion.objects.all(), "vedettes": vedettes})


def livraison(request):
    zones = ZoneLivraison.objects.select_related("taux_tva").prefetch_related("gouvernorats").order_by("frais_ttc_millimes")
    return render(request, "pages/livraison.html", {"zones": zones})


def page_legale(gabarit: str):
    def vue(request):
        return render(request, f"pages/{gabarit}.html")
    vue.__name__ = gabarit
    return vue


def contact(request):
    ip = adresse_ip(request)
    form = ContactForm(request.POST or None)
    if request.method == "POST":
        if CONTACT_PAR_IP.est_bloque(ip):
            form.add_error(None, f"Vous nous avez déjà écrit plusieurs fois. Réessayez dans {CONTACT_PAR_IP.minutes} minutes.")
        elif form.is_valid():
            CONTACT_PAR_IP.compter_echec(ip)  # chaque envoi compte, réussi ou non
            if not form.est_un_robot():
                form.save()
            messages.success(request, "Message reçu. Nous vous répondons par e-mail sous deux jours ouvrés.")
            return redirect("pages:contact")
    return render(request, "pages/contact.html", {"form": form})
