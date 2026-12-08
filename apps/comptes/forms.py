from django import forms
from django.contrib.auth.forms import AuthenticationForm, PasswordResetForm, UserCreationForm
from django.core.exceptions import ValidationError

from .limitation import CONNEXION_PAR_COMPTE, CONNEXION_PAR_IP, adresse_ip
from .models import Utilisateur, normaliser_email
from .telephone import normaliser_telephone

MESSAGE_TROP_D_ESSAIS = (
    "Trop de tentatives de connexion. Pour protéger votre compte, réessayez dans {minutes} minutes "
    "ou choisissez « Mot de passe oublié »."
)


class InscriptionForm(UserCreationForm):
    accepte_cgv = forms.BooleanField(
        label="J'ai lu et j'accepte les conditions générales de vente",
        error_messages={"required": "Vous devez accepter les conditions générales de vente pour créer un compte."},
    )

    class Meta:
        model = Utilisateur
        fields = ("first_name", "last_name", "email", "telephone")
        labels = {"first_name": "Prénom", "last_name": "Nom", "telephone": "Téléphone (pour la livraison)"}
        help_texts = {"telephone": "8 chiffres. Le livreur vous appelle à ce numéro.", "email": ""}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for requis in ("first_name", "last_name", "telephone"):
            self.fields[requis].required = True
        self.fields["email"].widget.attrs.update(autocomplete="email", inputmode="email")
        self.fields["telephone"].widget.attrs.update(autocomplete="tel", inputmode="tel", placeholder="22 123 456")

    def clean_email(self):
        email = normaliser_email(self.cleaned_data["email"])
        if Utilisateur.objects.filter(email__iexact=email).exists():
            raise ValidationError(
                "Un compte existe déjà avec cette adresse. Connectez-vous, ou choisissez « Mot de passe oublié ».",
                code="email_deja_utilise",
            )
        return email

    def clean_telephone(self):
        return normaliser_telephone(self.cleaned_data["telephone"])


class ConnexionForm(AuthenticationForm):
    """Connexion par e-mail, limitée à 5 échecs par compte et 20 par adresse IP sur 15 minutes."""

    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": "Adresse e-mail ou mot de passe incorrect.",
    }

    def __init__(self, request=None, *args, **kwargs):
        super().__init__(request, *args, **kwargs)
        self.fields["username"].label = "Adresse e-mail"
        self.fields["username"].widget.attrs.update(autocomplete="email", inputmode="email")

    def clean(self):
        email = normaliser_email(self.cleaned_data.get("username"))
        ip = adresse_ip(self.request) if self.request else ""
        if CONNEXION_PAR_COMPTE.est_bloque(email) or CONNEXION_PAR_IP.est_bloque(ip):
            raise ValidationError(
                MESSAGE_TROP_D_ESSAIS.format(minutes=CONNEXION_PAR_COMPTE.minutes), code="trop_d_essais"
            )
        try:
            donnees = super().clean()
        except ValidationError:
            CONNEXION_PAR_COMPTE.compter_echec(email)
            CONNEXION_PAR_IP.compter_echec(ip)
            raise
        CONNEXION_PAR_COMPTE.reinitialiser(email)
        return donnees


class MotDePasseOublieForm(PasswordResetForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].label = "Adresse e-mail de votre compte"

    def get_users(self, email):
        return super().get_users(normaliser_email(email))
