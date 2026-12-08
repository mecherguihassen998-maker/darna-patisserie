from django import forms

from apps.comptes.telephone import normaliser_telephone
from apps.livraison.models import Gouvernorat

from .etats import ModePaiement


class ChoixGouvernorat(forms.ModelChoiceField):
    def label_from_instance(self, g):
        return g.nom


class LivraisonForm(forms.Form):
    nom_destinataire = forms.CharField(label="Nom de la personne qui reçoit", max_length=120,
                                       widget=forms.TextInput(attrs={"autocomplete": "name"}))
    telephone = forms.CharField(label="Téléphone du destinataire", max_length=20,
                                help_text="Le livreur appelle avant de passer.",
                                widget=forms.TextInput(attrs={"autocomplete": "tel", "inputmode": "tel"}))
    gouvernorat = ChoixGouvernorat(label="Gouvernorat", queryset=Gouvernorat.objects.select_related("zone").order_by("nom"),
                                   empty_label="Choisissez…")
    adresse = forms.CharField(label="Adresse", max_length=255,
                              help_text="Rue, quartier, repère : « en face de la pharmacie ».",
                              widget=forms.Textarea(attrs={"rows": 3, "autocomplete": "street-address"}))
    mode_paiement = forms.TypedChoiceField(label="Paiement", coerce=ModePaiement,
                                           choices=[(m.value, m.libelle) for m in ModePaiement],
                                           widget=forms.RadioSelect, initial=ModePaiement.COD.value)

    def clean_telephone(self):
        return normaliser_telephone(self.cleaned_data["telephone"])
