from django.contrib import admin

from .models import Gouvernorat, ZoneLivraison


class GouvernoratInline(admin.TabularInline):
    model = Gouvernorat
    extra = 0


@admin.register(ZoneLivraison)
class ZoneLivraisonAdmin(admin.ModelAdmin):
    list_display = ("code", "nom", "frais_ttc_millimes", "cod_autorise")
    inlines = [GouvernoratInline]


from .models import AppelConfirmation, RemiseCaisse, TentativeLivraison  # noqa: E402


@admin.register(AppelConfirmation)
class AppelConfirmationAdmin(admin.ModelAdmin):
    list_display = ("commande", "resultat", "agent", "cree_le")
    list_filter = ("resultat",)
    readonly_fields = ("commande", "resultat", "note", "agent", "cree_le")


@admin.register(TentativeLivraison)
class TentativeLivraisonAdmin(admin.ModelAdmin):
    list_display = ("commande", "resultat", "livreur", "montant_attendu", "montant_encaisse", "cree_le")
    list_filter = ("resultat", "livreur")
    readonly_fields = ("commande", "resultat", "livreur", "montant_attendu", "montant_encaisse", "note", "cree_le")


@admin.register(RemiseCaisse)
class RemiseCaisseAdmin(admin.ModelAdmin):
    list_display = ("jour", "livreur", "montant_remis", "enregistre_par")
    list_filter = ("jour",)
