from django import forms
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import UserChangeForm

from .models import GROUPE_LIVREURS, Utilisateur


class UtilisateurForm(UserChangeForm):
    """Un seul rôle par compte : un livreur n'est pas du personnel, un administrateur est du personnel."""

    class Meta(UserChangeForm.Meta):
        model = Utilisateur
        fields = "__all__"

    def clean(self):
        donnees = super().clean()
        livreur = any(g.name == GROUPE_LIVREURS for g in donnees.get("groups") or [])
        if livreur and (donnees.get("is_staff") or donnees.get("is_superuser")):
            raise forms.ValidationError("Un livreur ne peut pas être du personnel ni administrateur : "
                                        "retirez-le du groupe « Livreurs » ou décochez « statut équipe ».")
        if donnees.get("is_superuser") and not donnees.get("is_staff"):
            donnees["is_staff"] = True  # l'administrateur travaille aussi dans l'atelier
        return donnees


@admin.register(Utilisateur)
class UtilisateurAdmin(UserAdmin):
    form = UtilisateurForm
    ordering = ("-date_joined",)
    list_display = ("email", "first_name", "last_name", "telephone", "role_affiche", "date_joined")
    search_fields = ("email", "first_name", "last_name", "telephone")
    readonly_fields = ("last_login", "date_joined")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Identité", {"fields": ("first_name", "last_name", "telephone")}),
        ("Droits", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Dates", {"fields": ("last_login", "date_joined")}),
    )
    @admin.display(description="rôle")
    def role_affiche(self, obj):
        return obj.role_libelle

    add_fieldsets = ((None, {"classes": ("wide",), "fields": ("email", "usable_password", "password1", "password2")}),)
