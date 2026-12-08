from django import forms
from django.core.validators import FileExtensionValidator

from .importation import TAILLE_MAX_OCTETS


class ImportCatalogueForm(forms.Form):
    fichier = forms.FileField(
        label="Fichier CSV",
        validators=[FileExtensionValidator(["csv"], "Choisissez un fichier .csv.")],
        help_text="UTF-8, séparateur point-virgule ou virgule. Colonnes obligatoires : sku, nom, occasion, prix_ttc, tva, stock_physique, poids_g.",
        widget=forms.ClearableFileInput(attrs={"accept": ".csv,text/csv"}),
    )

    def clean_fichier(self):
        fichier = self.cleaned_data["fichier"]
        if fichier.size > TAILLE_MAX_OCTETS:
            raise forms.ValidationError(f"Fichier trop lourd (maximum {TAILLE_MAX_OCTETS // (1024 * 1024)} Mo).")
        return fichier
