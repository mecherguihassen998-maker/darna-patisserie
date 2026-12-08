from django.urls import path

from . import views

app_name = "comptes"

urlpatterns = [
    path("", views.tableau_de_bord, name="tableau_de_bord"),
    path("inscription/", views.InscriptionView.as_view(), name="inscription"),
    path("connexion/", views.ConnexionView.as_view(), name="connexion"),
    path("deconnexion/", views.DeconnexionView.as_view(), name="deconnexion"),
    path("mot-de-passe/oublie/", views.MotDePasseOublieView.as_view(), name="mdp_oublie"),
    path("mot-de-passe/envoye/", views.MotDePasseEnvoyeView.as_view(), name="mdp_envoye"),
    path("mot-de-passe/nouveau/<uidb64>/<token>/", views.NouveauMotDePasseView.as_view(), name="mdp_nouveau"),
    path("mot-de-passe/change/", views.MotDePasseChangeView.as_view(), name="mdp_change"),
    path("mot-de-passe/modifier/", views.ChangerMotDePasseView.as_view(), name="mdp_changer"),
]
