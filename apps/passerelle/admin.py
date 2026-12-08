from django.contrib import admin, messages

from . import services
from .models import EtatPasserelle, Notification, Paiement


class NotificationInline(admin.TabularInline):
    model = Notification
    extra = 0
    can_delete = False
    readonly_fields = ("evenement_id", "type", "statut", "tentatives", "derniere_reponse", "cree_le", "envoyee_le")
    fields = readonly_fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Paiement)
class PaiementAdmin(admin.ModelAdmin):
    list_display = ("identifiant", "reference_marchand", "montant", "statut", "carte_fin", "cree_le")
    list_filter = ("statut",)
    search_fields = ("identifiant", "reference_marchand")
    readonly_fields = [f.name for f in Paiement._meta.fields]
    inlines = [NotificationInline]

    def has_add_permission(self, request):
        return False


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("evenement_id", "type", "paiement", "statut", "tentatives", "derniere_reponse", "cree_le")
    list_filter = ("statut", "type")
    readonly_fields = ("paiement", "evenement_id", "type", "corps", "statut", "tentatives", "derniere_reponse", "cree_le", "envoyee_le")
    actions = ["renvoyer"]

    def has_add_permission(self, request):
        return False

    @admin.action(description="Renvoyer (ou rejouer) la notification signée")
    def renvoyer(self, request, queryset):
        for notification in queryset:
            ok = services.envoyer(notification)
            self.message_user(request, f"{notification.evenement_id} : {'reçue par la boutique' if ok else 'échec'}",
                              messages.SUCCESS if ok else messages.WARNING)


@admin.register(EtatPasserelle)
class EtatPasserelleAdmin(admin.ModelAdmin):
    list_display = ("__str__", "en_panne")
    list_editable = ("en_panne",)
    list_display_links = None

    def has_delete_permission(self, request, obj=None):
        return False
