from django import forms

from .models import MessageContact


class ContactForm(forms.ModelForm):
    # Champ piège : invisible pour une personne, rempli par les robots qui remplissent tout.
    site_web = forms.CharField(required=False, label="Laissez ce champ vide", widget=forms.TextInput(attrs={"tabindex": "-1", "autocomplete": "off"}))

    class Meta:
        model = MessageContact
        fields = ["nom", "email", "sujet", "reference_commande", "message"]
        labels = {"nom": "Votre nom", "email": "Votre adresse e-mail", "sujet": "C'est à propos de",
                  "reference_commande": "Référence de commande (si vous en avez une)", "message": "Votre message"}
        widgets = {
            "nom": forms.TextInput(attrs={"autocomplete": "name"}),
            "email": forms.EmailInput(attrs={"autocomplete": "email"}),
            "reference_commande": forms.TextInput(attrs={"placeholder": "DAR-XXXXXX", "autocapitalize": "characters"}),
            "message": forms.Textarea(attrs={"rows": 6, "maxlength": 2000}),
        }

    def est_un_robot(self) -> bool:
        return bool(self.cleaned_data.get("site_web"))

    def clean_reference_commande(self):
        return self.cleaned_data["reference_commande"].strip().upper()
