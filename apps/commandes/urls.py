from django.urls import path

from . import views

app_name = "commandes"

urlpatterns = [
    path("panier/", views.voir_panier, name="panier"),
    path("panier/tiroir/", views.tiroir, name="tiroir"),
    path("panier/ajouter/<slug:sku>/", views.ajouter_au_panier, name="ajouter"),
    path("panier/ligne/<int:ligne_id>/", views.modifier_ligne, name="modifier_ligne"),
    path("commande/", views.passer_commande, name="passer_commande"),
    path("commande/<str:reference>/", views.confirmation, name="confirmation"),
]
