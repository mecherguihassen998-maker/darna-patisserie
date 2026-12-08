from django.contrib import admin

from .models import MessageContact


@admin.register(MessageContact)
class MessageContactAdmin(admin.ModelAdmin):
    list_display = ("recu_le", "nom", "email", "sujet", "reference_commande", "traite")
    list_filter = ("traite", "sujet")
    list_editable = ("traite",)
    search_fields = ("nom", "email", "reference_commande", "message")
    readonly_fields = ("nom", "email", "sujet", "reference_commande", "message", "recu_le")

    def has_add_permission(self, request):
        return False  # les messages viennent du site, jamais du back-office
