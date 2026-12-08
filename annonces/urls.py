from django.urls import path

from . import views

urlpatterns = [
    path("", views.liste, name="annonces"),
    path("nouvelle/", views.creer, name="annonce_creer"),
    path("<int:pk>/", views.detail, name="annonce_detail"),
    path("<int:pk>/modifier/", views.modifier, name="annonce_modifier"),
    path("<int:pk>/aimer/", views.aimer, name="annonce_aimer"),
    path("<int:pk>/partager/", views.partager, name="annonce_partager"),
    path("<int:pk>/archiver/", views.archiver, name="annonce_archiver"),
    path("<int:pk>/epingler/", views.epingler, name="annonce_epingler"),
]