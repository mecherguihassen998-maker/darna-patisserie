from django.contrib import admin

from .models import Produit, TauxTVA


@admin.register(TauxTVA)
class TauxTVAAdmin(admin.ModelAdmin):
    list_display = ("code", "libelle", "taux_pb")


@admin.register(Produit)
class ProduitAdmin(admin.ModelAdmin):
    list_display = ("sku", "nom", "prix_ttc_millimes", "stock", "stock_reserve", "actif")
    list_filter = ("actif", "taux_tva")
    search_fields = ("sku", "nom")
    readonly_fields = ("stock_reserve",)  # la réservation ne se modifie que par le service de stock
