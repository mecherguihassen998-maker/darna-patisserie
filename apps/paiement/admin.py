from django.contrib import admin

from .models import JournalPaiement, TentativePaiement


@admin.register(TentativePaiement)
class TentativePaiementAdmin(admin.ModelAdmin):
    list_display = ("commande", "numero", "statut", "identifiant_passerelle", "cree_le")
    list_filter = ("statut",)
    search_fields = ("commande__reference", "identifiant_passerelle")
    readonly_fields = [f.name for f in TentativePaiement._meta.fields]

    def has_add_permission(self, request):
        return False


@admin.register(JournalPaiement)
class JournalPaiementAdmin(admin.ModelAdmin):
    """Lecture seule : un journal ne se corrige pas."""

    list_display = ("recu_le", "source", "reference", "type", "montant", "resultat", "motif", "statut_commande")
    list_filter = ("resultat", "source", "motif")
    search_fields = ("reference", "evenement_id", "identifiant_passerelle")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
