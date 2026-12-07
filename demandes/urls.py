from django.urls import path

from . import views

urlpatterns = [
    path("", views.mes_demandes, name="mes_demandes"),
    path("nouvelle/", views.nouvelle, name="nouvelle_demande"),
    path("<int:pk>/", views.detail, name="demande_detail"),
    path("pieces/<int:pk>/", views.piece, name="piece_jointe"),
    path("<int:pk>/annuler/", views.annuler, name="annuler_demande"),
    path("<int:pk>/redeposer/", views.redepot, name="redepot_pieces"),
    path("traitement/", views.liste_agent, name="agent_liste"),
]