from django import forms

from apps.atelier.forms import ChampMontant

from .models import ResultatLivraison

CHOIX_LIVREUR = [
    (ResultatLivraison.LIVRE.value, "Livré"),
    (ResultatLivraison.ABSENT.value, "Client absent"),
    (ResultatLivraison.REFUS.value, "Colis refusé"),
]


class PassageForm(forms.Form):
    """Ce que le livreur note devant la porte. Les cas rares (livraison partielle, adresse erronée) restent à l'atelier."""

    resultat = forms.ChoiceField(label="Résultat", choices=CHOIX_LIVREUR, widget=forms.RadioSelect)
    montant_encaisse = ChampMontant(label="Espèces reçues (TND)", required=False,
                                    help_text="Ce que le client vous a donné. Un écart est noté, la facture ne change pas.")
    intact = forms.BooleanField(label="Coffrets scellés et intacts", required=False, initial=True)
    note = forms.CharField(label="Note", max_length=255, required=False)
