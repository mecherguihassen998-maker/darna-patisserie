from django.urls import path

from . import views

app_name = "pages"

urlpatterns = [
    path("livraison/", views.livraison, name="livraison"),
    path("contact/", views.contact, name="contact"),
    path("conditions-generales-de-vente/", views.page_legale("cgv"), name="cgv"),
    path("mentions-legales/", views.page_legale("mentions"), name="mentions"),
    path("confidentialite/", views.page_legale("confidentialite"), name="confidentialite"),
]
