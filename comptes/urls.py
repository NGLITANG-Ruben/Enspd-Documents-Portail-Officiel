from django.urls import path

from . import views

urlpatterns = [
    path("", views.accueil, name="accueil"),
    path("inscription/", views.inscription, name="inscription"),
    path("connexion/", views.connexion, name="connexion"),
    path("connexion/code/", views.saisie_code, name="saisie_code"),
    path("connexion/code/renvoyer/", views.renvoi_code, name="renvoi_code"),
    path("deconnexion/", views.deconnexion, name="deconnexion"),
    path("espace/", views.espace, name="espace"),
]