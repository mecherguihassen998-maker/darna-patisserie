from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth import views as auth
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.generic import FormView

from apps.commandes.etats import Statut

from .forms import ConnexionForm, InscriptionForm, MotDePasseOublieForm
from .limitation import MOT_DE_PASSE_OUBLIE_PAR_IP, adresse_ip
from .roles import espace_du_role

TABLEAU_DE_BORD = "comptes:tableau_de_bord"


def _suivante_sure(request, par_defaut=TABLEAU_DE_BORD):
    """Redirection après connexion : seulement vers notre propre site (pas de redirection ouverte)."""
    suivante = request.POST.get("next") or request.GET.get("next")
    if suivante and url_has_allowed_host_and_scheme(suivante, {request.get_host()}, require_https=request.is_secure()):
        return suivante
    return par_defaut


class InscriptionView(FormView):
    template_name = "comptes/inscription.html"
    form_class = InscriptionForm

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect(TABLEAU_DE_BORD)
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        utilisateur = form.save()
        login(self.request, utilisateur, backend="django.contrib.auth.backends.ModelBackend")
        messages.success(self.request, f"Bienvenue chez Darna, {utilisateur.first_name}. Votre compte est créé.")
        return redirect(_suivante_sure(self.request))


class ConnexionView(auth.LoginView):
    template_name = "comptes/connexion.html"
    authentication_form = ConnexionForm
    redirect_authenticated_user = True

    def get_default_redirect_url(self):
        """Sans page demandée, chacun arrive dans son espace : client → son compte, équipe → l'atelier, livreur → sa tournée."""
        return espace_du_role(self.request.user)


class DeconnexionView(auth.LogoutView):
    next_page = "accueil"


class MotDePasseOublieView(auth.PasswordResetView):
    """Même réponse que l'adresse existe ou non (on ne révèle pas qui est client),
    et au plus 5 demandes par heure et par IP (pas de bombardement d'e-mails)."""

    template_name = "comptes/mdp_oublie.html"
    form_class = MotDePasseOublieForm
    email_template_name = "comptes/emails/mdp_oublie.txt"
    subject_template_name = "comptes/emails/mdp_oublie_sujet.txt"
    success_url = reverse_lazy("comptes:mdp_envoye")

    def form_valid(self, form):
        ip = adresse_ip(self.request)
        if MOT_DE_PASSE_OUBLIE_PAR_IP.est_bloque(ip):
            return redirect(self.success_url)
        MOT_DE_PASSE_OUBLIE_PAR_IP.compter_echec(ip)
        return super().form_valid(form)


class MotDePasseEnvoyeView(auth.PasswordResetDoneView):
    template_name = "comptes/mdp_envoye.html"


class NouveauMotDePasseView(auth.PasswordResetConfirmView):
    template_name = "comptes/mdp_nouveau.html"
    success_url = reverse_lazy("comptes:mdp_change")


class MotDePasseChangeView(auth.PasswordResetCompleteView):
    template_name = "comptes/mdp_change.html"


class ChangerMotDePasseView(auth.PasswordChangeView):
    template_name = "comptes/mdp_changer.html"
    success_url = reverse_lazy(TABLEAU_DE_BORD)

    def form_valid(self, form):
        messages.success(self.request, "Votre mot de passe est modifié.")
        return super().form_valid(form)


@login_required
def tableau_de_bord(request):
    from django.utils import timezone

    from apps.commandes.services import expirer_si_echue
    for echue in request.user.commandes.filter(statut=Statut.VALIDEE, expire_le__lte=timezone.now()):
        expirer_si_echue(echue)  # vérification paresseuse à la lecture
    if not request.user.est_client:  # compte de travail : pas de commandes, un lien vers son espace
        return render(request, "comptes/tableau_de_bord.html", {"espace": espace_du_role(request.user)})
    commandes = request.user.commandes.exclude(statut=Statut.PANIER).order_by("-valide_le")
    return render(request, "comptes/tableau_de_bord.html", {"commandes": commandes})
