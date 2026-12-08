from django.contrib import admin

from .models import Gouvernorat, ZoneLivraison


class GouvernoratInline(admin.TabularInline):
    model = Gouvernorat
    extra = 0


@admin.register(ZoneLivraison)
class ZoneLivraisonAdmin(admin.ModelAdmin):
    list_display = ("code", "nom", "frais_ttc_millimes", "cod_autorise")
    inlines = [GouvernoratInline]
