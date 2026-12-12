from django import forms

from apps.livraison.models import ResultatAppel, ResultatLivraison
from apps.noyau.argent import Montant, MontantInvalide


class ChampMontant(forms.CharField):
    """Saisie en dinars (« 42,500 »), rendu en millimes entiers."""

    def to_python(self, valeur):
        valeur = super().to_python(valeur)
        if valeur in ("", None):
            return 0
        try:
            montant = Montant.depuis_dinars(valeur)
        except MontantInvalide as erreur:
            raise forms.ValidationError("Montant illisible : écrivez par exemple 42,500.") from erreur
        if montant.millimes < 0:
            raise forms.ValidationError("Le montant ne peut pas être négatif.")
        return montant.millimes


class AppelForm(forms.Form):
    resultat = forms.ChoiceField(label="Résultat de l'appel", choices=ResultatAppel.choices, widget=forms.RadioSelect)
    note = forms.CharField(label="Note", max_length=255, required=False)


def comptes_livreurs():
    from django.contrib.auth import get_user_model

    from apps.comptes.models import GROUPE_LIVREURS
    return (get_user_model().objects.filter(groups__name=GROUPE_LIVREURS, is_active=True, is_staff=False, is_superuser=False)
            .order_by("first_name", "email"))


class ExpeditionForm(forms.Form):
    """Un compte livreur (il verra la course sur son téléphone) ou, à défaut, le nom d'un transporteur externe."""

    compte_livreur = forms.ModelChoiceField(label="Livreur (compte)", queryset=None, required=False,
                                            empty_label="— Aucun compte : transporteur externe —")
    livreur = forms.CharField(label="Ou nom du transporteur", max_length=80, required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["compte_livreur"].queryset = comptes_livreurs()

    def clean(self):
        donnees = super().clean()
        compte = donnees.get("compte_livreur")
        if compte:
            donnees["livreur"] = compte.get_full_name() or compte.email
        elif not donnees.get("livreur"):
            raise forms.ValidationError("Choisissez un livreur ou écrivez le nom du transporteur.")
        return donnees


class TentativeForm(forms.Form):
    resultat = forms.ChoiceField(label="Résultat du passage", choices=ResultatLivraison.choices, widget=forms.RadioSelect)
    livreur = forms.CharField(label="Livreur", max_length=80)
    montant_encaisse = ChampMontant(label="Montant encaissé (TND)", required=False,
                                    help_text="Ce que le livreur a réellement reçu. Un écart est noté, la facture ne change pas.")
    intact = forms.BooleanField(label="Coffrets revenus scellés et intacts", required=False, initial=True)
    note = forms.CharField(label="Note", max_length=255, required=False)


class AdresseForm(forms.Form):
    adresse = forms.CharField(label="Adresse corrigée", max_length=255, widget=forms.Textarea(attrs={"rows": 2}))


class RemiseForm(forms.Form):
    livreur = forms.CharField(label="Livreur", max_length=80)
    montant_remis = ChampMontant(label="Espèces remises (TND)")
    note = forms.CharField(label="Note", max_length=255, required=False)
