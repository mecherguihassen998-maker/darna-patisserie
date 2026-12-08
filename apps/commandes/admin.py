from django.contrib import admin

from .models import Commande, JournalTransition, LigneCommande


class LigneInline(admin.TabularInline):
    model = LigneCommande
    extra = 0
    readonly_fields = ("libelle", "sku", "prix_unitaire_ttc", "taux_tva_pb")


class JournalInline(admin.TabularInline):
    model = JournalTransition
    extra = 0
    can_delete = False
    readonly_fields = ("cree_le", "depuis", "vers", "accepte", "acteur", "motif")

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Commande)
class CommandeAdmin(admin.ModelAdmin):
    list_display = ("reference", "statut", "mode_paiement", "total_ttc", "etat_stock", "cree_le")
    list_filter = ("statut", "mode_paiement")
    search_fields = ("reference", "nom_destinataire", "telephone")
    # Statut et totaux ne se modifient jamais à la main : uniquement par les services (machine à états).
    readonly_fields = ("reference", "statut", "etat_stock", "total_produits_ttc", "frais_livraison_ttc",
                       "timbre_fiscal", "total_ttc", "valide_le", "expire_le")
    inlines = [LigneInline, JournalInline]
