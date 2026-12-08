from django.contrib import admin

from .models import Avoir, Facture, LigneFacture


class PieceEnLectureSeule(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False  # une facture ne se supprime jamais


class LigneFactureInline(admin.TabularInline):
    model = LigneFacture
    extra = 0
    can_delete = False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Facture)
class FactureAdmin(PieceEnLectureSeule):
    list_display = ("numero", "commande", "mode_paiement", "total_ttc", "emise_le")
    inlines = [LigneFactureInline]


@admin.register(Avoir)
class AvoirAdmin(PieceEnLectureSeule):
    list_display = ("numero", "facture", "motif", "total_ttc", "emis_le")
