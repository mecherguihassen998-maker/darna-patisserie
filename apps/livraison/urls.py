from django.urls import path

from . import views

app_name = "livraison"

urlpatterns = [
    path("", views.tournee, name="tournee"),
    path("<str:reference>/", views.course, name="course"),
]
