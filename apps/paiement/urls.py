from django.urls import path

from . import views

app_name = "paiement"

urlpatterns = [
    path("notification/", views.notification, name="notification"),
    path("<str:reference>/payer/", views.payer, name="payer"),
    path("<str:reference>/retour/", views.retour, name="retour"),
    path("<str:reference>/annuler/", views.annuler, name="annuler"),
    path("<str:reference>/livraison/", views.passer_en_livraison, name="passer_en_livraison"),
]
