from django.urls import path

from . import views

app_name = "passerelle"

urlpatterns = [
    path("api/paiements/", views.api_paiements, name="api_paiements"),
    path("api/paiements/<str:identifiant>/", views.api_paiement, name="api_paiement"),
    path("payer/<str:identifiant>/", views.payer, name="payer"),
    path("payer/<str:identifiant>/retour/", views.annuler, name="annuler"),
]
