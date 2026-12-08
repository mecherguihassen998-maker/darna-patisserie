from django.urls import path

from . import views

app_name = "atelier"

urlpatterns = [
    path("", views.tableau, name="tableau"),
    path("caisse/", views.caisse, name="caisse"),
    path("paiements/", views.journal_paiement, name="journal_paiement"),
    path("commandes/<str:reference>/", views.commande, name="commande"),
    path("commandes/<str:reference>/bon-de-preparation/", views.bon_preparation, name="bon_preparation"),
    path("commandes/<str:reference>/bon-de-livraison/", views.bon_livraison, name="bon_livraison"),
    path("factures/<str:numero>/", views.facture, name="facture"),
    path("avoirs/<str:numero>/", views.avoir, name="avoir"),
    path("ma-facture/<str:reference>/", views.facture_client, name="facture_client"),
]
