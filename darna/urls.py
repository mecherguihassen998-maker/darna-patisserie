from django.contrib import admin
from django.urls import include, path

from . import views

admin.site.site_header = "Darna Pâtisserie · back-office"
admin.site.site_title = "Darna back-office"

urlpatterns = [
    path("", views.accueil, name="accueil"),
    path("sante/", views.sante, name="sante"),
    path("boutique/", include("apps.catalogue.urls")),
    path("compte/", include("apps.comptes.urls")),
    path("gestion/", admin.site.urls),
]
