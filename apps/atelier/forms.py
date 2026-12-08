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


class ExpeditionForm(forms.Form):
    livreur = forms.CharField(label="Livreur", max_length=80)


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
