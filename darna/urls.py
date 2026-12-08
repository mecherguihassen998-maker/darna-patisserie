from django.contrib import admin
from django.urls import path

from . import views

admin.site.site_header = "Darna Pâtisserie · back-office"
admin.site.site_title = "Darna back-office"

urlpatterns = [
    path("", views.accueil, name="accueil"),
    path("sante/", views.sante, name="sante"),
    path("gestion/", admin.site.urls),
]
