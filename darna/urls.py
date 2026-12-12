from django.contrib import admin
from django.urls import include, path

from apps.pages import views as pages

from . import views

admin.site.site_header = "Darna Pâtisserie · back-office"
admin.site.site_title = "Darna back-office"
# /gestion/ (accès direct aux tables) : administrateur seulement. L'équipe travaille dans /atelier/.
admin.site.has_permission = lambda request: request.user.is_active and request.user.is_superuser

urlpatterns = [
    path("", pages.accueil, name="accueil"),
    path("sante/", views.sante, name="sante"),
    path("boutique/", include("apps.catalogue.urls")),
    path("compte/", include("apps.comptes.urls")),
    path("", include("apps.commandes.urls")),
    path("", include("apps.pages.urls")),
    path("paiement/", include("apps.paiement.urls")),
    path("passerelle/", include("apps.passerelle.urls")),
    path("atelier/", include("apps.atelier.urls")),
    path("livreur/", include("apps.livraison.urls")),
    path("gestion/", admin.site.urls),
]
